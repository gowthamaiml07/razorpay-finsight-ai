import json
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from app.ai import gemini as gemini_module
from app.ai.gemini import GeminiError, GeminiModel, GeminiResult, GeminiUsage
from app.ai.tools import ToolValidationError, execute_tool, validate_call
from app.api.v1.ai import detached_ai_context
from app.core.auth_context import build_context
from app.core.config import settings
from app.core.enums import UserRole
from app.core.errors import APIError
from app.core.permissions import Permission, permissions_for_role
from app.main import app
from app.models.ai import AIConfigurationAudit, AIRequest, AIUsageEvent, AIToolExecution
from app.models.merchant import User
from app.models.financial_event import FinancialEvent as StoredFinancialEvent
from app.models.settlement import Settlement
from app.schemas.ai import AI_SYNTHETIC_NOTICE, AIConfigurationPatchIn
from app.schemas.guard import GUARD_NOTICE
from app.services.ai import AIService


@pytest.fixture(autouse=True)
def _test_owner_user(test_session_factory) -> None:
    db = test_session_factory()
    try:
        if db.get(User, "test-owner-user") is None:
            db.add(
                User(
                    id="test-owner-user",
                    merchant_id=settings.demo_merchant_id,
                    full_name="Phase 19 Test Owner",
                    email=f"phase19-owner-{uuid4().hex}@finsight.local",
                    password_hash="test-only-not-a-real-password",
                    role=UserRole.OWNER.value,
                    is_active=True,
                )
            )
            db.commit()
    finally:
        db.close()


def _context() -> object:
    return build_context(
        session_id=f"test-session-{uuid4().hex}",
        user_id="test-owner-user",
        merchant_id=settings.demo_merchant_id,
        role=UserRole.OWNER,
        email="owner.demo@finsight.local",
        permissions=frozenset(Permission),
    )


def _models() -> list[GeminiModel]:
    return [
        GeminiModel(
            id="gemini-3.8-flash",
            display_name="Gemini 3.8 Flash",
            input_token_limit=1000000,
            output_token_limit=65536,
            capabilities=("text", "structured_output", "streaming", "function_calling"),
        )
    ]


def _patched_provider(monkeypatch: pytest.MonkeyPatch, service_module: object) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", "test-key")
    monkeypatch.setattr(service_module.gemini, "discover_models", lambda force=False: _models())
    monkeypatch.setattr(service_module.gemini, "validate_model", lambda preferred=None: "gemini-3.8-flash")


def test_gemini_model_selection_excludes_agents_and_non_chat_models(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        gemini_module,
        "discover_models",
        lambda force=False: [
            GeminiModel(
                id="models/antigravity-preview-05-2026",
                display_name="Agent",
                input_token_limit=1000,
                output_token_limit=1000,
                capabilities=(),
            ),
            GeminiModel(
                id="models/gemini-2.5-flash",
                display_name="Gemini 2.5 Flash",
                input_token_limit=1000,
                output_token_limit=1000,
                capabilities=("text", "structured_output"),
            ),
        ],
    )
    monkeypatch.setattr(settings, "gemini_model", "gemini-3.8-flash")
    assert gemini_module.select_model() == "gemini-2.5-flash"
    with pytest.raises(GeminiError):
        gemini_module.validate_model("models/antigravity-preview-05-2026")


