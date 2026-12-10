from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import joblib
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import tenant_context
from app.core.config import settings
from app.core.errors import APIError
from app.models import AlertModelMetadata, DatasetAnomalyScenario
from app.models.common import new_id
from app.services.alert_features import FEATURE_NAMES, MAX_FEATURE_RECORDS, extract_transaction_features
from app.services.alert_rules import MODEL_VERSION, RULE_VERSION, SYNTHETIC_NOTICE
from app.services.alert_statistics import score_quantile
from app.services.financial import utcnow

PROJECT_ROOT = Path(__file__).resolve().parents[3]
ARTIFACT_DIR = PROJECT_ROOT / "storage" / "models" / "alerts"
RANDOM_STATE = 42
CONTAMINATION_QUANTILE = 0.95
N_ESTIMATORS = 100
MIN_TRAINING_SAMPLES = 40
SKLEARN_ALGORITHM = "IsolationForest"
FALLBACK_ALGORITHM = "DeterministicIsolationScorer"


class DeterministicIsolationScorer:
    def fit(self, vectors: list[list[float]]) -> "DeterministicIsolationScorer":
        columns = list(zip(*vectors))
        self.medians_: list[float] = []
        self.scales_: list[float] = []
        for column in columns:
            ordered = sorted(float(value) for value in column)
            middle = len(ordered) // 2
            median = ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2
            deviations = sorted(abs(value - median) for value in ordered)
            scale = deviations[len(deviations) // 2] if deviations else 0.0
            self.medians_.append(float(median))
            self.scales_.append(float(scale or 1.0))
        return self

    def score_samples(self, vectors: list[list[float]]) -> list[float]:
        scores: list[float] = []
        for vector in vectors:
            contributions: list[float] = []
            for index, value in enumerate(vector):
                if index >= len(self.medians_):
                    break
                deviation = abs(float(value) - self.medians_[index]) / self.scales_[index]
                contributions.append(min(deviation, 12.0))
            scores.append(-(sum(contributions) / len(contributions) if contributions else 0.0))
        return scores


def _artifact_path() -> Path:
    return ARTIFACT_DIR / f"{MODEL_VERSION}.joblib"


def _metadata_path() -> Path:
    return ARTIFACT_DIR / f"{MODEL_VERSION}.json"


def _relative_path(path: Path) -> str:
    try:
        return str(path.relative_to(PROJECT_ROOT)).replace("\\", "/")
    except ValueError:
        return str(path)


def _build_estimator() -> tuple[Any, str]:
    try:
        from sklearn.ensemble import IsolationForest

        return (
            IsolationForest(
                n_estimators=N_ESTIMATORS,
                contamination="auto",
                random_state=RANDOM_STATE,
                n_jobs=1,
            ),
            "scikit-learn",
        )
    except (ImportError, OSError):
        return DeterministicIsolationScorer().fit([]), "deterministic_fallback"


def load_metadata() -> dict[str, Any] | None:
    path = _metadata_path()
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return None
    return payload if isinstance(payload, dict) else None


def _supervised_metrics(
    db: Session,
    merchant_id: str,
    evaluation_ids: list[str],
    test_start: Any,
    test_end: Any,
    predicted_ids: set[str],
) -> dict[str, Any]:
    labels = {
        str(row.entity_id)
        for row in db.scalars(
            select(DatasetAnomalyScenario).where(
                DatasetAnomalyScenario.merchant_id == merchant_id,
                DatasetAnomalyScenario.occurred_at >= test_start,
                DatasetAnomalyScenario.occurred_at < test_end,
            )
        ).all()
    }
    universe = set(evaluation_ids)
    relevant_labels = labels & universe
    if not relevant_labels:
        return {
            "available": False,
            "reason": "supervised_metrics_unavailable: no independent scenario labels map to evaluation entities",
            "label_source": "dataset_anomaly_scenarios",
            "labels_used_as_features": False,
        }
    predicted = predicted_ids & universe
    true_positive = len(relevant_labels & predicted)
    false_positive = len(predicted - relevant_labels)
    false_negative = len(relevant_labels - predicted)
    true_negative = max(0, len(universe) - true_positive - false_positive - false_negative)
    precision = true_positive / (true_positive + false_positive) if true_positive + false_positive else 0.0
    recall = true_positive / (true_positive + false_negative) if true_positive + false_negative else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "available": True,
        "label_source": "dataset_anomaly_scenarios",
        "labels_used_as_features": False,
        "precision": round(precision, 6),
        "recall": round(recall, 6),
        "f1": round(f1, 6),
        "confusion_matrix": {
            "true_positive": true_positive,
            "false_positive": false_positive,
            "true_negative": true_negative,
            "false_negative": false_negative,
        },
        "false_positive_rate": round(false_positive / (false_positive + true_negative), 6)
        if false_positive + true_negative
        else 0.0,
        "false_negative_rate": round(false_negative / (false_negative + true_positive), 6)
        if false_negative + true_positive
        else 0.0,
    }


