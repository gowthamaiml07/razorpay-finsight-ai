from __future__ import annotations

import csv
import io
import re
import time
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import sqlalchemy as sa
from fastapi import BackgroundTasks
from sqlalchemy import case, desc, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.core import tenant_context
from app.core.config import settings
from app.core.enums import (
    AlertCategory,
    AlertSeverity,
    AlertSeverityLevel,
    AlertStatus,
    AlertType,
    DetectionMethod,
    InvoiceStatus,
    PaymentStatus,
    RefundStatus,
    SettlementStatus,
)
from app.core.errors import APIError
from app.db.session import SessionLocal
from app.models import (
    Alert,
    AlertEvidence,
    AlertLifecycleEvent,
    AlertModelMetadata,
    AlertNotification,
    AlertRule,
    AlertRuleEvaluation,
    AnomalyDetection,
    DetectionExecution,
    GeneratedReport,
    Invoice,
    ReconciliationItem,
    Refund,
    Settlement,
    SettlementAdjustment,
    TaxRecord,
    Transaction,
)
from app.models.common import new_id
from app.schemas.settings import (
    ANOMALY_DEFAULTS,
    NOTIFICATION_DEFAULTS,
    is_quiet_hours,
    merge_preferences,
)
from app.services import alert_ml, alert_rules, alert_statistics
from app.services.dashboard import safe_bps
from app.services.financial import EventService, MerchantService, not_found, utcnow
from app.services.settlement_explorer import SettlementExplorerService

RULE_VERSION = alert_rules.RULE_VERSION
MODEL_VERSION = alert_rules.MODEL_VERSION
SYNTHETIC_NOTICE = alert_rules.SYNTHETIC_NOTICE
DETECTION_RECORD_LIMIT = 5000
DETECTION_TIME_LIMIT_SECONDS = 60
AUTOMATIC_TRIGGER_TYPES = {"scheduled", "event"}
EXPORT_LIMIT = 5000
MAX_PAGE_SIZE = 200
FINALIZED_PAYMENT_STATUSES = {
    PaymentStatus.CAPTURED,
    PaymentStatus.FAILED,
    PaymentStatus.PARTIALLY_REFUNDED,
    PaymentStatus.REFUNDED,
}
CAPTURED_PAYMENT_STATUSES = {
    PaymentStatus.CAPTURED,
    PaymentStatus.PARTIALLY_REFUNDED,
    PaymentStatus.REFUNDED,
}
STATISTICAL_Z_THRESHOLD = 3.5
CSV_NUMERIC_PATTERN = re.compile(r"^[+-]?\d+(?:\.\d+)?$")
SEVERITY_ORDER = {"info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}
alerts_session_factory: sessionmaker[Session] = SessionLocal

ALERT_TYPE_BY_RULE = {
    "payment_failure_spike": AlertType.PENDING_PAYMENT_AGING,
    "unusual_transaction_amount": AlertType.FEE_VARIANCE,
    "captured_revenue_drop": AlertType.SETTLEMENT_COMPLETED,
    "refund_rate_spike": AlertType.REFUND_SPIKE,
    "settlement_shortfall": AlertType.SETTLEMENT_DISCREPANCY,
    "settlement_delay": AlertType.SETTLEMENT_COMPLETED,
    "unallocated_deduction": AlertType.SETTLEMENT_DISCREPANCY,
    "processing_fee_variance": AlertType.FEE_VARIANCE,
    "overdue_invoice": AlertType.GST_DUE,
    "tax_evidence_missing": AlertType.GST_DUE,
    "duplicate_financial_reference": AlertType.SETTLEMENT_DISCREPANCY,
    "report_failed": AlertType.GST_DUE,
}
SEVERITY_TO_LEGACY = {
    AlertSeverityLevel.CRITICAL: AlertSeverity.DANGER,
    AlertSeverityLevel.HIGH: AlertSeverity.DANGER,
    AlertSeverityLevel.MEDIUM: AlertSeverity.WARNING,
    AlertSeverityLevel.LOW: AlertSeverity.INFO,
    AlertSeverityLevel.INFO: AlertSeverity.INFO,
}
ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    AlertStatus.OPEN: {"acknowledged", "under_review", "dismissed", "snoozed", "resolved"},
    AlertStatus.MONITORING: {"acknowledged", "under_review", "resolved", "dismissed", "open"},
    AlertStatus.ACKNOWLEDGED: {"under_review", "resolved", "dismissed", "snoozed", "open"},
    AlertStatus.UNDER_REVIEW: {"resolved", "dismissed", "snoozed", "open"},
    AlertStatus.DISMISSED: {"open"},
    AlertStatus.SNOOZED: {"open", "acknowledged", "under_review", "resolved"},
    AlertStatus.RESOLVED: {"open"},
}
EVENT_BY_STATUS = {
    "acknowledged": "alert.acknowledged",
    "resolved": "alert.resolved",
    "dismissed": "alert.dismissed",
    "open": "alert.reopened",
    "under_review": "alert.updated",
    "snoozed": "alert.updated",
    "monitoring": "alert.updated",
}


@dataclass(frozen=True)
class Observation:
    value: int
    sample_size: int
    window_start: datetime
    window_end: datetime
    entity_type: str
    entity_id: str
    details: dict[str, Any]
    evidence: list[dict[str, Any]]
    unit: str = "paise"


def _status(value: Any) -> str:
    return getattr(value, "value", str(value))


def _window_start(end: datetime, window: str) -> datetime:
    return end - alert_statistics.window_span(window)


def _evidence(
    record_type: str,
    entity_reference: str,
    recorded_field: str,
    observed_value: int | str,
    baseline_value: int | str | None,
    evaluation_period: str,
    source_resource: str,
    occurred_at: datetime | None = None,
) -> dict[str, Any]:
    return {
        "record_type": record_type,
        "entity_reference": entity_reference,
        "recorded_field": recorded_field,
        "observed_value": str(observed_value),
        "baseline_value": None if baseline_value is None else str(baseline_value),
        "evaluation_period": evaluation_period,
        "source_resource": source_resource,
        "occurred_at": occurred_at,
    }


def _period_label(start: datetime, end: datetime) -> str:
    return f"{start.isoformat()}..{end.isoformat()}"


def _transaction_series(
    db: Session, merchant_id: str, rule: AlertRule, end: datetime, metric: str
) -> list[Observation]:
    start = end - alert_statistics.window_span(rule.evaluation_window) * 6
    rows = db.execute(
        select(Transaction.created_at, Transaction.id, Transaction.amount_paise)
        .where(
            Transaction.merchant_id == merchant_id,
            Transaction.created_at >= start,
            Transaction.created_at < end,
            Transaction.payment_status.in_(CAPTURED_PAYMENT_STATUSES if metric == "transaction_amount_paise" else FINALIZED_PAYMENT_STATUSES),
        )
        .order_by(sa.asc(Transaction.created_at), sa.asc(Transaction.id))
        .limit(DETECTION_RECORD_LIMIT)
    ).all()
    observations: list[Observation] = []
    for occurred_at, entity_id, amount in rows:
        observations.append(
            Observation(
                value=int(amount),
                sample_size=1,
                window_start=occurred_at,
                window_end=occurred_at + timedelta(seconds=1),
                entity_type="transaction",
                entity_id=str(entity_id),
                details={"payment_amount_paise": int(amount)},
                evidence=[
                    _evidence(
                        "transaction",
                        str(entity_id),
                        "amount_paise",
                        int(amount),
                        None,
                        _period_label(occurred_at, occurred_at + timedelta(seconds=1)),
                        f"/api/v1/transactions/{entity_id}",
                        occurred_at,
                    )
                ],
            )
        )
    return observations


