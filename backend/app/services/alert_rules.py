from __future__ import annotations

from typing import Any

import sqlalchemy as sa
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import tenant_context
from app.core.config import settings
from app.core.enums import AlertCategory, AlertSeverityLevel, DetectionMethod, RuleOperator
from app.core.errors import APIError
from app.models import AlertRule, AlertRuleVersion
from app.models.common import new_id
from app.services.financial import not_found, utcnow

RULE_VERSION = "phase14-v1"
MODEL_VERSION = "phase14-iforest-v1"
SYNTHETIC_NOTICE = (
    "Synthetic financial data. Alerts and anomaly detections are deterministic demonstrations "
    "for review and are not confirmed fraud, financial loss or compliance findings."
)
EVALUATION_WINDOWS = ("1h", "24h", "7d", "30d", "90d")
OPERATORS = tuple(item.value for item in RuleOperator)
SEVERITIES = tuple(item.value for item in AlertSeverityLevel)
CATEGORIES = tuple(item.value for item in AlertCategory)
DETECTION_METHODS = tuple(item.value for item in DetectionMethod)
ALLOWED_METRICS = (
    "payment_failure_rate_bps",
    "transaction_amount_paise",
    "captured_revenue_paise",
    "refund_rate_bps",
    "settlement_shortfall_paise",
    "settlement_delay_minutes",
    "unallocated_deduction_count",
    "processing_fee_rate_bps",
    "overdue_invoice_count",
    "tax_evidence_missing_count",
    "duplicate_financial_reference_count",
    "report_failed_count",
)
ALLOWED_CONFIG_KEYS = (
    "segment",
    "exclude_pending",
    "only_completed_settlements",
    "require_actual_payout",
    "min_evidence_count",
    "comparison",
)
UPDATABLE_FIELDS = (
    "name",
    "description",
    "category",
    "metric",
    "operator",
    "threshold_value",
    "threshold_bps",
    "evaluation_window",
    "min_sample_size",
    "severity",
    "cooldown_minutes",
    "enabled",
    "config",
)
MAX_CONFIG_DEPTH = 4


def _rule(
    rule_key: str,
    name: str,
    description: str,
    category: str,
    metric: str,
    operator: str,
    threshold_value: int,
    evaluation_window: str,
    min_sample_size: int,
    severity: str,
    cooldown_minutes: int,
    threshold_bps: int | None = None,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "rule_key": rule_key,
        "name": name,
        "description": description,
        "category": category,
        "metric": metric,
        "operator": operator,
        "threshold_value": threshold_value,
        "threshold_bps": threshold_bps,
        "evaluation_window": evaluation_window,
        "min_sample_size": min_sample_size,
        "severity": severity,
        "cooldown_minutes": cooldown_minutes,
        "enabled": True,
        "rule_version": RULE_VERSION,
        "config": config or {},
    }