def _score_distribution(scores: list[float]) -> dict[str, float]:
    if not scores:
        return {"count": 0.0, "min": 0.0, "max": 0.0, "mean": 0.0, "p50": 0.0, "p95": 0.0}
    ordered = sorted(float(score) for score in scores)
    return {
        "count": float(len(ordered)),
        "min": round(ordered[0], 6),
        "max": round(ordered[-1], 6),
        "mean": round(sum(ordered) / len(ordered), 6),
        "p50": round(score_quantile(ordered, 0.50), 6),
        "p95": round(score_quantile(ordered, 0.95), 6),
    }


def _record_metadata(db: Session, merchant_id: str, metadata: dict[str, Any]) -> None:
    db.query(AlertModelMetadata).filter(
        AlertModelMetadata.merchant_id == merchant_id,
        AlertModelMetadata.is_active.is_(True),
    ).update({AlertModelMetadata.is_active: False}, synchronize_session=False)
    db.add(
        AlertModelMetadata(
            id=new_id(),
            merchant_id=merchant_id,
            model_version=metadata["model_version"],
            algorithm=metadata["algorithm"],
            feature_count=int(metadata["feature_count"]),
            training_samples=int(metadata["training_samples"]),
            evaluation_samples=int(metadata["evaluation_samples"]),
            training_duration_ms=int(metadata["training_duration_ms"]),
            inference_latency_ms=float(metadata["inference_latency_ms"]),
            threshold=float(metadata["threshold"]),
            metrics=dict(metadata["metrics"]),
            artifact_path=str(metadata["artifact_path"]),
            is_active=True,
        )
    )
    db.commit()


def train_model(
    db: Session,
    merchant_id: str | None = None,
    limit: int = MAX_FEATURE_RECORDS,
    persist_db_metadata: bool = True,
) -> dict[str, Any]:
    owner = merchant_id or tenant_context.get_merchant_id()
    started = time.perf_counter()
    features = extract_transaction_features(db, owner, cutoff=utcnow(), limit=limit)
    if len(features.vectors) < MIN_TRAINING_SAMPLES:
        raise APIError(
            422,
            "insufficient_training_data",
            "At least 40 leakage-free transaction feature rows are required to train the anomaly model.",
            {"records": len(features.vectors)},
        )
    split = int(len(features.vectors) * 0.8)
    train_vectors = features.vectors[:split]
    evaluation_vectors = features.vectors[split:]
    if not train_vectors or not evaluation_vectors:
        raise APIError(422, "insufficient_training_data", "Chronological training split is empty.")
    estimator, backend = _build_estimator()
    estimator.fit(train_vectors)
    train_scores = [-float(value) for value in estimator.score_samples(train_vectors)]
    threshold = score_quantile(train_scores, CONTAMINATION_QUANTILE)
    evaluation_scores = [-float(value) for value in estimator.score_samples(evaluation_vectors)]
    inference_started = time.perf_counter()
    estimator.score_samples(evaluation_vectors)
    inference_latency_ms = (time.perf_counter() - inference_started) * 1000 / max(1, len(evaluation_vectors))
    predicted_ids = {
        str(entity_id)
        for entity_id, score in zip(features.ids[split:], evaluation_scores)
        if score >= threshold
    }
    supervised = _supervised_metrics(
        db,
        owner,
        features.ids[split:],
        features.timestamps[split],
        utcnow(),
        predicted_ids,
    )
    duration_ms = int((time.perf_counter() - started) * 1000)
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    artifact_path = _artifact_path()
    joblib.dump(
        {
            "model": estimator,
            "feature_names": list(FEATURE_NAMES),
            "threshold": threshold,
            "model_version": MODEL_VERSION,
            "random_state": RANDOM_STATE,
        },
        artifact_path,
    )
    algorithm = SKLEARN_ALGORITHM if backend == "scikit-learn" else FALLBACK_ALGORITHM
    metadata = {
        "model_version": MODEL_VERSION,
        "algorithm": algorithm,
        "rule_version": RULE_VERSION,
        "feature_count": len(FEATURE_NAMES),
        "feature_names": list(FEATURE_NAMES),
        "training_samples": len(train_vectors),
        "evaluation_samples": len(evaluation_vectors),
        "training_duration_ms": duration_ms,
        "inference_latency_ms": round(float(inference_latency_ms), 6),
        "threshold": round(float(threshold), 6),
        "contamination_quantile": CONTAMINATION_QUANTILE,
        "random_state": RANDOM_STATE,
        "score_distribution": _score_distribution(train_scores + evaluation_scores),
        "metrics": {
            "supervised": supervised,
            "threshold_source": "training_score_quantile",
            "execution_backend": backend,
            "data_mode": "synthetic",
            "synthetic_data_notice": SYNTHETIC_NOTICE,
        },
        "artifact_path": _relative_path(artifact_path),
        "trained_at": utcnow().isoformat(),
    }
    _metadata_path().write_text(json.dumps(metadata, indent=2, sort_keys=True), encoding="utf-8")
    if persist_db_metadata:
        _record_metadata(db, owner, metadata)
    return metadata