def _daily_grouped_series(
    db: Session, merchant_id: str, rule: AlertRule, end: datetime, metric: str
) -> list[Observation]:
    span = alert_statistics.window_span(rule.evaluation_window)
    start = end - span * 6
    day = sa.func.date_trunc("day", Transaction.created_at)
    finalized = sa.case(
        (Transaction.payment_status.in_(FINALIZED_PAYMENT_STATUSES), 1), else_=0
    )
    failed = sa.case((Transaction.payment_status == PaymentStatus.FAILED, 1), else_=0)
    captured = sa.case((Transaction.payment_status.in_(CAPTURED_PAYMENT_STATUSES), 1), else_=0)
    if metric == "payment_failure_rate_bps":
        query = (
            select(day.label("bucket"), func.sum(finalized), func.sum(failed), func.count(Transaction.id))
            .where(
                Transaction.merchant_id == merchant_id,
                Transaction.created_at >= start,
                Transaction.created_at < end,
                Transaction.payment_status.in_(FINALIZED_PAYMENT_STATUSES),
            )
            .group_by("bucket")
            .order_by(sa.asc("bucket"))
        )
        rows = db.execute(query).all()
        return [
            Observation(
                value=safe_bps(int(row[2] or 0), int(row[1] or 0)),
                sample_size=int(row[1] or 0),
                window_start=row[0],
                window_end=row[0] + timedelta(days=1),
                entity_type="merchant",
                entity_id=f"{merchant_id}:{row[0].date().isoformat()}",
                details={"finalized_payments": int(row[1] or 0), "failed_payments": int(row[2] or 0)},
                evidence=[
                    _evidence(
                        "payment_failure_denominator",
                        merchant_id,
                        "finalized_payment_count",
                        int(row[1] or 0),
                        None,
                        _period_label(row[0], row[0] + timedelta(days=1)),
                        "/api/v1/transactions?status=Failed",
                        row[0],
                    )
                ],
                unit="bps",
            )
            for row in rows
            if int(row[1] or 0) > 0
        ]

    query = (
        select(day.label("bucket"), func.sum(Transaction.amount_paise), func.count(Transaction.id))
        .where(
            Transaction.merchant_id == merchant_id,
            Transaction.created_at >= start,
            Transaction.created_at < end,
            Transaction.payment_status.in_(CAPTURED_PAYMENT_STATUSES),
            captured == 1,
        )
        .group_by("bucket")
        .order_by(sa.asc("bucket"))
    )
    rows = db.execute(query).all()
    return [
        Observation(
            value=int(row[1] or 0),
            sample_size=int(row[2] or 0),
            window_start=row[0],
            window_end=row[0] + timedelta(days=1),
            entity_type="merchant",
            entity_id=f"{merchant_id}:{row[0].date().isoformat()}",
            details={"captured_payments": int(row[2] or 0)},
            evidence=[
                _evidence(
                    "captured_revenue",
                    merchant_id,
                    "captured_amount_paise",
                    int(row[1] or 0),
                    None,
                    _period_label(row[0], row[0] + timedelta(days=1)),
                    "/api/v1/dashboard/overview",
                    row[0],
                )
            ],
        )
        for row in rows
    ]


def _refund_rate_series(db: Session, merchant_id: str, rule: AlertRule, end: datetime) -> list[Observation]:
    span = alert_statistics.window_span(rule.evaluation_window)
    start = end - span * 6
    refund_day = sa.func.date_trunc("day", Refund.processed_at)
    refund_rows = db.execute(
        select(refund_day.label("bucket"), func.sum(Refund.amount_paise), func.count(Refund.id))
        .where(
            Refund.merchant_id == merchant_id,
            Refund.refund_status == RefundStatus.PROCESSED,
            Refund.processed_at.is_not(None),
            Refund.processed_at >= start,
            Refund.processed_at < end,
        )
        .group_by("bucket")
        .order_by(sa.asc("bucket"))
    ).all()
    revenue_day = sa.func.date_trunc("day", Transaction.captured_at)
    revenue_rows = db.execute(
        select(revenue_day.label("bucket"), func.sum(Transaction.amount_paise))
        .where(
            Transaction.merchant_id == merchant_id,
            Transaction.payment_status.in_(CAPTURED_PAYMENT_STATUSES),
            Transaction.captured_at.is_not(None),
            Transaction.captured_at >= start,
            Transaction.captured_at < end,
        )
        .group_by("bucket")
        .order_by(sa.asc("bucket"))
    ).all()
    revenue = {row[0]: int(row[1] or 0) for row in revenue_rows}
    observations: list[Observation] = []
    for bucket, refund_amount, count in refund_rows:
        captured = revenue.get(bucket, 0)
        if captured <= 0:
            continue
        observations.append(
            Observation(
                value=safe_bps(int(refund_amount or 0), captured),
                sample_size=int(count or 0),
                window_start=bucket,
                window_end=bucket + timedelta(days=1),
                entity_type="merchant",
                entity_id=f"{merchant_id}:{bucket.date().isoformat()}",
                details={"processed_refund_paise": int(refund_amount or 0), "captured_revenue_paise": captured},
                evidence=[
                    _evidence(
                        "processed_refund",
                        merchant_id,
                        "refund_amount_paise",
                        int(refund_amount or 0),
                        captured,
                        _period_label(bucket, bucket + timedelta(days=1)),
                        "/api/v1/refunds",
                        bucket,
                    )
                ],
                unit="bps",
            )
        )
    return observations


def _settlement_series(db: Session, merchant_id: str, rule: AlertRule, end: datetime, metric: str) -> list[Observation]:
    span = alert_statistics.window_span(rule.evaluation_window)
    start = end - span * 6
    view = SettlementExplorerService(db)._settlement_view().subquery("alert_settlement_view")
    conditions = [
        view.c.merchant_id == merchant_id,
        view.c.settlement_date >= start,
        view.c.settlement_date < end,
        view.c.settlement_status == SettlementStatus.COMPLETED,
    ]
    if metric == "settlement_shortfall_paise":
        conditions.extend([view.c.discrepancy_paise < 0, view.c.actual_payout_paise > 0, view.c.utr_reference.is_not(None)])
    else:
        conditions.append(view.c.completion_proxy_minutes.is_not(None))
    rows = db.execute(select(view).where(*conditions).order_by(sa.asc(view.c.settlement_date))).all()
    observations: list[Observation] = []
    for row in rows:
        values = row._mapping
        if metric == "settlement_shortfall_paise":
            value = abs(int(values["discrepancy_paise"]))
            recorded_field = "payout_shortfall_paise"
        else:
            value = max(0, int(values["completion_proxy_minutes"]))
            recorded_field = "completion_proxy_minutes"
        settlement_id = str(values["id"])
        observations.append(
            Observation(
                value=value,
                sample_size=1,
                window_start=values["settlement_date"],
                window_end=values["settlement_date"] + timedelta(seconds=1),
                entity_type="settlement",
                entity_id=settlement_id,
                details={
                    "expected_payout_paise": int(values["expected_payout_paise"]),
                    "actual_payout_paise": int(values["actual_payout_paise"]),
                    "reconciliation_status": str(values["reconciliation_status"]),
                },
                evidence=[
                    _evidence(
                        "settlement",
                        settlement_id,
                        recorded_field,
                        value,
                        values["expected_payout_paise"],
                        _period_label(values["settlement_date"], values["settlement_date"] + timedelta(seconds=1)),
                        f"/api/v1/settlements/{settlement_id}",
                        values["settlement_date"],
                    )
                ],
            )
        )
    return observations


def _unallocated_deduction_series(
    db: Session, merchant_id: str, rule: AlertRule, end: datetime
) -> list[Observation]:
    start = end - alert_statistics.window_span(rule.evaluation_window) * 6
    adjustments = db.scalars(
        select(SettlementAdjustment)
        .where(
            SettlementAdjustment.merchant_id == merchant_id,
            SettlementAdjustment.created_at >= start,
            SettlementAdjustment.created_at < end,
        )
        .order_by(sa.asc(SettlementAdjustment.created_at))
        .limit(DETECTION_RECORD_LIMIT)
    ).all()
    observations: list[Observation] = []
    for adjustment in adjustments:
        token = adjustment.reference or adjustment.reason
        linked = db.scalar(
            select(func.count(ReconciliationItem.id)).where(
                ReconciliationItem.merchant_id == merchant_id,
                ReconciliationItem.settlement_id == adjustment.settlement_id,
                ReconciliationItem.explanation.ilike(f"%{token}%") if token else sa.false(),
            )
        )
        if linked:
            continue
        observations.append(
            Observation(
                value=1,
                sample_size=1,
                window_start=adjustment.created_at,
                window_end=adjustment.created_at + timedelta(seconds=1),
                entity_type="settlement",
                entity_id=adjustment.settlement_id,
                details={
                    "adjustment_id": adjustment.id,
                    "adjustment_type": _status(adjustment.adjustment_type),
                    "signed_amount_paise": int(adjustment.signed_amount_paise),
                },
                evidence=[
                    _evidence(
                        "settlement_adjustment",
                        adjustment.id,
                        "signed_amount_paise",
                        int(adjustment.signed_amount_paise),
                        0,
                        _period_label(adjustment.created_at, adjustment.created_at + timedelta(seconds=1)),
                        f"/api/v1/settlements/{adjustment.settlement_id}",
                        adjustment.created_at,
                    )
                ],
            )
        )
    return observations


def _fee_rate_series(db: Session, merchant_id: str, rule: AlertRule, end: datetime) -> list[Observation]:
    span = alert_statistics.window_span(rule.evaluation_window)
    start = end - span * 6
    day = sa.func.date_trunc("day", Settlement.created_at)
    rows = db.execute(
        select(day.label("bucket"), func.sum(Settlement.fee_amount_paise), func.sum(Settlement.gross_amount_paise), func.count(Settlement.id))
        .where(
            Settlement.merchant_id == merchant_id,
            Settlement.created_at >= start,
            Settlement.created_at < end,
            Settlement.settlement_status == SettlementStatus.COMPLETED,
            Settlement.gross_amount_paise > 0,
        )
        .group_by("bucket")
        .order_by(sa.asc("bucket"))
    ).all()
    return [
        Observation(
            value=safe_bps(int(row[1] or 0), int(row[2] or 0)),
            sample_size=int(row[3] or 0),
            window_start=row[0],
            window_end=row[0] + timedelta(days=1),
            entity_type="merchant",
            entity_id=f"{merchant_id}:{row[0].date().isoformat()}",
            details={"fee_paise": int(row[1] or 0), "gross_paise": int(row[2] or 0)},
            evidence=[
                _evidence(
                    "processing_fee",
                    merchant_id,
                    "fee_rate_bps",
                    safe_bps(int(row[1] or 0), int(row[2] or 0)),
                    None,
                    _period_label(row[0], row[0] + timedelta(days=1)),
                    "/api/v1/settlements",
                    row[0],
                )
            ],
            unit="bps",
        )
        for row in rows
    ]