DEFAULT_RULES: tuple[dict[str, Any], ...] = (
    _rule(
        "payment_failure_spike",
        "Payment failure spike",
        "Finalized payment failures exceed the recent robust baseline.",
        AlertCategory.PAYMENTS,
        "payment_failure_rate_bps",
        RuleOperator.GT,
        2500,
        "24h",
        10,
        AlertSeverityLevel.HIGH,
        60,
        threshold_bps=1500,
        config={"exclude_pending": True},
    ),
    _rule(
        "unusual_transaction_amount",
        "Unusual transaction amount",
        "A captured payment amount is materially above the recent transaction baseline.",
        AlertCategory.PAYMENTS,
        "transaction_amount_paise",
        RuleOperator.GT,
        500_000,
        "30d",
        5,
        AlertSeverityLevel.MEDIUM,
        120,
        threshold_bps=3000,
    ),
    _rule(
        "captured_revenue_drop",
        "Captured revenue drop",
        "Captured revenue in the window is materially below the recent robust baseline.",
        AlertCategory.PAYMENTS,
        "captured_revenue_paise",
        RuleOperator.LT,
        1,
        "24h",
        3,
        AlertSeverityLevel.HIGH,
        180,
        threshold_bps=1500,
    ),
    _rule(
        "refund_rate_spike",
        "Refund rate spike",
        "Processed refund value as a share of captured revenue exceeds the recent baseline.",
        AlertCategory.REFUNDS,
        "refund_rate_bps",
        RuleOperator.GT,
        1200,
        "7d",
        3,
        AlertSeverityLevel.MEDIUM,
        180,
        threshold_bps=1000,
    ),
    _rule(
        "settlement_shortfall",
        "Settlement shortfall",
        "Completed settlement payout is below expected payout with actual payout evidence recorded.",
        AlertCategory.SETTLEMENTS,
        "settlement_shortfall_paise",
        RuleOperator.GT,
        100,
        "30d",
        1,
        AlertSeverityLevel.HIGH,
        240,
        config={"only_completed_settlements": True, "require_actual_payout": True},
    ),
    _rule(
        "settlement_delay",
        "Settlement delay",
        "Settlement completion proxy duration is above the recent baseline.",
        AlertCategory.SETTLEMENTS,
        "settlement_delay_minutes",
        RuleOperator.GT,
        720,
        "30d",
        2,
        AlertSeverityLevel.MEDIUM,
        240,
        threshold_bps=2000,
        config={"only_completed_settlements": True},
    ),
    _rule(
        "unallocated_deduction",
        "Unallocated settlement deduction",
        "A recorded settlement deduction has no linked reconciliation or tax evidence.",
        AlertCategory.SETTLEMENTS,
        "unallocated_deduction_count",
        RuleOperator.GT,
        0,
        "30d",
        1,
        AlertSeverityLevel.MEDIUM,
        240,
    ),
    _rule(
        "processing_fee_variance",
        "Processing fee variance",
        "Processing fee rate differs materially from the recent robust baseline.",
        AlertCategory.SETTLEMENTS,
        "processing_fee_rate_bps",
        RuleOperator.GT,
        350,
        "7d",
        2,
        AlertSeverityLevel.LOW,
        360,
        threshold_bps=1000,
    ),
    _rule(
        "overdue_invoice",
        "Overdue invoice",
        "Collectible invoices are past their due date and remain unpaid.",
        AlertCategory.INVOICES,
        "overdue_invoice_count",
        RuleOperator.GT,
        0,
        "30d",
        1,
        AlertSeverityLevel.MEDIUM,
        720,
    ),
    _rule(
        "tax_evidence_missing",
        "Tax evidence missing",
        "Captured payments in the window have no deterministic GST evidence record.",
        AlertCategory.TAX,
        "tax_evidence_missing_count",
        RuleOperator.GT,
        0,
        "30d",
        1,
        AlertSeverityLevel.MEDIUM,
        720,
    ),
    _rule(
        "duplicate_financial_reference",
        "Duplicate financial reference",
        "Multiple finalized payments share the same order reference in the window.",
        AlertCategory.INTEGRITY,
        "duplicate_financial_reference_count",
        RuleOperator.GT,
        0,
        "30d",
        2,
        AlertSeverityLevel.HIGH,
        360,
    ),
    _rule(
        "report_failed",
        "Report generation failed",
        "Generated reports failed during the evaluation window.",
        AlertCategory.REPORTING,
        "report_failed_count",
        RuleOperator.GT,
        0,
        "7d",
        1,
        AlertSeverityLevel.LOW,
        360,
    ),
)

DEFAULT_RULE_MAP = {item["rule_key"]: item for item in DEFAULT_RULES}


def serialize_rule(rule: AlertRule) -> dict[str, Any]:
    return {
        "id": rule.id,
        "merchant_id": rule.merchant_id,
        "rule_key": rule.rule_key,
        "name": rule.name,
        "description": rule.description,
        "category": rule.category,
        "metric": rule.metric,
        "operator": rule.operator,
        "threshold_value": int(rule.threshold_value),
        "threshold_bps": rule.threshold_bps,
        "evaluation_window": rule.evaluation_window,
        "min_sample_size": int(rule.min_sample_size),
        "severity": rule.severity,
        "cooldown_minutes": int(rule.cooldown_minutes),
        "enabled": bool(rule.enabled),
        "rule_version": rule.rule_version,
        "config": rule.config or {},
        "created_at": rule.created_at,
        "updated_at": rule.updated_at,
        "last_evaluated_at": rule.last_evaluated_at,
        "last_triggered_at": rule.last_triggered_at,
    }