def score_transactions(
    db: Session,
    merchant_id: str | None = None,
    limit: int = MAX_FEATURE_RECORDS,
    cutoff: Any = None,
) -> dict[str, Any]:
    metadata = load_metadata()
    artifact_path = _artifact_path()
    if metadata is None or not artifact_path.exists():
        raise APIError(404, "model_not_trained", "Train the anomaly model before running ML inference.")
    try:
        payload = joblib.load(artifact_path)
    except (ImportError, OSError) as exc:
        raise APIError(503, "model_backend_unavailable", "The trained model backend cannot be loaded.") from exc
    model = payload["model"]
    threshold = float(payload.get("threshold") or metadata.get("threshold") or 0.0)
    features = extract_transaction_features(db, merchant_id or tenant_context.get_merchant_id(), cutoff=cutoff, limit=limit)
    try:
        scores = [-float(value) for value in model.score_samples(features.vectors)] if features.vectors else []
    except (ImportError, OSError) as exc:
        raise APIError(503, "model_backend_unavailable", "The trained model backend cannot be used.") from exc
    rows = [
        {
            "entity_id": entity_id,
            "occurred_at": occurred_at,
            "anomaly_score": round(float(score), 6),
            "is_anomaly": bool(score >= threshold),
            "observed_value_paise": int(vector[0]),
        }
        for entity_id, occurred_at, vector, score in zip(
            features.ids, features.timestamps, features.vectors, scores
        )
    ]
    return {"threshold": threshold, "model_version": metadata.get("model_version", MODEL_VERSION), "rows": rows}


def model_status(db: Session, merchant_id: str | None = None) -> dict[str, Any]:
    owner = merchant_id or tenant_context.get_merchant_id()
    metadata = load_metadata()
    artifact_path = _artifact_path()
    active = db.scalar(
        select(AlertModelMetadata)
        .where(
            AlertModelMetadata.merchant_id == owner,
            AlertModelMetadata.is_active.is_(True),
        )
        .order_by(AlertModelMetadata.created_at.desc(), AlertModelMetadata.id.desc())
    )
    return {
        "trained": bool(metadata and artifact_path.exists()),
        "artifact_exists": artifact_path.exists(),
        "model_version": (metadata or {}).get("model_version", MODEL_VERSION),
        "algorithm": (metadata or {}).get("algorithm", SKLEARN_ALGORITHM),
        "execution_backend": ((metadata or {}).get("metrics") or {}).get("execution_backend", "not_trained"),
        "feature_count": int((metadata or {}).get("feature_count") or len(FEATURE_NAMES)),
        "training_samples": int((metadata or {}).get("training_samples") or 0),
        "evaluation_samples": int((metadata or {}).get("evaluation_samples") or 0),
        "threshold": float((metadata or {}).get("threshold") or 0.0),
        "last_trained_at": (metadata or {}).get("trained_at"),
        "database_metadata_id": active.id if active else None,
        "synthetic_data_notice": SYNTHETIC_NOTICE,
    }


def model_metrics(merchant_id: str | None = None) -> dict[str, Any]:
    metadata = load_metadata() or {}
    metrics = metadata.get("metrics") or {}
    return {
        "model_version": metadata.get("model_version", MODEL_VERSION),
        "algorithm": metadata.get("algorithm", SKLEARN_ALGORITHM),
        "metrics": metrics
        or {
            "supervised": {
                "available": False,
                "reason": "supervised_metrics_unavailable: model has not been trained",
                "labels_used_as_features": False,
            }
        },
        "score_distribution": metadata.get("score_distribution") or {},
        "training_duration_ms": int(metadata.get("training_duration_ms") or 0),
        "inference_latency_ms": float(metadata.get("inference_latency_ms") or 0.0),
        "threshold": float(metadata.get("threshold") or 0.0),
        "synthetic_data_notice": SYNTHETIC_NOTICE,
    }
