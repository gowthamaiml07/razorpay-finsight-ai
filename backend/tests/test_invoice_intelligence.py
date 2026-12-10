import csv
import io
from collections.abc import Generator
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.core.enums import InvoiceStatus, PaymentStatus
from app.services.invoice_intelligence import _date_end
from app.models import (
    EventOutbox,
    EventPublication,
    FinancialEvent,
    Invoice,
    InvoiceAllocation,
    Transaction,
)

INVOICE_URL = "/api/v1/invoices"


@pytest.fixture(autouse=True)
def _cleanup_invoice_rows(test_session_factory) -> Generator[None, None, None]:
    with test_session_factory() as db:
        invoice_ids = set(db.scalars(select(Invoice.id)).all())
        transaction_ids = set(db.scalars(select(Transaction.id)).all())
        event_ids = set(db.scalars(select(FinancialEvent.event_id)).all())
        outbox_ids = set(db.scalars(select(EventOutbox.id)).all())

    yield

    with test_session_factory() as db:
        new_invoice_ids = set(db.scalars(select(Invoice.id)).all()) - invoice_ids
        new_transaction_ids = set(db.scalars(select(Transaction.id)).all()) - transaction_ids
        new_event_ids = set(db.scalars(select(FinancialEvent.event_id)).all()) - event_ids
        new_outbox_ids = set(db.scalars(select(EventOutbox.id)).all()) - outbox_ids

        if new_event_ids:
            db.execute(delete(EventPublication).where(EventPublication.event_id.in_(new_event_ids)))
            db.execute(delete(EventOutbox).where(EventOutbox.event_id.in_(new_event_ids)))
            db.execute(delete(FinancialEvent).where(FinancialEvent.event_id.in_(new_event_ids)))
        if new_outbox_ids:
            db.execute(delete(EventOutbox).where(EventOutbox.id.in_(new_outbox_ids)))
        if new_invoice_ids:
            for invoice in db.scalars(select(Invoice).where(Invoice.id.in_(new_invoice_ids))).all():
                db.delete(invoice)
        if new_transaction_ids:
            for transaction in db.scalars(
                select(Transaction).where(Transaction.id.in_(new_transaction_ids))
            ).all():
                db.delete(transaction)
        db.commit()


def _uid() -> str:
    return uuid4().hex[:8]


def _moment(days: int = 0) -> datetime:
    return datetime.now(timezone.utc) + timedelta(days=days)


def test_date_end_handles_month_and_year_rollover() -> None:
    assert _date_end(date(2026, 11, 30)) == datetime(2026, 11, 30, 18, 30, tzinfo=timezone.utc)
    assert _date_end(date(2026, 12, 31)) == datetime(2026, 12, 31, 18, 30, tzinfo=timezone.utc)


def _invoice_payload(
    *,
    suffix: str,
    unit_price_paise: int = 10_000,
    quantity: int = 2,
    tax_rate_bps: int = 1_800,
    issued_days: int = -1,
    due_days: int = 7,
    status: str = "draft",
    customer_reference: str | None = None,
) -> dict:
    return {
        "invoice_number": f"INV-PHASE10-{suffix}",
        "customer_reference": customer_reference or f"Customer {suffix}",
        "customer_email": f"{suffix}@example.test",
        "currency": "INR",
        "issued_at": _moment(issued_days).isoformat(),
        "due_at": _moment(due_days).isoformat(),
        "invoice_status": status,
        "items": [
            {
                "description": f"Service {suffix}",
                "quantity": quantity,
                "unit_price_paise": unit_price_paise,
                "discount_paise": 500,
                "tax_rate_bps": tax_rate_bps,
            }
        ],
    }


def _custom_params() -> dict[str, str]:
    return {
        "range": "custom",
        "start_date": _moment(-30).date().isoformat(),
        "end_date": _moment(2).date().isoformat(),
    }