def _sanitize_config(value: Any, depth: int = 0) -> Any:
    if depth > MAX_CONFIG_DEPTH:
        raise APIError(422, "invalid_rule_config", "Rule configuration is too deeply nested.")
    if value is None or isinstance(value, (bool, int)):
        return value
    if isinstance(value, str):
        if len(value) > 200 or "__" in value:
            raise APIError(422, "invalid_rule_config", "Rule configuration contains an unsupported value.")
        return value
    if isinstance(value, list):
        if len(value) > 50:
            raise APIError(422, "invalid_rule_config", "Rule configuration lists are bounded to 50 items.")
        return [_sanitize_config(item, depth + 1) for item in value]
    if isinstance(value, dict):
        if len(value) > 30:
            raise APIError(422, "invalid_rule_config", "Rule configuration objects are bounded to 30 keys.")
        return {
            str(key): _sanitize_config(item, depth + 1)
            for key, item in value.items()
            if str(key) in ALLOWED_CONFIG_KEYS or str(key) in {"min_evidence_count", "comparison"}
        }
    raise APIError(422, "invalid_rule_config", "Rule configuration must contain JSON-safe values only.")


def validate_rule_values(values: dict[str, Any]) -> dict[str, Any]:
    validated = dict(values)
    if "metric" in validated and validated["metric"] not in ALLOWED_METRICS:
        raise APIError(422, "invalid_rule_metric", "The requested rule metric is not supported.")
    if "operator" in validated and validated["operator"] not in OPERATORS:
        raise APIError(422, "invalid_rule_operator", "The requested rule operator is not supported.")
    if "category" in validated and validated["category"] not in CATEGORIES:
        raise APIError(422, "invalid_rule_category", "The requested rule category is not supported.")
    if "severity" in validated and validated["severity"] not in SEVERITIES:
        raise APIError(422, "invalid_rule_severity", "The requested rule severity is not supported.")
    if "evaluation_window" in validated and validated["evaluation_window"] not in EVALUATION_WINDOWS:
        raise APIError(422, "invalid_rule_window", "The requested evaluation window is not supported.")
    for key in ("threshold_value", "min_sample_size", "cooldown_minutes"):
        if key in validated:
            value = validated[key]
            if isinstance(value, bool) or not isinstance(value, int) or value < (1 if key == "min_sample_size" else 0):
                raise APIError(422, "invalid_rule_value", f"{key} must be a bounded non-negative integer.")
    if "threshold_bps" in validated and validated["threshold_bps"] is not None:
        value = validated["threshold_bps"]
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 10_000:
            raise APIError(422, "invalid_rule_value", "threshold_bps must be between 0 and 10000.")
    for key in ("name", "description"):
        if key in validated and (not isinstance(validated[key], str) or not validated[key].strip()):
            raise APIError(422, "invalid_rule_value", f"{key} must be a non-empty string.")
    if "enabled" in validated and not isinstance(validated["enabled"], bool):
        raise APIError(422, "invalid_rule_value", "enabled must be a boolean.")
    if "config" in validated:
        validated["config"] = _sanitize_config(validated["config"] or {})
    return validated


def ensure_default_rules(db: Session) -> list[AlertRule]:
    merchant_id = tenant_context.get_merchant_id()
    for definition in DEFAULT_RULES:
        existing = db.scalar(
            select(AlertRule).where(AlertRule.merchant_id == merchant_id, AlertRule.rule_key == definition["rule_key"])
        )
        if existing is None:
            rule = AlertRule(
                id=new_id(),
                merchant_id=merchant_id,
                **definition,
            )
            db.add(rule)
            db.flush()
            db.add(
                AlertRuleVersion(
                    id=new_id(),
                    merchant_id=merchant_id,
                    rule_id=rule.id,
                    version=1,
                    config=dict(definition["config"]),
                    actor="system",
                )
            )
    db.commit()
    return list_rules(db)


