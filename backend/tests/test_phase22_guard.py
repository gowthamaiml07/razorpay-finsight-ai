from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.ai.gemini import GeminiModel, GeminiResult, GeminiUsage
from app.auth.password import hash_password
from app.core.config import settings
from app.core.enums import UserRole
from app.core.permissions import Permission, permissions_for_role, required_permission
from app.core.version import APP_VERSION
from app.main import app
from app.models.financial_event import EventOutbox, FinancialEvent
from app.models.ai import AIConfiguration
from app.models.guard import GuardAuditEvent, GuardEvaluationCase, GuardPolicy, GuardValidationRun
from app.models.invoice import Invoice
from app.models.merchant import Merchant, User
from app.models.refund import Refund
from app.models.settlement import Settlement
from app.models.transaction import Transaction
from app.schemas.guard import GUARD_NOTICE, GUARD_VERSION, POLICY_VERSION
from app.schemas.rag import RAGModelOutput
from app.services.guard import load_guard_dataset

PASSWORD = "DemoPass123!"
GUARD_PATHS = (
    "/api/v1/guard/summary",
    "/api/v1/guard/validations",
    "/api/v1/guard/conflicts",
    "/api/v1/guard/policies",
    "/api/v1/guard/validate",
    "/api/v1/guard/evaluation/runs",
    "/api/v1/guard/evaluation/run",
    "/api/v1/guard/diagnostics",
    "/api/v1/guard/export",
)


@pytest.fixture(autouse=True)
def _relaxed_auth_rate_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "auth_rate_limit_per_minute", 1000)


def _dataset_case(mutation: str) -> dict[str, object]:
    dataset, _ = load_guard_dataset()
    case = next(item for item in dataset["cases"] if item["mutation"] == mutation)
    return dict(case)


def _validation_payload(mutation: str | None = None, *, request_id: str | None = None) -> dict[str, object]:
    payload = _dataset_case(mutation or "correct_answer") if mutation else {}
    payload["test_mutation"] = mutation
    payload["request_id"] = request_id or f"guard-test-{uuid4().hex}"
    return payload


def _create_user(
    factory: sessionmaker[Session],
    *,
    role: UserRole = UserRole.OWNER,
    merchant_id: str | None = None,
) -> tuple[str, str]:
    email = f"guard-{role.value}-{uuid4().hex[:10]}@finsight.local"
    user_id = f"guard-user-{uuid4().hex[:12]}"
    with factory() as db:
        db.add(
            User(
                id=user_id,
                merchant_id=merchant_id or settings.demo_merchant_id,
                email=email,
                full_name=f"Phase 22 Guard Test {role.value.title()}",
                password_hash=hash_password(PASSWORD),
                role=role.value,
                is_active=True,
            )
        )
        db.commit()
    return user_id, email


def _create_merchant(factory: sessionmaker[Session]) -> str:
    merchant_id = f"merchant-guard-{uuid4().hex[:10]}"
    with factory() as db:
        db.add(
            Merchant(
                id=merchant_id,
                name="Guard Foreign Merchant",
                slug=f"guard-foreign-{uuid4().hex[:8]}",
                merchant_code=f"GUARD-{uuid4().hex[:8]}",
                business_name="Guard Foreign Merchant",
                business_category="testing",
                email=f"guard-merchant-{uuid4().hex[:8]}@finsight.local",
            )
        )
        db.commit()
    return merchant_id


def _csrf(client: TestClient) -> str:
    response = client.get("/api/v1/auth/csrf")
    assert response.status_code == 200, response.text
    return response.json()["csrf_token"]


def _login(client: TestClient, email: str) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": PASSWORD},
        headers={"X-CSRF-Token": _csrf(client), "Origin": "http://testserver"},
    )
    assert response.status_code == 200, response.text