def test_phase19_notice_and_capabilities(client, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", None)
    status = client.get("/api/v1/ai/status")
    assert status.status_code == 200
    assert status.json()["synthetic_data_notice"] == AI_SYNTHETIC_NOTICE
    capabilities = client.get("/api/v1/ai/capabilities")
    assert capabilities.status_code == 200
    assert capabilities.json()["embeddings"] is False
    assert capabilities.json()["full_rag"] is False
    assert capabilities.json()["real_payment_execution"] is False
    tools = client.get("/api/v1/ai/tools")
    assert tools.status_code == 200
    assert len(tools.json()["tools"]) == 15
    assert all(item["accepts_merchant_id"] is False for item in tools.json()["tools"])


def test_phase19_role_permissions_are_deny_by_default() -> None:
    viewer = permissions_for_role(UserRole.VIEWER)
    analyst = permissions_for_role(UserRole.ANALYST)
    assert Permission.AI_READ in viewer
    assert Permission.AI_GENERATE not in viewer
    assert Permission.AI_CONFIGURE not in viewer
    assert Permission.AI_USAGE not in viewer
    assert Permission.AI_GENERATE in analyst
    assert Permission.AI_USAGE in analyst
    assert Permission.AI_CONFIGURE not in analyst


def test_tool_allowlist_blocks_privileged_arguments(test_session_factory) -> None:
    assert validate_call("get_settlement_breakdown", {}) == {}
    with pytest.raises(ToolValidationError):
        validate_call("get_dashboard_summary", {"merchant_id": "forged"})
    with pytest.raises(ToolValidationError):
        validate_call("drop_table", {})
    db = test_session_factory()
    try:
        settlement = db.scalar(
            select(Settlement).where(Settlement.merchant_id == settings.demo_merchant_id)
        )
        assert settlement is not None
        result = execute_tool(
            db,
            "merchant_other",
            "get_settlement_breakdown",
            {"settlement_id": settlement.id},
        )
        assert result["items"] == []
        assert result["evidence"] == []
    finally:
        db.close()


def test_generate_uses_deterministic_evidence_and_records_usage(
    test_session_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import app.services.ai as service_module

    _patched_provider(monkeypatch, service_module)
    calls: list[dict[str, object]] = []

    def fake_generate_json(**kwargs: object) -> GeminiResult:
        calls.append(kwargs)
        if len(calls) == 1:
            payload = {"category": "financial_question", "requested_tools": [], "limitations": []}
        else:
            payload = {
                "answer": "Authoritative totals were supplied by read-only evidence.",
                "evidence_refs": [f"transaction_summary:{settings.demo_merchant_id}"],
                "claims": [],
                "limitations": ["Explanation only."],
            }
        return GeminiResult(
            output_text=json.dumps(payload),
            model="gemini-3.8-flash",
            usage=GeminiUsage(12, 7, 19),
            latency_ms=4,
            provider_request_id="provider-request-test",
        )

    monkeypatch.setattr(service_module.gemini, "generate_json", fake_generate_json)
    db = test_session_factory()
    try:
        prompt = f"Summarize captured payments {uuid4().hex}"
        response = AIService(db).generate(
            service_module.AIGenerateIn(prompt=prompt),
            _context(),
        )
        assert response.status == "completed"
        assert response.synthetic_data_notice == AI_SYNTHETIC_NOTICE
        assert response.generated_explanation_authoritative is False
        assert response.evidence_status == "verified"
        assert response.guard is not None
        assert response.guard["notice"] == GUARD_NOTICE
        assert response.guard["validation_id"]
        assert GUARD_NOTICE in response.limitations
        assert response.calculation_trace.entries
        assert response.usage.input_tokens == 12
        assert response.usage.output_tokens == 7
        request_row = db.get(AIRequest, response.request_id)
        assert request_row is not None
        assert request_row.status == "completed"
        usage_count = db.scalar(
            select(func.count()).select_from(AIUsageEvent).where(AIUsageEvent.request_id == response.request_id)
        )
        assert usage_count == 1
        tool_rows = db.scalars(
            select(AIToolExecution).where(AIToolExecution.request_id == response.request_id)
        ).all()
        assert len(tool_rows) == 1
        assert tool_rows[0].tool_name == "get_dashboard_summary"
        event_count = db.scalar(
            select(func.count()).select_from(StoredFinancialEvent).where(
                StoredFinancialEvent.event_type == "ai.request.completed",
                StoredFinancialEvent.entity_id == response.request_id,
            )
        )
        assert event_count == 1
    finally:
        db.close()


def test_configuration_patch_requires_known_model_and_writes_audit(
    test_session_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import app.services.ai as service_module

    _patched_provider(monkeypatch, service_module)
    db = test_session_factory()
    try:
        service = AIService(db)
        result = service.patch_configuration(
            settings.demo_merchant_id,
            _context(),
            AIConfigurationPatchIn(temperature=0.2, evidence_limit=5),
        )
        assert result.temperature == 0.2
        assert result.evidence_limit == 5
        assert result.effective_source == "database"
        assert result.synthetic_data_notice == AI_SYNTHETIC_NOTICE
        audit_count = db.scalar(
            select(func.count()).select_from(AIConfigurationAudit).where(
                AIConfigurationAudit.merchant_id == settings.demo_merchant_id
            )
        )
        assert audit_count == 1
    finally:
        db.rollback()
        db.close()


def test_provider_errors_are_sanitized_and_recorded(
    test_session_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import app.services.ai as service_module

    _patched_provider(monkeypatch, service_module)

    def failing_generate_json(**kwargs: object) -> GeminiResult:
        raise GeminiError("auth_failed", "AIzaSecretKeyMustNeverBeReturned")

    monkeypatch.setattr(service_module.gemini, "generate_json", failing_generate_json)
    db = test_session_factory()
    try:
        with pytest.raises(APIError) as exc:
            AIService(db).generate(
                    service_module.AIGenerateIn(prompt=f"Explain refunds {uuid4().hex}"),
                    _context(),

            )
        assert exc.value.status_code == 503
        assert exc.value.code == "auth_failed"
        assert "AIzaSecretKeyMustNeverBeReturned" not in json.dumps(exc.value.details or {})
        failed = db.scalar(
            select(func.count()).select_from(AIRequest).where(
                AIRequest.merchant_id == settings.demo_merchant_id,
                AIRequest.status == "failed",
            )
        )
        assert failed >= 1
    finally:
        db.rollback()
        db.close()


def test_stream_endpoint_emits_sse_and_finalizes_without_db_hold(
    client,
    test_session_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import app.api.v1.ai as api_module
    import app.services.ai as service_module

    _patched_provider(monkeypatch, service_module)
    monkeypatch.setattr(api_module, "SessionLocal", test_session_factory)
    monkeypatch.setattr(service_module, "SessionLocal", test_session_factory)
    monkeypatch.setattr(
        service_module.gemini,
        "stream_text",
        lambda **kwargs: iter(["Total is 12345 paise."]),
    )
    def detached_context_override() -> object:
        db = test_session_factory()
        try:
            return _context()
        finally:
            db.close()

    app.dependency_overrides[detached_ai_context] = detached_context_override

    response = client.post("/api/v1/ai/stream", json={"prompt": "Explain this payout in plain words."})
    assert response.status_code == 200
    assert "event: started" in response.text
    assert "event: delta" in response.text
    assert "event: completed" in response.text
    assert AI_SYNTHETIC_NOTICE in response.text
    assert GUARD_NOTICE in response.text
    assert "12345" not in response.text
    db = test_session_factory()
    try:
        streamed = db.scalar(
            select(AIRequest).where(
                AIRequest.merchant_id == settings.demo_merchant_id,
                AIRequest.status == "completed",
            ).order_by(AIRequest.created_at.desc())
        )
        assert streamed is not None
        usage_count = db.scalar(
            select(func.count()).select_from(AIUsageEvent).where(AIUsageEvent.request_id == streamed.id)
        )
        assert usage_count == 1
    finally:
        db.close()