def _overdue_invoice_series(db: Session, merchant_id: str, rule: AlertRule, end: datetime) -> list[Observation]:
    start = end - alert_statistics.window_span(rule.evaluation_window) * 6
    day = sa.func.date_trunc("day", Invoice.due_at)
    rows = db.execute(
        select(day.label("bucket"), func.count(Invoice.id), func.sum(Invoice.total_amount_paise))
        .where(
            Invoice.merchant_id == merchant_id,
            Invoice.invoice_status.in_((InvoiceStatus.SENT, InvoiceStatus.OVERDUE)),
            Invoice.invoice_status.notin_((InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED, InvoiceStatus.PAID)),
            Invoice.due_at >= start,
            Invoice.due_at < end,
            Invoice.due_at <= end,
            Invoice.paid_at.is_(None),
        )
        .group_by("bucket")
        .order_by(sa.asc("bucket"))
    ).all()
    return [
        Observation(
            value=int(row[1] or 0),
            sample_size=int(row[1] or 0),
            window_start=row[0],
            window_end=row[0] + timedelta(days=1),
            entity_type="merchant",
            entity_id=f"{merchant_id}:{row[0].date().isoformat()}",
            details={"overdue_amount_paise": int(row[2] or 0)},
            evidence=[
                _evidence(
                    "invoice",
                    merchant_id,
                    "overdue_invoice_count",
                    int(row[1] or 0),
                    None,
                    _period_label(row[0], row[0] + timedelta(days=1)),
                    "/api/v1/invoice-intelligence/explorer",
                    row[0],
                )
            ],
        )
        for row in rows
    ]


def _tax_evidence_series(db: Session, merchant_id: str, rule: AlertRule, end: datetime) -> list[Observation]:
    start = end - alert_statistics.window_span(rule.evaluation_window) * 6
    tax_references = select(TaxRecord.reference_id).where(TaxRecord.merchant_id == merchant_id)
    rows = db.execute(
        select(
            sa.func.date_trunc("day", Transaction.captured_at).label("bucket"),
            func.count(Transaction.id),
        )
        .where(
            Transaction.merchant_id == merchant_id,
            Transaction.payment_status.in_(CAPTURED_PAYMENT_STATUSES),
            Transaction.captured_at.is_not(None),
            Transaction.captured_at >= start,
            Transaction.captured_at < end,
            Transaction.id.not_in(tax_references),
        )
        .group_by("bucket")
        .order_by(sa.asc("bucket"))
    ).all()
    return [
        Observation(
            value=int(row[1] or 0),
            sample_size=int(row[1] or 0),
            window_start=row[0],
            window_end=row[0] + timedelta(days=1),
            entity_type="merchant",
            entity_id=f"{merchant_id}:{row[0].date().isoformat()}",
            details={"missing_tax_evidence_payments": int(row[1] or 0)},
            evidence=[
                _evidence(
                    "tax_record",
                    merchant_id,
                    "missing_tax_evidence_count",
                    int(row[1] or 0),
                    None,
                    _period_label(row[0], row[0] + timedelta(days=1)),
                    "/api/v1/tax/intelligence/reconciliation",
                    row[0],
                )
            ],
        )
        for row in rows
    ]


def _duplicate_reference_series(db: Session, merchant_id: str, rule: AlertRule, end: datetime) -> list[Observation]:
    start = end - alert_statistics.window_span(rule.evaluation_window) * 6
    rows = db.execute(
        select(Transaction.order_id, func.count(Transaction.id))
        .where(
            Transaction.merchant_id == merchant_id,
            Transaction.created_at >= start,
            Transaction.created_at < end,
            Transaction.payment_status.in_(FINALIZED_PAYMENT_STATUSES),
        )
        .group_by(Transaction.order_id)
        .having(func.count(Transaction.id) > 1)
        .order_by(sa.asc(Transaction.order_id))
        .limit(DETECTION_RECORD_LIMIT)
    ).all()
    return [
        Observation(
            value=int(row[1] or 0) - 1,
            sample_size=int(row[1] or 0),
            window_start=start,
            window_end=end,
            entity_type="order",
            entity_id=str(row[0]),
            details={"matching_finalized_payments": int(row[1] or 0)},
            evidence=[
                _evidence(
                    "transaction",
                    str(row[0]),
                    "duplicate_order_reference_count",
                    int(row[1] or 0),
                    None,
                    _period_label(start, end),
                    f"/api/v1/transactions?search={row[0]}",
                    end,
                )
            ],
        )
        for row in rows
    ]


def _report_failed_series(db: Session, merchant_id: str, rule: AlertRule, end: datetime) -> list[Observation]:
    start = end - alert_statistics.window_span(rule.evaluation_window) * 6
    day = sa.func.date_trunc("day", GeneratedReport.created_at)
    rows = db.execute(
        select(day.label("bucket"), func.count(GeneratedReport.id))
        .where(
            GeneratedReport.merchant_id == merchant_id,
            GeneratedReport.created_at >= start,
            GeneratedReport.created_at < end,
            GeneratedReport.report_status == "failed",
        )
        .group_by("bucket")
        .order_by(sa.asc("bucket"))
    ).all()
    return [
        Observation(
            value=int(row[1] or 0),
            sample_size=int(row[1] or 0),
            window_start=row[0],
            window_end=row[0] + timedelta(days=1),
            entity_type="merchant",
            entity_id=f"{merchant_id}:{row[0].date().isoformat()}",
            details={"failed_reports": int(row[1] or 0)},
            evidence=[
                _evidence(
                    "generated_report",
                    merchant_id,
                    "failed_report_count",
                    int(row[1] or 0),
                    None,
                    _period_label(row[0], row[0] + timedelta(days=1)),
                    "/api/v1/reports/history",
                    row[0],
                )
            ],
        )
        for row in rows
    ]


def build_observations(
    db: Session,
    rule: AlertRule,
    end: datetime | None = None,
    limit: int = DETECTION_RECORD_LIMIT,
) -> list[Observation]:
    moment = end or utcnow()
    merchant_id = tenant_context.get_merchant_id()
    metric = rule.metric
    bounded = min(max(1, int(limit)), DETECTION_RECORD_LIMIT)
    if metric == "payment_failure_rate_bps":
        observations = _daily_grouped_series(db, merchant_id, rule, moment, metric)
    elif metric == "transaction_amount_paise":
        observations = _transaction_series(db, merchant_id, rule, moment, metric)
    elif metric == "captured_revenue_paise":
        observations = _daily_grouped_series(db, merchant_id, rule, moment, metric)
    elif metric == "refund_rate_bps":
        observations = _refund_rate_series(db, merchant_id, rule, moment)
    elif metric in {"settlement_shortfall_paise", "settlement_delay_minutes"}:
        observations = _settlement_series(db, merchant_id, rule, moment, metric)
    elif metric == "unallocated_deduction_count":
        observations = _unallocated_deduction_series(db, merchant_id, rule, moment)
    elif metric == "processing_fee_rate_bps":
        observations = _fee_rate_series(db, merchant_id, rule, moment)
    elif metric == "overdue_invoice_count":
        observations = _overdue_invoice_series(db, merchant_id, rule, moment)
    elif metric == "tax_evidence_missing_count":
        observations = _tax_evidence_series(db, merchant_id, rule, moment)
    elif metric == "duplicate_financial_reference_count":
        observations = _duplicate_reference_series(db, merchant_id, rule, moment)
    elif metric == "report_failed_count":
        observations = _report_failed_series(db, merchant_id, rule, moment)
    else:
        observations = []
    return observations[-bounded:]


def _observation_match(rule: AlertRule, observation: Observation, baseline_values: list[int]) -> tuple[bool, float, int]:
    baseline = alert_statistics.median_paise(baseline_values)
    matched = alert_statistics.compare_value(
        observation.value,
        baseline,
        rule.operator,
        int(rule.threshold_value),
        rule.threshold_bps,
        observation.unit,
    )
    z_score = alert_statistics.robust_z_score(observation.value, baseline_values)
    direction_ok = (
        z_score <= -STATISTICAL_Z_THRESHOLD
        if rule.operator in {"lt", "lte"}
        else z_score >= STATISTICAL_Z_THRESHOLD
    )
    statistical = direction_ok and observation.sample_size >= int(rule.min_sample_size)
    return matched, z_score, baseline


