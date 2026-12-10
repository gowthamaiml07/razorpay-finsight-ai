from datetime import timedelta
from uuid import uuid4

import pytest
from fastapi import Request
from sqlalchemy import func, select

from app.auth.dependencies import enforce_request_access
from app.core.auth_context import activate, build_context, deactivate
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
    ReconciliationRunStatus,
    ReconciliationStatus,
    SettlementStatus,
    UserRole,
)
from app.core.permissions import permissions_for_role, required_permission
from app.core.permissions import Permission
from app.main import app
from app.models.alert import Alert
from app.models.financial_event import EventOutbox
from app.models.merchant import Merchant, MerchantSetting
from app.models.transaction import Transaction
from app.models.reconciliation import (
    ReconciliationCalculationTrace,
    ReconciliationEvidence,
    ReconciliationItem,
    ReconciliationMatchingCandidate,
    ReconciliationReviewEvent,
    ReconciliationRun,
    ReconciliationSnapshot,
)
from app.models.settlement import Settlement, SettlementAdjustment, SettlementItem
from app.services import report_templates
from app.services.financial import utcnow

NOTICE = (
    "Synthetic financial data. Reconciliation results are deterministic demonstrations "
    "for review and do not represent confirmed financial loss, fraud, official filings "
    "or real financial corrections."
)


@pytest.fixture()
def reconciliation_seed(test_session_factory, monkeypatch):
    suffix = uuid4().hex[:10]
    merchant_id = f"merchant-recon-{suffix}"
    monkeypatch.setattr(settings, "demo_merchant_id", merchant_id)
    now = utcnow()
    settlement_date = now - timedelta(days=1)

    with test_session_factory() as db:
        db.add(
            Merchant(
                id=merchant_id,
                name="Reconciliation Test Merchant",
                slug=f"reconciliation-test-{suffix}",
                merchant_code=f"RECON-{suffix}",
                business_name="Reconciliation Test Merchant",
                business_category="financial_services",
                email=f"recon-{suffix}@finsight.local",
                status=MerchantStatus.ACTIVE,
                created_at=now,
                updated_at=now,
            )
        )
        db.add(
            MerchantSetting(
                id=f"setting-recon-{suffix}",
                merchant_id=merchant_id,
                timezone="Asia/Kolkata",
                currency="INR",
                notification_preferences={},
                simulation_preferences={},
                general_preferences={},
                appearance_preferences={},
                financial_preferences={},
                report_preferences={},
                anomaly_preferences={},
                configuration_version=1,
                last_configured_by="local_demo",
                last_configured_at=now,
            )
        )

        settlements = []
        for index, actual_paise in enumerate((9632, 9132), start=1):
            transaction_id = f"txn-recon-{suffix}-{index}"
            settlement_id = f"set-recon-{suffix}-{index}"
            payment_id = f"pay-recon-{suffix}-{index}"
            order_id = f"ord-recon-{suffix}-{index}"
            db.add(
                Transaction(
                    id=transaction_id,
                    merchant_id=merchant_id,
                    payment_id=payment_id,
                    order_id=order_id,
                    customer_reference=f"cust-recon-{suffix}-{index}",
                    amount_paise=10000,
                    currency="INR",
                    payment_method=PaymentMethod.UPI,
                    payment_status=PaymentStatus.CAPTURED,
                    fee_paise=200,
                    gst_paise=18,
                    captured_at=settlement_date,
                    data_source=DataSource.SYNTHETIC,
                    created_at=now,
                    updated_at=now,
                )
            )
            db.add(
                Settlement(
                    id=settlement_id,
                    merchant_id=merchant_id,
                    settlement_reference=f"SET-RECON-{suffix}-{index}",
                    gross_amount_paise=10000,
                    refund_amount_paise=100,
                    fee_amount_paise=200,
                    gst_amount_paise=18,
                    adjustment_amount_paise=-50,
                    expected_payout_paise=9632,
                    actual_payout_paise=actual_paise,
                    settlement_status=SettlementStatus.COMPLETED,
                    utr_reference=f"UTR-RECON-{suffix}-{index}",
                    settlement_date=settlement_date,
                    data_source=DataSource.SYNTHETIC,
                    created_at=now,
                    updated_at=now,
                )
            )
            db.add(
                SettlementAdjustment(
                    id=f"adj-recon-{suffix}-{index}",
                    merchant_id=merchant_id,
                    settlement_id=settlement_id,
                    adjustment_type=AdjustmentType.FEE_CORRECTION,
                    signed_amount_paise=-50,
                    reason="Demonstration fee correction",
                    reference=f"ADJ-RECON-{suffix}-{index}",
                    created_at=now,
                )
            )
            db.add(
                SettlementItem(
                    id=f"item-recon-{suffix}-{index}",
                    merchant_id=merchant_id,
                    settlement_id=settlement_id,
                    transaction_id=transaction_id,
                    amount_paise=10000,
                    fee_paise=200,
                    gst_paise=18,
                    refund_paise=100,
                    net_amount_paise=9632,
                    created_at=now,
                )
            )
            settlements.append(settlement_id)
        db.commit()
    yield {
        "merchant_id": merchant_id,
        "settlement_ids": settlements,
        "expected_payout_paise": 19264,
        "actual_payout_paise": 18764,
        "difference_paise": -500,
    }


