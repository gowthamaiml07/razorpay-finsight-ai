from __future__ import annotations

import hashlib
import io
import json
import math
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

import sqlalchemy as sa
from fastapi import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import tenant_context
from app.core.enums import (
    AlertSeverityLevel,
    ReconciliationRunStatus,
    ReconciliationStatus,
    SettlementStatus,
    TaxReferenceType,
)
from app.core.errors import APIError
from app.models import (
    Alert,
    Invoice,
    InvoiceAllocation,
    InvoiceCreditAdjustment,
    ReconciliationCalculationTrace,
    ReconciliationEvidence,
    ReconciliationItem,
    ReconciliationMatchingCandidate,
    ReconciliationReviewEvent,
    ReconciliationRun,
    ReconciliationSnapshot,
    Refund,
    Settlement,
    SettlementAdjustment,
    SettlementItem,
    TaxRecord,
    Transaction,
)
from app.models.common import new_id
from app.models.reconciliation import (
    EVIDENCE_CLASSIFICATIONS,
    MATCHING_METHODS,
    RECONCILIATION_STATUSES,
    REVIEW_STATUSES,
)
from app.schemas.reconciliation import (
    CALCULATION_VERSION,
    MATCHING_RULE_VERSION,
    SYNTHETIC_DATA_NOTICE,
    AssistantContextOut,
    CalculationOut,
    DiscrepanciesOut,
    DiscrepancyOut,
    EvidenceOut,
    ExecutionsOut,
    PayoutExplanationOut,
    RelationshipsOut,
    ResultDetailOut,
    ReviewRequestIn,
    RunRequestIn,
    SourceDataOut,
    SummaryOut,
    TrendsOut,
)
from app.schemas.refund_intelligence import RefundIntelligenceQuery
from app.schemas.settlement_explorer import SettlementExplorerQuery
from app.schemas.tax_intelligence import TaxIntelligenceQuery
from app.schemas.transaction_intelligence import TransactionIntelligenceQuery
from app.schemas.invoice_intelligence import InvoiceIntelligenceQuery
from app.services import alerts as alert_service
from app.services.dashboard import safe_bps
from app.services.financial import EventService, not_found, utcnow
from app.services.report_exports import export_bytes
from app.services.settlement_explorer import (
    ExplorerWindow,
    SettlementExplorerService,
    _align_bucket,
    _bucket_label,
    _next_bucket,
    _status_value,
)
from app.services.tax_intelligence import TaxIntelligenceService
from app.services.transaction_intelligence import TransactionIntelligenceService
from app.services.refund_intelligence import RefundIntelligenceService
from app.services.invoice_intelligence import InvoiceIntelligenceService

IST = ZoneInfo("Asia/Kolkata")
MAX_RANGE_SPAN = timedelta(days=370)
MAX_TREND_POINTS = 400
MAX_EVIDENCE_ROWS = 80
MAX_EXPORT_ROWS = 5000
DISCREPANCY_STATUSES = {
    "partially_matched",
    "unmatched",
    "shortfall",
    "excess_payout",
    "missing_evidence",
    "requires_review",
}
SEVERITY_LEVELS = ("info", "low", "medium", "high", "critical")
STATUS_ORDER = {status: index for index, status in enumerate(RECONCILIATION_STATUSES)}


@dataclass(frozen=True)
class LatestReconciliationItem:
    id: str
    reconciliation_reference: str
    review_status: str
    review_priority: str
    evidence_status: str
    reconciliation_status: Any
    discrepancy_category: str | None
    related_alerts: Any


@dataclass(frozen=True)
class ReconciliationWindow:
    key: str
    label: str
    start: datetime
    end: datetime

    def period(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "label": self.label,
            "start": self.start,
            "end": self.end,
        }


