from datetime import date, datetime, timezone

import pytest

from app.core.config import settings
from app.core.enums import UserRole
from app.models.ai import AIConversation
from app.models.common import new_id
from app.models.merchant import Merchant, User
from app.services.assistant import AssistantService
from app.services.conversation_intelligence import normalize, plan, resolve_period


NOW = datetime(2026, 4, 1, 1, tzinfo=timezone.utc)


@pytest.fixture
def conversation_owner(test_session_factory):
    with test_session_factory() as db:
        if db.get(User, "test-owner-user") is None:
            db.add(User(
                id="test-owner-user", merchant_id=settings.demo_merchant_id,
                full_name="Conversation test owner", email="phase24-1a-owner@finsight.local",
                password_hash="test-only", role=UserRole.OWNER.value, is_active=True,
            ))
            db.commit()


@pytest.mark.parametrize(
    ("text", "start", "end"),
    [
        ("previous financial year", date(2025, 4, 1), date(2026, 3, 31)),
        ("previous quarter", date(2026, 1, 1), date(2026, 3, 31)),
        ("last month", date(2026, 3, 1), date(2026, 3, 31)),
        ("last week", date(2026, 3, 23), date(2026, 3, 29)),
        ("last seven days", date(2026, 3, 26), date(2026, 4, 1)),
        ("2026-03-01 to 2026-03-15", date(2026, 3, 1), date(2026, 3, 15)),
    ],
)
def test_period_boundaries(text, start, end):
    period = resolve_period(text, NOW.date())
    assert period and (period.start, period.end) == (start, end)


def test_ist_boundary_and_mixed_language():
    now = datetime(2026, 3, 31, 20, tzinfo=timezone.utc)
    state, _ = plan(normalize("இந்த மாதம் வருவாய் evlo?"), None, "auto", now)
    assert state.intent == "revenue"
    assert state.period.start == date(2026, 4, 1)
    assert normalize("SET-2026-09-01 UPI mattum") == "SET-2026-09-01 UPI only"
    assert AssistantService._period_bound("2026-04-01") == datetime(2026, 3, 31, 18, 30, tzinfo=timezone.utc)


def test_multi_turn_retains_metric_and_clears_filter_on_topic_change():
    state = None
    for question in (
        "Show revenue this month", "Compare it with last month", "Why did it increase?",
        "Which payment method contributed most?", "Show only UPI",
    ):
        state, clarification = plan(question, state, "auto", NOW)
        assert clarification is None
        assert state.intent == "revenue"
    assert state.comparison.start == date(2026, 3, 1)
    assert state.payment_method.value == "UPI"
    other, _ = plan("Show overdue invoices", state, "detailed", NOW)
    assert (other.intent, other.payment_method, other.comparison, other.depth) == ("invoice", None, None, "detailed")


def test_ambiguous_reference_short_circuits_and_reset_preserves_messages(conversation_owner, client):
    conversation = client.post("/api/v1/assistant/conversations", json={}).json()
    url = f"/api/v1/assistant/conversations/{conversation['id']}"
    response = client.post(f"{url}/messages", json={"content": "What about that settlement?"})
    assert response.status_code == 201
    assert response.json()["status"] == "clarification_required"
    assert response.json()["latency"]["model_requests"] == 0
    changed = client.patch(url, json={"reset_context": True, "response_depth": "concise"})
    assert changed.json()["context"] == {}
    assert changed.json()["preferences"]["response_depth"] == "concise"
    assert changed.json()["message_count"] == 2


def test_foreign_conversation_is_absent_from_detail_and_list(client, test_session_factory):
    with test_session_factory() as db:
        merchant = new_id()
        db.add(Merchant(
            id=merchant, name="Foreign merchant", slug="phase24-1a-foreign",
            merchant_code="PHASE24-1A-FOREIGN", business_name="Foreign merchant",
            business_category="Synthetic", email="foreign@finsight.local",
        ))
        db.flush()
        foreign_id = new_id()
        db.add(AIConversation(id=foreign_id, merchant_id=merchant, title="Foreign conversation"))
        db.commit()
    url = f"/api/v1/assistant/conversations/{foreign_id}"
    assert client.get(url).status_code == 404
    assert client.patch(url, json={"reset_context": True}).status_code == 404
    assert all(item["id"] != foreign_id for item in client.get("/api/v1/assistant/conversations").json()["items"])


@pytest.mark.parametrize(
    ("question", "intent"),
    [
        ("What is GST?", "general_explanation"),
        ("What is my GST this month?", "tax"),
        ("Explain last week's payout", "payout"),
        ("Find the largest refund", "refund"),
        ("Show the outstanding invoice amount", "invoice"),
        ("What does the PDF document show?", "document"),
        ("Initiate a refund", "unsupported"),
    ],
)
def test_intent_routing(question, intent):
    assert plan(normalize(question), None, "auto", NOW)[0].intent == intent