def rule_preview(db: Session, rule: AlertRule) -> dict[str, Any]:
    observations = build_observations(db, rule)
    matches: list[dict[str, Any]] = []
    for index, observation in enumerate(observations):
        baseline_values = [item.value for item in observations[max(0, index - 6) : index]]
        matched, z_score, baseline = _observation_match(rule, observation, baseline_values)
        if matched or abs(z_score) >= STATISTICAL_Z_THRESHOLD:
            matches.append(
                {
                    "entity_type": observation.entity_type,
                    "entity_id": observation.entity_id,
                    "observed_value": observation.value,
                    "unit": observation.unit,
                    "baseline_value": baseline,
                    "robust_z_score": round(float(z_score), 4),
                    "sample_size": observation.sample_size,
                    "window_start": observation.window_start,
                    "window_end": observation.window_end,
                    "matched_rule": matched,
                    "matched_statistical": abs(z_score) >= STATISTICAL_Z_THRESHOLD,
                }
            )
        if len(matches) >= 50:
            break
    return {
        "rule_id": rule.id,
        "rule_key": rule.rule_key,
        "rule_version": rule.rule_version,
        "observations_evaluated": len(observations),
        "matches": matches,
        "synthetic_data_notice": SYNTHETIC_NOTICE,
    }


def publish_event(event_type: str, entity_id: str, payload: dict[str, Any]) -> None:
    db = alerts_session_factory()
    try:
        EventService().record(
            db,
            event_type,
            entity_id,
            {"entity_id": entity_id, "data_mode": "synthetic", **payload},
        )
        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()


def _notification_preferences(db: Session) -> dict[str, Any]:
    setting = MerchantService(db).get_settings()
    return merge_preferences(NOTIFICATION_DEFAULTS, setting.notification_preferences or {})


def _notification_allowed_with_preferences(
    preferences: dict[str, Any],
    alert: Alert,
    moment: datetime,
) -> bool:
    if not bool(preferences.get("in_app_enabled")):
        return False
    categories = preferences.get("categories") or {}
    if categories.get(str(alert.category), True) is False:
        return False
    minimum = str(preferences.get("minimum_severity") or "info")
    severity = str(alert.severity_level or "info")
    if SEVERITY_ORDER.get(severity, 0) < SEVERITY_ORDER.get(minimum, 0):
        return False
    if is_quiet_hours(preferences, moment):
        return False
    return True


def _notification_allowed(db: Session, alert: Alert, moment: datetime | None = None) -> bool:
    return _notification_allowed_with_preferences(
        _notification_preferences(db),
        alert,
        moment or utcnow(),
    )


def _anomaly_preferences(db: Session) -> dict[str, Any]:
    setting = MerchantService(db).get_settings()
    return merge_preferences(ANOMALY_DEFAULTS, setting.anomaly_preferences or {})


def _preference_int(preferences: dict[str, Any], key: str) -> int:
    value = preferences.get(key)
    default = int(ANOMALY_DEFAULTS[key])
    return default if value is None else max(0, int(value))


def _preference_minutes(preferences: dict[str, Any], key: str) -> int:
    return _preference_int(preferences, key)


def _automatic_evaluation_allowed(
    db: Session,
    trigger_type: str,
    preferences: dict[str, Any],
    now: datetime,
) -> bool:
    if trigger_type not in AUTOMATIC_TRIGGER_TYPES:
        return True
    interval_seconds = _preference_minutes(preferences, "evaluation_interval_minutes") * 60
    last_started_at = db.scalar(
        select(DetectionExecution.started_at)
        .where(
            DetectionExecution.merchant_id == tenant_context.get_merchant_id(),
            DetectionExecution.trigger_type.in_(AUTOMATIC_TRIGGER_TYPES),
        )
        .order_by(desc(DetectionExecution.started_at), desc(DetectionExecution.id))
        .limit(1)
    )
    if last_started_at is None:
        return True
    return (now - last_started_at).total_seconds() >= interval_seconds


def _ensure_notification(db: Session, alert: Alert) -> None:
    existing = db.scalar(
        select(AlertNotification).where(
            AlertNotification.merchant_id == alert.merchant_id,
            AlertNotification.alert_id == alert.id,
        )
    )
    if existing is None and _notification_allowed(db, alert):
        db.add(
            AlertNotification(
                id=new_id(),
                merchant_id=alert.merchant_id,
                alert_id=alert.id,
                is_read=False,
            )
        )


def _mark_notification_unread(db: Session, alert: Alert) -> None:
    notification = db.scalar(
        select(AlertNotification).where(
            AlertNotification.merchant_id == alert.merchant_id,
            AlertNotification.alert_id == alert.id,
        )
    )
    if notification is None:
        _ensure_notification(db, alert)
        return
    if _notification_allowed(db, alert):
        notification.is_read = False
        notification.read_at = None


def _add_evidence(
    db: Session,
    alert: Alert,
    evidence_rows: list[dict[str, Any]],
    detection_method: str,
    version: str,
) -> int:
    created = 0
    for index, item in enumerate(evidence_rows):
        evidence_id = str(item.get("entity_reference") or index)
        evidence_id = f"{item.get('record_type', 'record')}:{evidence_id}:{item.get('recorded_field', index)}"[:120]
        existing = db.scalar(
            select(AlertEvidence).where(
                AlertEvidence.merchant_id == alert.merchant_id,
                AlertEvidence.alert_id == alert.id,
                AlertEvidence.evidence_id == evidence_id,
            )
        )
        if existing is not None:
            continue
        db.add(
            AlertEvidence(
                id=new_id(),
                merchant_id=alert.merchant_id,
                alert_id=alert.id,
                evidence_id=evidence_id,
                record_type=str(item.get("record_type") or "record")[:60],
                entity_reference=str(item.get("entity_reference") or alert.entity_id)[:120],
                recorded_field=str(item.get("recorded_field") or "observed_value")[:80],
                observed_value=item.get("observed_value"),
                baseline_value=item.get("baseline_value"),
                evaluation_period=item.get("evaluation_period"),
                detection_method=detection_method,
                rule_or_model_version=version,
                source_resource=str(item.get("source_resource") or "")[:240],
                occurred_at=item.get("occurred_at"),
            )
        )
        created += 1
    return created


def serialize_alert(alert: Alert | None) -> dict[str, Any] | None:
    if alert is None:
        return None
    return {
        "id": alert.id,
        "merchant_id": alert.merchant_id,
        "alert_type": _status(alert.alert_type),
        "severity": _status(alert.severity),
        "title": alert.title,
        "description": alert.description,
        "entity_type": alert.entity_type,
        "entity_id": alert.entity_id,
        "alert_status": _status(alert.alert_status),
        "category": alert.category,
        "detection_method": alert.detection_method,
        "fingerprint": alert.fingerprint,
        "rule_id": alert.rule_id,
        "rule_version": alert.rule_version,
        "anomaly_id": alert.anomaly_id,
        "severity_level": alert.severity_level,
        "observed_value_paise": alert.observed_value_paise,
        "expected_value_paise": alert.expected_value_paise,
        "deviation_bps": alert.deviation_bps,
        "threshold_value": alert.threshold_value,
        "threshold_bps": alert.threshold_bps,
        "last_occurred_at": alert.last_occurred_at,
        "occurrence_count": int(alert.occurrence_count or 1),
        "snooze_until": alert.snooze_until,
        "read_at": alert.read_at,
        "resolved_at": alert.resolved_at,
        "metadata": alert.alert_metadata or {},
        "created_at": alert.created_at,
    }


def get_alert(db: Session, alert_id: str) -> Alert:
    alert = db.scalar(
        select(Alert).where(Alert.id == alert_id, Alert.merchant_id == tenant_context.get_merchant_id())
    )
    if alert is None:
        raise not_found("Alert", alert_id)
    return alert


def _fingerprint(category: str, entity_type: str, entity_id: str, moment: datetime) -> str:
    return f"{category}|{entity_type}|{entity_id}|{moment.date().isoformat()}"[:240]