def _sha(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _status(value: Any) -> str:
    return getattr(value, "value", str(value))


def _normalize_datetime(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=IST).astimezone(timezone.utc)
    return value.astimezone(timezone.utc)


def _ist_midnight(moment: datetime) -> datetime:
    local = moment.astimezone(IST)
    return datetime(local.year, local.month, local.day, tzinfo=IST)


def _shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    total = year * 12 + (month - 1) + delta
    return total // 12, total % 12 + 1


def _date_to_utc(value: date, end: bool = False) -> datetime:
    moment = datetime.combine(value, time.max if end else time.min, tzinfo=IST)
    return moment.astimezone(timezone.utc)


def _signed_bps(numerator: int, denominator: int) -> int:
    if denominator == 0:
        return 0
    sign = -1 if (numerator < 0) != (denominator < 0) else 1
    return sign * safe_bps(abs(numerator), abs(denominator))


def _iso(value: datetime | None) -> str | None:
    return None if value is None else value.isoformat()


def _jsonable(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_jsonable(item) for item in value]
    return _status(value) if hasattr(value, "value") else value


class ReconciliationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.merchant_id = tenant_context.get_merchant_id()
        self.events: list[tuple[str, str, dict[str, Any]]] = []
        self.settlements = SettlementExplorerService(db)
        self.event_service = EventService()

    def _window(
        self,
        range_key: str | None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> ReconciliationWindow:
        has_start = start_date is not None
        has_end = end_date is not None
        if range_key == "custom" or (range_key is None and (has_start or has_end)):
            if not has_start or not has_end:
                raise APIError(
                    400,
                    "invalid_range",
                    "Custom reconciliation ranges require both start_date and end_date.",
                    {"range": "custom"},
                )
            assert start_date is not None and end_date is not None
            start, end = _date_to_utc(start_date), _date_to_utc(end_date, end=True)
            if start >= end:
                raise APIError(400, "invalid_range", "start_date must be before end_date.")
            if end - start > MAX_RANGE_SPAN:
                raise APIError(400, "invalid_range", "Reconciliation range cannot exceed 370 days.")
            return ReconciliationWindow("custom", "Custom range", start, end)

        if range_key is not None and (has_start or has_end):
            raise APIError(400, "invalid_range", "Named ranges cannot be combined with custom dates.")

        now = utcnow()
        local_today = _ist_midnight(now)
        local = now.astimezone(IST)
        key = range_key or "30d"
        if key == "today":
            start, end, label = local_today, now, "Today"
        elif key == "yesterday":
            start, end, label = local_today - timedelta(days=1), local_today, "Yesterday"
        elif key in {"7d", "30d", "90d"}:
            days = int(key[:-1])
            start, end, label = local_today - timedelta(days=days - 1), now, f"Last {days} days"
        elif key in {"12m", "current_fy"}:
            start = now - timedelta(days=365)
            end, label = now, "Last 12 months" if key == "12m" else "Current financial year"
        elif key == "this_month":
            start = datetime(local.year, local.month, 1, tzinfo=IST)
            end, label = now, "This month"
        elif key == "previous_month":
            year, month = _shift_month(local.year, local.month, -1)
            start = datetime(year, month, 1, tzinfo=IST)
            end = datetime(local.year, local.month, 1, tzinfo=IST)
            label = "Previous month"
        elif key == "current_quarter":
            quarter_month = ((local.month - 1) // 3) * 3 + 1
            start = datetime(local.year, quarter_month, 1, tzinfo=IST)
            end, label = now, "Current quarter"
        elif key == "previous_quarter":
            quarter_month = ((local.month - 1) // 3) * 3 + 1
            year, start_month = _shift_month(local.year, quarter_month, -3)
            start = datetime(year, start_month, 1, tzinfo=IST)
            end = datetime(local.year, quarter_month, 1, tzinfo=IST)
            label = "Previous quarter"
        elif key == "previous_fy":
            fy_start_month = 4 if local.month >= 4 else 4
            fy_year = local.year if local.month >= 4 else local.year - 1
            start = datetime(fy_year - 1, fy_start_month, 1, tzinfo=IST)
            end = datetime(fy_year, fy_start_month, 1, tzinfo=IST)
            label = "Previous financial year"
        else:
            raise APIError(400, "invalid_range", "Invalid reconciliation range.", {"range": key})
        return ReconciliationWindow(key, label, start.astimezone(timezone.utc), end.astimezone(timezone.utc))

    def _settlement_query(
        self,
        window: ReconciliationWindow,
        *,
        search: str | None = None,
        min_amount_paise: int | None = None,
        max_amount_paise: int | None = None,
        page: int = 1,
        page_size: int = 200,
        granularity: str = "day",
    ) -> SettlementExplorerQuery:
        return SettlementExplorerQuery(
            range_key="custom",
            start_date=window.start,
            end_date=window.end,
            date_basis="settlement_date",
            search=search,
            min_amount_paise=min_amount_paise,
            max_amount_paise=max_amount_paise,
            page=page,
            page_size=min(max(page_size, 1), 200),
            granularity=granularity if granularity in {"day", "week", "month"} else "day",
        )

    def _records(self, window: ReconciliationWindow, query: Any | None = None) -> list[dict[str, Any]]:
        query = query or {}
        rows, _ = self.settlements._filtered_view(
            self._settlement_query(
                window,
                search=getattr(query, "search", None),
                min_amount_paise=getattr(query, "min_amount_paise", None),
                max_amount_paise=getattr(query, "max_amount_paise", None),
                page_size=200,
            ),
            ExplorerWindow(
                key=window.key,
                label=window.label,
                start=window.start,
                end=window.end,
                date_basis="settlement_date",
                granularity="day",
            ),
        )
        now = utcnow()
        return [self.settlements._row_to_record(row, now) for row in rows]

    def _related_records(self, record: dict[str, Any]) -> list[dict[str, Any]]:
        settlement_id = record["id"]
        related: list[dict[str, Any]] = [
            {
                "entity_type": "settlement",
                "entity_id": settlement_id,
                "reference": record["settlement_reference"],
                "relationship": "source",
                "source_path": f"/settlements/{settlement_id}",
            }
        ]
        items = self.db.scalars(
            select(SettlementItem)
            .where(
                SettlementItem.merchant_id == self.merchant_id,
                SettlementItem.settlement_id == settlement_id,
            )
            .order_by(sa.asc(SettlementItem.created_at), sa.asc(SettlementItem.id))
            .limit(12)
        ).all()
        for item in items:
            related.append(
                {
                    "entity_type": "transaction_allocation",
                    "entity_id": item.id,
                    "reference": item.transaction_id,
                    "relationship": "allocated_transaction",
                    "source_path": f"/settlements/{settlement_id}/transactions",
                }
            )
        transaction_ids = [item.transaction_id for item in items]
        if transaction_ids:
            refunds = self.db.scalars(
                select(Refund)
                .where(Refund.merchant_id == self.merchant_id, Refund.transaction_id.in_(transaction_ids))
                .order_by(sa.asc(Refund.created_at), sa.asc(Refund.id))
                .limit(12)
            ).all()
            for refund in refunds:
                related.append(
                    {
                        "entity_type": "refund",
                        "entity_id": refund.id,
                        "reference": refund.refund_reference,
                        "relationship": "refund_deduction",
                        "source_path": f"/refunds/{refund.id}",
                    }
                )
        adjustments = self.db.scalars(
            select(SettlementAdjustment)
            .where(
                SettlementAdjustment.merchant_id == self.merchant_id,
                SettlementAdjustment.settlement_id == settlement_id,
            )
            .order_by(sa.asc(SettlementAdjustment.created_at), sa.asc(SettlementAdjustment.id))
            .limit(12)
        ).all()
        for adjustment in adjustments:
            related.append(
                {
                    "entity_type": "adjustment",
                    "entity_id": adjustment.id,
                    "reference": adjustment.reference,
                    "relationship": "signed_adjustment",
                    "source_path": f"/settlements/{settlement_id}/adjustments",
                }
            )
        return related

    def _calculation_breakdown(self, record: dict[str, Any]) -> list[dict[str, Any]]:
        return [
            {
                "key": "gross_allocated",
                "label": "Gross allocated",
                "amount_paise": int(record["gross_amount_paise"]),
                "note": "Recorded settlement gross amount.",
            },
            {
                "key": "refund_deduction",
                "label": "Refund deduction",
                "amount_paise": -int(record["refund_amount_paise"]),
                "note": "Recorded processed refund deductions.",
            },
            {
                "key": "processing_fee",
                "label": "Processing fee",
                "amount_paise": -int(record["fee_amount_paise"]),
                "note": "Recorded processing fees.",
            },
            {
                "key": "gst_deduction",
                "label": "Fee GST",
                "amount_paise": -int(record["gst_amount_paise"]),
                "note": "Recorded GST on processing fees.",
            },
            {
                "key": "signed_adjustment",
                "label": "Signed adjustment",
                "amount_paise": int(record["recorded_adjustments_paise"]),
                "note": "Recorded signed settlement adjustments.",
            },
            {
                "key": "expected_payout",
                "label": "Expected payout",
                "amount_paise": int(record["expected_payout_paise"]),
                "note": "Gross minus deductions plus signed adjustments.",
            },
            {
                "key": "actual_payout",
                "label": "Actual payout",
                "amount_paise": int(record["actual_payout_paise"]),
                "note": "Recorded actual payout.",
            },
            {
                "key": "signed_difference",
                "label": "Signed difference",
                "amount_paise": int(record["difference_paise"]),
                "note": "Actual payout minus expected payout.",
            },
        ]

    def _evaluate(
        self,
        record: dict[str, Any],
        window: ReconciliationWindow | None = None,
        *,
        include_related_records: bool = True,
    ) -> dict[str, Any]:
        settlement_status = record["settlement_status"]
        difference = int(record["difference_paise"])
        absolute = abs(difference)
        expected = int(record["expected_payout_paise"])
        actual = int(record["actual_payout_paise"])
        completed = settlement_status == SettlementStatus.COMPLETED
        item_count = int(record["transaction_count"])
        variance = int(record["allocation_variance_paise"])
        has_utr = bool(record.get("utr_reference"))
        utr = str(record.get("utr_reference") or "")

        status: ReconciliationStatus
        category: str | None = None
        if not completed:
            status = (
                ReconciliationStatus.PENDING_SETTLEMENT
                if settlement_status in {SettlementStatus.PENDING, SettlementStatus.PROCESSING}
                else ReconciliationStatus.NOT_ELIGIBLE
            )
            category = "missing_payout_evidence" if settlement_status == SettlementStatus.FAILED else None
            evidence_status = "not_required"
            matching_method = "not_evaluated"
        elif not has_utr or (actual == 0 and expected > 0):
            status = ReconciliationStatus.MISSING_EVIDENCE
            category = "missing_payout_evidence"
            evidence_status = "missing"
            matching_method = "not_evaluated"
        elif item_count == 0:
            status = ReconciliationStatus.UNMATCHED
            category = "missing_transaction_allocation"
            evidence_status = "missing"
            matching_method = "not_evaluated"
        elif record["transaction_count"] != record["distinct_transaction_count"]:
            status = ReconciliationStatus.REQUIRES_REVIEW
            category = "duplicate_allocation"
            evidence_status = "partial"
            matching_method = "ambiguous_candidate"
        elif difference < 0:
            status = ReconciliationStatus.SHORTFALL
            category = "settlement_shortfall"
            evidence_status = "complete"
            matching_method = "supported_calculated"
        elif difference > 0:
            status = ReconciliationStatus.EXCESS_PAYOUT
            category = "settlement_excess"
            evidence_status = "complete"
            matching_method = "supported_calculated"
        elif variance != 0:
            status = ReconciliationStatus.PARTIALLY_MATCHED
            category = "missing_transaction_allocation"
            evidence_status = "partial"
            matching_method = "supported_calculated"
        elif int(record["item_refunds_paise"]) != int(record["refund_amount_paise"]):
            status = ReconciliationStatus.PARTIALLY_MATCHED
            category = "refund_deduction_mismatch"
            evidence_status = "partial"
            matching_method = "supported_calculated"
        elif int(record["item_fees_paise"]) != int(record["fee_amount_paise"]):
            status = ReconciliationStatus.PARTIALLY_MATCHED
            category = "processing_fee_mismatch"
            evidence_status = "partial"
            matching_method = "supported_calculated"
        elif int(record["item_gst_paise"]) != int(record["gst_amount_paise"]):
            status = ReconciliationStatus.PARTIALLY_MATCHED
            category = "tax_deduction_mismatch"
            evidence_status = "partial"
            matching_method = "supported_calculated"
        elif int(record["recorded_adjustments_paise"]) != int(record["adjustment_amount_paise"]):
            status = ReconciliationStatus.PARTIALLY_MATCHED
            category = "adjustment_mismatch"
            evidence_status = "partial"
            matching_method = "supported_calculated"
        elif not record["evidence_complete"]:
            status = ReconciliationStatus.REQUIRES_REVIEW
            category = "missing_financial_reference"
            evidence_status = "partial"
            matching_method = "exact_reference"
        else:
            status = ReconciliationStatus.MATCHED
            evidence_status = "complete"
            matching_method = "explicit_relationship"

        if evidence_status == "missing" and item_count == 0 and completed:
            category = category or "missing_transaction_allocation"
        if category is None and status in {ReconciliationStatus.SHORTFALL, ReconciliationStatus.EXCESS_PAYOUT}:
            category = "unsupported_financial_difference"

        if evidence_status == "missing" and completed:
            priority = "critical" if absolute >= 100000 else "high"
        elif status in {ReconciliationStatus.SHORTFALL, ReconciliationStatus.EXCESS_PAYOUT}:
            priority = "critical" if absolute >= 100000 else "high" if absolute >= 10000 else "medium"
        elif status == ReconciliationStatus.REQUIRES_REVIEW:
            priority = "high"
        elif status == ReconciliationStatus.PARTIALLY_MATCHED:
            priority = "medium"
        else:
            priority = "low"

        matched_amount = max(0, expected - absolute) if completed and utr else 0
        settlement_id = str(record["id"])
        reference = f"REC-{settlement_id[:8].upper()}"
        evaluated_at = record.get("updated_at") or utcnow()
        return {
            "id": _sha(f"{self.merchant_id}|{settlement_id}|evaluation")[:36],
            "reconciliation_reference": reference,
            "entity_type": "settlement",
            "entity_id": settlement_id,
            "entity_reference": str(record["settlement_reference"]),
            "reconciliation_status": status.value,
            "discrepancy_category": category or "",
            "expected_amount_paise": expected,
            "actual_amount_paise": actual,
            "signed_difference_paise": difference,
            "absolute_difference_paise": absolute,
            "matching_method": matching_method,
            "matched_amount_paise": matched_amount,
            "unmatched_amount_paise": absolute if completed else 0,
            "matching_rule_version": MATCHING_RULE_VERSION,
            "evidence_status": evidence_status,
            "review_status": "unreviewed",
            "review_priority": priority,
            "calculation_version": CALCULATION_VERSION,
            "evaluated_at": evaluated_at,
            "source_path": f"/settlements/{settlement_id}",
            "calculation_breakdown": self._calculation_breakdown(record),
            "related_records": self._related_records(record) if include_related_records else [],
            "related_alerts": [],
            "review_events": [],
            "record": record,
            "window": window,
        }

    def _evaluations(self, window: ReconciliationWindow, query: Any | None = None) -> list[dict[str, Any]]:
        return [self._evaluate(record, window) for record in self._records(window, query)]

    def _latest_items(self) -> dict[str, LatestReconciliationItem]:
        ranked = (
            select(
                ReconciliationItem.entity_id,
                ReconciliationItem.id,
                ReconciliationItem.reconciliation_reference,
                ReconciliationItem.review_status,
                ReconciliationItem.review_priority,
                ReconciliationItem.evidence_status,
                ReconciliationItem.reconciliation_status,
                ReconciliationItem.discrepancy_category,
                ReconciliationItem.related_alerts,
                func.row_number()
                .over(
                    partition_by=ReconciliationItem.entity_id,
                    order_by=(
                        sa.desc(ReconciliationItem.evaluated_at),
                        sa.desc(ReconciliationItem.updated_at),
                    ),
                )
                .label("item_rank"),
            )
            .where(ReconciliationItem.merchant_id == self.merchant_id)
            .subquery()
        )
        rows = self.db.execute(
            select(
                ranked.c.entity_id,
                ranked.c.id,
                ranked.c.reconciliation_reference,
                ranked.c.review_status,
                ranked.c.review_priority,
                ranked.c.evidence_status,
                ranked.c.reconciliation_status,
                ranked.c.discrepancy_category,
                ranked.c.related_alerts,
            ).where(ranked.c.item_rank == 1)
        ).all()
        return {
            row.entity_id: LatestReconciliationItem(
                id=row.id,
                reconciliation_reference=row.reconciliation_reference,
                review_status=row.review_status,
                review_priority=row.review_priority,
                evidence_status=row.evidence_status,
                reconciliation_status=row.reconciliation_status,
                discrepancy_category=row.discrepancy_category,
                related_alerts=row.related_alerts,
            )
            for row in rows
        }

    def _apply_review_state(self, evaluation: dict[str, Any], item: LatestReconciliationItem | None) -> dict[str, Any]:
        if item is None:
            return evaluation
        enriched = dict(evaluation)
        enriched["id"] = item.id
        enriched["reconciliation_reference"] = item.reconciliation_reference
        enriched["review_status"] = item.review_status
        enriched["review_priority"] = item.review_priority
        enriched["evidence_status"] = item.evidence_status
        enriched["reconciliation_status"] = _status(item.reconciliation_status)
        enriched["discrepancy_category"] = item.discrepancy_category or ""
        if item.review_status in {"accepted", "resolved"} and enriched["reconciliation_status"] in DISCREPANCY_STATUSES:
            enriched["reconciliation_status"] = ReconciliationStatus.RESOLVED_INTERNALLY.value
        enriched["related_alerts"] = list(item.related_alerts or [])
        enriched["review_events"] = [
            {
                "id": event.id,
                "actor_label": event.actor_label,
                "previous_review_status": event.previous_review_status,
                "new_review_status": event.new_review_status,
                "note": event.note,
                "created_at": event.created_at,
            }
            for event in self.db.scalars(
                select(ReconciliationReviewEvent)
                .where(
                    ReconciliationReviewEvent.merchant_id == self.merchant_id,
                    ReconciliationReviewEvent.reconciliation_item_id == item.id,
                )
                .order_by(sa.asc(ReconciliationReviewEvent.created_at), sa.asc(ReconciliationReviewEvent.id))
            ).all()
        ]
        return enriched

    def _filter_evaluations(self, evaluations: list[dict[str, Any]], query: Any) -> list[dict[str, Any]]:
        items = evaluations
        status = getattr(query, "status", None)
        category = getattr(query, "category", None)
        entity_type = getattr(query, "entity_type", None)
        entity_id = getattr(query, "entity_id", None)
        evidence_status = getattr(query, "evidence_status", None)
        priority = getattr(query, "priority", None)
        search = getattr(query, "search", None)
        minimum = getattr(query, "min_amount_paise", None)
        maximum = getattr(query, "max_amount_paise", None)
        if status and status != "all":
            items = [item for item in items if item["reconciliation_status"] == status]
        if category and category != "all":
            items = [item for item in items if item["discrepancy_category"] == category]
        if entity_type and entity_type != "all":
            items = [item for item in items if item["entity_type"] == entity_type]
        if entity_id:
            items = [item for item in items if item["entity_id"] == entity_id]
        if evidence_status and evidence_status != "all":
            classification_map = {
                "recorded_financial_value": "complete",
                "deterministically_calculated_value": "complete",
                "historical_comparison": "complete",
                "statistical_estimate": "partial",
                "missing_evidence": "missing",
                "explicit_assumption": "partial",
            }
            expected_status = classification_map.get(evidence_status, evidence_status)
            items = [item for item in items if item["evidence_status"] == expected_status]
        if priority and priority != "all":
            items = [item for item in items if item["review_priority"] == priority]
        if minimum is not None:
            items = [item for item in items if item["absolute_difference_paise"] >= minimum]
        if maximum is not None:
            items = [item for item in items if item["absolute_difference_paise"] <= maximum]
        if search:
            needle = search.casefold()
            items = [
                item
                for item in items
                if needle in item["entity_reference"].casefold()
                or needle in item["entity_id"].casefold()
                or needle in item["reconciliation_reference"].casefold()
            ]
        return items

    def _sort_evaluations(self, items: list[dict[str, Any]], sort_by: str, sort_order: str) -> list[dict[str, Any]]:
        allowed = {
            "evaluated_at",
            "signed_difference_paise",
            "absolute_difference_paise",
            "expected_amount_paise",
            "actual_amount_paise",
            "entity_reference",
            "review_priority",
        }
        key = sort_by if sort_by in allowed else "evaluated_at"
        reverse = sort_order != "asc"
        if key == "review_priority":
            order = {name: index for index, name in enumerate(SEVERITY_LEVELS)}
            return sorted(items, key=lambda item: order.get(item[key], 99), reverse=reverse)
        return sorted(items, key=lambda item: (item[key], item["entity_id"]), reverse=reverse)

    def _waterfall(self, records: list[dict[str, Any]]) -> dict[str, int]:
        gross = sum(int(record["gross_amount_paise"]) for record in records)
        refunds = sum(int(record["refund_amount_paise"]) for record in records)
        fees = sum(int(record["fee_amount_paise"]) for record in records)
        gst = sum(int(record["gst_amount_paise"]) for record in records)
        adjustments = sum(int(record["recorded_adjustments_paise"]) for record in records)
        expected = gross - refunds - fees - gst + adjustments
        actual = sum(int(record["actual_payout_paise"]) for record in records)
        return {
            "gross_allocated_paise": gross,
            "refund_deduction_paise": refunds,
            "processing_fee_paise": fees,
            "gst_deduction_paise": gst,
            "signed_adjustment_paise": adjustments,
            "expected_payout_paise": expected,
            "actual_payout_paise": actual,
            "reconciliation_difference_paise": actual - expected,
        }

    def _last_successful_run_at(self) -> datetime | None:
        return self.db.scalar(
            select(ReconciliationRun.completed_at)
            .where(
                ReconciliationRun.merchant_id == self.merchant_id,
                ReconciliationRun.run_status == ReconciliationRunStatus.COMPLETED,
            )
            .order_by(sa.desc(ReconciliationRun.completed_at))
            .limit(1)
        )

    def summary(self, query: Any) -> SummaryOut:
        window = self._window(query.range_key, query.start_date, query.end_date)
        records = self._records(window, query)
        evaluations = [self._evaluate(record, window, include_related_records=False) for record in records]
        eligible = [
            item for item in evaluations if item["reconciliation_status"] != ReconciliationStatus.NOT_ELIGIBLE.value
        ]
        waterfall = self._waterfall(records)
        count = lambda status: sum(1 for item in eligible if item["reconciliation_status"] == status)
        pending_value = sum(
            int(record["expected_payout_paise"])
            for record in records
            if record["settlement_status"] in {SettlementStatus.PENDING, SettlementStatus.PROCESSING}
        )
        matched = count(ReconciliationStatus.MATCHED.value)
        partially = count(ReconciliationStatus.PARTIALLY_MATCHED.value)
        kpis = {
            "expected_payout_paise": waterfall["expected_payout_paise"],
            "actual_payout_paise": waterfall["actual_payout_paise"],
            "unreconciled_difference_paise": waterfall["reconciliation_difference_paise"],
            "match_rate_bps": safe_bps(matched + partially, len(eligible)) if eligible else None,
            "eligible_records": len(eligible),
            "matched_records": matched,
            "partially_matched_records": partially,
            "unmatched_records": count(ReconciliationStatus.UNMATCHED.value),
            "missing_evidence_records": count(ReconciliationStatus.MISSING_EVIDENCE.value),
            "requires_review_records": count(ReconciliationStatus.REQUIRES_REVIEW.value),
            "confirmed_settlement_shortfalls": count(ReconciliationStatus.SHORTFALL.value),
            "confirmed_excess_payouts": count(ReconciliationStatus.EXCESS_PAYOUT.value),
            "absolute_discrepancy_exposure_paise": sum(
                item["absolute_difference_paise"] for item in eligible
            ),
            "pending_settlement_value_paise": pending_value,
        }
        return SummaryOut(
            generated_at=utcnow(),
            engine_status="operational",
            last_successful_reconciliation_at=self._last_successful_run_at(),
            kpis=kpis,
            waterfall=waterfall,
        )

    def trends(self, query: Any) -> TrendsOut:
        window = self._window(query.range_key, query.start_date, query.end_date)
        evaluations = self._evaluations(window, query)
        granularity = query.granularity
        buckets: list[datetime] = []
        cursor = _align_bucket(window.start, granularity)
        while cursor < window.end and len(buckets) < MAX_TREND_POINTS:
            buckets.append(cursor)
            cursor = _next_bucket(cursor, granularity)
        if not buckets:
            buckets = [_align_bucket(window.start, granularity)]
        grouped: dict[datetime, list[dict[str, Any]]] = {bucket: [] for bucket in buckets}
        for item in evaluations:
            record = item["record"]
            bucket = _align_bucket(record["settlement_date"], granularity)
            if bucket in grouped:
                grouped[bucket].append(item)
        points = []
        for bucket in buckets:
            items = grouped[bucket]
            expected = sum(item["expected_amount_paise"] for item in items)
            actual = sum(item["actual_amount_paise"] for item in items)
            matched = sum(1 for item in items if item["reconciliation_status"] == ReconciliationStatus.MATCHED.value)
            points.append(
                {
                    "key": bucket.isoformat(),
                    "label": _bucket_label(bucket, granularity),
                    "start": bucket,
                    "end": _next_bucket(bucket, granularity),
                    "expected_payout_paise": expected,
                    "actual_payout_paise": actual,
                    "match_rate_bps": safe_bps(matched, len(items)) if items else None,
                    "shortfall_count": sum(
                        1 for item in items if item["reconciliation_status"] == ReconciliationStatus.SHORTFALL.value
                    ),
                    "excess_count": sum(
                        1 for item in items if item["reconciliation_status"] == ReconciliationStatus.EXCESS_PAYOUT.value
                    ),
                    "absolute_discrepancy_paise": sum(item["absolute_difference_paise"] for item in items),
                }
            )
        return TrendsOut(granularity=granularity, points=points)

    def discrepancies(self, query: Any) -> DiscrepanciesOut:
        window = self._window(query.range_key, query.start_date, query.end_date)
        evaluations = self._filter_evaluations(self._evaluations(window, query), query)
        latest = self._latest_items()
        items = [
            self._apply_review_state(item, latest.get(item["entity_id"]))
            for item in evaluations
            if item["reconciliation_status"] in DISCREPANCY_STATUSES
        ]
        items = self._sort_evaluations(items, query.sort_by, query.sort_order)
        total = len(items)
        start = (query.page - 1) * query.page_size
        page_items = items[start : start + query.page_size]
        return DiscrepanciesOut(
            items=[DiscrepancyOut.model_validate(item) for item in page_items],
            total=total,
            page=query.page,
            page_size=query.page_size,
            sort_by=query.sort_by,
            sort_order=query.sort_order,
        )

    def payout_explanation(self, query: Any) -> PayoutExplanationOut:
        window = self._window(query.range_key, query.start_date, query.end_date)
        previous = ReconciliationWindow(
            "previous",
            "Previous period",
            window.start - (window.end - window.start),
            window.start,
        )
        current_records = self._records(window)
        previous_records = self._records(previous)
        current = self._waterfall(current_records)
        prior = self._waterfall(previous_records)
        change = current["actual_payout_paise"] - prior["actual_payout_paise"]
        contribution_defs = (
            ("gross", "Gross allocations", "gross_allocated_paise", "Recorded gross payout allocations."),
            ("refunds", "Refund deductions", "refund_deduction_paise", "Recorded processed refund deductions."),
            ("fees", "Processing fees", "processing_fee_paise", "Recorded processing fees."),
            ("gst", "Fee GST", "gst_deduction_paise", "Recorded GST on processing fees."),
            ("adjustments", "Signed adjustments", "signed_adjustment_paise", "Recorded signed adjustments."),
        )
        contributions = []
        for key, label, field, note in contribution_defs:
            delta = current[field] - prior[field]
            amount = -delta if field in {"refund_deduction_paise", "processing_fee_paise", "gst_deduction_paise"} else delta
            contributions.append(
                {
                    "key": key,
                    "label": label,
                    "amount_paise": amount,
                    "note": note,
                    "references": [f"/settlements?range_key={window.key}"],
                }
            )
        difference_delta = (
            current["reconciliation_difference_paise"] - prior["reconciliation_difference_paise"]
        )
        contributions.append(
            {
                "key": "reconciliation_difference",
                "label": "Reconciliation difference",
                "amount_paise": difference_delta,
                "note": "Recorded difference between expected and actual payouts.",
                "references": [f"/settlements?range_key={window.key}"],
            }
        )
        explained = sum(item["amount_paise"] for item in contributions)
        residual = change - explained
        return PayoutExplanationOut(
            explanation_id=_sha(f"payout|{window.key}|{window.start.isoformat()}|{window.end.isoformat()}")[:36],
            current_period=window.period(),
            previous_period=previous.period(),
            current_actual_payout_paise=current["actual_payout_paise"],
            previous_actual_payout_paise=prior["actual_payout_paise"],
            absolute_change_paise=change,
            change_bps=_signed_bps(change, prior["actual_payout_paise"]),
            contributions=contributions,
            explained_total_paise=explained,
            residual_paise=residual,
            evidence_limitations=[
                "Only recorded PostgreSQL settlement components are compared.",
                "Residual differences remain unexplained rather than being attributed to unsupported causes.",
            ],
            comparison_disclosure=(
                "Current and previous comparison windows are deterministic and cover equal duration. "
                "The analysis is a review aid and does not represent confirmed financial loss."
            ),
        )

    def _source_response(self, rows: list[dict[str, Any]], query: Any) -> SourceDataOut:
        return SourceDataOut(
            items=rows,
            total=len(rows),
            page=query.page,
            page_size=query.page_size,
        )

    def source_data(self, source: str, query: Any) -> SourceDataOut:
        window = self._window(query.range_key, query.start_date, query.end_date)
        if source == "settlements":
            rows = [self.settlements._explorer_row(record).model_dump(mode="json") for record in self._records(window, query)]
            return self._source_response(rows, query)
        if source == "transactions":
            intelligence = TransactionIntelligenceService(self.db).explorer(
                TransactionIntelligenceQuery(
                    range_key="custom",
                    start_date=window.start.date(),
                    end_date=window.end.date(),
                    search=query.search,
                    page=query.page,
                    page_size=query.page_size,
                    sort_by="created_at",
                    sort_order=query.sort_order,
                )
            )
            return self._source_response([item.model_dump(mode="json") for item in intelligence.items], query)
        if source == "refunds":
            intelligence = RefundIntelligenceService(self.db).explorer(
                RefundIntelligenceQuery(
                    range_key="custom",
                    start_date=window.start.date(),
                    end_date=window.end.date(),
                    search=query.search,
                    page=query.page,
                    page_size=query.page_size,
                    sort_by="initiated_at",
                    sort_order=query.sort_order,
                )
            )
            return self._source_response([item.model_dump(mode="json") for item in intelligence.items], query)
        if source == "invoices":
            intelligence = InvoiceIntelligenceService(self.db).explorer(
                InvoiceIntelligenceQuery(
                    range_key="custom",
                    start_date=window.start.date(),
                    end_date=window.end.date(),
                    search=query.search,
                    page=query.page,
                    page_size=query.page_size,
                    sort_by="issued_at",
                    sort_order=query.sort_order,
                )
            )
            return self._source_response([item.model_dump(mode="json") for item in intelligence.items], query)
        if source in {"fees", "tax"}:
            reference_type = TaxReferenceType.PAYMENT_PROCESSING_FEE if source == "fees" else None
            intelligence = TaxIntelligenceService(self.db).explorer(
                TaxIntelligenceQuery(
                    range_key="custom",
                    start_date=window.start.date(),
                    end_date=window.end.date(),
                    reference_type=reference_type,
                    search=query.search,
                    page=query.page,
                    page_size=query.page_size,
                    sort_by="created_at",
                    sort_order=query.sort_order,
                )
            )
            return self._source_response([item.model_dump(mode="json") for item in intelligence.items], query)
        raise APIError(404, "source_not_found", "Reconciliation source was not found.", {"source": source})

    def _evidence_rows(
        self,
        evaluation: dict[str, Any],
        calculation_id: str,
        reconciliation_item_id: str | None = None,
    ) -> list[dict[str, Any]]:
        record = evaluation["record"]
        settlement_id = record["id"]
        window = evaluation.get("window")
        period_start = window.start if window else None
        period_end = window.end if window else None
        rows: list[dict[str, Any]] = []

        def add(
            source_type: str,
            source_id: str,
            field: str,
            value: Any,
            recorded_at: datetime | None,
            path: str,
            classification: str = "recorded_financial_value",
            calculation_reference: str | None = None,
        ) -> None:
            evidence_id = _sha(
                f"{self.merchant_id}|{calculation_id}|{settlement_id}|{source_type}|{source_id}|{field}"
            )[:80]
            amount = (
                int(value)
                if isinstance(value, int) and not isinstance(value, bool) and field.endswith("_paise")
                else None
            )
            rows.append(
                {
                    "evidence_id": evidence_id,
                    "merchant_id": self.merchant_id,
                    "reconciliation_item_id": reconciliation_item_id,
                    "source_entity_type": source_type,
                    "source_entity_id": source_id,
                    "source_field": field,
                    "recorded_value": _jsonable(value),
                    "amount_paise": amount,
                    "currency": "INR",
                    "period_start": period_start,
                    "period_end": period_end,
                    "calculation_reference": calculation_reference,
                    "source_record_at": recorded_at,
                    "evidence_created_at": utcnow(),
                    "source_navigation_path": path,
                    "classification": classification,
                    "calculation_version": CALCULATION_VERSION,
                }
            )

        for entry in self.settlements.evidence(settlement_id):
            classification = (
                "recorded_financial_value"
                if entry.evidence_type not in {"financial_event", "event_publication"}
                else "recorded_financial_value"
            )
            add(
                entry.evidence_type,
                entry.entity_id,
                entry.field,
                entry.recorded_value,
                entry.recorded_at,
                entry.navigation_href,
                classification,
            )
        add(
            "settlement_calculation",
            settlement_id,
            "expected_payout_paise",
            record["expected_payout_paise"],
            record["updated_at"],
            evaluation["source_path"],
            "deterministically_calculated_value",
            calculation_id,
        )
        add(
            "settlement_calculation",
            settlement_id,
            "signed_difference_paise",
            record["difference_paise"],
            record["updated_at"],
            evaluation["source_path"],
            "deterministically_calculated_value",
            calculation_id,
        )
        if evaluation["evidence_status"] == "missing":
            add(
                "payout_evidence",
                settlement_id,
                "utr_reference",
                "missing_evidence",
                None,
                evaluation["source_path"],
                "missing_evidence",
                calculation_id,
            )
        return rows[:MAX_EVIDENCE_ROWS]

    def _calculation_row(self, evaluation: dict[str, Any], scope: str | None = None) -> dict[str, Any]:
        record = evaluation["record"]
        calculation_id = _sha(f"calculation|{self.merchant_id}|{record['id']}|{scope or ''}")[:80]
        return {
            "calculation_id": calculation_id,
            "calculation_name": "Expected payout and signed difference",
            "formula_version": CALCULATION_VERSION,
            "inputs": {
                "gross_allocated_paise": int(record["gross_amount_paise"]),
                "refund_deduction_paise": int(record["refund_amount_paise"]),
                "processing_fee_paise": int(record["fee_amount_paise"]),
                "gst_deduction_paise": int(record["gst_amount_paise"]),
                "signed_adjustment_paise": int(record["recorded_adjustments_paise"]),
                "actual_payout_paise": int(record["actual_payout_paise"]),
                "recorded_expected_payout_paise": int(record["expected_payout_paise"]),
            },
            "intermediate_totals": {
                "item_derived_paise": int(record["item_derived_paise"]),
                "allocation_variance_paise": int(record["allocation_variance_paise"]),
                "expected_payout_paise": int(record["expected_payout_paise"]),
            },
            "operations": evaluation["calculation_breakdown"],
            "final_result_paise": int(record["difference_paise"]),
            "missing_inputs": (
                ["utr_reference"] if not record.get("utr_reference") else []
            )
            + (["settlement_items"] if int(record["transaction_count"]) == 0 else []),
            "rounding_rules": [
                "All monetary values are integer paise.",
                "Signed adjustments retain their recorded sign.",
                "Fee GST is deducted once and never re-added to item GST.",
            ],
            "executed_at": evaluation["evaluated_at"],
        }

    def _candidate_rows(self, evaluation: dict[str, Any]) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for related in evaluation["related_records"]:
            method = (
                "explicit_relationship"
                if related["relationship"] == "source"
                else "exact_reference"
                if related["entity_type"] in {"refund", "adjustment"}
                else "supported_calculated"
            )
            rows.append(
                {
                    "candidate_entity_type": related["entity_type"],
                    "candidate_entity_id": related["entity_id"],
                    "candidate_reference": related["reference"],
                    "relationship": related["relationship"],
                    "amount_paise": None,
                    "matching_method": method,
                    "evidence_path": related["source_path"],
                }
            )
        return rows

    def _record_execution_events(self, run: ReconciliationRun) -> None:
        self.event_service.record(
            self.db,
            "reconciliation.started",
            run.id,
            {
                "reconciliation_reference": run.reconciliation_reference,
                "trigger_type": run.trigger_type,
                "calculation_version": run.calculation_version,
                "synthetic_data_notice": SYNTHETIC_DATA_NOTICE,
            },
        )
        self.event_service.record(
            self.db,
            "reconciliation.completed",
            run.id,
            {
                "reconciliation_reference": run.reconciliation_reference,
                "results_count": run.results_count,
                "discrepancy_count": run.discrepancy_count,
                "synthetic_data_notice": SYNTHETIC_DATA_NOTICE,
            },
        )

    def _execution(self, run: ReconciliationRun) -> dict[str, Any]:
        return {
            "id": run.id,
            "execution_reference": run.reconciliation_reference,
            "status": run.run_status,
            "execution_status": _status(run.run_status),
            "trigger_type": run.trigger_type,
            "range_key": (
                run.summary.get("range", {}).get("key")
                if isinstance(run.summary, dict) and isinstance(run.summary.get("range"), dict)
                else None
            ),
            "started_at": run.created_at,
            "completed_at": run.completed_at,
            "created_at": run.created_at,
            "records_evaluated": run.results_count,
            "items_evaluated": run.results_count,
            "discrepancies_found": run.discrepancy_count,
            "error_message": None,
            "calculation_version": run.calculation_version,
        }

    def run(self, payload: RunRequestIn, actor_label: str = "Local user") -> dict[str, Any]:
        if payload.idempotency_key:
            existing = self.db.scalar(
                select(ReconciliationRun).where(
                    ReconciliationRun.merchant_id == self.merchant_id,
                    ReconciliationRun.idempotency_key == payload.idempotency_key,
                )
            )
            if existing is not None:
                return self._execution(existing)
        window = self._window(payload.range_key, payload.start_date, payload.end_date)
        evaluations = self._evaluations(window)
        if payload.entity_type == "settlement" and payload.entity_id:
            evaluations = [item for item in evaluations if item["entity_id"] == payload.entity_id]
        waterfall = self._waterfall([item["record"] for item in evaluations])
        now = utcnow()
        run = ReconciliationRun(
            id=new_id(),
            merchant_id=self.merchant_id,
            reconciliation_reference=f"REC-{now.strftime('%Y%m%d%H%M%S')}-{new_id()[:8].upper()}",
            period_start=window.start,
            period_end=window.end,
            run_status=ReconciliationRunStatus.COMPLETED,
            trigger_type=payload.trigger_type,
            idempotency_key=payload.idempotency_key,
            entity_type=payload.entity_type,
            entity_id=payload.entity_id,
            actor_label=actor_label,
            expected_amount_paise=waterfall["expected_payout_paise"],
            actual_amount_paise=waterfall["actual_payout_paise"],
            difference_paise=waterfall["reconciliation_difference_paise"],
            results_count=len(evaluations),
            discrepancy_count=sum(
                1 for item in evaluations if item["reconciliation_status"] in DISCREPANCY_STATUSES
            ),
            calculation_version=CALCULATION_VERSION,
            matching_rule_version=MATCHING_RULE_VERSION,
            summary={},
            created_at=now,
            completed_at=now,
        )
        self.db.add(run)
        self.db.flush()

        self._record_execution_events(run)
        for evaluation in evaluations:
            item_id = new_id()
            item = ReconciliationItem(
                id=item_id,
                merchant_id=self.merchant_id,
                reconciliation_run_id=run.id,
                reconciliation_reference=f"{run.reconciliation_reference}-{item_id[:8]}",
                settlement_id=evaluation["entity_id"],
                entity_type=evaluation["entity_type"],
                entity_id=evaluation["entity_id"],
                entity_reference=evaluation["entity_reference"],
                expected_amount_paise=evaluation["expected_amount_paise"],
                actual_amount_paise=evaluation["actual_amount_paise"],
                difference_paise=evaluation["signed_difference_paise"],
                absolute_difference_paise=evaluation["absolute_difference_paise"],
                reconciliation_status=ReconciliationStatus(evaluation["reconciliation_status"]),
                discrepancy_category=evaluation["discrepancy_category"] or None,
                review_priority=evaluation["review_priority"],
                review_status="unreviewed",
                matching_method=evaluation["matching_method"],
                matched_amount_paise=evaluation["matched_amount_paise"],
                unmatched_amount_paise=evaluation["unmatched_amount_paise"],
                matching_rule_version=MATCHING_RULE_VERSION,
                evidence_status=evaluation["evidence_status"],
                calculation_version=CALCULATION_VERSION,
                evaluated_at=evaluation["evaluated_at"],
                explanation=SYNTHETIC_DATA_NOTICE,
                source_path=evaluation["source_path"],
                calculation_breakdown=evaluation["calculation_breakdown"],
                related_records=evaluation["related_records"],
                related_alerts=[],
                updated_at=now,
            )
            self.db.add(item)
            self.db.flush()

            calculation = self._calculation_row(evaluation, scope=item.id)
            self.db.add(
                ReconciliationCalculationTrace(
                    id=new_id(),
                    merchant_id=self.merchant_id,
                    reconciliation_item_id=item.id,
                    calculation_id=calculation["calculation_id"],
                    calculation_name=calculation["calculation_name"],
                    formula_version=calculation["formula_version"],
                    inputs=calculation["inputs"],
                    intermediate_totals=calculation["intermediate_totals"],
                    operations=calculation["operations"],
                    final_result_paise=calculation["final_result_paise"],
                    missing_inputs=calculation["missing_inputs"],
                    rounding_rules=calculation["rounding_rules"],
                    executed_at=calculation["executed_at"],
                )
            )
            for evidence in self._evidence_rows(
                evaluation, calculation["calculation_id"], reconciliation_item_id=item.id
            ):
                self.db.add(ReconciliationEvidence(id=new_id(), **evidence))
            for candidate in self._candidate_rows(evaluation):
                self.db.add(
                    ReconciliationMatchingCandidate(
                        id=new_id(),
                        merchant_id=self.merchant_id,
                        reconciliation_item_id=item.id,
                        matching_rule_version=MATCHING_RULE_VERSION,
                        created_at=now,
                        **candidate,
                    )
                )

            if evaluation["reconciliation_status"] in DISCREPANCY_STATUSES:
                observation = alert_service.Observation(
                    value=evaluation["absolute_difference_paise"],
                    sample_size=1,
                    window_start=window.start,
                    window_end=window.end,
                    entity_type=evaluation["entity_type"],
                    entity_id=evaluation["entity_id"],
                    details={
                        "reconciliation_reference": item.reconciliation_reference,
                        "discrepancy_category": evaluation["discrepancy_category"],
                        "synthetic_data_notice": SYNTHETIC_DATA_NOTICE,
                    },
                    evidence=[
                        {
                            "source_type": "settlement",
                            "source_id": evaluation["entity_id"],
                            "source_resource": evaluation["source_path"],
                            "recorded_value_paise": evaluation["absolute_difference_paise"],
                            "calculation_definition": CALCULATION_VERSION,
                            "date_cohort": f"{window.start.isoformat()} to {window.end.isoformat()}",
                        }
                    ],
                    unit="paise",
                )
                severity = (
                    AlertSeverityLevel.HIGH
                    if evaluation["review_priority"] in {"critical", "high"}
                    else AlertSeverityLevel.MEDIUM
                )
                alert_id, created = alert_service._persist_detection(
                    self.db,
                    rule=None,
                    observation=observation,
                    detection_method="rule",
                    anomaly_score=None,
                    threshold=None,
                    severity=_status(severity),
                    version="phase17-recon-v1",
                    now=now,
                    events=self.events,
                )
                item.related_alerts = [alert_id]
                self.event_service.record(
                    self.db,
                    "reconciliation.discrepancy_detected",
                    item.id,
                    {
                        "alert_id": alert_id,
                        "alert_created": created,
                        "discrepancy_category": evaluation["discrepancy_category"],
                        "synthetic_data_notice": SYNTHETIC_DATA_NOTICE,
                    },
                )
            self.event_service.record(
                self.db,
                "reconciliation.result_evaluated",
                item.id,
                {
                    "reconciliation_status": evaluation["reconciliation_status"],
                    "absolute_difference_paise": evaluation["absolute_difference_paise"],
                    "synthetic_data_notice": SYNTHETIC_DATA_NOTICE,
                },
            )

        summary = self.summary(payload)
        run.summary = _jsonable(
            {
                "kpis": summary.kpis.model_dump(),
                "waterfall": summary.waterfall.model_dump(),
                "range": window.period(),
            }
        )
        snapshot_payload = dict(run.summary)
        checksum = _sha(json.dumps(snapshot_payload, sort_keys=True, default=str))
        snapshot_id = new_id()
        self.db.add(
            ReconciliationSnapshot(
                id=snapshot_id,
                merchant_id=self.merchant_id,
                reconciliation_run_id=run.id,
                scope="summary",
                idempotency_key=f"{run.id}|summary|{checksum}",
                payload=snapshot_payload,
                checksum=checksum,
                created_at=now,
            )
        )
        self.event_service.record(
            self.db,
            "reconciliation.snapshot_created",
            snapshot_id,
            {
                "reconciliation_run_id": run.id,
                "checksum": checksum,
                "synthetic_data_notice": SYNTHETIC_DATA_NOTICE,
            },
        )
        for event_type, entity_id, event_payload in self.events:
            self.event_service.record(self.db, event_type, entity_id, event_payload)
        self.events.clear()
        self.db.flush()
        execution = self._execution(run)
        self.db.commit()
        return execution

    def executions(self, page: int, page_size: int) -> ExecutionsOut:
        total = int(
            self.db.scalar(
                select(func.count(ReconciliationRun.id)).where(ReconciliationRun.merchant_id == self.merchant_id)
            )
            or 0
        )
        rows = self.db.scalars(
            select(ReconciliationRun)
            .where(ReconciliationRun.merchant_id == self.merchant_id)
            .order_by(sa.desc(ReconciliationRun.created_at), sa.desc(ReconciliationRun.id))
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        return ExecutionsOut(
            items=[self._execution(row) for row in rows],
            total=total,
            page=page,
            page_size=page_size,
        )

    def execution(self, execution_id: str) -> dict[str, Any]:
        run = self.db.scalar(
            select(ReconciliationRun).where(
                ReconciliationRun.id == execution_id,
                ReconciliationRun.merchant_id == self.merchant_id,
            )
        )
        if run is None:
            raise not_found("Reconciliation execution", execution_id)
        return self._execution(run)

    def _result_item(self, result_id: str) -> tuple[ReconciliationItem | None, dict[str, Any]]:
        item = self.db.scalar(
            select(ReconciliationItem).where(
                ReconciliationItem.id == result_id,
                ReconciliationItem.merchant_id == self.merchant_id,
            )
        )
        if item is not None:
            evaluation = {
                "id": item.id,
                "reconciliation_reference": item.reconciliation_reference,
                "entity_type": item.entity_type,
                "entity_id": item.entity_id,
                "entity_reference": item.entity_reference,
                "reconciliation_status": _status(item.reconciliation_status),
                "discrepancy_category": item.discrepancy_category or "",
                "expected_amount_paise": item.expected_amount_paise,
                "actual_amount_paise": item.actual_amount_paise,
                "signed_difference_paise": item.difference_paise,
                "absolute_difference_paise": item.absolute_difference_paise,
                "matching_method": item.matching_method,
                "matched_amount_paise": item.matched_amount_paise,
                "unmatched_amount_paise": item.unmatched_amount_paise,
                "matching_rule_version": item.matching_rule_version,
                "evidence_status": item.evidence_status,
                "review_status": item.review_status,
                "review_priority": item.review_priority,
                "calculation_version": item.calculation_version,
                "evaluated_at": item.evaluated_at,
                "source_path": item.source_path or f"/settlements/{item.entity_id}",
                "calculation_breakdown": item.calculation_breakdown or [],
                "related_records": item.related_records or [],
                "related_alerts": item.related_alerts or [],
                "review_events": [],
            }
            if item.entity_type == "settlement":
                settlement = self.db.scalar(
                    select(Settlement).where(
                        Settlement.id == item.entity_id,
                        Settlement.merchant_id == self.merchant_id,
                    )
                )
                if settlement is not None:
                    evaluation["record"] = self.settlements._row_to_record(
                        self.settlements._settlement_row(settlement.id)
                    )
                    evaluation["window"] = self._window("30d")
            return item, self._apply_review_state(evaluation, item)
        settlement = self.db.scalar(
            select(Settlement).where(Settlement.id == result_id, Settlement.merchant_id == self.merchant_id)
        )
        if settlement is None:
            raise not_found("Reconciliation result", result_id)
        record = self.settlements._row_to_record(self.settlements._settlement_row(result_id))
        window = self._window("30d")
        return None, self._apply_review_state(self._evaluate(record, window), None)

    def result(self, result_id: str) -> ResultDetailOut:
        _, evaluation = self._result_item(result_id)
        return ResultDetailOut(
            id=evaluation["id"],
            reconciliation_reference=evaluation["reconciliation_reference"],
            merchant_id=self.merchant_id,
            entity_type=evaluation["entity_type"],
            entity_id=evaluation["entity_id"],
            entity_reference=evaluation["entity_reference"],
            reconciliation_status=evaluation["reconciliation_status"],
            discrepancy_category=evaluation["discrepancy_category"],
            expected_amount_paise=evaluation["expected_amount_paise"],
            actual_amount_paise=evaluation["actual_amount_paise"],
            signed_difference_paise=evaluation["signed_difference_paise"],
            absolute_difference_paise=evaluation["absolute_difference_paise"],
            matching_method=evaluation["matching_method"],
            matched_amount_paise=evaluation["matched_amount_paise"],
            unmatched_amount_paise=evaluation["unmatched_amount_paise"],
            matching_rule_version=evaluation["matching_rule_version"],
            evidence_status=evaluation["evidence_status"],
            review_status=evaluation["review_status"],
            calculation_version=evaluation["calculation_version"],
            evaluated_at=evaluation["evaluated_at"],
            calculation_breakdown=evaluation["calculation_breakdown"],
            related_records=evaluation["related_records"],
            review_events=evaluation["review_events"],
            related_alerts=evaluation["related_alerts"],
            source_path=evaluation["source_path"],
        )

    def evidence(self, result_id: str) -> EvidenceOut:
        item, evaluation = self._result_item(result_id)
        if item is not None:
            rows = self.db.scalars(
                select(ReconciliationEvidence)
                .where(
                    ReconciliationEvidence.merchant_id == self.merchant_id,
                    ReconciliationEvidence.reconciliation_item_id == item.id,
                )
                .order_by(sa.asc(ReconciliationEvidence.source_entity_type), sa.asc(ReconciliationEvidence.evidence_id))
            ).all()
            if rows:
                return EvidenceOut(
                    items=[
                        {
                            "evidence_id": row.evidence_id,
                            "merchant_id": row.merchant_id,
                            "source_entity_type": row.source_entity_type,
                            "source_entity_id": row.source_entity_id,
                            "source_field": row.source_field,
                            "recorded_value": row.recorded_value,
                            "amount_paise": row.amount_paise,
                            "currency": row.currency,
                            "period_start": row.period_start,
                            "period_end": row.period_end,
                            "calculation_reference": row.calculation_reference,
                            "source_record_at": row.source_record_at,
                            "evidence_created_at": row.evidence_created_at,
                            "source_navigation_path": row.source_navigation_path,
                            "classification": row.classification,
                            "calculation_version": row.calculation_version,
                        }
                        for row in rows
                    ]
                )
        calculation = self._calculation_row(evaluation)
        return EvidenceOut(items=self._evidence_rows(evaluation, calculation["calculation_id"]))

    def calculation(self, result_id: str) -> CalculationOut:
        item, evaluation = self._result_item(result_id)
        if item is not None:
            row = self.db.scalar(
                select(ReconciliationCalculationTrace).where(
                    ReconciliationCalculationTrace.merchant_id == self.merchant_id,
                    ReconciliationCalculationTrace.reconciliation_item_id == item.id,
                )
            )
            if row is not None:
                trace = {
                    "calculation_id": row.calculation_id,
                    "calculation_name": row.calculation_name,
                    "formula_version": row.formula_version,
                    "inputs": row.inputs,
                    "intermediate_totals": row.intermediate_totals,
                    "operations": row.operations,
                    "final_result_paise": row.final_result_paise,
                    "missing_inputs": row.missing_inputs,
                    "rounding_rules": row.rounding_rules,
                    "executed_at": row.executed_at,
                }
                return CalculationOut(calculation=trace, items=[trace])
        trace = self._calculation_row(evaluation)
        return CalculationOut(calculation=trace, items=[trace])

    def relationships(self, result_id: str) -> RelationshipsOut:
        item, evaluation = self._result_item(result_id)
        nodes: list[dict[str, Any]] = [
            {
                "id": evaluation["id"],
                "type": "reconciliation_result",
                "label": evaluation["reconciliation_reference"],
                "reference": evaluation["reconciliation_reference"],
                "source_path": evaluation["source_path"],
            }
        ]
        edges: list[dict[str, Any]] = []
        candidates: list[dict[str, Any]] = []
        if item is not None:
            rows = self.db.scalars(
                select(ReconciliationMatchingCandidate)
                .where(
                    ReconciliationMatchingCandidate.merchant_id == self.merchant_id,
                    ReconciliationMatchingCandidate.reconciliation_item_id == item.id,
                )
                .order_by(sa.asc(ReconciliationMatchingCandidate.created_at), sa.asc(ReconciliationMatchingCandidate.id))
            ).all()
            candidates = [
                {
                    "id": row.candidate_entity_id,
                    "type": row.candidate_entity_type,
                    "label": row.candidate_reference,
                    "reference": row.candidate_reference,
                    "source_path": row.evidence_path,
                    "relationship": row.relationship,
                    "amount_paise": row.amount_paise,
                }
                for row in rows
            ]
        if not candidates:
            candidates = [
                {
                    "id": row["entity_id"],
                    "type": row["entity_type"],
                    "label": row["reference"],
                    "reference": row["reference"],
                    "source_path": row["source_path"],
                    "relationship": row["relationship"],
                    "amount_paise": None,
                }
                for row in evaluation["related_records"]
            ]
        seen: set[str] = set()
        for candidate in candidates:
            node_id = f"{candidate['type']}:{candidate['id']}"
            if node_id not in seen:
                seen.add(node_id)
                nodes.append(
                    {
                        "id": node_id,
                        "type": candidate["type"],
                        "label": candidate["label"],
                        "reference": candidate["reference"],
                        "source_path": candidate["source_path"],
                    }
                )
            edges.append(
                {
                    "from_id": evaluation["id"],
                    "to_id": node_id,
                    "relationship": candidate["relationship"],
                    "amount_paise": candidate["amount_paise"],
                }
            )
        return RelationshipsOut(nodes=nodes, edges=edges, items=nodes)

    def assistant_context(self, result_id: str) -> AssistantContextOut:
        detail = self.result(result_id)
        evidence = self.evidence(result_id)
        evidence_ids = [row.evidence_id for row in evidence.items[:8]]
        findings = [
            {
                "label": "Signed difference",
                "value": f"{detail.signed_difference_paise} paise",
                "evidence_ids": evidence_ids,
            },
            {
                "label": "Expected payout",
                "value": f"{detail.expected_amount_paise} paise",
                "evidence_ids": evidence_ids[:4],
            },
            {
                "label": "Actual payout",
                "value": f"{detail.actual_amount_paise} paise",
                "evidence_ids": evidence_ids[:4],
            },
        ]
        return AssistantContextOut(
            suggested_questions=[
                "Why is this payout different from the expected amount?",
                "Which recorded evidence supports this reconciliation result?",
                "What remains unexplained after the component breakdown?",
            ],
            deterministic_findings=findings,
        )

    def _review(self, result_id: str, review_status: str, note: str | None, actor_label: str) -> ResultDetailOut:
        item = self.db.scalar(
            select(ReconciliationItem).where(
                ReconciliationItem.id == result_id,
                ReconciliationItem.merchant_id == self.merchant_id,
            )
        )
        if item is None:
            raise not_found("Reconciliation result", result_id)
        if review_status not in REVIEW_STATUSES:
            raise APIError(422, "validation_error", "Unsupported review status.", {"review_status": review_status})
        previous = item.review_status
        item.review_status = review_status
        item.updated_at = utcnow()
        self.db.add(
            ReconciliationReviewEvent(
                id=new_id(),
                merchant_id=self.merchant_id,
                reconciliation_item_id=item.id,
                actor_label=actor_label,
                previous_review_status=previous,
                new_review_status=review_status,
                note=note,
                created_at=utcnow(),
            )
        )
        self.event_service.record(
            self.db,
            "reconciliation.review_updated",
            item.id,
            {
                "previous_review_status": previous,
                "new_review_status": review_status,
                "note_present": note is not None,
                "synthetic_data_notice": SYNTHETIC_DATA_NOTICE,
            },
        )
        if note is not None:
            self.event_service.record(
                self.db,
                "reconciliation.note_added",
                item.id,
                {
                    "previous_review_status": previous,
                    "new_review_status": review_status,
                    "note_present": True,
                    "synthetic_data_notice": SYNTHETIC_DATA_NOTICE,
                },
            )
        self.db.flush()
        detail = self.result(result_id)
        self.db.commit()
        return detail

    def review(self, result_id: str, payload: ReviewRequestIn, actor_label: str = "Local user") -> ResultDetailOut:
        return self._review(result_id, payload.review_status, payload.note, payload.actor_label or actor_label)

    def add_note(self, result_id: str, note: str, actor_label: str = "Local user") -> ResultDetailOut:
        item = self.db.scalar(
            select(ReconciliationItem).where(
                ReconciliationItem.id == result_id,
                ReconciliationItem.merchant_id == self.merchant_id,
            )
        )
        if item is None:
            raise not_found("Reconciliation result", result_id)
        return self._review(result_id, item.review_status, note, actor_label)

    def export(self, export_format: str, scope: str, query: Any) -> Response:
        window = self._window(query.range_key, query.start_date, query.end_date)
        evaluations = self._filter_evaluations(self._evaluations(window, query), query)
        latest = self._latest_items()
        evaluations = [self._apply_review_state(item, latest.get(item["entity_id"])) for item in evaluations]
        if scope == "summary":
            summary = self.summary(query)
            columns = [{"key": "metric", "label": "Metric"}, {"key": "value", "label": "Value (paise)"}]
            rows = [
                {"metric": key, "value": value}
                for key, value in {**summary.kpis.model_dump(), **summary.waterfall.model_dump()}.items()
                if isinstance(value, int)
            ]
            totals = {
                key: value
                for key, value in summary.waterfall.model_dump().items()
                if isinstance(value, int)
            }
            title = "Reconciliation Summary"
        elif scope == "discrepancies":
            columns = [
                {"key": "entity_reference", "label": "Reference"},
                {"key": "reconciliation_status", "label": "Status"},
                {"key": "discrepancy_category", "label": "Category"},
                {"key": "signed_difference_paise", "label": "Signed difference (paise)"},
                {"key": "absolute_difference_paise", "label": "Absolute difference (paise)"},
                {"key": "evidence_status", "label": "Evidence"},
                {"key": "review_priority", "label": "Priority"},
            ]
            rows = [
                {
                    "entity_reference": item["entity_reference"],
                    "reconciliation_status": item["reconciliation_status"],
                    "discrepancy_category": item["discrepancy_category"],
                    "signed_difference_paise": item["signed_difference_paise"],
                    "absolute_difference_paise": item["absolute_difference_paise"],
                    "evidence_status": item["evidence_status"],
                    "review_priority": item["review_priority"],
                }
                for item in evaluations[:MAX_EXPORT_ROWS]
            ]
            totals = {
                "absolute_discrepancy_exposure_paise": sum(item["absolute_difference_paise"] for item in evaluations),
                "discrepancy_count": len(evaluations),
            }
            title = "Reconciliation Discrepancies"
        elif scope == "evidence":
            columns = [
                {"key": "evidence_id", "label": "Evidence ID"},
                {"key": "source_entity_type", "label": "Source type"},
                {"key": "source_field", "label": "Field"},
                {"key": "recorded_value", "label": "Recorded value"},
                {"key": "classification", "label": "Classification"},
                {"key": "source_navigation_path", "label": "Source path"},
            ]
            rows = []
            for evaluation in evaluations[:200]:
                calculation = self._calculation_row(evaluation)
                for row in self._evidence_rows(evaluation, calculation["calculation_id"]):
                    rows.append(row)
                    if len(rows) >= MAX_EXPORT_ROWS:
                        break
                if len(rows) >= MAX_EXPORT_ROWS:
                    break
            totals = {"evidence_records": len(rows)}
            title = "Reconciliation Evidence"
        else:
            raise APIError(422, "validation_error", "Unsupported export scope.", {"scope": scope})
        payload = export_bytes(
            export_format=export_format,
            columns=columns,
            rows=rows,
            summary={"calculation_version": CALCULATION_VERSION},
            totals=totals,
            config={
                "template_id": f"reconciliation_{scope}",
                "generated_at": utcnow().isoformat(),
                "synthetic_data_notice": SYNTHETIC_DATA_NOTICE,
                "date_basis": "settlement_date",
            },
            period={"label": window.label},
            evidence=[],
            insights=[],
            limitations=[SYNTHETIC_DATA_NOTICE],
            title=title,
        )
        media = {
            "csv": "text/csv; charset=utf-8",
            "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "pdf": "application/pdf",
        }.get(export_format, "application/octet-stream")
        return Response(
            content=payload,
            media_type=media,
            headers={
                "Content-Disposition": f'attachment; filename="reconciliation-{scope}.{export_format}"',
                "Cache-Control": "no-store",
                "X-Reconciliation-Notice": SYNTHETIC_DATA_NOTICE,
            },
        )


@dataclass(frozen=True)
class _RunQuery:
    range_key: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    granularity: str = "day"