def _create(client: TestClient, payload: dict) -> dict:
    response = client.post(INVOICE_URL, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def test_invoice_summary_explorer_and_derived_statuses(client: TestClient) -> None:
    corpus = f"Audit {_uid()}"
    issued = _create(client, _invoice_payload(suffix=f"i{_uid()}", customer_reference=corpus))
    issued_id = issued["invoice"]["id"]
    issued_response = client.post(f"{INVOICE_URL}/{issued_id}/issue")
    assert issued_response.status_code == 200, issued_response.text
    assert issued_response.json()["invoice"]["invoice_status"] == "issued"

    overdue = _create(
        client,
        _invoice_payload(
            suffix=f"o{_uid()}",
            unit_price_paise=5_000,
            quantity=1,
            tax_rate_bps=0,
            issued_days=-10,
            due_days=-2,
            status="sent",
            customer_reference=f"{corpus} overdue",
        ),
    )
    assert overdue["invoice"]["total_amount_paise"] == 4_500
    assert overdue["invoice"]["invoice_status"] == "overdue"

    params = {**_custom_params(), "search": corpus}
    explorer = client.get(f"{INVOICE_URL}/explorer", params=params)
    assert explorer.status_code == 200, explorer.text
    rows = {row["invoice_number"]: row for row in explorer.json()["items"]}
    issued_row = rows[issued["invoice"]["invoice_number"]]
    overdue_row = rows[overdue["invoice"]["invoice_number"]]
    assert issued_row["total_amount_paise"] == 23_010
    assert issued_row["tax_amount_paise"] == 3_510
    assert issued_row["outstanding_paise"] == 23_010
    assert issued_row["days_overdue"] == 0
    assert overdue_row["invoice_status"] == "overdue"
    assert overdue_row["overdue_paise"] == 4_500
    assert overdue_row["days_overdue"] >= 2

    summary = client.get(f"{INVOICE_URL}/summary", params=params)
    assert summary.status_code == 200, summary.text
    payload = summary.json()
    assert payload["kpis"]["billed_paise"]["value"] == 27_510
    assert payload["kpis"]["outstanding_paise"]["value"] == 27_510
    assert payload["kpis"]["overdue_paise"]["value"] == 4_500
    assert payload["metrics"]["overdue_invoices"]["value"] == 1
    statuses = {item["key"]: item for item in payload["status_breakdown"]}
    assert statuses["issued"]["count"] == 1
    assert statuses["overdue"]["count"] == 1

    aging = client.get(f"{INVOICE_URL}/aging", params=params)
    assert aging.status_code == 200, aging.text
    assert aging.json()["total_outstanding_paise"] == 27_510
    assert aging.json()["total_overdue_paise"] == 4_500

    trends = client.get(f"{INVOICE_URL}/trends", params={**params, "granularity": "day"})
    assert trends.status_code == 200, trends.text
    assert sum(point["invoice_count"] for point in trends.json()["points"]) == 2

    customers = client.get(f"{INVOICE_URL}/customers", params=params)
    assert customers.status_code == 200, customers.text
    assert customers.json()["total"] == 2


def test_invoice_payment_simulation_is_authoritative_and_emits_events(
    client: TestClient,
    test_session_factory,
) -> None:
    created = _create(client, _invoice_payload(suffix=f"p{_uid()}"))
    invoice_id = created["invoice"]["id"]
    issued = client.post(f"{INVOICE_URL}/{invoice_id}/issue")
    assert issued.status_code == 200, issued.text

    patched = client.patch(
        f"{INVOICE_URL}/{invoice_id}",
        json={"notes": "Payment simulation test", "items": []},
    )
    assert patched.status_code == 422, patched.text

    patched = client.patch(f"{INVOICE_URL}/{invoice_id}", json={"notes": "Payment simulation test"})
    assert patched.status_code == 200, patched.text
    assert patched.json()["invoice"]["notes"] == "Payment simulation test"

    partial = client.post(
        f"{INVOICE_URL}/{invoice_id}/simulate-payment",
        json={"amount_paise": 5_000, "payment_method": "UPI", "payment_reference": "sim-partial"},
    )
    assert partial.status_code == 200, partial.text
    assert partial.json()["amount_paise"] == 5_000
    assert partial.json()["outstanding_paise"] == 18_010
    assert partial.json()["invoice"]["invoice_status"] == "issued"

    final = client.post(
        f"{INVOICE_URL}/{invoice_id}/simulate-payment",
        json={"amount_paise": 18_010, "payment_method": "UPI"},
    )
    assert final.status_code == 200, final.text
    assert final.json()["outstanding_paise"] == 0
    assert final.json()["invoice"]["invoice_status"] == "paid"
    assert final.json()["invoice"]["paid_at"] is not None

    payments = client.get(f"{INVOICE_URL}/{invoice_id}/payments")
    assert payments.status_code == 200, payments.text
    payment_payload = payments.json()
    assert payment_payload["collected_paise"] == 23_010
    assert payment_payload["credited_paise"] == 0
    assert payment_payload["total"] == 2
    assert all(item["payment_status"] == "Captured" for item in payment_payload["items"])

    timeline = client.get(f"{INVOICE_URL}/{invoice_id}/timeline")
    assert timeline.status_code == 200, timeline.text
    event_types = {item["event_type"] for item in timeline.json()}
    assert {
        "invoice.created",
        "invoice.issued",
        "invoice.payment_allocated",
        "invoice.paid",
    } <= event_types

    evidence = client.get(f"{INVOICE_URL}/{invoice_id}/evidence")
    assert evidence.status_code == 200, evidence.text
    evidence_types = {item["type"] for item in evidence.json()}
    assert {"invoice", "invoice_item", "invoice_allocation", "financial_event"} <= evidence_types

    detail = client.get(f"{INVOICE_URL}/{invoice_id}/detail")
    assert detail.status_code == 200, detail.text
    assert detail.json()["line_items"][0]["net_amount_paise"] == 19_500

    pdf = client.get(f"{INVOICE_URL}/{invoice_id}/pdf")
    assert pdf.status_code == 200, pdf.text
    assert pdf.content.startswith(b"%PDF")
    assert "application/pdf" in pdf.headers["content-type"]

    with test_session_factory() as db:
        allocations = list(
            db.scalars(
                select(InvoiceAllocation).where(
                    InvoiceAllocation.merchant_id == "merchant_finsight_demo",
                    InvoiceAllocation.invoice_id == invoice_id,
                )
            ).all()
        )
        assert sum(item.amount_paise for item in allocations) == 23_010
        transactions = list(
            db.scalars(
                select(Transaction).where(
                    Transaction.merchant_id == "merchant_finsight_demo",
                    Transaction.payment_id.like("sim-%"),
                )
            ).all()
        )
        assert any(transaction.payment_status == PaymentStatus.CAPTURED for transaction in transactions)
        events = list(
            db.scalars(
                select(FinancialEvent).where(
                    FinancialEvent.merchant_id == "merchant_finsight_demo",
                    FinancialEvent.entity_id == invoice_id,
                )
            ).all()
        )
        event_types_db = {event.event_type for event in events}
        assert "invoice.paid" in event_types_db
        outbox = list(
            db.scalars(
                select(EventOutbox).where(
                    EventOutbox.merchant_id == "merchant_finsight_demo",
                    EventOutbox.entity_id == invoice_id,
                )
            ).all()
        )
        assert any(row.event_type == "invoice.paid" for row in outbox)


def test_invoice_export_filters_and_reminders(client: TestClient, test_session_factory) -> None:
    suffix = _uid()
    created = _create(
        client,
        _invoice_payload(suffix=suffix, customer_reference=f"Export Customer {suffix}"),
    )
    invoice_id = created["invoice"]["id"]
    number = created["invoice"]["invoice_number"]

    exported = client.get(f"{INVOICE_URL}/export", params=_custom_params())
    assert exported.status_code == 200, exported.text
    rows = list(csv.DictReader(io.StringIO(exported.text)))
    assert any(row["invoice_number"] == number for row in rows)
    assert rows[0]["total_amount_inr"] is not None

    filtered = client.get(
        f"{INVOICE_URL}/explorer",
        params={**_custom_params(), "customer_reference": f"Export Customer {suffix}"},
    )
    assert filtered.status_code == 200, filtered.text
    assert [item["invoice_number"] for item in filtered.json()["items"]] == [number]

    reminder = client.post(
        f"{INVOICE_URL}/{invoice_id}/reminders",
        json={"channel": "email", "message": "Kindly review the invoice."},
    )
    assert reminder.status_code == 201, reminder.text
    assert reminder.json()["status"] == "queued"

    reminders = client.get(f"{INVOICE_URL}/{invoice_id}/reminders")
    assert reminders.status_code == 200, reminders.text
    assert reminders.json()["total"] == 1
    assert reminders.json()["items"][0]["message"] == "Kindly review the invoice."

    cancelled = client.post(f"{INVOICE_URL}/{invoice_id}/cancel")
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["invoice"]["invoice_status"] == "cancelled"
    assert cancelled.json()["invoice"]["stored_invoice_status"] == "cancelled"

    second_cancel = client.post(f"{INVOICE_URL}/{invoice_id}/cancel")
    assert second_cancel.status_code == 409, second_cancel.text
    assert second_cancel.json()["error"] == "invalid_invoice_state"

    with test_session_factory() as db:
        status = db.scalar(select(Invoice.invoice_status).where(Invoice.id == invoice_id))
        assert status == InvoiceStatus.CANCELLED


def test_invoice_explorer_search_matches_email_customer_and_number(client: TestClient) -> None:
    suffix = _uid()
    created = _create(
        client,
        _invoice_payload(suffix=f"s{suffix}", customer_reference=f"Search Customer {suffix}"),
    )
    number = created["invoice"]["invoice_number"]

    for term, expected in (
        (f"s{suffix}@example.test", number),
        (f"Search Customer {suffix}", number),
        (number, number),
    ):
        response = client.get(
            f"{INVOICE_URL}/explorer",
            params={**_custom_params(), "search": term},
        )
        assert response.status_code == 200, response.text
        assert number in [item["invoice_number"] for item in response.json()["items"]]


def test_invoice_create_validation_error_is_standardized(client: TestClient) -> None:
    payload = _invoice_payload(suffix=f"v{_uid()}")
    payload["issued_at"] = _moment(0).isoformat()
    payload["due_at"] = _moment(-2).isoformat()

    response = client.post(INVOICE_URL, json=payload)

    assert response.status_code == 422, response.text
    body = response.json()
    assert body["error"] == "validation_error"
    assert body["message"] == "Request validation failed."
    assert body["details"]["errors"][0]["ctx"]["error"] == "due_at must be after issued_at"
