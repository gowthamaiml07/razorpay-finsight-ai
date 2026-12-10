import csv
import io
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import settings
from app.core.enums import (
    AdjustmentType,
    AlertSeverity,
    AlertStatus,
    AlertType,
    DataSource,
    MerchantStatus,
    PaymentMethod,
    PaymentStatus,
    RefundStatus,
    SettlementStatus,
    TaxReferenceType,
)
from app.models import (
    Alert,
    Merchant,
    Refund,
    Settlement,
    SettlementAdjustment,
    SettlementItem,
    TaxRecord,
    Transaction,
)
from app.services.financial import EventService, utcnow

ROOT = Path(__file__).resolve().parents[2]
IST = ZoneInfo("Asia/Kolkata")
SUMMARY_URL = "/api/v1/settlements/summary"
TRENDS_URL = "/api/v1/settlements/trends"
EXPLORER_URL = "/api/v1/settlements/explorer"
EXPORT_URL = "/api/v1/settlements/export"


def _uid() -> str:
    return uuid4().hex[:7]


def _parse(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _custom_params(start: datetime, end: datetime, **extra: object) -> dict[str, object]:
    return {
        "range": "custom",
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        **extra,
    }


def _make_transaction(
    db,
    *,
    suffix: str,
    amount: int,
    fee: int = 0,
    gst: int = 0,
    payment_id: str | None = None,
    captured_at: datetime | None = None,
    status: PaymentStatus = PaymentStatus.CAPTURED,
) -> Transaction:
    moment = captured_at or utcnow()
    transaction = Transaction(
        id=f"tx-explorer-{suffix}",
        merchant_id=settings.demo_merchant_id,
        payment_id=payment_id or f"pay-explorer-{suffix}",
        order_id=f"ord-explorer-{suffix}",
        customer_reference="Settlement explorer test",
        amount_paise=amount,
        currency="INR",
        payment_method=PaymentMethod.UPI,
        payment_status=status,
        fee_paise=fee,
        gst_paise=gst,
        captured_at=moment,
        data_source=DataSource.SYNTHETIC,
        created_at=moment,
        updated_at=moment,
    )
    db.add(transaction)
    db.flush()
    return transaction


def _make_settlement(
    db,
    *,
    suffix: str,
    reference: str | None = None,
    status: SettlementStatus,
    expected: int,
    actual: int,
    gross: int | None = None,
    refund: int = 0,
    fee: int = 0,
    gst: int = 0,
    adjustment: int = 0,
    settlement_date: datetime | None = None,
    created_at: datetime | None = None,
    updated_at: datetime | None = None,
    utr: str | None = None,
    merchant_id: str | None = None,
) -> Settlement:
    created = created_at or utcnow() - timedelta(days=2)
    updated = updated_at or created + timedelta(minutes=12)
    scheduled = settlement_date or created + timedelta(minutes=5)
    settlement = Settlement(
        id=f"settlement-explorer-{suffix}",
        merchant_id=merchant_id or settings.demo_merchant_id,
        settlement_reference=reference or f"SETTLE-EXPLORER-{suffix}",
        gross_amount_paise=gross if gross is not None else expected + refund + fee + gst - adjustment,
        refund_amount_paise=refund,
        fee_amount_paise=fee,
        gst_amount_paise=gst,
        adjustment_amount_paise=adjustment,
        expected_payout_paise=expected,
        actual_payout_paise=actual,
        settlement_status=status,
        utr_reference=utr if utr is not None else f"UTREXPLORER{suffix}",
        settlement_date=scheduled,
        created_at=created,
        updated_at=updated,
        data_source=DataSource.SYNTHETIC,
    )
    db.add(settlement)
    db.flush()
    return settlement


def _make_item(
    db,
    settlement: Settlement,
    transaction: Transaction,
    *,
    suffix: str,
    amount: int | None = None,
    fee: int = 0,
    gst: int = 0,
    refund: int = 0,
) -> SettlementItem:
    allocated = transaction.amount_paise if amount is None else amount
    item = SettlementItem(
        id=f"item-explorer-{suffix}",
        merchant_id=settings.demo_merchant_id,
        settlement_id=settlement.id,
        transaction_id=transaction.id,
        amount_paise=allocated,
        fee_paise=fee,
        gst_paise=gst,
        refund_paise=refund,
        net_amount_paise=allocated - fee - gst - refund,
        created_at=settlement.created_at + timedelta(minutes=1),
    )
    db.add(item)
    db.flush()
    return item


def _make_adjustment(
    db,
    settlement: Settlement,
    *,
    suffix: str,
    signed_amount: int,
    created_at: datetime | None = None,
) -> SettlementAdjustment:
    adjustment = SettlementAdjustment(
        id=f"adj-explorer-{suffix}",
        merchant_id=settings.demo_merchant_id,
        settlement_id=settlement.id,
        adjustment_type=AdjustmentType.FEE_CORRECTION if signed_amount > 0 else AdjustmentType.CHARGEBACK,
        signed_amount_paise=signed_amount,
        reason="Explorer test adjustment",
        reference=f"ADJ-EXPLORER-{suffix}",
        created_at=created_at or settlement.created_at + timedelta(minutes=2),
    )
    db.add(adjustment)
    db.flush()
    return adjustment


def _make_matched_settlement(
    db,
    *,
    suffix: str,
    expected: int,
    actual: int | None = None,
    fee: int = 0,
    gst: int = 0,
    refund: int = 0,
    adjustment: int = 0,
    reference: str | None = None,
    settlement_date: datetime | None = None,
    created_at: datetime | None = None,
    updated_at: datetime | None = None,
    transaction_amount: int | None = None,
    payment_id: str | None = None,
    utr: str | None = None,
) -> tuple[Settlement, Transaction, SettlementItem]:
    gross = expected + refund + fee + gst - adjustment
    settlement = _make_settlement(
        db,
        suffix=suffix,
        reference=reference,
        status=SettlementStatus.COMPLETED,
        expected=expected,
        actual=expected if actual is None else actual,
        gross=gross,
        refund=refund,
        fee=fee,
        gst=gst,
        adjustment=adjustment,
        settlement_date=settlement_date,
        created_at=created_at,
        updated_at=updated_at,
        utr=utr,
    )
    transaction = _make_transaction(
        db,
        suffix=suffix,
        amount=gross if transaction_amount is None else transaction_amount,
        fee=fee,
        gst=gst,
        payment_id=payment_id,
        captured_at=settlement.created_at,
    )
    item = _make_item(
        db,
        settlement,
        transaction,
        suffix=suffix,
        amount=gross,
        fee=fee,
        gst=gst,
        refund=refund,
    )
    if adjustment:
        _make_adjustment(db, settlement, suffix=suffix, signed_amount=adjustment)
    return settlement, transaction, item


def _csv_rows(response) -> list[list[str]]:
    return list(csv.reader(io.StringIO(response.text)))


def test_summary_kpis_and_status_aware_discrepancy(
    client: TestClient,
    test_session_factory,
) -> None:
    end = utcnow() + timedelta(days=1)
    start = end - timedelta(days=6)
    params = _custom_params(start, end)
    baseline = client.get(SUMMARY_URL, params=params)
    assert baseline.status_code == 200
    before = baseline.json()

    with test_session_factory() as db:
        suffix = _uid()
        _make_matched_settlement(db, suffix=f"{suffix}a", expected=100_000, settlement_date=utcnow() - timedelta(days=2))
        _make_matched_settlement(db, suffix=f"{suffix}b", expected=200_000, actual=190_000, settlement_date=utcnow() - timedelta(days=2))
        _make_matched_settlement(db, suffix=f"{suffix}c", expected=300_000, actual=301_000, settlement_date=utcnow() - timedelta(days=2))
        _make_settlement(
            db,
            suffix=f"{suffix}p",
            status=SettlementStatus.PENDING,
            expected=400_000,
            actual=0,
            settlement_date=utcnow() + timedelta(days=1),
        )
        _make_settlement(
            db,
            suffix=f"{suffix}w",
            status=SettlementStatus.PROCESSING,
            expected=500_000,
            actual=0,
            settlement_date=utcnow() + timedelta(days=1),
        )
        db.commit()

    response = client.get(SUMMARY_URL, params=params)
    assert response.status_code == 200
    payload = response.json()
    kpis = payload["kpis"]
    metrics = payload["metrics"]

    assert set(kpis) == {
        "total_settled_amount",
        "pending_settlement_amount",
        "processing_payout_amount",
        "payout_discrepancy_amount",
    }
    assert kpis["total_settled_amount"]["value"] == before["kpis"]["total_settled_amount"]["value"] + 591_000
    assert kpis["payout_discrepancy_amount"]["value"] == before["kpis"]["payout_discrepancy_amount"]["value"] + 11_000
    assert metrics["net_discrepancy_paise"] == -9_000
    assert metrics["absolute_discrepancy_paise"] == 11_000
    assert kpis["pending_settlement_amount"]["value"] == before["kpis"]["pending_settlement_amount"]["value"] + 400_000
    assert kpis["processing_payout_amount"]["value"] == before["kpis"]["processing_payout_amount"]["value"] + 500_000
    assert all(type(kpi["value"]) is int for kpi in kpis.values())
    assert payload["data_mode"] == "synthetic"
    assert payload["selected_range"]["key"] == "custom"
    assert payload["selected_range"]["granularity"] is None
    assert payload["selected_range"]["timezone"] == "Asia/Kolkata"
    status_keys = {item["key"] for item in payload["status_breakdown"]}
    assert status_keys == {"pending", "processing", "completed", "failed"}
    reconciliation_keys = {item["key"] for item in payload["reconciliation_breakdown"]}
    assert "payout_shortfall" in reconciliation_keys
    assert "payout_excess" in reconciliation_keys


def test_pending_and_processing_zero_actual_not_flagged(
    client: TestClient,
    test_session_factory,
) -> None:
    end = utcnow() + timedelta(days=2)
    start = end - timedelta(days=4)
    suffix = _uid()
    with test_session_factory() as db:
        _make_settlement(
            db,
            suffix=f"{suffix}p",
            reference=f"PENDING-ZERO-{suffix}",
            status=SettlementStatus.PENDING,
            expected=70_000,
            actual=0,
            settlement_date=utcnow() + timedelta(days=1),
        )
        _make_settlement(
            db,
            suffix=f"{suffix}w",
            reference=f"PROCESSING-ZERO-{suffix}",
            status=SettlementStatus.PROCESSING,
            expected=80_000,
            actual=0,
            settlement_date=utcnow() + timedelta(days=1),
        )
        db.commit()

    params = _custom_params(start, end, search=suffix)
    response = client.get(EXPLORER_URL, params=params)
    assert response.status_code == 200
    rows = response.json()["items"]
    assert len(rows) == 2
    assert all(row["reconciliation_status"] == "not_eligible" for row in rows)
    assert all(row["discrepancy_paise"] < 0 for row in rows)
    assert all(row["scheduled_status"] == "upcoming" for row in rows)
    assert all(row["completion_proxy_minutes"] is None for row in rows)

    shortfall = client.get(EXPLORER_URL, params={**params, "discrepancy": "shortfall"})
    assert shortfall.status_code == 200
    assert shortfall.json()["total"] == 0
    summary = client.get(SUMMARY_URL, params=params)
    assert summary.status_code == 200
    breakdown = {item["key"]: item["count"] for item in summary.json()["reconciliation_breakdown"]}
    assert breakdown["not_eligible"] >= 2


def test_shortfall_excess_requires_review_and_insufficient_evidence(
    client: TestClient,
    test_session_factory,
) -> None:
    end = utcnow() + timedelta(days=1)
    start = end - timedelta(days=5)
    suffix = _uid()
    with test_session_factory() as db:
        _make_matched_settlement(db, suffix=f"{suffix}s", expected=50_000, actual=49_000)
        _make_matched_settlement(db, suffix=f"{suffix}e", expected=60_000, actual=60_500)
        _make_settlement(
            db,
            suffix=f"{suffix}n",
            status=SettlementStatus.COMPLETED,
            expected=70_000,
            actual=70_000,
            utr="",
        )
        settlement = _make_settlement(
            db,
            suffix=f"{suffix}r",
            status=SettlementStatus.COMPLETED,
            expected=80_000,
            actual=80_000,
            fee=100,
            gst=18,
        )
        transaction = _make_transaction(db, suffix=f"{suffix}r", amount=90_000, fee=100, gst=18)
        _make_item(db, settlement, transaction, suffix=f"{suffix}r", amount=70_000, fee=100, gst=18)
        db.commit()

    response = client.get(EXPLORER_URL, params=_custom_params(start, end, search=suffix))
    assert response.status_code == 200
    statuses = {row["settlement_reference"]: row["reconciliation_status"] for row in response.json()["items"]}
    assert statuses[f"SETTLE-EXPLORER-{suffix}s"] == "payout_shortfall"
    assert statuses[f"SETTLE-EXPLORER-{suffix}e"] == "payout_excess"
    assert statuses[f"SETTLE-EXPLORER-{suffix}n"] == "insufficient_evidence"
    assert statuses[f"SETTLE-EXPLORER-{suffix}r"] == "requires_review"

    shortfall = client.get(
        EXPLORER_URL,
        params=_custom_params(start, end, search=suffix, discrepancy="shortfall"),
    )
    assert shortfall.json()["total"] == 1
    excess = client.get(
        EXPLORER_URL,
        params=_custom_params(start, end, search=suffix, discrepancy="excess"),
    )
    assert excess.json()["total"] == 1
    none = client.get(
        EXPLORER_URL,
        params=_custom_params(start, end, search=suffix, discrepancy="none"),
    )
    assert none.json()["total"] == 0

    discrepancy = client.get(
        f"/api/v1/settlements/settlement-explorer-{suffix}n/discrepancy"
    )
    assert discrepancy.status_code == 200
    body = discrepancy.json()
    assert body["reconciliation_status"] == "insufficient_evidence"
    assert {cause["rule_id"] for cause in body["causes"]} >= {
        "missing_transaction_allocation",
        "missing_payout_evidence",
    }


def test_date_range_boundaries_and_validation(
    client: TestClient,
    test_session_factory,
) -> None:
    suffix = _uid()
    now = utcnow()
    today_start = datetime(now.astimezone(IST).year, now.astimezone(IST).month, now.astimezone(IST).day, tzinfo=IST).astimezone(timezone.utc)
    yesterday_noon = (today_start - timedelta(days=1)).astimezone(IST).replace(hour=12, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
    this_month = datetime(now.astimezone(IST).year, now.astimezone(IST).month, 1, tzinfo=IST).astimezone(timezone.utc) + timedelta(hours=2)
    local = now.astimezone(IST)
    year, month = (local.year - 1, 12) if local.month == 1 else (local.year, local.month - 1)
    last_month = datetime(year, month, 1, tzinfo=IST).astimezone(timezone.utc) + timedelta(hours=2)

    with test_session_factory() as db:
        _make_matched_settlement(db, suffix=f"{suffix}start", expected=10_000, settlement_date=today_start)
        _make_matched_settlement(db, suffix=f"{suffix}end", expected=10_001, settlement_date=today_start + timedelta(days=1))
        _make_matched_settlement(db, suffix=f"{suffix}yesterday", expected=10_002, settlement_date=yesterday_noon)
        _make_matched_settlement(db, suffix=f"{suffix}this", expected=10_003, settlement_date=this_month)
        _make_matched_settlement(db, suffix=f"{suffix}last", expected=10_004, settlement_date=last_month)
        db.commit()

    custom = client.get(
        EXPLORER_URL,
        params=_custom_params(today_start, today_start + timedelta(days=1), search=suffix),
    )
    assert custom.status_code == 200
    custom_refs = {row["settlement_reference"] for row in custom.json()["items"]}
    assert f"SETTLE-EXPLORER-{suffix}start" in custom_refs
    assert f"SETTLE-EXPLORER-{suffix}end" not in custom_refs

    yesterday = client.get(EXPLORER_URL, params={"range": "yesterday", "search": suffix})
    assert yesterday.status_code == 200
    assert f"SETTLE-EXPLORER-{suffix}yesterday" in {row["settlement_reference"] for row in yesterday.json()["items"]}
    today = client.get(EXPLORER_URL, params={"range": "today", "search": suffix})
    assert today.status_code == 200
    assert f"SETTLE-EXPLORER-{suffix}yesterday" not in {row["settlement_reference"] for row in today.json()["items"]}

    this_response = client.get(EXPLORER_URL, params={"range": "this_month", "search": suffix})
    last_response = client.get(EXPLORER_URL, params={"range": "last_month", "search": suffix})
    assert this_response.status_code == 200
    assert last_response.status_code == 200
    assert f"SETTLE-EXPLORER-{suffix}this" in {row["settlement_reference"] for row in this_response.json()["items"]}
    assert f"SETTLE-EXPLORER-{suffix}last" in {row["settlement_reference"] for row in last_response.json()["items"]}

    invalid_cases = [
        {"range": "30d", "start_date": start.isoformat(), "end_date": end.isoformat()}
        for start, end in [(today_start, today_start + timedelta(days=1))]
    ]
    invalid_cases.extend(
        [
            {"range": "custom", "start_date": today_start.isoformat()},
            {"range": "custom", "end_date": today_start.isoformat()},
            {
                "range": "custom",
                "start_date": today_start.isoformat(),
                "end_date": today_start.isoformat(),
            },
            {
                "range": "custom",
                "start_date": (now - timedelta(days=367)).isoformat(),
                "end_date": now.isoformat(),
            },
        ]
    )
    for params in invalid_cases:
        invalid = client.get(EXPLORER_URL, params=params)
        assert invalid.status_code == 400
        assert invalid.json()["error"] == "invalid_range"

    invalid_amounts = client.get(
        EXPLORER_URL,
        params=_custom_params(today_start, today_start + timedelta(days=1), min_amount_paise=500, max_amount_paise=100),
    )
    assert invalid_amounts.status_code == 422


def test_explorer_pagination_sorting_and_advanced_filters(
    client: TestClient,
    test_session_factory,
) -> None:
    suffix = _uid()
    now = utcnow()
    start = now - timedelta(days=3)
    end = now + timedelta(days=3)
    with test_session_factory() as db:
        _make_matched_settlement(db, suffix=f"{suffix}1", reference=f"ADV-{suffix}-1", expected=10_000, settlement_date=now - timedelta(days=1))
        _make_matched_settlement(db, suffix=f"{suffix}2", reference=f"ADV-{suffix}-2", expected=20_000, settlement_date=now - timedelta(days=1))
        _make_matched_settlement(db, suffix=f"{suffix}3", reference=f"ADV-{suffix}-3", expected=30_000, settlement_date=now - timedelta(days=1))
        _make_settlement(
            db,
            suffix=f"{suffix}future",
            reference=f"ADV-{suffix}-FUTURE",
            status=SettlementStatus.PENDING,
            expected=40_000,
            actual=0,
            settlement_date=now + timedelta(days=2),
        )
        db.commit()

    base = _custom_params(start, end, search=f"ADV-{suffix}")
    first = client.get(EXPLORER_URL, params={**base, "page": 1, "page_size": 2, "sort_by": "expected_payout_paise", "sort_order": "asc"})
    assert first.status_code == 200
    payload = first.json()
    assert payload["total"] == 4
    assert payload["total_pages"] == 2
    assert [row["expected_payout_paise"] for row in payload["items"]] == [10_000, 20_000]
    second = client.get(EXPLORER_URL, params={**base, "page": 2, "page_size": 2, "sort_by": "expected_payout_paise", "sort_order": "asc"})
    assert [row["expected_payout_paise"] for row in second.json()["items"]] == [30_000, 40_000]

    amount_filter = client.get(
        EXPLORER_URL,
        params={**base, "min_amount_paise": 15_000, "max_amount_paise": 25_000},
    )
    assert amount_filter.json()["total"] == 1
    status_filter = client.get(EXPLORER_URL, params={**base, "status": "completed"})
    assert status_filter.json()["total"] == 3
    upcoming = client.get(EXPLORER_URL, params={**base, "scheduled_status": "upcoming"})
    assert upcoming.json()["total"] == 1
    assert upcoming.json()["items"][0]["expected_payout_paise"] == 40_000
    not_upcoming = client.get(EXPLORER_URL, params={**base, "scheduled_status": "not_upcoming"})
    assert not_upcoming.json()["total"] == 3
    reconciliation = client.get(EXPLORER_URL, params={**base, "reconciliation_status": "not_eligible"})
    assert reconciliation.json()["total"] == 1

    created_basis = client.get(
        EXPLORER_URL,
        params={**base, "date_basis": "created_at", "start_date": (now - timedelta(hours=1)).isoformat()},
    )
    assert created_basis.status_code == 200
    assert created_basis.json()["total"] == 0

    with test_session_factory() as db:
        same_suffix = _uid()
        for index in range(2):
            _make_matched_settlement(
                db,
                suffix=f"{same_suffix}{index}",
                reference=f"TIE-{same_suffix}-{index}",
                expected=55_000,
                settlement_date=now - timedelta(days=1),
            )
        db.commit()
    tie = client.get(
        EXPLORER_URL,
        params=_custom_params(start, end, search=f"TIE-{same_suffix}", sort_by="expected_payout_paise", sort_order="desc"),
    )
    assert tie.status_code == 200
    ids = [row["id"] for row in tie.json()["items"]]
    assert ids == sorted(ids)


def test_detail_breakdown_transactions_refunds_adjustments_timeline_evidence(
    client: TestClient,
    test_session_factory,
) -> None:
    suffix = _uid()
    created = utcnow() - timedelta(days=3)
    updated = created + timedelta(minutes=45)
    with test_session_factory() as db:
        settlement, transaction, _ = _make_matched_settlement(
            db,
            suffix=suffix,
            expected=18_264,
            fee=200,
            gst=36,
            refund=1_000,
            adjustment=-500,
            created_at=created,
            updated_at=updated,
            transaction_amount=30_000,
        )
        refund = Refund(
            id=f"refund-explorer-{suffix}",
            merchant_id=settings.demo_merchant_id,
            transaction_id=transaction.id,
            refund_reference=f"RFND-EXPLORER-{suffix}",
            amount_paise=1_000,
            refund_status=RefundStatus.PROCESSED,
            refund_reason="Explorer detail test",
            initiated_at=created + timedelta(minutes=5),
            processed_at=created + timedelta(minutes=10),
            created_at=created + timedelta(minutes=5),
            data_source=DataSource.SYNTHETIC,
        )
        db.add(refund)
        db.add(
            Alert(
                id=f"alert-explorer-{suffix}",
                merchant_id=settings.demo_merchant_id,
                alert_type=AlertType.SETTLEMENT_DISCREPANCY,
                severity=AlertSeverity.WARNING,
                title="Explorer alert",
                description="Linked to settlement reference",
                entity_type="settlement",
                entity_id=settlement.id,
                alert_status=AlertStatus.OPEN,
                created_at=created + timedelta(minutes=20),
            )
        )
        db.add(
            TaxRecord(
                id=f"tax-explorer-{suffix}",
                merchant_id=settings.demo_merchant_id,
                reference_type=TaxReferenceType.PAYMENT_PROCESSING_FEE,
                reference_id=transaction.id,
                taxable_amount_paise=200,
                cgst_paise=18,
                sgst_paise=18,
                igst_paise=0,
                total_tax_paise=36,
                tax_period=created.strftime("%Y-%m"),
                created_at=created + timedelta(minutes=1),
            )
        )
        db.flush()
        EventService().record(
            db,
            "settlement.completed",
            settlement.id,
            {"settlement_reference": settlement.settlement_reference},
            occurred_at=updated,
        )
        EventService().record(
            db,
            "settlement.processing",
            settlement.settlement_reference,
            {"settlement_id": settlement.id},
            occurred_at=updated + timedelta(minutes=1),
        )
        db.commit()

    detail_url = f"/api/v1/settlements/settlement-explorer-{suffix}/detail"
    detail = client.get(detail_url)
    assert detail.status_code == 200
    body = detail.json()
    assert body["reconciliation_status"] == "matched"
    assert body["transaction_count"] == 1
    assert body["refund_count"] == 1
    assert body["adjustment_count"] == 1
    assert body["evidence_count"] > 0
    assert body["timeline_count"] >= 4
    assert body["breakdown"]["expected_payout_paise"] == 18_264
    assert body["breakdown"]["signed_adjustments_paise"] == -500
    assert body["breakdown"]["evidence_complete"] is True
    assert body["settlement"]["completion_proxy_minutes"] == 45

    breakdown = client.get(f"/api/v1/settlements/settlement-explorer-{suffix}/breakdown")
    assert breakdown.status_code == 200
    assert breakdown.json() == body["breakdown"]

    transactions = client.get(f"/api/v1/settlements/settlement-explorer-{suffix}/transactions")
    assert transactions.status_code == 200
    transaction_rows = transactions.json()["items"]
    assert transactions.json()["total"] == 1
    row = transaction_rows[0]
    assert row["transaction_amount_paise"] == 30_000
    assert row["allocated_amount_paise"] == 20_000
    assert row["allocation_share_bps"] == 6_666
    assert row["net_contribution_paise"] == 18_764
    assert sum(item["allocated_amount_paise"] for item in transaction_rows) == body["breakdown"]["item_gross_paise"]

    refunds = client.get(f"/api/v1/settlements/settlement-explorer-{suffix}/refunds")
    assert refunds.status_code == 200
    refund_row = refunds.json()["items"][0]
    assert refund_row["payment_id"] == transaction.payment_id
    assert refund_row["deduction_status"] == "deducted_current"
    assert refund_row["deducted_amount_paise"] == 1_000
    assert refund_row["settlement_reference"] == settlement.settlement_reference

    adjustments = client.get(f"/api/v1/settlements/settlement-explorer-{suffix}/adjustments")
    assert adjustments.status_code == 200
    assert adjustments.json()["total"] == 1
    assert adjustments.json()["items"][0]["signed_amount_paise"] == -500

    timeline = client.get(f"/api/v1/settlements/settlement-explorer-{suffix}/timeline")
    assert timeline.status_code == 200
    sources = {entry["source"] for entry in timeline.json()}
    assert "persisted_event" in sources
    assert "recorded_timestamp" in sources
    assert all(entry["occurred_at"] is not None for entry in timeline.json())

    evidence = client.get(f"/api/v1/settlements/settlement-explorer-{suffix}/evidence")
    assert evidence.status_code == 200
    assert len(evidence.json()) <= 100
    evidence_types = {entry["evidence_type"] for entry in evidence.json()}
    assert {
        "settlement",
        "transaction_allocation",
        "refund",
        "adjustment",
        "fee_tax_record",
        "financial_event",
        "event_publication",
    } <= evidence_types
    assert any(
        entry["evidence_type"] == "financial_event" and entry["field"] == "settlement.processing"
        for entry in evidence.json()
    )
    assert all(entry["navigation_href"] for entry in evidence.json())

    discrepancy = client.get(f"/api/v1/settlements/settlement-explorer-{suffix}/discrepancy")
    assert discrepancy.status_code == 200
    assert discrepancy.json()["signed_discrepancy_paise"] == 0
    assert discrepancy.json()["causes"] == []
    assert discrepancy.json()["conclusion"] == "Expected payout matches recorded actual payout."


def test_refund_attribution_and_expected_future_timeline(
    client: TestClient,
    test_session_factory,
) -> None:
    suffix = _uid()
    created = utcnow() - timedelta(days=2)
    updated = created + timedelta(minutes=30)
    with test_session_factory() as db:
        settlement, transaction, _ = _make_matched_settlement(
            db,
            suffix=f"{suffix}a",
            expected=10_000,
            refund=500,
            created_at=created,
            updated_at=updated,
        )
        db.add(
            Refund(
                id=f"refund-current-{suffix}",
                merchant_id=settings.demo_merchant_id,
                transaction_id=transaction.id,
                refund_reference=f"RFND-CURRENT-{suffix}",
                amount_paise=500,
                refund_status=RefundStatus.PROCESSED,
                refund_reason="Current deduction",
                initiated_at=created + timedelta(minutes=1),
                processed_at=created + timedelta(minutes=2),
                created_at=created + timedelta(minutes=1),
                data_source=DataSource.SYNTHETIC,
            )
        )
        db.add(
            Refund(
                id=f"refund-late-{suffix}",
                merchant_id=settings.demo_merchant_id,
                transaction_id=transaction.id,
                refund_reference=f"RFND-LATE-{suffix}",
                amount_paise=300,
                refund_status=RefundStatus.PROCESSED,
                refund_reason="Post settlement refund",
                initiated_at=created + timedelta(minutes=3),
                processed_at=updated + timedelta(days=1),
                created_at=created + timedelta(minutes=3),
                data_source=DataSource.SYNTHETIC,
            )
        )
        pending = _make_settlement(
            db,
            suffix=f"{suffix}future",
            status=SettlementStatus.PENDING,
            expected=12_000,
            actual=0,
            settlement_date=utcnow() + timedelta(days=2),
            created_at=utcnow(),
            updated_at=utcnow(),
        )
        future_transaction = _make_transaction(db, suffix=f"{suffix}future", amount=12_000)
        _make_item(db, pending, future_transaction, suffix=f"{suffix}future")
        db.commit()

    refunds = client.get(f"/api/v1/settlements/settlement-explorer-{suffix}a/refunds")
    assert refunds.status_code == 200
    statuses = {row["refund_reference"]: row["deduction_status"] for row in refunds.json()["items"]}
    assert statuses[f"RFND-CURRENT-{suffix}"] == "deducted_current"
    assert statuses[f"RFND-LATE-{suffix}"] == "not_deducted"
    late_row = next(row for row in refunds.json()["items"] if row["refund_reference"] == f"RFND-LATE-{suffix}")
    assert late_row["deducted_amount_paise"] == 0

    timeline = client.get(f"/api/v1/settlements/settlement-explorer-{suffix}future/timeline")
    assert timeline.status_code == 200
    future_entries = [entry for entry in timeline.json() if entry["source"] == "expected_future"]
    assert future_entries
    assert all(entry["occurred_at"] is None for entry in future_entries)
    assert all(entry["scheduled_for"] is not None for entry in future_entries)


def test_zero_value_and_negative_adjustment_handling(
    client: TestClient,
    test_session_factory,
) -> None:
    suffix = _uid()
    with test_session_factory() as db:
        _make_matched_settlement(db, suffix=f"{suffix}zero", expected=0, actual=0)
        _make_matched_settlement(db, suffix=f"{suffix}negative", expected=9_500, actual=9_500, adjustment=-500)
        db.commit()

    zero = client.get(f"/api/v1/settlements/settlement-explorer-{suffix}zero/detail")
    assert zero.status_code == 200
    assert zero.json()["reconciliation_status"] == "matched"
    assert zero.json()["breakdown"]["expected_payout_paise"] == 0
    assert zero.json()["breakdown"]["evidence_complete"] is True

    negative = client.get(f"/api/v1/settlements/settlement-explorer-{suffix}negative/breakdown")
    assert negative.status_code == 200
    assert negative.json()["signed_adjustments_paise"] == -500
    assert negative.json()["discrepancy_paise"] == 0
    assert negative.json()["evidence_complete"] is True


def test_csv_exports_and_formula_sanitization(
    client: TestClient,
    test_session_factory,
) -> None:
    suffix = _uid()
    reference = f'=HYPERLINK("http://example.invalid","{suffix}")'
    payment_id = f"+CMD-{suffix}"
    with test_session_factory() as db:
        settlement, _, _ = _make_matched_settlement(
            db,
            suffix=suffix,
            expected=12_345,
            actual=12_245,
            reference=reference,
            transaction_amount=12_345,
            payment_id=payment_id,
        )
        db.commit()

    response = client.get(EXPORT_URL, params={"scope": "settlements", "search": suffix})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]
    rows = _csv_rows(response)
    header = rows[0]
    row = next(item for item in rows[1:] if suffix in "".join(item))
    values = dict(zip(header, row))
    assert values["settlement_reference"].startswith("'=HYPERLINK")
    assert values["currency"] == "INR"
    assert values["expected_payout_inr"] == "123.45"
    assert int(values["expected_payout_paise"]) == 12_345
    assert values["discrepancy_paise"] == "-100"
    assert values["discrepancy_inr"] == "-1.00"
    assert values["settlement_id"] == settlement.id

    breakdown = client.get(f"/api/v1/settlements/{settlement.id}/export", params={"scope": "breakdown"})
    assert breakdown.status_code == 200
    assert breakdown.headers["content-type"].startswith("text/csv")
    assert "attachment" in breakdown.headers["content-disposition"]
    assert any("expected_payout_paise" in item for item in _csv_rows(breakdown)[0])

    transactions = client.get(f"/api/v1/settlements/{settlement.id}/export", params={"scope": "transactions"})
    assert transactions.status_code == 200
    transaction_rows = _csv_rows(transactions)
    transaction_values = dict(zip(transaction_rows[0], transaction_rows[1]))
    assert transaction_values["payment_id"].startswith("'+CMD")
    assert transaction_values["allocated_amount_inr"] == "123.45"

    invalid_scope = client.get(f"/api/v1/settlements/{settlement.id}/export", params={"scope": "unknown"})
    assert invalid_scope.status_code == 400
    assert invalid_scope.json()["error"] == "invalid_export_scope"


def test_completed_at_date_basis_uses_updated_at_proxy(
    client: TestClient,
    test_session_factory,
) -> None:
    now = utcnow()
    local = now.astimezone(IST)
    start = datetime(local.year, local.month, local.day, tzinfo=IST).astimezone(timezone.utc) - timedelta(days=1)
    end = start + timedelta(days=1)
    suffix = _uid()
    reference = f"SETTLE-EXPLORER-{suffix}"
    with test_session_factory() as db:
        _make_matched_settlement(
            db,
            suffix=suffix,
            expected=22_000,
            settlement_date=now - timedelta(days=10),
            created_at=now - timedelta(days=10),
            updated_at=start + timedelta(hours=12),
        )
        db.commit()

    params = _custom_params(start, end, search=suffix, date_basis="completed_at")
    by_proxy = client.get(EXPLORER_URL, params=params)
    assert by_proxy.status_code == 200
    assert reference in {row["settlement_reference"] for row in by_proxy.json()["items"]}

    by_settlement_date = client.get(EXPLORER_URL, params={**params, "date_basis": "settlement_date"})
    assert by_settlement_date.status_code == 200
    assert reference not in {row["settlement_reference"] for row in by_settlement_date.json()["items"]}

    for url in (SUMMARY_URL, TRENDS_URL):
        response = client.get(url, params=params)
        assert response.status_code == 200
    export = client.get(EXPORT_URL, params={**params, "scope": "settlements"})
    assert export.status_code == 200


def test_next_settlement_ignores_selected_range(
    client: TestClient,
    test_session_factory,
) -> None:
    now = utcnow()
    with test_session_factory() as db:
        _make_settlement(
            db,
            suffix=_uid(),
            status=SettlementStatus.PENDING,
            expected=90_000,
            actual=0,
            settlement_date=now + timedelta(days=100),
        )
        db.commit()
        expected = db.scalar(
            select(Settlement.settlement_date)
            .where(
                Settlement.merchant_id == settings.demo_merchant_id,
                Settlement.settlement_status.in_((SettlementStatus.PENDING, SettlementStatus.PROCESSING)),
                Settlement.settlement_date > now,
            )
            .order_by(Settlement.settlement_date.asc())
            .limit(1)
        )

    response = client.get(SUMMARY_URL, params={"range": "yesterday"})
    assert response.status_code == 200
    assert expected is not None
    assert _parse(response.json()["metrics"]["next_settlement_at"]) == expected


def test_merchant_isolation(client: TestClient, test_session_factory) -> None:
    suffix = _uid()
    other_merchant_id = f"merchant-other-{suffix}"
    with test_session_factory() as db:
        db.add(
            Merchant(
                id=other_merchant_id,
                name="Other Merchant",
                slug=f"other-{suffix}",
                merchant_code=f"OTHER-{suffix}",
                business_name="Other Merchant",
                business_category="Retail",
                email=f"other-{suffix}@example.invalid",
                currency="INR",
                timezone="Asia/Kolkata",
                status=MerchantStatus.ACTIVE,
            )
        )
        db.flush()
        settlement = _make_settlement(
            db,
            suffix=suffix,
            reference=f"OTHER-MERCHANT-{suffix}",
            status=SettlementStatus.COMPLETED,
            expected=10_000,
            actual=10_000,
            merchant_id=other_merchant_id,
        )
        settlement_id = settlement.id
        db.commit()

    detail = client.get(f"/api/v1/settlements/{settlement_id}/detail")
    assert detail.status_code == 404
    assert detail.json()["error"] == "not_found"
    explorer = client.get(EXPLORER_URL, params={"search": suffix})
    assert explorer.status_code == 200
    assert explorer.json()["total"] == 0


def test_no_hardcoded_demo_ids_in_production() -> None:
    files = [
        ROOT / "backend/app/schemas/settlement_explorer.py",
        ROOT / "backend/app/services/settlement_explorer.py",
        ROOT / "backend/app/api/v1/settlement_explorer.py",
    ]
    forbidden = ("merchant_finsight_demo", "seed-settlement-", "SET-2026")
    for path in files:
        content = path.read_text(encoding="utf-8")
        for token in forbidden:
            assert token not in content
        assert "settings.demo_merchant_id" in content or path.name == "settlement_explorer.py"


@pytest.mark.parametrize("endpoint", [SUMMARY_URL, TRENDS_URL, EXPLORER_URL])
def test_shared_endpoints_are_merchant_scoped(client: TestClient, endpoint: str) -> None:
    response = client.get(endpoint)
    assert response.status_code == 200
    payload = response.json()
    if endpoint == EXPLORER_URL:
        assert all(row["merchant_id"] == settings.demo_merchant_id for row in payload["items"])