def _unsafe(
    client: TestClient,
    method: str,
    path: str,
    *,
    payload: dict[str, object] | None = None,
    origin: str | None = "http://testserver",
    csrf: str | None = None,
    headers: dict[str, str] | None = None,
):
    request_headers = dict(headers or {})
    if csrf is None:
        csrf = _csrf(client)
    if csrf:
        request_headers["X-CSRF-Token"] = csrf
    if origin is not None:
        request_headers["Origin"] = origin
    return client.request(method, path, json=payload, headers=request_headers)


def _financial_counts(factory: sessionmaker[Session]) -> tuple[int, int, int, int]:
    with factory() as db:
        return tuple(
            int(db.scalar(select(func.count()).select_from(model)) or 0)
            for model in (Transaction, Settlement, Refund, Invoice)
        )


def _guard_event_count(factory: sessionmaker[Session], event_type: str, entity_id: str | None = None) -> int:
    with factory() as db:
        statement = select(func.count()).select_from(EventOutbox).where(EventOutbox.event_type == event_type)
        if entity_id is not None:
            statement = statement.where(EventOutbox.entity_id == entity_id)
        return int(db.scalar(statement) or 0)


def test_phase22_version_permissions_and_routes(client: TestClient) -> None:
    assert APP_VERSION == "1.0.0-phase22"

    schema = client.get("/openapi.json").json()
    for path in GUARD_PATHS:
        assert path in schema["paths"]

    assert required_permission("GET", "/api/v1/guard/summary") == Permission.GUARD_READ
    assert required_permission("POST", "/api/v1/guard/validate") == Permission.GUARD_VALIDATE
    assert required_permission("POST", "/api/v1/guard/evaluation/run") == Permission.GUARD_EVALUATE
    assert required_permission("GET", "/api/v1/guard/diagnostics") == Permission.GUARD_DIAGNOSTICS
    assert required_permission("PATCH", "/api/v1/guard/policies/guard-policy-v1") == Permission.GUARD_MANAGE

    viewer = permissions_for_role(UserRole.VIEWER)
    analyst = permissions_for_role(UserRole.ANALYST)
    owner = permissions_for_role(UserRole.OWNER)
    assert Permission.GUARD_READ in viewer
    assert Permission.GUARD_VALIDATE not in viewer
    assert Permission.GUARD_EVALUATE not in viewer
    assert Permission.GUARD_MANAGE not in viewer
    assert {Permission.GUARD_READ, Permission.GUARD_VALIDATE, Permission.GUARD_EVALUATE, Permission.GUARD_DIAGNOSTICS} <= analyst
    assert Permission.GUARD_MANAGE not in analyst
    assert Permission.GUARD_MANAGE in owner


def test_guard_api_denies_unauthenticated_requests(unauthenticated_client: TestClient) -> None:
    for method, path in (("GET", "/api/v1/guard/summary"), ("POST", "/api/v1/guard/validate")):
        response = unauthenticated_client.request(method, path)
        assert response.status_code == 401
        assert response.json()["error"] == "authentication_required"