def _persist_detection(
    db: Session,
    *,
    rule: AlertRule | None,
    observation: Observation,
    detection_method: str,
    anomaly_score: float | None,
    threshold: float | None,
    severity: str,
    version: str,
    now: datetime,
    events: list[tuple[str, str, dict[str, Any]]],
    fresh: bool = False,
) -> tuple[str, bool]:
    merchant_id = tenant_context.get_merchant_id()
    category = rule.category if rule else AlertCategory.PAYMENTS
    fingerprint = _fingerprint(str(category), observation.entity_type, observation.entity_id, observation.window_start)
    if fresh:
        fingerprint = f"{fingerprint}|test:{now.isoformat()}"[:240]
    anomaly_id = new_id()
    legacy_type = (
        ALERT_TYPE_BY_RULE.get(rule.rule_key, AlertType.SETTLEMENT_DISCREPANCY)
        if rule is not None
        else AlertType.FEE_VARIANCE
    )
    db.add(
        AnomalyDetection(
            id=anomaly_id,
            merchant_id=merchant_id,
            detection_kind={"rule": "rule", "statistical": "statistical", "ml": "ml", "hybrid": "rule"}[detection_method],
            category=str(category),
            entity_type=observation.entity_type,
            entity_id=observation.entity_id,
            anomaly_score=None if anomaly_score is None else float(anomaly_score),
            threshold=None if threshold is None else float(threshold),
            severity=severity,
            model_version=MODEL_VERSION if detection_method == "ml" else None,
            rule_version=version if detection_method != "ml" else None,
            observed_value_paise=observation.value if observation.unit == "paise" else None,
            baseline_value_paise=None,
            deviation_bps=None,
            details={"fingerprint": fingerprint, **observation.details},
            occurred_at=observation.window_start,
        )
    )
    events.append(
        (
            "anomaly.detected",
            anomaly_id,
            {
                "anomaly_id": anomaly_id,
                "detection_kind": detection_method,
                "entity_type": observation.entity_type,
                "entity_id": observation.entity_id,
                "severity": severity,
            },
        )
    )

    existing = db.scalar(select(Alert).where(Alert.merchant_id == merchant_id, Alert.fingerprint == fingerprint))
    if existing is None:
        existing = db.scalar(
            select(Alert).where(
                Alert.merchant_id == merchant_id,
                Alert.alert_type == legacy_type,
                Alert.entity_type == observation.entity_type,
                Alert.entity_id == observation.entity_id,
            )
        )
    if existing is not None:
        if fresh:
            _mark_notification_unread(db, existing)
        rule_cooldown = int(rule.cooldown_minutes) if rule is not None else 60
        preference_cooldown = _preference_minutes(_anomaly_preferences(db), "detection_cooldown_minutes")
        cooldown_minutes = max(rule_cooldown, preference_cooldown)
        cooldown_until = (
            existing.last_occurred_at + timedelta(minutes=cooldown_minutes)
            if existing.last_occurred_at is not None
            else None
        )
        if cooldown_until is not None and now < cooldown_until:
            events.append(
                (
                    "alert.updated",
                    existing.id,
                    {"alert_id": existing.id, "cooldown_suppressed": True, "fingerprint": fingerprint},
                )
            )
            return existing.id, False
        existing.occurrence_count = int(existing.occurrence_count or 1) + 1
        existing.last_occurred_at = now
        existing.observed_value_paise = observation.value if observation.unit == "paise" else None
        existing.expected_value_paise = None
        existing.anomaly_id = anomaly_id
        existing.deviation_bps = None
        existing.severity_level = severity
        if existing.detection_method != detection_method and existing.detection_method != DetectionMethod.HYBRID:
            existing.detection_method = DetectionMethod.HYBRID
        _add_evidence(db, existing, observation.evidence, existing.detection_method, version)
        events.append(
            (
                "alert.updated",
                existing.id,
                {"alert_id": existing.id, "occurrence_count": existing.occurrence_count, "fingerprint": fingerprint},
            )
        )
        return existing.id, False

    legacy_severity = SEVERITY_TO_LEGACY.get(severity, AlertSeverity.WARNING)
    title = rule.name if rule is not None else "Unusual transaction amount detected"
    description = rule.description if rule is not None else (
        "Isolation forest score exceeded the trained synthetic anomaly threshold."
    )
    alert = Alert(
        id=new_id(),
        merchant_id=merchant_id,
        alert_type=legacy_type,
        severity=legacy_severity,
        title=title[:200],
        description=f"{description} {SYNTHETIC_NOTICE}"[:4000],
        entity_type=observation.entity_type,
        entity_id=observation.entity_id,
        alert_status=AlertStatus.OPEN,
        category=str(category),
        detection_method=detection_method,
        fingerprint=fingerprint,
        rule_id=rule.id if rule is not None else None,
        rule_version=version if rule is not None else None,
        anomaly_id=anomaly_id,
        severity_level=severity,
        observed_value_paise=observation.value if observation.unit == "paise" else None,
        threshold_value=int(rule.threshold_value) if rule is not None else None,
        threshold_bps=rule.threshold_bps if rule is not None else None,
        last_occurred_at=now,
        occurrence_count=1,
        alert_metadata={
            "synthetic_data_notice": SYNTHETIC_NOTICE,
            "detection_kind": detection_method,
            "entity_reference": observation.entity_id,
            "source_records": [item.get("source_resource") for item in observation.evidence],
        },
    )
    db.add(alert)
    db.flush()
    _ensure_notification(db, alert)
    _add_evidence(db, alert, observation.evidence, detection_method, version)
    events.append(
        (
            "alert.created",
            alert.id,
            {
                "alert_id": alert.id,
                "rule_id": rule.id if rule is not None else None,
                "severity": severity,
                "detection_method": detection_method,
                "synthetic_data_notice": SYNTHETIC_NOTICE,
            },
        )
    )
    return alert.id, True


def _serialize_execution(execution: DetectionExecution) -> dict[str, Any]:
    return {
        "id": execution.id,
        "merchant_id": execution.merchant_id,
        "trigger_type": execution.trigger_type,
        "status": execution.status,
        "started_at": execution.started_at,
        "completed_at": execution.completed_at,
        "records_evaluated": int(execution.records_evaluated or 0),
        "alerts_created": int(execution.alerts_created or 0),
        "alerts_updated": int(execution.alerts_updated or 0),
        "errors": int(execution.errors or 0),
        "model_version": execution.model_version,
        "rule_versions": execution.rule_versions or {},
        "details": execution.details or {},
    }


def create_execution(db: Session, trigger_type: str = "manual", details: dict[str, Any] | None = None) -> DetectionExecution:
    execution = DetectionExecution(
        id=new_id(),
        merchant_id=tenant_context.get_merchant_id(),
        trigger_type=trigger_type[:40],
        status="running",
        started_at=utcnow(),
        model_version=MODEL_VERSION,
        rule_versions={"rule": RULE_VERSION},
        details={"synthetic_data_notice": SYNTHETIC_NOTICE, **(details or {})},
    )
    db.add(execution)
    db.commit()
    db.refresh(execution)
    return execution


def get_execution(db: Session, execution_id: str) -> DetectionExecution:
    execution = db.scalar(
        select(DetectionExecution).where(
            DetectionExecution.id == execution_id,
            DetectionExecution.merchant_id == tenant_context.get_merchant_id(),
        )
    )
    if execution is None:
        raise not_found("Detection execution", execution_id)
    return execution