def test_reconciliation_summary_uses_integer_waterfall(client, reconciliation_seed):
    response = client.get("/api/v1/reconciliation/summary", params={"range_key": "30d"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["synthetic_data_notice"] == NOTICE
    assert payload["calculation_version"] == report_templates.RECONCILIATION_CALCULATION_VERSION
    assert payload["engine_status"] == "operational"
    assert payload["kpis"]["expected_payout_paise"] == reconciliation_seed["expected_payout_paise"]
    assert payload["kpis"]["actual_payout_paise"] == reconciliation_seed["actual_payout_paise"]
    assert payload["kpis"]["unreconciled_difference_paise"] == reconciliation_seed["difference_paise"]
    assert payload["kpis"]["eligible_records"] == 2
    assert payload["kpis"]["confirmed_settlement_shortfalls"] == 1
    assert payload["waterfall"]["gross_allocated_paise"] == 20000
    assert payload["waterfall"]["refund_deduction_paise"] == 200
    assert payload["waterfall"]["processing_fee_paise"] == 400
    assert payload["waterfall"]["gst_deduction_paise"] == 36
    assert payload["waterfall"]["signed_adjustment_paise"] == -100
    assert payload["waterfall"]["reconciliation_difference_paise"] == reconciliation_seed["difference_paise"]


def test_reconciliation_source_endpoints_return_recorded_values(client, reconciliation_seed):
    for endpoint in ("settlements", "transactions", "refunds", "invoices", "fees", "tax"):
        response = client.get(f"/api/v1/reconciliation/{endpoint}", params={"range_key": "30d"})
        assert response.status_code == 200
        payload = response.json()
        assert payload["synthetic_data_notice"] == NOTICE
        assert isinstance(payload["items"], list)
        assert payload["total"] >= 0

    trends = client.get("/api/v1/reconciliation/trends", params={"range_key": "30d", "granularity": "day"})
    assert trends.status_code == 200
    assert trends.json()["synthetic_data_notice"] == NOTICE

    explanation = client.get("/api/v1/reconciliation/payout-explanation", params={"range_key": "30d"})
    assert explanation.status_code == 200
    payload = explanation.json()
    assert payload["synthetic_data_notice"] == NOTICE
    assert payload["current_actual_payout_paise"] == reconciliation_seed["actual_payout_paise"]
    assert payload["residual_paise"] == 0
    assert payload["contributions"]


def test_reconciliation_run_reuses_existing_alert_for_same_entity(client, reconciliation_seed, test_session_factory):
    settlement_id = reconciliation_seed["settlement_ids"][1]
    with test_session_factory() as db:
        db.add(
            Alert(
                id=f"alert-recon-legacy-{uuid4().hex[:10]}",
                merchant_id=reconciliation_seed["merchant_id"],
                alert_type=AlertType.FEE_VARIANCE,
                severity=AlertSeverity.WARNING,
                title="Existing settlement alert",
                description="Existing alert with a different fingerprint.",
                entity_type="settlement",
                entity_id=settlement_id,
                alert_status=AlertStatus.OPEN,
                category="payments",
                detection_method="rule",
                fingerprint=None,
                severity_level="medium",
                occurrence_count=1,
                alert_metadata={},
            )
        )
        db.commit()

    response = client.post(
        "/api/v1/reconciliation/run",
        json={"trigger_type": "manual", "range_key": "30d", "idempotency_key": f"run-{uuid4().hex[:10]}"},
    )
    assert response.status_code == 200, response.text

    with test_session_factory() as db:
        alerts = db.scalars(
            select(Alert).where(
                Alert.merchant_id == reconciliation_seed["merchant_id"],
                Alert.entity_id == settlement_id,
            )
        ).all()
        assert len(alerts) == 1
        assert int(alerts[0].occurrence_count) >= 1


def test_reconciliation_run_persists_full_audit_trail(client, reconciliation_seed, test_session_factory):
    run_response = client.post(
        "/api/v1/reconciliation/run",
        json={"trigger_type": "manual", "range_key": "30d", "idempotency_key": f"run-{uuid4().hex[:10]}"},
    )
    assert run_response.status_code == 200
    execution = run_response.json()
    assert execution["synthetic_data_notice"] == NOTICE
    assert execution["records_evaluated"] == 2
    assert execution["discrepancies_found"] == 1
    assert execution["range_key"] == "30d"

    executions = client.get("/api/v1/reconciliation/executions")
    assert executions.status_code == 200
    assert executions.json()["total"] == 1
    execution_detail = client.get(f"/api/v1/reconciliation/executions/{execution['id']}")
    assert execution_detail.status_code == 200
    assert execution_detail.json()["id"] == execution["id"]

    discrepancy_response = client.get("/api/v1/reconciliation/discrepancies", params={"range_key": "30d"})
    assert discrepancy_response.status_code == 200
    discrepancies = discrepancy_response.json()
    assert discrepancies["total"] == 1
    result_id = discrepancies["items"][0]["id"]
    assert discrepancies["items"][0]["discrepancy_category"] == "settlement_shortfall"
    assert discrepancies["items"][0]["signed_difference_paise"] == -500

    detail = client.get(f"/api/v1/reconciliation/results/{result_id}")
    assert detail.status_code == 200
    detail_payload = detail.json()
    assert detail_payload["synthetic_data_notice"] == NOTICE
    assert detail_payload["reconciliation_status"] == "shortfall"
    assert detail_payload["calculation_breakdown"]

    evidence = client.get(f"/api/v1/reconciliation/results/{result_id}/evidence")
    assert evidence.status_code == 200
    evidence_payload = evidence.json()
    assert evidence_payload["synthetic_data_notice"] == NOTICE
    assert evidence_payload["items"]
    assert any(item["classification"] == "recorded_financial_value" for item in evidence_payload["items"])

    calculation = client.get(f"/api/v1/reconciliation/results/{result_id}/calculation")
    assert calculation.status_code == 200
    assert calculation.json()["items"]

    relationships = client.get(f"/api/v1/reconciliation/results/{result_id}/relationships")
    assert relationships.status_code == 200
    assert relationships.json()["items"]
    assert detail_payload["related_alerts"]

    assistant = client.get(f"/api/v1/reconciliation/results/{result_id}/assistant-context")
    assert assistant.status_code == 200
    assert assistant.json()["synthetic_data_notice"] == NOTICE

    review = client.post(
        f"/api/v1/reconciliation/results/{result_id}/review",
        json={"review_status": "accepted", "note": "Verified against settlement statement."},
    )
    assert review.status_code == 200
    assert review.json()["review_status"] == "accepted"
    review_events = review.json()["review_events"]
    assert len(review_events) == 1
    assert review_events[0]["new_review_status"] == "accepted"

    note = client.post(
        f"/api/v1/reconciliation/results/{result_id}/notes",
        json={"note": "Follow up with finance team."},
    )
    assert note.status_code == 200
    assert len(note.json()["review_events"]) == 2

    with test_session_factory() as db:
        merchant_id = reconciliation_seed["merchant_id"]
        assert db.scalar(select(func.count(ReconciliationRun.id)).where(ReconciliationRun.merchant_id == merchant_id)) == 1
        assert db.scalar(select(func.count(ReconciliationItem.id)).where(ReconciliationItem.merchant_id == merchant_id)) == 2
        assert db.scalar(select(func.count(ReconciliationEvidence.id)).where(ReconciliationEvidence.merchant_id == merchant_id)) > 0
        assert db.scalar(select(func.count(ReconciliationCalculationTrace.id)).where(ReconciliationCalculationTrace.merchant_id == merchant_id)) == 2
        assert db.scalar(select(func.count(ReconciliationReviewEvent.id)).where(ReconciliationReviewEvent.merchant_id == merchant_id)) == 2
        assert db.scalar(select(func.count(ReconciliationSnapshot.id)).where(ReconciliationSnapshot.merchant_id == merchant_id)) > 0
        assert db.scalar(select(func.count(ReconciliationMatchingCandidate.id)).where(ReconciliationMatchingCandidate.merchant_id == merchant_id)) >= 0
        event_types = set(
            db.scalars(
                select(EventOutbox.event_type).where(EventOutbox.merchant_id == reconciliation_seed["merchant_id"])
            )
        )
        assert "reconciliation.started" in event_types
        assert "reconciliation.completed" in event_types
        assert "reconciliation.result_evaluated" in event_types
        assert "reconciliation.discrepancy_detected" in event_types
        assert "reconciliation.review_updated" in event_types
        assert "reconciliation.note_added" in event_types
        assert "reconciliation.snapshot_created" in event_types


def test_reconciliation_exports_carry_notice(client, reconciliation_seed):
    for export_format, media_type in (
        ("csv", "text/csv"),
        ("xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
        ("pdf", "application/pdf"),
    ):
        response = client.get(
            "/api/v1/reconciliation/export",
            params={"format": export_format, "scope": "summary", "range_key": "30d"},
        )
        assert response.status_code == 200
        assert response.headers["X-Reconciliation-Notice"] == NOTICE
        assert response.headers["Content-Type"].startswith(media_type)
        assert len(response.content) > 0
        assert "attachment" in response.headers["Content-Disposition"]

    for scope in ("discrepancies", "evidence"):
        response = client.get(
            "/api/v1/reconciliation/export",
            params={"format": "csv", "scope": scope, "range_key": "30d"},
        )
        assert response.status_code == 200
        assert NOTICE in response.text


def test_dashboard_overview_exposes_reconciliation_summary(client, reconciliation_seed):
    response = client.get("/api/v1/dashboard/overview", params={"range_key": "30d"})
    assert response.status_code == 200
    reconciliation = response.json()["reconciliation"]
    assert reconciliation is not None
    assert reconciliation["synthetic_data_notice"] == NOTICE
    assert reconciliation["kpis"]["expected_payout_paise"] == reconciliation_seed["expected_payout_paise"]


def test_reconciliation_report_templates_present(client):
    response = client.get("/api/v1/reports/templates")
    assert response.status_code == 200
    templates = {item["id"]: item for item in response.json()}
    expected = {
        "reconciliation_summary",
        "settlement_reconciliation",
        "transaction_allocation",
        "refund_deduction_reconciliation",
        "invoice_reconciliation",
        "payout_variance_analysis",
        "discrepancy_review",
        "financial_evidence",
    }
    assert expected <= set(templates)
    for template_id in expected:
        assert templates[template_id]["calculation_version"] == report_templates.RECONCILIATION_CALCULATION_VERSION
        assert templates[template_id]["synthetic_data_notice"] == report_templates.RECONCILIATION_REPORT_NOTICE


def test_reconciliation_permissions(client, reconciliation_seed):
    assert required_permission("GET", "/api/v1/reconciliation/summary") is Permission.RECONCILIATION_READ
    assert required_permission("GET", "/api/v1/reconciliation/export") is Permission.RECONCILIATION_EXPORT
    assert required_permission("POST", "/api/v1/reconciliation/run") is Permission.RECONCILIATION_EXECUTE
    assert required_permission("POST", "/api/v1/reconciliation/results/x/notes") is Permission.RECONCILIATION_REVIEW

    assert Permission.RECONCILIATION_READ in permissions_for_role(UserRole.VIEWER)
    assert Permission.RECONCILIATION_EXECUTE not in permissions_for_role(UserRole.VIEWER)

    async def viewer_context(request: Request):
        context = build_context(
            session_id="viewer-session",
            user_id="viewer-user",
            merchant_id=reconciliation_seed["merchant_id"],
            role=UserRole.VIEWER,
            email="viewer.demo@finsight.local",
        )
        token = activate(context)
        request.state.auth_context = context
        try:
            yield context
        finally:
            deactivate(token)

    app.dependency_overrides[enforce_request_access] = viewer_context
    assert client.get("/api/v1/reconciliation/summary").status_code == 200
    assert client.post("/api/v1/reconciliation/run", json={"range_key": "30d"}).status_code == 403
    assert client.get("/api/v1/reconciliation/export").status_code == 403


def test_persisted_generated_item_evidence_fallback(
    client, reconciliation_seed, test_session_factory
):
    merchant_id = reconciliation_seed["merchant_id"]
    settlement_id = reconciliation_seed["settlement_ids"][0]
    run_id = f"legacy-run-{uuid4().hex[:10]}"
    result_id = f"legacy-item-{uuid4().hex[:10]}"
    now = utcnow()
    with test_session_factory() as db:
        db.add(
            ReconciliationRun(
                id=run_id,
                merchant_id=merchant_id,
                reconciliation_reference=f"LEGACY-{run_id}",
                period_start=now - timedelta(days=1),
                period_end=now,
                run_status=ReconciliationRunStatus.COMPLETED,
                trigger_type="manual",
                created_at=now,
                completed_at=now,
            )
        )
        db.add(
            ReconciliationItem(
                id=result_id,
                merchant_id=merchant_id,
                reconciliation_run_id=run_id,
                reconciliation_reference=f"LEGACY-ITEM-{result_id}",
                settlement_id=settlement_id,
                entity_type="settlement",
                entity_id=settlement_id,
                entity_reference="SET-LEGACY",
                expected_amount_paise=9632,
                actual_amount_paise=9632,
                difference_paise=0,
                absolute_difference_paise=0,
                reconciliation_status=ReconciliationStatus.MATCHED,
                evidence_status="missing",
                matching_method="explicit_relationship",
                evaluated_at=now,
                updated_at=now,
            )
        )
        db.commit()

    response = client.get(f"/api/v1/reconciliation/results/{result_id}/evidence")
    assert response.status_code == 200
    payload = response.json()
    assert payload["synthetic_data_notice"] == NOTICE
    assert isinstance(payload["items"], list)
    assert payload["items"]