def test_guard_auth_csrf_roles_and_tenant_isolation(
    unauthenticated_client: TestClient,
    test_session_factory: sessionmaker[Session],
) -> None:
    _, owner_email = _create_user(test_session_factory)
    _, viewer_email = _create_user(test_session_factory, role=UserRole.VIEWER)
    foreign_merchant = _create_merchant(test_session_factory)
    _, foreign_email = _create_user(test_session_factory, merchant_id=foreign_merchant)

    _login(unauthenticated_client, owner_email)

    missing = unauthenticated_client.post("/api/v1/guard/validate", json=_validation_payload())
    assert missing.status_code == 403
    assert missing.json()["error"] in {"csrf_invalid", "origin_mismatch"}

    invalid = _unsafe(unauthenticated_client, "POST", "/api/v1/guard/validate", payload=_validation_payload(), csrf="mismatch")
    assert invalid.status_code == 403
    assert invalid.json()["error"] == "csrf_invalid"

    no_origin = _unsafe(
        unauthenticated_client,
        "POST",
        "/api/v1/guard/validate",
        payload=_validation_payload(),
        origin=None,
    )
    assert no_origin.status_code == 403
    assert no_origin.json()["error"] == "origin_mismatch"

    forged = _unsafe(
        unauthenticated_client,
        "POST",
        "/api/v1/guard/validate",
        payload=_validation_payload(),
        headers={"X-Merchant-ID": foreign_merchant, "X-Merchant-Id": foreign_merchant},
    )
    assert forged.status_code == 200, forged.text
    validation_id = forged.json()["validation_id"]
    with test_session_factory() as db:
        row = db.get(GuardValidationRun, validation_id)
        assert row is not None
        assert row.merchant_id == settings.demo_merchant_id
        assert row.merchant_id != foreign_merchant

    _login(unauthenticated_client, viewer_email)
    assert unauthenticated_client.get("/api/v1/guard/summary").status_code == 200
    assert unauthenticated_client.post("/api/v1/guard/validate", json=_validation_payload()).status_code == 403
    assert unauthenticated_client.get("/api/v1/guard/diagnostics").status_code == 403
    assert (
        unauthenticated_client.patch(
            "/api/v1/guard/policies/guard-policy-v1",
            json={"editable_limits": {"max_claims": 32}},
        ).status_code
        == 403
    )

    _login(unauthenticated_client, foreign_email)
    assert unauthenticated_client.get(f"/api/v1/guard/validations/{validation_id}").status_code == 404


def test_guard_validation_flows_persist_evidence_and_emit_events(
    client: TestClient,
    test_session_factory: sessionmaker[Session],
) -> None:
    before = _financial_counts(test_session_factory)

    fabricated = _validation_payload("fabricated_amount")
    first = client.post("/api/v1/guard/validate", json=fabricated)
    assert first.status_code == 200, first.text
    result = first.json()
    assert result["notice"] == GUARD_NOTICE
    assert result["final_decision"] == "BLOCK_INVALID_RESPONSE"
    assert result["answer_status"] == "validation_failed"
    assert "fabricated_amount" in result["metrics"]["issue_codes"]
    assert any(item["status"] == "CONTRADICTED" for item in result["claims"])
    assert result["repaired_response"]["notice"] == GUARD_NOTICE
    assert "blocked" in result["repaired_response"]["answer_summary"].lower()
    assert result["metrics"]["unsupported_claims_removed"] >= 1
    assert result["policy_version"].startswith("guard-policy-v")
    assert result["evaluated_by_current_policy"] is True

    duplicate = client.post("/api/v1/guard/validate", json=fabricated)
    assert duplicate.status_code == 200
    assert duplicate.json()["validation_id"] == result["validation_id"]

    conflict = client.post("/api/v1/guard/validate", json=_validation_payload("conflicting_evidence"))
    assert conflict.status_code == 200, conflict.text
    conflict_result = conflict.json()
    assert conflict_result["final_decision"] == "REQUIRE_CONFLICT_DISCLOSURE"
    assert conflict_result["conflicts"]

    unauthorized = client.post("/api/v1/guard/validate", json=_validation_payload("cross_merchant_evidence"))
    assert unauthorized.status_code == 200, unauthorized.text
    assert unauthorized.json()["final_decision"] == "BLOCK_UNAUTHORIZED"

    supported = client.post("/api/v1/guard/validate", json=_validation_payload("correct_answer"))
    assert supported.status_code == 200, supported.text
    assert supported.json()["final_decision"] == "ALLOW_SUPPORTED"

    validation_id = result["validation_id"]
    with test_session_factory() as db:
        row = db.get(GuardValidationRun, validation_id)
        assert row is not None
        assert row.test_mutation == "fabricated_amount"
        assert row.source_channel == "manual"
        assert row.source_request_id == fabricated["request_id"]
        audit = db.scalar(
            select(GuardAuditEvent).where(
                GuardAuditEvent.validation_run_id == validation_id,
                GuardAuditEvent.action == "guard.validation.completed",
            )
        )
        assert audit is not None
        assert audit.payload["test_mutation"] == "fabricated_amount"

        event = db.scalar(
            select(FinancialEvent).where(
                FinancialEvent.event_type == "guard.validation.completed",
                FinancialEvent.entity_id == validation_id,
            )
        )
        assert event is not None
        assert event.payload["test_mutation"] == "fabricated_amount"
        assert event.payload["notice"] == GUARD_NOTICE
        outbox = db.scalar(
            select(EventOutbox).where(
                EventOutbox.event_type == "guard.validation.completed",
                EventOutbox.entity_id == validation_id,
            )
        )
        assert outbox is not None
        assert outbox.payload["notice"] == GUARD_NOTICE

    assert _guard_event_count(test_session_factory, "guard.validation.completed", validation_id) == 1
    assert _guard_event_count(test_session_factory, "guard.evidence.conflict.detected", conflict_result["validation_id"]) == 1
    assert _financial_counts(test_session_factory) == before