def detect(
    db: Session,
    *,
    trigger_type: str = "manual",
    rule_keys: list[str] | None = None,
    include_ml: bool = True,
    limit_records: int = DETECTION_RECORD_LIMIT,
    execution_id: str | None = None,
) -> dict[str, Any]:
    started = time.monotonic()
    now = utcnow()
    execution = get_execution(db, execution_id) if execution_id else create_execution(db, trigger_type)
    preferences = _anomaly_preferences(db)
    if not _automatic_evaluation_allowed(db, trigger_type, preferences, now):
        execution.status = "completed"
        execution.completed_at = now
        execution.records_evaluated = 0
        execution.alerts_created = 0
        execution.alerts_updated = 0
        execution.errors = 0
        execution.details = {
            **(execution.details or {}),
            "skipped": True,
            "skipped_reason": "evaluation_interval_minutes",
        }
        db.commit()
        return _serialize_execution(execution)
    window_days = _preference_int(preferences, "statistical_window_days")
    if window_days <= 0:
        window_days = int(ANOMALY_DEFAULTS["statistical_window_days"])
    observation_cutoff = now - timedelta(days=window_days)
    enabled_categories = set(preferences.get("enabled_categories") or [])
    include_ml = include_ml and bool(preferences.get("include_ml"))
    minimum_sample_size = int(preferences.get("min_sample_size") or 1)
    rules = alert_rules.ensure_default_rules(db)
    rules = [rule for rule in rules if str(rule.category) in enabled_categories]
    if rule_keys is not None:
        rules = [rule for rule in rules if rule.rule_key in set(rule_keys)]
    events: list[tuple[str, str, dict[str, Any]]] = []
    records_evaluated = 0
    alerts_created = 0
    alerts_updated = 0
    errors = 0
    rule_versions: dict[str, str] = {}

    for rule in rules:
        if not rule.enabled:
            continue
        if time.monotonic() - started > DETECTION_TIME_LIMIT_SECONDS:
            errors += 1
            break
        rule_versions[rule.rule_key] = rule.rule_version
        try:
            observations = [
                item
                for item in build_observations(db, rule, end=now, limit=limit_records)
                if item.window_start >= observation_cutoff
            ]
            minimum_sample = max(int(rule.min_sample_size), minimum_sample_size)
            if observations:
                current = observations[-1]
                baseline_values = [
                    item.value for item in observations[-7:-1] if item.sample_size >= 1
                ]
                matched, z_score, baseline = _observation_match(rule, current, baseline_values)
                if current.sample_size < minimum_sample or (
                    not matched and abs(z_score) < STATISTICAL_Z_THRESHOLD
                ):
                    for index in range(len(observations) - 2, -1, -1):
                        candidate = observations[index]
                        if candidate.sample_size < minimum_sample:
                            continue
                        candidate_baseline_values = [
                            item.value
                            for item in observations[max(0, index - 6) : index]
                            if item.sample_size >= 1
                        ]
                        candidate_matched, candidate_z_score, candidate_baseline = _observation_match(
                            rule, candidate, candidate_baseline_values
                        )
                        if candidate_matched or abs(candidate_z_score) >= STATISTICAL_Z_THRESHOLD:
                            current = candidate
                            baseline_values = candidate_baseline_values
                            matched, z_score, baseline = (
                                candidate_matched,
                                candidate_z_score,
                                candidate_baseline,
                            )
                            break
            else:
                current = None
                baseline_values = []
                matched, z_score, baseline = False, 0.0, 0
            if current is None:
                rule.last_evaluated_at = now
                continue
            db.add(
                AlertRuleEvaluation(
                    id=new_id(),
                    merchant_id=rule.merchant_id,
                    rule_id=rule.id,
                    rule_version=rule.rule_version,
                    execution_id=execution.id,
                    window_start=current.window_start,
                    window_end=current.window_end,
                    observed_value_bps=current.value if current.unit == "bps" else None,
                    observed_value_paise=current.value if current.unit == "paise" else None,
                    baseline_value=baseline if baseline_values else None,
                    sample_size=int(current.sample_size),
                    matched=bool(matched),
                    details={
                        "robust_z_score": round(float(z_score), 4),
                        "metric": rule.metric,
                        "operator": rule.operator,
                        "synthetic_data_notice": SYNTHETIC_NOTICE,
                    },
                )
            )
            rule.last_evaluated_at = now
            records_evaluated += 1
            if current.sample_size < minimum_sample:
                continue
            if not matched and abs(z_score) < STATISTICAL_Z_THRESHOLD:
                continue
            method = (
                DetectionMethod.RULE
                if matched
                else DetectionMethod.STATISTICAL
            )
            severity = rule.severity
            _, created = _persist_detection(
                db,
                rule=rule,
                observation=current,
                detection_method=method,
                anomaly_score=float(z_score),
                threshold=float(rule.threshold_bps or rule.threshold_value),
                severity=severity,
                version=rule.rule_version,
                now=now,
                events=events,
                fresh=trigger_type == "test",
            )
            if created:
                alerts_created += 1
                rule.last_triggered_at = now
            else:
                alerts_updated += 1
        except Exception:
            errors += 1

    if include_ml and time.monotonic() - started <= DETECTION_TIME_LIMIT_SECONDS:
        try:
            ml_result = alert_ml.score_transactions(db, limit=limit_records, cutoff=now)
            flagged = [
                row
                for row in ml_result["rows"]
                if row["is_anomaly"] and row["occurred_at"] >= observation_cutoff
            ]
            records_evaluated += len(ml_result["rows"])
            for row in flagged[:50]:
                observation = Observation(
                    value=int(row["observed_value_paise"]),
                    sample_size=1,
                    window_start=row["occurred_at"],
                    window_end=row["occurred_at"] + timedelta(seconds=1),
                    entity_type="transaction",
                    entity_id=str(row["entity_id"]),
                    details={"anomaly_score": float(row["anomaly_score"]), "threshold": float(ml_result["threshold"])},
                    evidence=[
                        _evidence(
                            "transaction",
                            str(row["entity_id"]),
                            "amount_paise",
                            int(row["observed_value_paise"]),
                            None,
                            _period_label(row["occurred_at"], row["occurred_at"] + timedelta(seconds=1)),
                            f"/api/v1/transactions/{row['entity_id']}",
                            row["occurred_at"],
                        )
                    ],
                )
                _, created = _persist_detection(
                    db,
                    rule=None,
                    observation=observation,
                    detection_method=DetectionMethod.ML,
                    anomaly_score=float(row["anomaly_score"]),
                    threshold=float(ml_result["threshold"]),
                    severity=AlertSeverityLevel.MEDIUM,
                    version=MODEL_VERSION,
                    now=now,
                    events=events,
                    fresh=trigger_type == "test",
                )
                if created:
                    alerts_created += 1
                else:
                    alerts_updated += 1
        except APIError as exc:
            errors += 1
            execution.details["ml_status"] = exc.code
        except Exception:
            errors += 1
            execution.details["ml_status"] = "inference_failed"

    execution.status = "completed" if errors == 0 else "partial"
    execution.completed_at = utcnow()
    execution.records_evaluated = records_evaluated
    execution.alerts_created = alerts_created
    execution.alerts_updated = alerts_updated
    execution.errors = errors
    execution.rule_versions = rule_versions
    db.commit()
    for event_type, entity_id, payload in events:
        publish_event(event_type, entity_id, payload)
    publish_event(
        "detection.completed",
        execution.id,
        {
            "execution_id": execution.id,
            "records_evaluated": records_evaluated,
            "alerts_created": alerts_created,
            "alerts_updated": alerts_updated,
            "status": execution.status,
        },
    )
    return _serialize_execution(execution)


def run_detection_background(
    execution_id: str,
    *,
    trigger_type: str = "manual",
    rule_keys: list[str] | None = None,
    include_ml: bool = True,
    limit_records: int = DETECTION_RECORD_LIMIT,
) -> None:
    db = alerts_session_factory()
    try:
        detect(
            db,
            trigger_type=trigger_type,
            rule_keys=rule_keys,
            include_ml=include_ml,
            limit_records=limit_records,
            execution_id=execution_id,
        )
    except Exception:
        db.rollback()
    finally:
        db.close()


def queue_detection(
    db: Session,
    background_tasks: BackgroundTasks,
    *,
    trigger_type: str = "manual",
    rule_keys: list[str] | None = None,
    include_ml: bool = True,
    limit_records: int = DETECTION_RECORD_LIMIT,
) -> dict[str, Any]:
    execution = create_execution(
        db,
        trigger_type,
        {"rule_keys": rule_keys or [], "include_ml": include_ml, "limit_records": limit_records},
    )
    background_tasks.add_task(
        run_detection_background,
        execution.id,
        trigger_type=trigger_type,
        rule_keys=rule_keys,
        include_ml=include_ml,
        limit_records=limit_records,
    )
    return _serialize_execution(execution)


def transition_alert(
    db: Session,
    alert_id: str,
    target: str,
    note: str | None = None,
    actor: str = "system",
) -> dict[str, Any]:
    alert = get_alert(db, alert_id)
    current = _status(alert.alert_status)
    if target not in ALLOWED_TRANSITIONS.get(current, set()):
        raise APIError(
            409,
            "invalid_alert_transition",
            "That alert lifecycle transition is not allowed.",
            {"current": current, "target": target},
        )
    alert.alert_status = AlertStatus(target)
    alert.resolved_at = utcnow() if target == "resolved" else None
    alert.snooze_until = utcnow() + timedelta(hours=1) if target == "snoozed" else None
    if target in {"acknowledged", "under_review"}:
        alert.read_at = alert.read_at or utcnow()
    db.add(
        AlertLifecycleEvent(
            id=new_id(),
            merchant_id=alert.merchant_id,
            alert_id=alert.id,
            previous_status=current,
            new_status=target,
            note=(note or None)[:2000] if note else None,
            actor=actor[:80],
            supporting_evidence={"alert_id": alert.id, "fingerprint": alert.fingerprint, "synthetic_data_notice": SYNTHETIC_NOTICE},
        )
    )
    db.commit()
    db.refresh(alert)
    publish_event(
        EVENT_BY_STATUS.get(target, "alert.updated"),
        alert.id,
        {"alert_id": alert.id, "previous_status": current, "new_status": target, "actor": actor[:80]},
    )
    return serialize_alert(alert) or {}


def add_note(db: Session, alert_id: str, note: str, actor: str = "system") -> dict[str, Any]:
    alert = get_alert(db, alert_id)
    if not note.strip():
        raise APIError(422, "invalid_note", "A non-empty note is required.")
    current = _status(alert.alert_status)
    db.add(
        AlertLifecycleEvent(
            id=new_id(),
            merchant_id=alert.merchant_id,
            alert_id=alert.id,
            previous_status=current,
            new_status=current,
            note=note.strip()[:2000],
            actor=actor[:80],
            supporting_evidence={"alert_id": alert.id, "synthetic_data_notice": SYNTHETIC_NOTICE},
        )
    )
    db.commit()
    publish_event(
        "alert.note_added",
        alert.id,
        {"alert_id": alert.id, "actor": actor[:80], "note_length": len(note.strip()[:2000])},
    )
    return serialize_alert(alert) or {}


