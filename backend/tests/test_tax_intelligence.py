import csv
import io
from datetime import timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.core.enums import (
    DataSource,
    InvoiceStatus,
    MerchantStatus,
    PaymentMethod,
    PaymentStatus,
    RefundStatus,
    TaxReferenceType,
)
from app.models import (
    FinancialEvent,
    Invoice,
    InvoiceAllocation,
    Merchant,
    Refund,
    TaxAdjustment,
    TaxRecord,
    Transaction,
)
from app.services.financial import utcnow

IST = ZoneInfo("Asia/Kolkata")
BASE_URL = "/api/v1/tax/intelligence"


@pytest.fixture()
def isolated_merchant(test_session_factory, monkeypatch):
    suffix = uuid4().hex[:10]
    merchant_id = f"merchant-ti-{suffix}"
    monkeypatch.setattr(settings, "demo_merchant_id", merchant_id)
    monkeypatch.setattr(settings, "demo_merchant_code", f"TI-{suffix}")
    with test_session_factory() as db:
        db.add(
            Merchant(
                id=merchant_id,
                name="Fixture Tax Merchant",
                slug=f"fixture-tax-{suffix}",
                merchant_code=f"TI-{suffix}",
                business_name="Fixture Tax Merchant",
                business_category="Retail Commerce",
                email=f"tax-{suffix}@finsight.local",
                currency="INR",
                timezone="Asia/Kolkata",
                status=MerchantStatus.ACTIVE,
            )
        )
        db.commit()
    yield merchant_id


@pytest.fixture()
def db(test_session_factory):
    with test_session_factory() as session:
        try:
            yield session
        finally:
            session.rollback()


def _suffix() -> str:
    return uuid4().hex[:8]


def _period(moment=None) -> str:
    local = (moment or utcnow()).astimezone(IST)
    return f"{local.year:04d}-{local.month:02d}"


def _tx(db, suffix: str, amount: int = 100_000, fee: int = 100, gst: int = 18) -> Transaction:
    moment = utcnow() - timedelta(hours=2)
    transaction = Transaction(
        id=f"tx-ti-{suffix}",
        merchant_id=settings.demo_merchant_id,
        payment_id=f"pay-ti-{suffix}",
        order_id=f"ord-ti-{suffix}",
        customer_reference=f"cust-ti-{suffix}",
        amount_paise=amount,
        currency="INR",
        payment_method=PaymentMethod.UPI,
        payment_status=PaymentStatus.CAPTURED,
        fee_paise=fee,
        gst_paise=gst,
        captured_at=moment,
        data_source=DataSource.SYNTHETIC,
        created_at=moment,
        updated_at=moment,
    )
    db.add(transaction)
    db.commit()
    db.refresh(transaction)
    return transaction


