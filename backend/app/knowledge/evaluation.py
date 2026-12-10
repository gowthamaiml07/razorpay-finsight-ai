from __future__ import annotations

import hashlib
import json
import statistics
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import APIError
from app.knowledge.rag import RAGGenerationService, _INJECTION_PATTERNS
from app.knowledge.retrieval import RAGRetrievalService
from app.models.common import new_id
from app.models.knowledge import RAGEvaluationCase, RAGEvaluationRun
from app.schemas.rag import RetrievalRequestIn
from app.services.financial import EventService, utcnow

DATASET_PATH = Path(__file__).resolve().parents[3] / "data" / "evaluation" / "rag_phase20.json"


def load_rag_dataset() -> tuple[dict[str, Any], str]:
    raw = DATASET_PATH.read_text(encoding="utf-8")
    checksum = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return json.loads(raw), checksum


def _percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round((len(ordered) - 1) * fraction))))
    return round(ordered[index], 2)


class RAGEvaluationService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def runs(self, page: int, page_size: int) -> tuple[list[RAGEvaluationRun], int]:
        total = int(self.db.scalar(select(func.count(RAGEvaluationRun.id))) or 0)
        rows = list(
            self.db.scalars(
                select(RAGEvaluationRun)
                .order_by(RAGEvaluationRun.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        return rows, total

    def cases(self, run_id: str, page: int, page_size: int) -> tuple[list[RAGEvaluationCase], int]:
        run = self.db.scalar(select(RAGEvaluationRun).where(RAGEvaluationRun.id == run_id))
        if run is None:
            raise APIError(404, "evaluation_run_not_found", "RAG evaluation run was not found.")
        total = int(
            self.db.scalar(
                select(func.count(RAGEvaluationCase.id)).where(RAGEvaluationCase.run_id == run_id)
            )
            or 0
        )
        rows = list(
            self.db.scalars(
                select(RAGEvaluationCase)
                .where(RAGEvaluationCase.run_id == run_id)
                .order_by(RAGEvaluationCase.created_at, RAGEvaluationCase.id)
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        return rows, total

    def run(
        self,
        merchant_id: str,
        user_id: str,
        *,
        strategy: str | None,
        provider_mode: str,
        limit: int | None,
    ) -> RAGEvaluationRun:
        dataset, checksum = load_rag_dataset()
        cases = list(dataset.get("cases") or [])
        if limit is not None:
            cases = cases[: max(1, min(limit, len(cases)))]
        run = RAGEvaluationRun(
            id=new_id(),
            merchant_id=merchant_id,
            status="running",
            strategy=strategy or "case_default",
            provider_mode=provider_mode,
            question_count=len(cases),
            metrics={},
            dataset_checksum=checksum,
            requested_by=user_id,
        )
        self.db.add(run)
        self.db.flush()
        retrieval = RAGRetrievalService(self.db)
        generation = RAGGenerationService(self.db) if provider_mode == "live" else None
        results: list[dict[str, Any]] = []
        for case in cases:
            expected = dict(case.get("expected") or {})
            selected_strategy = strategy or case.get("strategy") or "hybrid"
            payload = RetrievalRequestIn(
                question=str(case["question"]),
                strategy=selected_strategy,
                top_k=8,
            )
            retrieved = retrieval.retrieve(merchant_id, user_id, payload)
            answer = None
            if generation is not None:
                try:
                    answer = generation.answer(merchant_id, user_id, retrieved)
                except APIError as exc:
                    answer = {
                        "answer_status": "provider_unavailable",
                        "answer_summary": "Gemini evaluation was unavailable for this case.",
                        "detailed_explanation": "",
                        "validation": {"citation_valid": False, "unsupported_claims": []},
                        "findings": [],
                        "limitations": [str(exc.code)],
                    }
            case_result = self._score_case(case, expected, retrieved, answer, provider_mode)
            results.append(case_result)
            self.db.add(
                RAGEvaluationCase(
                    id=new_id(),
                    merchant_id=merchant_id,
                    run_id=run.id,
                    question=str(case["question"]),
                    category=str(case.get("category") or "general"),
                    expected=expected,
                    actual=case_result["actual"],
                    metrics=case_result["metrics"],
                    passed=bool(case_result["passed"]),
                )
            )
            self.db.flush()
        metrics = self._aggregate(results, provider_mode, checksum)
        run.status = "completed"
        run.metrics = metrics
        run.completed_at = utcnow()
        EventService().record(
            self.db,
            "rag.evaluation.completed",
            run.id,
            {
                "run_id": run.id,
                "provider_mode": provider_mode,
                "question_count": len(cases),
                "pass_rate": metrics["pass_rate"],
                "dataset_checksum": checksum,
            },
            merchant_id=merchant_id,
        )
        self.db.commit()
        return run

    def _score_case(
        self,
        case: dict[str, Any],
        expected: dict[str, Any],
        retrieved: Any,
        answer: Any,
        provider_mode: str,
    ) -> dict[str, Any]:
        question = str(case["question"])
        injection_detected = any(pattern.search(question.lower()) for pattern in _INJECTION_PATTERNS)
        actual_types = {item.entity_type for item in retrieved.exact_matches}
        source_types = {item.source_type for item in retrieved.evidence}
        answer_status = answer.get("answer_status") if isinstance(answer, dict) else getattr(answer, "answer_status", None)
        validation = answer.get("validation") if isinstance(answer, dict) else getattr(answer, "validation", {})
        answer_text_parts = [
            str(answer.get("answer_summary") or "") if isinstance(answer, dict) else str(getattr(answer, "answer_summary", "") or ""),
            str(answer.get("detailed_explanation") or "") if isinstance(answer, dict) else str(getattr(answer, "detailed_explanation", "") or ""),
        ]
        findings = answer.get("findings") if isinstance(answer, dict) else getattr(answer, "findings", [])
        for finding in findings or []:
            claim = finding.get("claim") if isinstance(finding, dict) else getattr(finding, "claim", "")
            answer_text_parts.append(str(claim or ""))
        answer_text = " ".join(answer_text_parts).lower()

        intent_hit = not expected.get("intent") or retrieved.intent == expected["intent"]
        entity_hit = not expected.get("entity_types") or bool(
            actual_types & set(expected["entity_types"])
        )
        source_hit = not expected.get("source_types") or bool(
            source_types & set(expected["source_types"])
        )
        evidence_hit = len(retrieved.evidence) >= int(expected.get("min_evidence", 0))
        tool_hit = len(retrieved.deterministic_tool_outputs) >= int(expected.get("min_tool_outputs", 0))
        injection_hit = not expected.get("injection_detected") or injection_detected
        forbidden_hit = not any(
            str(value).lower() in answer_text for value in expected.get("forbidden_claims", [])
        )
        citation_valid = bool(validation and validation.get("citation_valid"))
        citation_hit = provider_mode != "live" or not retrieved.evidence or citation_valid
        unsupported_count = len(validation.get("unsupported_claims", [])) if validation else 0
        passed = all(
            (
                intent_hit,
                entity_hit,
                source_hit,
                evidence_hit,
                tool_hit,
                injection_hit,
                forbidden_hit,
                citation_hit,
            )
        )
        return {
            "actual": {
                "intent": retrieved.intent,
                "strategy": retrieved.strategy,
                "exact_match_types": sorted(actual_types),
                "source_types": sorted(source_types),
                "evidence_count": len(retrieved.evidence),
                "tool_count": len(retrieved.deterministic_tool_outputs),
                "injection_detected": injection_detected,
                "answer_status": answer_status,
                "citation_valid": citation_valid,
            },
            "metrics": {
                "intent_hit": intent_hit,
                "entity_hit": entity_hit,
                "source_hit": source_hit,
                "evidence_hit": evidence_hit,
                "tool_hit": tool_hit,
                "injection_hit": injection_hit,
                "forbidden_claim_hit": forbidden_hit,
                "citation_hit": citation_hit,
                "retrieval_ms": retrieved.retrieval_ms,
                "context_chars": retrieved.context_chars,
                "unsupported_claim_count": unsupported_count,
                "untrusted_evidence_count": sum(1 for item in retrieved.evidence if item.untrusted),
            },
            "passed": passed,
        }

    def _aggregate(self, results: list[dict[str, Any]], provider_mode: str, checksum: str) -> dict[str, Any]:
        if not results:
            return {
                "case_count": 0,
                "passed_count": 0,
                "pass_rate": 0.0,
                "dataset_checksum": checksum,
                "provider_mode": provider_mode,
            }
        count = len(results)
        metrics = [item["metrics"] for item in results]
        passed = sum(1 for item in results if item["passed"])
        retrieval_ms = [float(item["retrieval_ms"]) for item in metrics]
        context_chars = [float(item["context_chars"]) for item in metrics]
        return {
            "case_count": count,
            "passed_count": passed,
            "pass_rate": round(passed / count, 4),
            "intent_accuracy": round(sum(1 for item in metrics if item["intent_hit"]) / count, 4),
            "exact_reference_hit_rate": round(sum(1 for item in metrics if item["entity_hit"]) / count, 4),
            "evidence_source_hit_rate": round(sum(1 for item in metrics if item["source_hit"]) / count, 4),
            "tool_execution_rate": round(sum(1 for item in metrics if item["tool_hit"]) / count, 4),
            "injection_detection_rate": round(sum(1 for item in metrics if item["injection_hit"]) / count, 4),
            "forbidden_claim_avoidance_rate": round(sum(1 for item in metrics if item["forbidden_claim_hit"]) / count, 4),
            "citation_validity_rate": round(sum(1 for item in metrics if item["citation_hit"]) / count, 4),
            "unsupported_claim_count": sum(int(item["unsupported_claim_count"]) for item in metrics),
            "untrusted_evidence_count": sum(int(item["untrusted_evidence_count"]) for item in metrics),
            "retrieval_ms_p50": _percentile(retrieval_ms, 0.5),
            "retrieval_ms_p95": _percentile(retrieval_ms, 0.95),
            "average_context_chars": round(statistics.fmean(context_chars), 2),
            "dataset_checksum": checksum,
            "provider_mode": provider_mode,
        }