def alert_evidence(db: Session, alert_id: str) -> list[dict[str, Any]]:
    alert = get_alert(db, alert_id)
    rows = db.scalars(
        select(AlertEvidence)
        .where(AlertEvidence.merchant_id == alert.merchant_id, AlertEvidence.alert_id == alert.id)
        .order_by(sa.asc(AlertEvidence.created_at), sa.asc(AlertEvidence.id))
    ).all()
    return [
        {
            "id": row.id,
            "alert_id": row.alert_id,
            "evidence_id": row.evidence_id,
            "record_type": row.record_type,
            "entity_reference": row.entity_reference,
            "recorded_field": row.recorded_field,
            "observed_value": row.observed_value,
            "baseline_value": row.baseline_value,
            "evaluation_period": row.evaluation_period,
            "detection_method": row.detection_method,
            "rule_or_model_version": row.rule_or_model_version,
            "source_resource": row.source_resource,
            "occurred_at": row.occurred_at,
            "created_at": row.created_at,
        }
        for row in rows
    ]


def alert_timeline(db: Session, alert_id: str) -> list[dict[str, Any]]:
    alert = get_alert(db, alert_id)
    rows = db.scalars(
        select(AlertLifecycleEvent)
        .where(
            AlertLifecycleEvent.merchant_id == alert.merchant_id,
            AlertLifecycleEvent.alert_id == alert.id,
        )
        .order_by(sa.asc(AlertLifecycleEvent.created_at), sa.asc(AlertLifecycleEvent.id))
    ).all()
    return [
        {
            "id": row.id,
            "alert_id": row.alert_id,
            "previous_status": row.previous_status,
            "new_status": row.new_status,
            "note": row.note,
            "actor": row.actor,
            "supporting_evidence": row.supporting_evidence or {},
            "created_at": row.created_at,
        }
        for row in rows
    ]


def assistant_context(db: Session, alert_id: str) -> dict[str, Any]:
    alert = get_alert(db, alert_id)
    payload = serialize_alert(alert) or {}
    evidence = alert_evidence(db, alert.id)
    return {
        "alert_id": alert.id,
        "category": alert.category,
        "severity": alert.severity_level,
        "alert_status": payload["alert_status"],
        "suggested_questions": [
            "Why was this alert generated?",
            "Which source records support this alert?",
            "How does the observed value compare with the baseline?",
            "What changed between occurrences?",
            "What should a human reviewer verify next?",
        ],
        "context": {
            "merchant_id": alert.merchant_id,
            "entity_type": alert.entity_type,
            "entity_id": alert.entity_id,
            "detection_method": alert.detection_method,
            "rule_version": alert.rule_version,
            "occurrence_count": int(alert.occurrence_count or 1),
            "observed_value_paise": alert.observed_value_paise,
            "expected_value_paise": alert.expected_value_paise,
            "deviation_bps": alert.deviation_bps,
            "evidence_count": len(evidence),
            "evidence": evidence,
        },
        "ai_status": "development_not_configured",
        "synthetic_data_notice": SYNTHETIC_NOTICE,
    }


def list_alerts(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 25,
    search: str | None = None,
    category: str | None = None,
    severity: str | None = None,
    status: str | None = None,
    detection_method: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    min_amount_paise: int | None = None,
    max_amount_paise: int | None = None,
    sort_by: str = "created_at",
    sort_order: str = "desc",
) -> dict[str, Any]:
    allowed_sorts = {
        "created_at": Alert.created_at,
        "last_occurred_at": Alert.last_occurred_at,
        "severity": Alert.severity_level,
        "severity_level": Alert.severity_level,
        "status": Alert.alert_status,
        "alert_status": Alert.alert_status,
        "category": Alert.category,
        "detection_method": Alert.detection_method,
        "observed_value_paise": Alert.observed_value_paise,
        "occurrence_count": Alert.occurrence_count,
        "id": Alert.id,
    }
    column = allowed_sorts.get(sort_by, Alert.created_at)
    stmt = select(Alert).where(Alert.merchant_id == tenant_context.get_merchant_id())
    if search:
        pattern = f"%{search}%"
        stmt = stmt.where(
            sa.or_(
                Alert.title.ilike(pattern),
                Alert.description.ilike(pattern),
                Alert.entity_id.ilike(pattern),
                Alert.fingerprint.ilike(pattern),
            )
        )
    if category:
        stmt = stmt.where(Alert.category == category)
    if severity:
        stmt = stmt.where(Alert.severity_level == severity)
    if status:
        stmt = stmt.where(Alert.alert_status == status)
    if detection_method:
        stmt = stmt.where(Alert.detection_method == detection_method)
    if start_date:
        stmt = stmt.where(Alert.created_at >= start_date)
    if end_date:
        stmt = stmt.where(Alert.created_at <= end_date)
    if min_amount_paise is not None:
        stmt = stmt.where(Alert.observed_value_paise >= min_amount_paise)
    if max_amount_paise is not None:
        stmt = stmt.where(Alert.observed_value_paise <= max_amount_paise)
    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
    direction = sa.asc if sort_order == "asc" else sa.desc
    stmt = stmt.order_by(direction(column), sa.asc(Alert.id))
    size = min(max(1, int(page_size)), MAX_PAGE_SIZE)
    stmt = stmt.offset((max(1, int(page)) - 1) * size).limit(size)
    rows = db.scalars(stmt).all()
    return {
        "items": [serialize_alert(row) for row in rows],
        "total": total,
        "page": max(1, int(page)),
        "page_size": size,
        "total_pages": (total + size - 1) // size if total else 0,
    }


def _alert_rows(db: Session) -> list[Alert]:
    return list(
        db.scalars(
            select(Alert).where(Alert.merchant_id == tenant_context.get_merchant_id()).order_by(sa.asc(Alert.id))
        ).all()
    )


def summary(db: Session) -> dict[str, Any]:
    rows = _alert_rows(db)
    by_status = Counter(_status(row.alert_status) for row in rows)
    by_severity = Counter(row.severity_level for row in rows)
    by_category = Counter(row.category for row in rows)
    by_method = Counter(row.detection_method for row in rows)
    unread = int(
        db.scalar(
            select(func.count(AlertNotification.id)).where(
                AlertNotification.merchant_id == tenant_context.get_merchant_id(),
                AlertNotification.is_read.is_(False),
            )
        )
        or 0
    )
    last_execution = db.scalar(
        select(DetectionExecution)
        .where(DetectionExecution.merchant_id == tenant_context.get_merchant_id())
        .order_by(sa.desc(DetectionExecution.started_at), sa.desc(DetectionExecution.id))
    )
    return {
        "total_alerts": len(rows),
        "open_alerts": by_status.get("open", 0),
        "acknowledged_alerts": by_status.get("acknowledged", 0),
        "under_review_alerts": by_status.get("under_review", 0),
        "resolved_alerts": by_status.get("resolved", 0),
        "dismissed_alerts": by_status.get("dismissed", 0),
        "snoozed_alerts": by_status.get("snoozed", 0),
        "critical_alerts": by_severity.get("critical", 0) + by_severity.get("high", 0),
        "unread_notifications": unread,
        "by_category": dict(sorted(by_category.items())),
        "by_severity": dict(sorted(by_severity.items())),
        "by_detection_method": dict(sorted(by_method.items())),
        "rule_version": RULE_VERSION,
        "model_version": MODEL_VERSION,
        "last_detection": _serialize_execution(last_execution) if last_execution else None,
        "generated_at": utcnow(),
        "synthetic_data_notice": SYNTHETIC_NOTICE,
    }


def _bucket_key(moment: datetime, granularity: str) -> str:
    local = moment.astimezone(ZoneInfo("Asia/Kolkata"))
    if granularity == "month":
        return local.strftime("%Y-%m")
    if granularity == "week":
        monday = local.date() - timedelta(days=local.weekday())
        return monday.isoformat()
    return local.date().isoformat()


def trends(db: Session, granularity: str = "day") -> dict[str, Any]:
    if granularity not in {"day", "week", "month"}:
        raise APIError(422, "invalid_granularity", "granularity must be day, week or month.")
    buckets: dict[str, Counter[str]] = {}
    for row in _alert_rows(db):
        key = _bucket_key(row.created_at, granularity)
        buckets.setdefault(key, Counter())[row.severity_level] += 1
    points = [
        {
            "bucket": key,
            "total": sum(counts.values()),
            "critical": counts.get("critical", 0) + counts.get("high", 0),
            "high": counts.get("high", 0),
            "medium": counts.get("medium", 0),
            "low": counts.get("low", 0),
            "info": counts.get("info", 0),
        }
        for key, counts in sorted(buckets.items())
    ]
    return {
        "granularity": granularity,
        "points": points,
        "timezone": "Asia/Kolkata",
        "synthetic_data_notice": SYNTHETIC_NOTICE,
    }


def categories(db: Session) -> list[dict[str, Any]]:
    counts = Counter(row.category for row in _alert_rows(db))
    return [{"category": key, "count": count} for key, count in sorted(counts.items())]


