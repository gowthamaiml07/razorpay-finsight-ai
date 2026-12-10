import csv
import io
from datetime import date, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from app.core.config import settings
from app.core.enums import (
    DataSource,
    InvoiceStatus,
    MerchantStatus,
    PaymentMethod,
    PaymentStatus,
    RefundStatus,
    SettlementStatus,
    TaxReferenceType,
)
from app.models import (
    Invoice,
    InvoiceCreditAdjustment,
    InvoiceItem,
    Merchant,
    Refund,
    Settlement,
    SettlementItem,
    TaxAdjustment,
    TaxRecord,
    Transaction,
)
from app.services.financial import utcnow

BASE_URL = "/api/v1/tax/intelligence"


@pytest.fixture()
def isolated_merchant(test_session_factory, monkeypatch):
    suffix = uuid4().hex[:10]
    merchant_id = f"merchant-tc-{suffix}"
    monkeypatch.setattr(settings, "demo_merchant_id", merchant_id)
    monkeypatch.setattr(settings, "demo_merchant_code", f"TC-{suffix}")
    with test_session_factory() as db:
        db.add(
            Merchant(
                id=merchant_id,
                name="Fixture Tax Compliance Merchant",
                slug=f"fixture-tax-compliance-{suffix}",
                merchant_code=f"TC-{suffix}",
                business_name="Fixture Tax Compliance Merchant",
                business_category="Retail Commerce",
                email=f"tc-{suffix}@finsight.local",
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


def _tx(db, *, suffix: str, amount: int = 10000, fee: int = 200, gst: int = 36, method: PaymentMethod = PaymentMethod.UPI, captured_at=None):
    moment = captured_at or utcnow()
    row = Transaction(
        id=f"tx-tc-{suffix}",
        merchant_id=settings.demo_merchant_id,
        payment_id=f"pay-tc-{suffix}",
        order_id=f"ord-tc-{suffix}",
        customer_reference=f"cust-tc-{suffix}",
        amount_paise=amount,
        currency="INR",
        payment_method=method,
        payment_status=PaymentStatus.CAPTURED,
        fee_paise=fee,
        gst_paise=gst,
        captured_at=moment,
        data_source=DataSource.SYNTHETIC,
        created_at=moment,
        updated_at=moment,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _tax(db, *, suffix: str, ref_type: TaxReferenceType, ref_id: str, taxable: int, cgst: int, sgst: int, igst: int = 0, period: str, created_at=None):
    moment = created_at or utcnow()
    row = TaxRecord(
        id=f"tax-tc-{suffix}",
        merchant_id=settings.demo_merchant_id,
        reference_type=ref_type,
        reference_id=ref_id,
        taxable_amount_paise=taxable,
        cgst_paise=cgst,
        sgst_paise=sgst,
        igst_paise=igst,
        total_tax_paise=cgst + sgst + igst,
        tax_period=period,
        created_at=moment,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _invoice(db, *, suffix: str, status: InvoiceStatus, subtotal: int = 10000, discount: int = 0, tax: int = 1800, issued_at=None):
    moment = issued_at or utcnow()
    row = Invoice(
        id=f"inv-tc-{suffix}",
        merchant_id=settings.demo_merchant_id,
        invoice_number=f"INV-TC-{suffix}",
        customer_reference=f"cust-tc-{suffix}",
        customer_email=f"{suffix}@example.test",
        gstin="27AAPFU0939F1ZV",
        subtotal_paise=subtotal,
        discount_paise=discount,
        tax_amount_paise=tax,
        total_amount_paise=subtotal - discount + tax,
        invoice_status=status,
        issued_at=moment,
        due_at=moment + timedelta(days=7),
        paid_at=moment if status == InvoiceStatus.PAID else None,
        data_source=DataSource.SYNTHETIC,
        created_at=moment,
        updated_at=moment,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _invoice_item(db, *, suffix: str, invoice: Invoice, tax_rate_bps: int, taxable: int, tax: int):
    row = InvoiceItem(
        id=f"invitem-tc-{suffix}",
        merchant_id=settings.demo_merchant_id,
        invoice_id=invoice.id,
        description="Item",
        quantity=1,
        unit_price_paise=taxable,
        discount_paise=0,
        tax_rate_bps=tax_rate_bps,
        tax_amount_paise=tax,
        total_amount_paise=taxable + tax,
    )
    db.add(row)
    db.commit()
    return row


def _settlement(db, *, suffix: str, settlement_date, gross=10000, fee=200, gst=36, refund=0, expected=9764, actual=9764):
    row = Settlement(
        id=f"set-tc-{suffix}",
        merchant_id=settings.demo_merchant_id,
        settlement_reference=f"SET-TC-{suffix}",
        gross_amount_paise=gross,
        refund_amount_paise=refund,
        fee_amount_paise=fee,
        gst_amount_paise=gst,
        adjustment_amount_paise=0,
        expected_payout_paise=expected,
        actual_payout_paise=actual,
        settlement_status=SettlementStatus.COMPLETED,
        utr_reference=f"UTR-{suffix}",
        settlement_date=settlement_date,
        data_source=DataSource.SYNTHETIC,
        created_at=settlement_date,
        updated_at=settlement_date,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _refund(db, *, suffix: str, tx: Transaction, amount: int, processed_at):
    row = Refund(
        id=f"rfnd-tc-{suffix}",
        merchant_id=settings.demo_merchant_id,
        transaction_id=tx.id,
        refund_reference=f"RFND-TC-{suffix}",
        amount_paise=amount,
        refund_status=RefundStatus.PROCESSED,
        refund_reason="Customer request",
        refund_type="partial",
        idempotency_key=f"idem-tc-{suffix}",
        initiated_at=processed_at - timedelta(minutes=5),
        processed_at=processed_at,
        status_updated_at=processed_at,
        data_source=DataSource.SYNTHETIC,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def test_fy_resolution_and_quarter_mapping(client, isolated_merchant):
    fy = client.get(f"{BASE_URL}/financial-years")
    assert fy.status_code == 200
    body = fy.json()
    assert body["data_mode"] == "synthetic"
    assert any(item["key"].endswith("-27") or item["key"] for item in body["items"])

    q1 = client.get(f"{BASE_URL}/processing-fees", params={"financial_year": "2026-27", "quarter": "Q1"})
    assert q1.status_code == 200
    cohort = q1.json()["cohort"]
    assert cohort["financial_year"] == "2026-27"
    assert cohort["quarter"] == "Q1"
    from datetime import datetime, timezone
    assert datetime.fromisoformat(cohort["start_inclusive"].replace("Z","+00:00")).astimezone(timezone.utc).isoformat().startswith("2026-03-31T18:30:00")
    assert datetime.fromisoformat(cohort["end_exclusive"].replace("Z","+00:00")).astimezone(timezone.utc).isoformat().startswith("2026-06-30T18:30:00")


def test_invalid_combinations(client, isolated_merchant):
    assert client.get(f"{BASE_URL}/processing-fees", params={"quarter": "Q1"}).status_code == 400
    assert client.get(f"{BASE_URL}/processing-fees", params={"financial_year": "2026-27", "range": "7d"}).status_code == 400
    assert client.get(f"{BASE_URL}/processing-fees", params={"financial_year": "2026-27", "period": "2025-03"}).status_code == 400
    assert client.get(f"{BASE_URL}/processing-fees", params={"range": "custom", "start_date": "2026-01-01"}).status_code == 400


def test_processing_fee_aggregation(client, db, isolated_merchant):
    tx = _tx(db, suffix="pf1", amount=10000, fee=200, gst=36, method=PaymentMethod.UPI)
    st = _settlement(db, suffix="pf1", settlement_date=tx.captured_at)
    db.add(SettlementItem(id="sit-tc-pf1", merchant_id=settings.demo_merchant_id, settlement_id=st.id, transaction_id=tx.id, amount_paise=10000, fee_paise=200, gst_paise=36, refund_paise=0, net_amount_paise=9764))
    db.commit()
    period = tx.captured_at.strftime("%Y-%m")
    _tax(db, suffix="pf1", ref_type=TaxReferenceType.PAYMENT_PROCESSING_FEE, ref_id=tx.id, taxable=200, cgst=18, sgst=18, period=period, created_at=tx.captured_at)
    res = client.get(f"{BASE_URL}/processing-fees", params={"period": period})

    assert res.status_code == 200
    body = res.json()
    assert body["metrics"]["record_count"] == 1
    assert body["metrics"]["fee_paise"] == 200
    assert body["metrics"]["gst_paise"] == 36
    assert body["metrics"]["combined_paise"] == 236


def test_invoice_status_exclusion(client, db, isolated_merchant):
    issued = _invoice(db, suffix="i1", status=InvoiceStatus.SENT, tax=1800)
    _invoice(db, suffix="i2", status=InvoiceStatus.DRAFT, tax=500)
    _invoice_item(db, suffix="ii1", invoice=issued, tax_rate_bps=1800, taxable=10000, tax=1800)
    res = client.get(f"{BASE_URL}/invoice-gst", params={"range": "365d"})
    assert res.status_code == 200
    body = res.json()
    assert body["metrics"]["eligible_invoice_count"] == 1
    assert body["metrics"]["excluded_invoice_count"] >= 1
    assert all(item["invoice_status"] in {"sent", "paid", "overdue"} for item in body["items"])


def test_component_and_rate_buckets(client, db, isolated_merchant):
    tx = _tx(db, suffix="cr1")
    _tax(db, suffix="cr1", ref_type=TaxReferenceType.MERCHANT_SALE, ref_id=tx.id, taxable=10000, cgst=900, sgst=900, period="2026-11", created_at=tx.captured_at)
    inv = _invoice(db, suffix="cr1", status=InvoiceStatus.PAID, tax=1800)
    _invoice_item(db, suffix="cr1a", invoice=inv, tax_rate_bps=1800, taxable=10000, tax=1800)
    _invoice_item(db, suffix="cr1b", invoice=inv, tax_rate_bps=0, taxable=5000, tax=0)
    comp = client.get(f"{BASE_URL}/gst-components", params={"period": "2026-11"})
    assert comp.status_code == 200
    assert comp.json()["metrics"]["total_tax_paise"] >= 1800
    rates = client.get(f"{BASE_URL}/gst-rates", params={"range": "365d"})
    assert rates.status_code == 200
    labels = {item["label"] for item in rates.json()["items"]}
    assert "0%" in labels


def test_settlement_no_double_count_and_refund_adjustments(client, db, isolated_merchant):
    tx = _tx(db, suffix="s1", amount=10000, fee=200, gst=36)
    st = _settlement(db, suffix="s1", settlement_date=tx.captured_at, gst=36)
    db.add(SettlementItem(id="sit-tc-s1", merchant_id=settings.demo_merchant_id, settlement_id=st.id, transaction_id=tx.id, amount_paise=10000, fee_paise=200, gst_paise=36, refund_paise=0, net_amount_paise=9764))
    db.commit()
    res = client.get(f"{BASE_URL}/settlement-deductions", params={"range": "365d"})
    assert res.status_code == 200
    item = next(i for i in res.json()["items"] if i["settlement_id"] == st.id)
    assert item["gst_paise"] == 36
    assert item["declared_item_gst_paise"] == 36
    assert item["unallocated_gst_paise"] == 0

    fee_tax = _tax(db, suffix="rfee1", ref_type=TaxReferenceType.PAYMENT_PROCESSING_FEE, ref_id=tx.id, taxable=200, cgst=18, sgst=18, period="2026-11", created_at=tx.captured_at)
    refund = _refund(db, suffix="r1", tx=tx, amount=1000, processed_at=tx.captured_at)
    db.add(TaxAdjustment(id="tadj-tc-r1", merchant_id=settings.demo_merchant_id, transaction_id=tx.id, refund_id=refund.id, tax_record_id=fee_tax.id, allocation_sequence=1, adjustment_type="refund_processing_fee", taxable_amount_paise=-20, cgst_paise=-2, sgst_paise=-2, igst_paise=0, total_tax_paise=-4, tax_period="2026-11", reason="test", data_source=DataSource.SYNTHETIC, created_at=refund.processed_at))
    db.commit()
    ref = client.get(f"{BASE_URL}/refund-adjustments", params={"range": "365d"})
    assert ref.status_code == 200
    row = next(i for i in ref.json()["items"] if i["refund_id"] == refund.id)
    assert row["signed_total_paise"] == -4
    assert row["adjustment_count"] == 1


def test_credit_adjustments_read_only(client, db, isolated_merchant):
    inv = _invoice(db, suffix="ca1", status=InvoiceStatus.SENT)
    db.add(InvoiceCreditAdjustment(id="ica-tc-1", merchant_id=settings.demo_merchant_id, invoice_id=inv.id, amount_paise=500, reason="Goodwill", data_source=DataSource.SYNTHETIC))
    db.commit()
    res = client.get(f"{BASE_URL}/credit-adjustments", params={"range": "365d"})
    assert res.status_code == 200
    body = res.json()
    assert body["metrics"]["adjustment_count"] >= 1
    assert body["metrics"]["tax_effect_inferred"] is False


def test_reconciliation_v2_and_data_quality_statuses(client, db, isolated_merchant):
    tx = _tx(db, suffix="dq1", amount=10000, fee=200, gst=36)
    _tax(db, suffix="dq1", ref_type=TaxReferenceType.PAYMENT_PROCESSING_FEE, ref_id=tx.id, taxable=200, cgst=18, sgst=18, period="2026-11", created_at=tx.captured_at)
    recon = client.get(f"{BASE_URL}/reconciliation-v2", params={"period": "2026-11"})
    assert recon.status_code == 200
    statuses = {item["status"] for item in recon.json()["items"]}
    assert statuses.issubset({"matched", "difference_detected", "missing_evidence", "not_applicable", "requires_review"})
    dq = client.get(f"{BASE_URL}/data-quality", params={"range": "365d"})
    assert dq.status_code == 200
    dq_statuses = {item["status"] for item in dq.json()["items"]}
    assert "informational" in dq_statuses
    assert "readiness_bps" in dq.json()["metrics"]


def test_evidence_pagination_and_review_crud(client, db, isolated_merchant):
    tx = _tx(db, suffix="ev1")
    _tax(db, suffix="ev1", ref_type=TaxReferenceType.MERCHANT_SALE, ref_id=tx.id, taxable=10000, cgst=900, sgst=900, period="2026-11", created_at=tx.captured_at)
    ev = client.get(f"{BASE_URL}/evidence", params={"range": "365d", "page": 1, "page_size": 5})
    assert ev.status_code == 200
    assert ev.json()["metrics"]["page"] == 1
    assert ev.json()["metrics"]["page_size"] == 5

    note = client.put(f"{BASE_URL}/review-note", json={"financial_year": "2026-27", "tax_period": "2026-11", "status": "under_review", "note": "Check"})
    assert note.status_code == 200
    assert note.json()["status"] == "under_review"
    got = client.get(f"{BASE_URL}/review-note", params={"financial_year": "2026-27", "tax_period": "2026-11"})
    assert got.status_code == 200
    assert got.json()["note"] == "Check"

    rem = client.post(f"{BASE_URL}/review-reminders", json={"title": "File review", "financial_year": "2026-27", "tax_period": "2026-11", "due_date": "2026-12-15", "completed": False})
    assert rem.status_code == 200
    rid = rem.json()["id"]
    patched = client.patch(f"{BASE_URL}/review-reminders/{rid}", json={"completed": True})
    assert patched.status_code == 200
    assert patched.json()["completed"] is True
    listed = client.get(f"{BASE_URL}/review-reminders", params={"financial_year": "2026-27"})
    assert listed.status_code == 200
    assert any(item["id"] == rid for item in listed.json())


def test_export_csv_and_pdf(client, db, isolated_merchant):
    tx = _tx(db, suffix="ex1")
    _tax(db, suffix="ex1", ref_type=TaxReferenceType.PAYMENT_PROCESSING_FEE, ref_id=tx.id, taxable=200, cgst=18, sgst=18, period="2026-11", created_at=tx.captured_at)
    csv_res = client.get(f"{BASE_URL}/reports/export", params={"report": "processing_fees", "format": "csv", "period": "2026-11"})
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    rows = list(csv.reader(io.StringIO(csv_res.text)))
    assert len(rows) >= 1
    pdf_res = client.get(f"{BASE_URL}/reports/export", params={"report": "period_summary", "format": "pdf", "period": "2026-11"})
    assert pdf_res.status_code == 200
    assert "application/pdf" in pdf_res.headers["content-type"]
    assert pdf_res.content.startswith(b"%PDF")