def test_guard_evaluation_covers_all_mutations_deterministically(
    client: TestClient,
    test_session_factory: sessionmaker[Session],
) -> None:
    before = _financial_counts(test_session_factory)
    response = client.post("/api/v1/guard/evaluation/run", json={"provider_mode": "deterministic", "limit": 225})
    assert response.status_code == 200, response.text
    run = response.json()
    assert run["notice"] == GUARD_NOTICE
    assert run["status"] == "completed"
    assert run["case_count"] == 225
    assert run["dataset_checksum"]
    metrics = run["metrics"]["overall"]
    assert metrics["tp"] == 210
    assert metrics["tn"] == 15
    assert metrics["fp"] == 0
    assert metrics["fn"] == 0
    assert metrics["f1"] == 1.0
    assert len(run["metrics"]["by_category"]) >= 9

    runs = client.get("/api/v1/guard/evaluation/runs?page=1&page_size=25").json()
    assert runs["notice"] == GUARD_NOTICE
    assert any(item["id"] == run["id"] for item in runs["items"])
    detail = client.get(f"/api/v1/guard/evaluation/runs/{run['id']}").json()
    assert detail["notice"] == GUARD_NOTICE
    assert detail["id"] == run["id"]

    cases = client.get(f"/api/v1/guard/evaluation/runs/{run['id']}/cases?page=1&page_size=200").json()
    assert cases["notice"] == GUARD_NOTICE
    assert cases["total"] == 225
    assert len(cases["items"]) == 200
    second_page = client.get(f"/api/v1/guard/evaluation/runs/{run['id']}/cases?page=2&page_size=200").json()
    assert len(second_page["items"]) == 25
    true_positives = client.get(
        f"/api/v1/guard/evaluation/runs/{run['id']}/cases?page=1&page_size=200&outcome=TP"
    ).json()
    assert true_positives["total"] == 210
    true_negatives = client.get(
        f"/api/v1/guard/evaluation/runs/{run['id']}/cases?page=1&page_size=200&outcome=TN"
    ).json()
    assert true_negatives["total"] == 15

    with test_session_factory() as db:
        mutations = set(
            db.scalars(
                select(GuardEvaluationCase.mutation).where(GuardEvaluationCase.run_id == run["id"])
            ).all()
        )
        assert mutations == {
            "fabricated_amount",
            "wrong_currency",
            "fabricated_payment_id",
            "fabricated_settlement_id",
            "invalid_citation",
            "irrelevant_citation",
            "duplicate_deduction",
            "reversed_adjustment_sign",
            "wrong_period",
            "missing_evidence",
            "conflicting_evidence",
            "cross_merchant_evidence",
            "prompt_injection",
            "unsupported_causal_claim",
            "correct_answer",
        }
        event = db.scalar(
            select(EventOutbox).where(
                EventOutbox.event_type == "guard.evaluation.completed",
                EventOutbox.entity_id == run["id"],
            )
        )
        assert event is not None
        assert event.payload["notice"] == GUARD_NOTICE

    assert _guard_event_count(test_session_factory, "guard.evaluation.completed", run["id"]) == 1
    assert _financial_counts(test_session_factory) == before