def severity(db: Session) -> list[dict[str, Any]]:
    counts = Counter(row.severity_level for row in _alert_rows(db))
    return [{"severity": key, "count": count} for key, count in sorted(counts.items())]


def notifications(db: Session) -> list[dict[str, Any]]:
    preferences = _notification_preferences(db)
    rows = db.execute(
        select(AlertNotification, Alert)
        .join(Alert, sa.and_(Alert.id == AlertNotification.alert_id, Alert.merchant_id == AlertNotification.merchant_id))
        .where(AlertNotification.merchant_id == tenant_context.get_merchant_id())
        .order_by(sa.desc(AlertNotification.created_at), sa.desc(AlertNotification.id))
        .limit(MAX_PAGE_SIZE)
    ).all()
    unread_only = bool(preferences.get("unread_only"))
    moment = utcnow()
    items = [
        {
            "id": item.id,
            "alert_id": item.alert_id,
            "title": alert.title,
            "severity": alert.severity_level,
            "category": str(alert.category),
            "is_read": bool(item.is_read),
            "read_at": item.read_at,
            "created_at": item.created_at,
            "updated_at": item.updated_at,
            "synthetic_data_notice": SYNTHETIC_NOTICE,
        }
        for item, alert in rows
        if not unread_only or not item.is_read
        if _notification_allowed_with_preferences(preferences, alert, moment)
    ]
    if not bool(preferences.get("group_similar")):
        return [{key: value for key, value in item.items() if key != "category"} for item in items]
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for item in items:
        key = (str(item["category"]), str(item["severity"]))
        grouped.setdefault(key, []).append(item)
    result: list[dict[str, Any]] = []
    for key in sorted(grouped):
        members = grouped[key]
        representative = {k: v for k, v in members[0].items() if k != "category"}
        representative["group_key"] = f"{key[0]}|{key[1]}"
        representative["group_count"] = len(members)
        representative["grouped_alert_ids"] = [str(member["alert_id"]) for member in members]
        result.append(representative)
    return result


def mark_notification_read(db: Session, alert_id: str) -> dict[str, Any]:
    item = db.scalar(
        select(AlertNotification).where(
            AlertNotification.merchant_id == tenant_context.get_merchant_id(),
            AlertNotification.alert_id == alert_id,
        )
    )
    if item is None:
        raise not_found("Alert notification", alert_id)
    if not item.is_read:
        item.is_read = True
        item.read_at = utcnow()
        db.commit()
        publish_event(
            "notification.updated",
            item.alert_id,
            {"notification_id": item.id, "alert_id": item.alert_id, "is_read": True},
        )
    return {"alert_id": item.alert_id, "is_read": bool(item.is_read), "read_at": item.read_at}


def mark_all_notifications_read(db: Session) -> dict[str, Any]:
    rows = db.scalars(
        select(AlertNotification).where(
            AlertNotification.merchant_id == tenant_context.get_merchant_id(),
            AlertNotification.is_read.is_(False),
        )
    ).all()
    moment = utcnow()
    for item in rows:
        item.is_read = True
        item.read_at = moment
    db.commit()
    for item in rows:
        publish_event(
            "notification.updated",
            item.alert_id,
            {"notification_id": item.id, "alert_id": item.alert_id, "is_read": True},
        )
    return {"updated": len(rows), "is_read": True, "read_at": moment}


def _csv_cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, datetime):
        return value.isoformat()
    text = str(value)
    if text and text[0] in {"=", "+", "-", "@", "\t", "\r"} and not CSV_NUMERIC_PATTERN.fullmatch(text):
        return "'" + text
    return text


def export_csv(db: Session, **filters: Any) -> bytes:
    payload = list_alerts(db, page=1, page_size=EXPORT_LIMIT, **{
        key: value for key, value in filters.items()
        if key in {
            "search", "category", "severity", "status", "detection_method", "start_date", "end_date",
            "min_amount_paise", "max_amount_paise", "sort_by", "sort_order",
        }
    })
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["Razorpay FinSight AI — synthetic alert intelligence export"])
    writer.writerow(["Synthetic data notice", SYNTHETIC_NOTICE])
    writer.writerow(["Rule version", RULE_VERSION, "Model version", MODEL_VERSION])
    writer.writerow([])
    headers = (
        "id", "created_at", "title", "category", "severity_level", "alert_status", "detection_method",
        "entity_type", "entity_id", "observed_value_paise", "deviation_bps", "occurrence_count",
    )
    writer.writerow(headers)
    for alert in payload["items"]:
        writer.writerow([_csv_cell(alert.get(key)) for key in headers])
    writer.writerow([])
    writer.writerow(["Record count", len(payload["items"])])
    return output.getvalue().encode("utf-8")


def serialize_anomaly(row: AnomalyDetection) -> dict[str, Any]:
    return {
        "id": row.id,
        "merchant_id": row.merchant_id,
        "detection_kind": row.detection_kind,
        "category": row.category,
        "entity_type": row.entity_type,
        "entity_id": row.entity_id,
        "anomaly_score": row.anomaly_score,
        "threshold": row.threshold,
        "severity": row.severity,
        "model_version": row.model_version,
        "rule_version": row.rule_version,
        "observed_value_paise": row.observed_value_paise,
        "baseline_value_paise": row.baseline_value_paise,
        "deviation_bps": row.deviation_bps,
        "details": row.details or {},
        "occurred_at": row.occurred_at,
        "created_at": row.created_at,
    }


def list_anomalies(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 25,
    detection_kind: str | None = None,
    category: str | None = None,
    severity: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    sort_by: str = "occurred_at",
    sort_order: str = "desc",
) -> dict[str, Any]:
    allowed = {
        "occurred_at": AnomalyDetection.occurred_at,
        "created_at": AnomalyDetection.created_at,
        "anomaly_score": AnomalyDetection.anomaly_score,
        "severity": AnomalyDetection.severity,
        "id": AnomalyDetection.id,
    }
    column = allowed.get(sort_by, AnomalyDetection.occurred_at)
    stmt = select(AnomalyDetection).where(AnomalyDetection.merchant_id == tenant_context.get_merchant_id())
    if detection_kind:
        stmt = stmt.where(AnomalyDetection.detection_kind == detection_kind)
    if category:
        stmt = stmt.where(AnomalyDetection.category == category)
    if severity:
        stmt = stmt.where(AnomalyDetection.severity == severity)
    if start_date:
        stmt = stmt.where(AnomalyDetection.occurred_at >= start_date)
    if end_date:
        stmt = stmt.where(AnomalyDetection.occurred_at <= end_date)
    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
    direction = sa.asc if sort_order == "asc" else sa.desc
    size = min(max(1, int(page_size)), MAX_PAGE_SIZE)
    stmt = stmt.order_by(direction(column), sa.asc(AnomalyDetection.id)).offset((max(1, int(page)) - 1) * size).limit(size)
    rows = db.scalars(stmt).all()
    return {
        "items": [serialize_anomaly(row) for row in rows],
        "total": total,
        "page": max(1, int(page)),
        "page_size": size,
        "total_pages": (total + size - 1) // size if total else 0,
    }


def anomaly_summary(db: Session) -> dict[str, Any]:
    rows = db.scalars(
        select(AnomalyDetection).where(AnomalyDetection.merchant_id == tenant_context.get_merchant_id())
    ).all()
    kind = Counter(row.detection_kind for row in rows)
    severity_counts = Counter(row.severity for row in rows)
    category_counts = Counter(row.category for row in rows)
    scores = [float(row.anomaly_score) for row in rows if row.anomaly_score is not None]
    return {
        "total_detections": len(rows),
        "by_kind": dict(sorted(kind.items())),
        "by_severity": dict(sorted(severity_counts.items())),
        "by_category": dict(sorted(category_counts.items())),
        "mean_anomaly_score": round(sum(scores) / len(scores), 6) if scores else None,
        "model_version": MODEL_VERSION,
        "rule_version": RULE_VERSION,
        "synthetic_data_notice": SYNTHETIC_NOTICE,
    }


def model_status(db: Session) -> dict[str, Any]:
    return alert_ml.model_status(db)


def model_metrics() -> dict[str, Any]:
    return alert_ml.model_metrics()


def train_model_background(limit_records: int = DETECTION_RECORD_LIMIT) -> None:
    db = alerts_session_factory()
    try:
        metadata = alert_ml.train_model(db, limit=limit_records)
        publish_event(
            "detection.completed",
            metadata["model_version"],
            {"model_version": metadata["model_version"], "training_completed": True},
        )
    except Exception:
        db.rollback()
    finally:
        db.close()


def queue_model_training(
    db: Session,
    background_tasks: BackgroundTasks,
    limit_records: int = DETECTION_RECORD_LIMIT,
) -> dict[str, Any]:
    background_tasks.add_task(train_model_background, limit_records)
    return {
        "status": "queued",
        "model_version": MODEL_VERSION,
        "limit_records": limit_records,
        "synthetic_data_notice": SYNTHETIC_NOTICE,
    }