def _tax_record(
    db,
    transaction: Transaction,
    reference_type: TaxReferenceType,
    reference_id: str,
    *,
    suffix: str,
    taxable: int,
    cgst: int,
    sgst: int,
    igst: int = 0,
    tax_period: str | None = None,
) -> TaxRecord:
    record = TaxRecord(
        id=f"tax-ti-{suffix}",
        merchant_id=transaction.merchant_id,
        reference_type=reference_type,
        reference_id=reference_id,
        taxable_amount_paise=taxable,
        cgst_paise=cgst,
        sgst_paise=sgst,
        igst_paise=igst,
        total_tax_paise=cgst + sgst + igst,
        tax_period=tax_period or _period(transaction.captured_at),
        created_at=transaction.captured_at or utcnow(),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def _invoice(db, transaction: Transaction, suffix: str, tax_amount: int = 16_200) -> Invoice:
    subtotal = transaction.amount_paise
    invoice = Invoice(
        id=f"invoice-ti-{suffix}",
        merchant_id=transaction.merchant_id,
        invoice_number=f"INV-TI-{suffix}",
        customer_reference=transaction.customer_reference,
        customer_email="customer@example.test",
        gstin="27AAPFU0939F1ZV",
        subtotal_paise=subtotal,
        discount_paise=0,
        tax_amount_paise=tax_amount,
        total_amount_paise=subtotal + tax_amount,
        invoice_status=InvoiceStatus.PAID,
        issued_at=transaction.created_at,
        due_at=transaction.created_at + timedelta(days=7),
        paid_at=transaction.created_at + timedelta(minutes=5),
        data_source=DataSource.SYNTHETIC,
        created_at=transaction.created_at,
        updated_at=transaction.created_at,
    )
    db.add(invoice)
    db.commit()
    db.refresh(invoice)
    return invoice


def _allocation(
    db,
    transaction: Transaction,
    invoice: Invoice,
    suffix: str,
    amount: int,
    created_at=None,
) -> InvoiceAllocation:
    moment = created_at or transaction.created_at
    allocation = InvoiceAllocation(
        id=f"alloc-ti-{suffix}",
        merchant_id=transaction.merchant_id,
        invoice_id=invoice.id,
        transaction_id=transaction.id,
        amount_paise=amount,
        payment_reference=transaction.payment_id,
        payment_method=PaymentMethod.UPI.value,
        idempotency_key=f"alloc-ti-{suffix}",
        data_source=DataSource.SYNTHETIC,
        created_at=moment,
        updated_at=moment,
    )
    db.add(allocation)
    db.commit()
    db.refresh(allocation)
    return allocation


def _refund_row(db, transaction: Transaction, suffix: str, amount: int = 100) -> Refund:
    moment = transaction.created_at or utcnow()
    refund = Refund(
        id=f"refund-ti-{suffix}",
        merchant_id=transaction.merchant_id,
        transaction_id=transaction.id,
        refund_reference=f"RFND-TI-{suffix}",
        amount_paise=amount,
        refund_status=RefundStatus.PROCESSED,
        refund_reason="Recorded refund fixture",
        refund_type="partial",
        idempotency_key=f"refund-ti-idem-{suffix}",
        initiated_at=moment,
        processed_at=moment,
        status_updated_at=moment,
        data_source=DataSource.SYNTHETIC,
    )
    db.add(refund)
    db.commit()
    db.refresh(refund)
    return refund


def _refund_payload(transaction: Transaction, suffix: str, amount: int) -> dict[str, object]:
    moment = utcnow()
    return {
        "transaction_id": transaction.id,
        "refund_reference": f"RFND-TI-{suffix}",
        "amount_paise": amount,
        "refund_reason": "Customer requested cancellation",
        "refund_status": "pending",
        "initiated_at": moment.isoformat(),
        "processed_at": None,
        "data_source": "synthetic",
        "idempotency_key": f"idem-ti-{suffix}",
    }


def _default_tax_records(db, transaction: Transaction, suffix: str, invoice: Invoice | None = None):
    fee = _tax_record(
        db,
        transaction,
        TaxReferenceType.PAYMENT_PROCESSING_FEE,
        transaction.id,
        suffix=f"{suffix}-fee",
        taxable=transaction.fee_paise,
        cgst=9,
        sgst=9,
    )
    sale = _tax_record(
        db,
        transaction,
        TaxReferenceType.MERCHANT_SALE,
        transaction.id,
        suffix=f"{suffix}-sale",
        taxable=transaction.amount_paise,
        cgst=9_000,
        sgst=9_000,
    )
    invoice_tax = None
    if invoice is not None:
        invoice_tax = _tax_record(
            db,
            transaction,
            TaxReferenceType.INVOICE,
            invoice.id,
            suffix=f"{suffix}-invoice",
            taxable=invoice.subtotal_paise,
            cgst=invoice.tax_amount_paise // 2,
            sgst=invoice.tax_amount_paise - invoice.tax_amount_paise // 2,
        )
    return fee, sale, invoice_tax


def test_summary_components_and_periods(client, db, isolated_merchant):
    suffix = _suffix()
    transaction = _tx(db, suffix)
    invoice = _invoice(db, transaction, suffix)
    _default_tax_records(db, transaction, suffix, invoice)
    params = {"period": _period()}

    summary = client.get(f"{BASE_URL}/summary", params=params)
    assert summary.status_code == 200
    body = summary.json()
    metrics = body["metrics"]
    assert metrics["cgst_paise"] + metrics["sgst_paise"] + metrics["igst_paise"] == metrics["total_tax_paise"]
    assert metrics["record_count"] == 3
    assert body["kpis"]["total_tax_paise"] == 18 + 18_000 + 16_200
    assert "AI verification" in body["note"]

    breakdown = client.get(f"{BASE_URL}/breakdown", params=params).json()
    assert sum(item["total_tax_paise"] for item in breakdown["by_reference_type"]) == body["kpis"]["total_tax_paise"]
    assert 9_998 <= sum(item["share_bps"] for item in breakdown["by_reference_type"]) <= 10_002

    periods = client.get(f"{BASE_URL}/periods", params=params).json()
    assert periods["items"][0]["tax_period"] == _period()
    assert periods["items"][0]["total_tax_paise"] == body["kpis"]["total_tax_paise"]

    trends = client.get(f"{BASE_URL}/trends", params={**params, "granularity": "month"}).json()
    assert sum(point["total_tax_paise"] for point in trends["points"]) == body["kpis"]["total_tax_paise"]


def test_period_and_range_validation(client, isolated_merchant):
    invalid_period = client.get(f"{BASE_URL}/summary", params={"period": "2026-13"})
    assert invalid_period.status_code == 422
    assert invalid_period.json()["error"] == "validation_error"

    combined = client.get(f"{BASE_URL}/summary", params={"period": _period(), "range": "7d"})
    assert combined.status_code == 400
    assert combined.json()["error"] == "invalid_period_range"

    missing_end = client.get(f"{BASE_URL}/summary", params={"range": "custom", "start_date": "2026-11-01"})
    assert missing_end.status_code == 400
    assert missing_end.json()["error"] == "invalid_range"

    invalid_amounts = client.get(f"{BASE_URL}/explorer", params={"min_amount_paise": 100, "max_amount_paise": 10})
    assert invalid_amounts.status_code == 422
    assert invalid_amounts.json()["error"] == "validation_error"

    invalid_sort = client.get(f"{BASE_URL}/explorer", params={"sort_by": "unknown"})
    assert invalid_sort.status_code == 422


def test_reconciliation_status_and_filters(client, db, isolated_merchant):
    suffix = _suffix()
    transaction = _tx(db, suffix)
    _tax_record(
        db,
        transaction,
        TaxReferenceType.PAYMENT_PROCESSING_FEE,
        transaction.id,
        suffix=f"{suffix}-fee",
        taxable=transaction.fee_paise,
        cgst=99,
        sgst=99,
        tax_period=_period(),
    )
    params = {"period": _period()}
    body = client.get(f"{BASE_URL}/reconciliation", params=params).json()
    fee_row = next(row for row in body["rows"] if row["reference_type"] == "payment_processing_fee")
    assert fee_row["record_count"] == 1
    assert fee_row["declared_tax_paise"] == 198
    assert fee_row["transaction_gst_paise"] == 18
    assert fee_row["difference_paise"] == 180
    assert fee_row["status"] == "variance"
    assert body["overall_status"] in {"variance", "missing"}

    filtered = client.get(f"{BASE_URL}/reconciliation", params={**params, "reference_type": "payment_processing_fee"}).json()
    assert [row["reference_type"] for row in filtered["rows"]] == ["payment_processing_fee"]


def test_explorer_filters_and_export_sanitization(client, db, isolated_merchant):
    suffix = _suffix()
    transaction = _tx(db, suffix)
    record = _tax_record(
        db,
        transaction,
        TaxReferenceType.MERCHANT_SALE,
        f"=SUM(1+1)-{suffix}",
        suffix=suffix,
        taxable=transaction.amount_paise,
        cgst=9_000,
        sgst=9_000,
    )
    params = {"period": _period(), "reference_type": "merchant_sale", "search": "=SUM", "min_amount_paise": 18_000}

    explorer = client.get(f"{BASE_URL}/explorer", params=params)
    assert explorer.status_code == 200
    body = explorer.json()
    assert body["total"] == 1
    assert body["items"][0]["id"] == record.id
    assert body["items"][0]["adjusted_tax_paise"] == 18_000

    exported = client.get(f"{BASE_URL}/export", params=params)
    assert exported.status_code == 200
    assert exported.headers["content-type"].startswith("text/csv")
    rows = list(csv.reader(io.StringIO(exported.text)))
    assert rows[0][0] == "id"
    assert any(row[3] == "'=SUM(1+1)-" + suffix for row in rows[1:])


def test_anomaly_detection_and_filing_checklist(client, db, isolated_merchant):
    suffix = _suffix()
    transaction = _tx(db, suffix)
    _tax_record(
        db,
        transaction,
        TaxReferenceType.MERCHANT_SALE,
        transaction.id,
        suffix=suffix,
        taxable=transaction.amount_paise,
        cgst=1,
        sgst=1,
        tax_period="2020-01",
    )
    local_now = utcnow().astimezone(IST)
    params = {
        "range": "custom",
        "start_date": (local_now - timedelta(days=1)).date().isoformat(),
        "end_date": (local_now + timedelta(days=1)).date().isoformat(),
    }

    anomalies = client.get(f"{BASE_URL}/anomalies", params=params).json()
    types = {(item["anomaly_type"], item["reference_id"]) for item in anomalies["items"]}
    assert ("gst_variance", transaction.id) in types
    assert ("tax_period_inconsistent", transaction.id) in types
    assert ("missing_tax_record", transaction.id) in types
    assert all(item["source"] == "deterministic_rule" for item in anomalies["items"])
    assert "No AI verification" in anomalies["note"]

    checklist = client.get(f"{BASE_URL}/filing-checklist", params=params).json()
    assert checklist["period"] is None
    keys = {item["key"] for item in checklist["items"]}
    assert {"tax_records_present", "reconciliation", "anomaly_review", "filing_submission"} <= keys
    assert next(item for item in checklist["items"] if item["key"] == "filing_submission")["status"] == "unavailable"
    assert "not a GST filing product" in checklist["note"]


def test_detail_evidence_linked_source_timeline_and_adjustments(client, db, isolated_merchant):
    suffix = _suffix()
    transaction = _tx(db, suffix)
    invoice = _invoice(db, transaction, suffix)
    fee, sale, invoice_tax = _default_tax_records(db, transaction, suffix, invoice)
    refund = _refund_row(db, transaction, suffix)
    adjustment = TaxAdjustment(
        id=f"tax-adj-ti-{suffix}",
        merchant_id=transaction.merchant_id,
        transaction_id=transaction.id,
        refund_id=refund.id,
        tax_record_id=fee.id,
        allocation_sequence=1,
        adjustment_type="refund_processing_fee",
        taxable_amount_paise=-100,
        cgst_paise=-9,
        sgst_paise=-9,
        igst_paise=0,
        total_tax_paise=-18,
        tax_period=fee.tax_period,
        reason="Recorded tax adjustment fixture",
        data_source=DataSource.SYNTHETIC,
    )
    db.add(adjustment)
    db.commit()
    db.add(
        FinancialEvent(
            event_id=f"event-ti-{suffix}",
            event_type="payment.captured",
            merchant_id=transaction.merchant_id,
            entity_id=transaction.id,
            occurred_at=utcnow(),
            payload={"payment_id": transaction.payment_id},
            sequence_number=999_000 + int(uuid4().int % 1000),
            schema_version="1.0",
        )
    )
    db.commit()

    detail = client.get(f"{BASE_URL}/records/{fee.id}/detail")
    assert detail.status_code == 200
    body = detail.json()
    assert body["id"] == fee.id
    assert body["linked_source"]["source_kind"] == "transaction"
    assert body["linked_source"]["display_reference"] == transaction.payment_id
    assert body["adjustment_count"] == 1

    evidence = client.get(f"{BASE_URL}/records/{fee.id}/evidence").json()
    types = {item["type"] for item in evidence}
    assert {"tax_record", "transaction", "tax_adjustment", "financial_event"} <= types
    assert all(item["recorded"] is True for item in evidence)

    linked = client.get(f"{BASE_URL}/records/{invoice_tax.id}/linked-source").json()
    assert linked["source_kind"] == "invoice"
    assert linked["display_reference"] == invoice.invoice_number

    timeline = client.get(f"{BASE_URL}/records/{fee.id}/timeline").json()
    assert timeline["record_id"] == fee.id
    assert any(item["event_type"] == "payment.captured" for item in timeline["items"])

    adjustments = client.get(f"{BASE_URL}/records/{fee.id}/adjustments").json()
    assert adjustments["total"] == 1
    assert adjustments["signed_total_paise"] == -18
    assert adjustments["items"][0]["allocation_sequence"] == 1

    sale_detail = client.get(f"{BASE_URL}/records/{sale.id}/detail").json()
    assert sale_detail["adjustment_count"] == 0


def test_processed_refund_tax_adjustments_do_not_double_count_allocations(client, db, isolated_merchant):
    suffix = _suffix()
    transaction = _tx(db, suffix, amount=90_000)
    invoice = _invoice(db, transaction, suffix, tax_amount=16_200)
    first = _allocation(db, transaction, invoice, f"{suffix}-a", 40_000)
    second = _allocation(
        db,
        transaction,
        invoice,
        f"{suffix}-b",
        50_000,
        created_at=transaction.created_at + timedelta(seconds=1),
    )
    fee_record, sale_record, invoice_record = _default_tax_records(db, transaction, suffix, invoice)

    created = client.post("/api/v1/refunds", json=_refund_payload(transaction, suffix, 30_000))
    assert created.status_code == 201
    refund_id = created.json()["id"]
    processed = client.post(f"/api/v1/refunds/{refund_id}/process")
    assert processed.status_code == 200
    assert client.post(f"/api/v1/refunds/{refund_id}/process").status_code == 409

    rows = list(
        db.scalars(
            select(TaxAdjustment).where(
                TaxAdjustment.merchant_id == isolated_merchant,
                TaxAdjustment.refund_id == refund_id,
            )
        ).all()
    )
    invoice_rows = [row for row in rows if row.tax_record_id == invoice_record.id]
    sale_rows = [row for row in rows if row.tax_record_id == sale_record.id]
    fee_rows = [row for row in rows if row.tax_record_id == fee_record.id]
    assert first.amount_paise + second.amount_paise == transaction.amount_paise
    assert len(invoice_rows) == 1
    assert invoice_rows[0].allocation_sequence == 1
    assert sum(row.taxable_amount_paise for row in invoice_rows) == -30_000
    assert sum(row.taxable_amount_paise for row in invoice_rows) != -60_000
    assert not sale_rows
    assert len(fee_rows) == 1
    assert fee_rows[0].allocation_sequence == 1
    for row in rows:
        assert row.cgst_paise + row.sgst_paise + row.igst_paise == row.total_tax_paise
        assert row.total_tax_paise < 0

    impact = client.get(f"/api/v1/refunds/{refund_id}/financial-impact").json()
    assert impact["tax_adjustment_available"] is True
    assert impact["tax_adjustment_paise"] == sum(row.total_tax_paise for row in rows)
    evidence = client.get(f"/api/v1/refunds/{refund_id}/evidence").json()
    assert any(item["type"] == "tax_adjustment" for item in evidence)

    adjustments = client.get(f"{BASE_URL}/records/{invoice_record.id}/adjustments").json()
    assert adjustments["total"] == 1
    assert adjustments["signed_total_paise"] == invoice_rows[0].total_tax_paise


def test_refund_tax_adjustment_falls_back_when_invoice_tax_record_is_missing(client, db, isolated_merchant):
    suffix = _suffix()
    transaction = _tx(db, suffix, amount=100_000)
    invoice = _invoice(db, transaction, suffix, tax_amount=16_200)
    _allocation(db, transaction, invoice, f"{suffix}-a", 30_000)
    _allocation(
        db,
        transaction,
        invoice,
        f"{suffix}-b",
        40_000,
        created_at=transaction.created_at + timedelta(seconds=1),
    )
    fee_record, sale_record, _ = _default_tax_records(db, transaction, suffix)

    created = client.post("/api/v1/refunds", json=_refund_payload(transaction, suffix, 50_000))
    assert created.status_code == 201
    refund_id = created.json()["id"]
    assert client.post(f"/api/v1/refunds/{refund_id}/process").status_code == 200

    rows = list(
        db.scalars(
            select(TaxAdjustment).where(
                TaxAdjustment.merchant_id == isolated_merchant,
                TaxAdjustment.refund_id == refund_id,
            )
        ).all()
    )
    sale_rows = [row for row in rows if row.tax_record_id == sale_record.id]
    fee_rows = [row for row in rows if row.tax_record_id == fee_record.id]
    assert len(sale_rows) == 1
    assert sale_rows[0].taxable_amount_paise == -50_000
    assert len(fee_rows) == 1
    assert sum(row.taxable_amount_paise for row in sale_rows) == -50_000