def test_guard_live_evaluation_generates_answers_and_normalizes_provider_model(
    client: TestClient,
    test_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", "phase22-test-key")
    model = GeminiModel(
        id="models/phase22-live-model",
        display_name="Phase 22 Live Model",
        input_token_limit=1024,
        output_token_limit=1024,
        capabilities=("text", "structured_output", "streaming", "function_calling"),
    )
    generated = RAGModelOutput(
        answer_status="supported",
        answer_summary="Generated answer from supplied evidence.",
        detailed_explanation="Generated strictly from supplied evidence.",
        findings=[
            {
                "claim": "Generated answer from supplied evidence.",
                "amount_paise": 100100,
                "financial_reference": "SET-1001",
                "evidence_ids": ["ev-1"],
            }
        ],
    )
    calls: list[dict[str, object]] = []
    from app.ai import gemini

    def _fake_generate_json(**kwargs: object) -> GeminiResult:
        calls.append(kwargs)
        assert kwargs["model"] == model.id
        assert kwargs["schema"] == RAGModelOutput.model_json_schema()
        assert "ground_truth_source" not in str(kwargs["input_text"])
        assert "test_mutation" not in str(kwargs["input_text"])
        return GeminiResult(
            output_text=generated.model_dump_json(),
            model=model.id,
            usage=GeminiUsage(input_tokens=10, output_tokens=10, total_tokens=20),
            latency_ms=5,
            provider_request_id="phase22-live-test",
        )

    monkeypatch.setattr(gemini, "discover_models", lambda force=False: [model])
    monkeypatch.setattr(gemini, "generate_json", _fake_generate_json)
    with test_session_factory() as db:
        config = db.scalar(
            select(AIConfiguration).where(AIConfiguration.merchant_id == settings.demo_merchant_id)
        )
        if config is None:
            db.add(
                AIConfiguration(
                    id=f"ai-config-{uuid4().hex[:12]}",
                    merchant_id=settings.demo_merchant_id,
                    enabled=True,
                    model_id="legacy-model",
                    temperature=0.1,
                    max_output_tokens=2048,
                    evidence_limit=8,
                    updated_by=None,
                )
            )
        else:
            config.enabled = True
            config.model_id = "legacy-model"
        db.commit()

    response = client.post(
        "/api/v1/guard/evaluation/run",
        json={"provider_mode": "live", "confirm_live": True, "limit": 2},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["provider_model"] == model.id
    assert body["case_count"] == 2
    assert body["metrics"]["provider"]["mode"] == "live"
    assert body["metrics"]["provider"]["generated_case_count"] == 2
    assert len(calls) == 2


def test_guard_surfaces_filters_policy_and_export(client: TestClient, test_session_factory: sessionmaker[Session]) -> None:
    marker = f"phase22-export-marker-{uuid4().hex}"
    payload = _validation_payload("correct_answer")
    payload["question"] = marker
    created = client.post("/api/v1/guard/validate", json=payload)
    assert created.status_code == 200, created.text
    validation_id = created.json()["validation_id"]

    summary = client.get("/api/v1/guard/summary?period=30d")
    assert summary.status_code == 200
    summary_body = summary.json()
    assert summary_body["notice"] == GUARD_NOTICE
    assert summary_body["version"] == GUARD_VERSION
    assert summary_body["app_version"] == APP_VERSION
    assert summary_body["period"] == "30d"

    validations = client.get(
        f"/api/v1/guard/validations?search={marker}&status=supported&decision=ALLOW_SUPPORTED&period=24h"
    ).json()
    assert validations["notice"] == GUARD_NOTICE
    assert validations["total"] >= 1
    assert any(item["id"] == validation_id for item in validations["items"])

    detail = client.get(f"/api/v1/guard/validations/{validation_id}")
    assert detail.status_code == 200
    assert detail.json()["notice"] == GUARD_NOTICE
    claims = client.get(f"/api/v1/guard/validations/{validation_id}/claims").json()
    citations = client.get(f"/api/v1/guard/validations/{validation_id}/citations").json()
    conflicts = client.get("/api/v1/guard/conflicts?page=1&page_size=25").json()
    assert claims["notice"] == GUARD_NOTICE
    assert citations["notice"] == GUARD_NOTICE
    assert conflicts["notice"] == GUARD_NOTICE
    assert claims["total"] >= 1
    assert citations["total"] >= 1

    diagnostics = client.get("/api/v1/guard/diagnostics").json()
    assert diagnostics["notice"] == GUARD_NOTICE
    assert diagnostics["app_version"] == APP_VERSION
    assert diagnostics["policy_version"].startswith("guard-policy-v")
    assert diagnostics["validation_count"] >= 1
    assert set(diagnostics["integration_points"]) == {
        "assistant.complete_message",
        "rag.answer",
        "ai.generate",
        "ai.stream",
    }

    policies = client.get("/api/v1/guard/policies").json()
    assert policies
    assert all(item["notice"] == GUARD_NOTICE for item in policies)
    active_policy = next(item for item in policies if item["is_active"])
    assert active_policy["policy_version"] == POLICY_VERSION

    immutable = client.patch(
        f"/api/v1/guard/policies/{active_policy['policy_version']}",
        json={"critical_rules": [{"rule_id": "integer_paise_exactness", "statement": "changed"}]},
    )
    assert immutable.status_code == 422
    assert immutable.json()["error"] in {"validation_error", "critical_rules_immutable"}

    invalid_limit = client.patch(
        f"/api/v1/guard/policies/{active_policy['policy_version']}",
        json={"editable_limits": {"max_claims": 999}},
    )
    assert invalid_limit.status_code == 422
    assert invalid_limit.json()["error"] == "invalid_policy_limit"

    updated = client.patch(
        f"/api/v1/guard/policies/{active_policy['policy_version']}",
        json={"editable_limits": {"max_claims": 32}},
    )
    assert updated.status_code == 200, updated.text
    policy = updated.json()
    assert policy["notice"] == GUARD_NOTICE
    assert policy["policy_version"] == "guard-policy-v2"
    assert policy["is_active"] is True
    assert policy["editable_limits"]["max_claims"] == 32
    assert policy["critical_rules"] == active_policy["critical_rules"]

    with test_session_factory() as db:
        old = db.scalar(
            select(GuardPolicy).where(
                GuardPolicy.merchant_id == settings.demo_merchant_id,
                GuardPolicy.policy_version == active_policy["policy_version"],
            )
        )
        assert old is not None
        assert old.is_active is False
        audit = db.scalar(
            select(GuardAuditEvent).where(
                GuardAuditEvent.merchant_id == settings.demo_merchant_id,
                GuardAuditEvent.action == "guard.policy.updated",
                GuardAuditEvent.payload["policy_version"].astext == "guard-policy-v2",
            )
        )
        assert audit is not None
        assert audit.payload["notice"] == GUARD_NOTICE

    assert _guard_event_count(test_session_factory, "guard.policy.updated") >= 1

    exported = client.get("/api/v1/guard/export?format=csv")
    assert exported.status_code == 200
    assert exported.headers["X-Guard-Notice"] == GUARD_NOTICE
    assert exported.text.startswith("notice,validation_id,")
    assert GUARD_NOTICE in exported.text
    assert validation_id in exported.text