def list_rules(db: Session) -> list[AlertRule]:
    return list(
        db.scalars(
            select(AlertRule)
            .where(AlertRule.merchant_id == tenant_context.get_merchant_id())
            .order_by(sa.asc(AlertRule.rule_key), sa.asc(AlertRule.id))
        ).all()
    )


def get_rule(db: Session, rule_id: str) -> AlertRule:
    rule = db.scalar(
        select(AlertRule).where(AlertRule.id == rule_id, AlertRule.merchant_id == tenant_context.get_merchant_id())
    )
    if rule is None:
        raise not_found("Alert rule", rule_id)
    return rule


def version_history(db: Session, rule_id: str) -> list[dict[str, Any]]:
    rule = get_rule(db, rule_id)
    rows = db.scalars(
        select(AlertRuleVersion)
        .where(AlertRuleVersion.merchant_id == rule.merchant_id, AlertRuleVersion.rule_id == rule.id)
        .order_by(sa.desc(AlertRuleVersion.version), sa.desc(AlertRuleVersion.created_at))
    ).all()
    return [
        {
            "id": item.id,
            "rule_id": item.rule_id,
            "version": int(item.version),
            "config": item.config or {},
            "actor": item.actor,
            "created_at": item.created_at,
        }
        for item in rows
    ]


def _next_version(db: Session, rule: AlertRule) -> int:
    current = db.scalar(
        select(func_max()).where(AlertRuleVersion.rule_id == rule.id, AlertRuleVersion.merchant_id == rule.merchant_id)
    )
    return int(current or 0) + 1


def func_max() -> Any:
    return sa.func.max(AlertRuleVersion.version)


def update_rule(db: Session, rule_id: str, patch: dict[str, Any], actor: str = "system") -> dict[str, Any]:
    rule = get_rule(db, rule_id)
    unknown = set(patch) - set(UPDATABLE_FIELDS)
    if unknown:
        raise APIError(422, "invalid_rule_field", "Unsupported rule fields.", {"fields": sorted(unknown)})
    values = validate_rule_values({key: value for key, value in patch.items() if value is not None})
    for key, value in values.items():
        setattr(rule, key, value)
    version = _next_version(db, rule)
    db.add(
        AlertRuleVersion(
            id=new_id(),
            merchant_id=rule.merchant_id,
            rule_id=rule.id,
            version=version,
            config=serialize_rule(rule)["config"],
            actor=actor[:80],
        )
    )
    rule.updated_at = utcnow()
    db.commit()
    db.refresh(rule)
    from app.services import alerts as alerts_service

    alerts_service.publish_event(
        "rule.updated",
        rule.id,
        {"rule_id": rule.id, "rule_key": rule.rule_key, "version": version, "actor": actor[:80]},
    )
    return serialize_rule(rule)


def restore_rule(db: Session, rule_id: str, actor: str = "system") -> dict[str, Any]:
    rule = get_rule(db, rule_id)
    definition = DEFAULT_RULE_MAP.get(rule.rule_key)
    if definition is None:
        raise APIError(422, "rule_not_restorable", "This rule has no built-in default configuration.")
    for key, value in definition.items():
        if key in UPDATABLE_FIELDS:
            setattr(rule, key, value)
    rule.rule_version = RULE_VERSION
    version = _next_version(db, rule)
    db.add(
        AlertRuleVersion(
            id=new_id(),
            merchant_id=rule.merchant_id,
            rule_id=rule.id,
            version=version,
            config=dict(definition["config"]),
            actor=actor[:80],
        )
    )
    rule.updated_at = utcnow()
    db.commit()
    db.refresh(rule)
    from app.services import alerts as alerts_service

    alerts_service.publish_event(
        "rule.updated",
        rule.id,
        {"rule_id": rule.id, "rule_key": rule.rule_key, "version": version, "actor": actor[:80], "restored": True},
    )
    return serialize_rule(rule)


def preview_rule(db: Session, rule_id: str) -> dict[str, Any]:
    rule = get_rule(db, rule_id)
    from app.services import alerts as alerts_service

    return alerts_service.rule_preview(db, rule)
