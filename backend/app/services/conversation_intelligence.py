"""Deterministic, non-authoritative conversation routing for the Assistant."""

import re
from datetime import date, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from app.core.enums import PaymentMethod, PaymentStatus

Depth = Literal["auto", "concise", "detailed", "deep_analysis"]
Complexity = Literal["simple", "moderate", "complex", "multi_step"]
IST = ZoneInfo("Asia/Kolkata")
PROMPT_VERSION = "assistant-conversation-24.1a"


class Period(BaseModel):
    label: str
    start: date
    end: date


class CalculationSnapshot(BaseModel):
    period: Period
    payment_method: PaymentMethod | None
    transaction_status: PaymentStatus | None
    amount_paise: int


class ConversationState(BaseModel):
    version: int = 1
    updated_at: datetime
    intent: str
    period: Period | None = None
    comparison: Period | None = None
    payment_method: PaymentMethod | None = None
    transaction_status: PaymentStatus | None = None
    entities: dict[str, str] = Field(default_factory=dict)
    references: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list, max_length=12)
    depth: Depth = "auto"
    complexity: Complexity = "simple"
    objective: str = ""
    last_calculation: CalculationSnapshot | None = None


def normalize(text: str) -> str:
    text = " ".join(text.split())
    for original, translated in (
        ("இந்த மாதம்", "this month"), ("கடந்த மாதம்", "last month"),
        ("வருவாய்", "revenue"), ("பரிவர்த்தனை", "transactions"),
        ("இந்த வாரம்", "this week"), ("இன்று", "today"), ("நேற்று", "yesterday"),
        ("evlo", "how much"), ("indha maasam", "this month"),
        ("pona maasam", "last month"), ("indha vaaram", "this week"),
        ("mattum", "only"),
    ):
        text = re.sub(re.escape(original), translated, text, flags=re.I)
    return text


def resolve_period(text: str, today: date) -> Period | None:
    text = text.casefold()
    custom = re.search(r"(\d{4}-\d{2}-\d{2})\s*(?:to|through|\.\.|–)\s*(\d{4}-\d{2}-\d{2})", text)
    if custom:
        start, end = map(date.fromisoformat, custom.groups())
        if end < start:
            raise ValueError("The end date must be on or after the start date.")
        return Period(label="custom", start=start, end=end)
    month = today.replace(day=1)
    week = today - timedelta(days=today.weekday())
    quarter = today.replace(month=((today.month - 1) // 3) * 3 + 1, day=1)
    year = date(today.year - (today.month < 4), 4, 1)
    previous_month_end = month - timedelta(days=1)
    previous_quarter_end = quarter - timedelta(days=1)
    ranges = (
        (r"(?:previous|last) financial year", "previous_financial_year", date(year.year - 1, 4, 1), year - timedelta(days=1)),
        (r"(?:current|this) financial year", "current_financial_year", year, today),
        (r"(?:previous|last) quarter", "previous_quarter", previous_quarter_end.replace(month=((previous_quarter_end.month - 1) // 3) * 3 + 1, day=1), previous_quarter_end),
        (r"(?:current|this) quarter", "this_quarter", quarter, today),
        (r"(?:previous|last) month", "last_month", previous_month_end.replace(day=1), previous_month_end),
        (r"(?:current|this) month", "this_month", month, today),
        (r"(?:previous|last) week", "last_week", week - timedelta(days=7), week - timedelta(days=1)),
        (r"(?:current|this) week", "this_week", week, today),
        (r"last (?:seven|7) days", "rolling_7", today - timedelta(days=6), today),
        (r"last (?:thirty|30) days", "rolling_30", today - timedelta(days=29), today),
        (r"yesterday", "yesterday", today - timedelta(days=1), today - timedelta(days=1)),
        (r"today", "today", today, today),
    )
    matches = [(match.start(), label, start, end) for pattern, label, start, end in ranges if (match := re.search(rf"\b{pattern}\b", text))]
    if not matches:
        return None
    _, label, start, end = min(matches)
    return Period(label=label, start=start, end=end)


def classify(text: str) -> str:
    patterns = (
        ("general_conversation", r"^(hi|hello|hey|thanks|thank you|வணக்கம்)[!. ]*$"),
        ("unsupported", r"\b(execute|initiate|approve|transfer|delete)\s+(?:a\s+)?(?:payment|refund|transaction|settlement|record)"),
        ("general_explanation", r"^(?:(?:what is|define)\s+(?:(?:a|an|the)\s+)?(?:gst|upi|settlement|refund|invoice|reconciliation)|what does\s+(?:gst|upi)\s+mean)[?. ]*$"),
        ("document", r"\b(document|statement|pdf)\b"),
        ("refund", r"\brefunds?\b"),
        ("invoice", r"\b(invoices?|outstanding|overdue)\b"),
        ("payout", r"\bpayouts?\b"),
        ("settlement", r"\b(settlements?|reconciliation|reconcile)\b"),
        ("tax", r"\b(tax|gst)\b"),
        ("fee", r"\bfees?\b"),
        ("revenue", r"\b(revenue|sales|gross collections)\b"),
        ("transaction", r"\b(transactions?|payments?|upi)\b"),
        ("trend", r"\btrend\b"),
        ("evidence", r"\b(cite|citation|evidence|source)\b"),
    )
    return next((intent for intent, pattern in patterns if re.search(pattern, text, re.I)), "financial_question")


def plan(text: str, previous: ConversationState | None, requested: Depth, now: datetime) -> tuple[ConversationState, str | None]:
    intent = classify(text)
    if re.search(r"\b(settlements?|reconcile)\b", text, re.I) and intent == "payout":
        intent = "settlement"
    followup = bool(re.search(r"\b(it|that|those|this amount|same period|previous one|only|contributed most)\b|^\s*(compare|and |why did)", text, re.I))
    comparison = bool(re.search(r"\b(compare|versus|vs|increase|decrease|change|contributed)\b", text, re.I))
    inherited = previous if previous and followup and intent in {previous.intent, "financial_question", "evidence", "transaction"} else None
    if inherited:
        intent = inherited.intent
    complexity: Complexity = "multi_step" if re.search(r"\b(compare.*why|contributed most)\b", text, re.I) else "complex" if comparison else "moderate" if intent in {"settlement", "document", "trend"} else "simple"
    depth: Depth = requested if requested != "auto" else {"simple": "concise", "moderate": "detailed", "complex": "detailed", "multi_step": "deep_analysis"}[complexity]
    state = ConversationState(
        version=previous.version + 1 if previous else 1,
        updated_at=now, intent=intent, complexity=complexity, depth=depth,
        objective=inherited.objective if inherited else intent,
    )
    if inherited:
        state.period, state.comparison = inherited.period, inherited.comparison
        state.entities, state.references = dict(inherited.entities), list(inherited.references)
        state.evidence_ids = list(inherited.evidence_ids)
        state.last_calculation = inherited.last_calculation
        state.payment_method, state.transaction_status = inherited.payment_method, inherited.transaction_status
    elif previous and re.search(r"\bsame period\b", text, re.I):
        state.period = previous.period
    try:
        today = now.astimezone(IST).date()
        compared = re.split(r"\b(?:with|versus|vs\.?|against)\s+", text, maxsplit=1, flags=re.I) if comparison else [text]
        specified = resolve_period(compared[0], today)
        if len(compared) == 2:
            state.comparison = resolve_period(compared[1], today) or state.comparison
        elif inherited and comparison and specified:
            state.comparison, specified = specified, None
        state.period = specified or state.period
    except ValueError:
        return state, "Which date range should I use? Enter a valid start and end date in YYYY-MM-DD format."
    if comparison and state.period and not state.comparison:
        days = (state.period.end - state.period.start).days + 1
        state.comparison = Period(label="previous_equivalent", start=state.period.start - timedelta(days=days), end=state.period.start - timedelta(days=1))
    state.payment_method = next((method for method in PaymentMethod if re.search(rf"\b{re.escape(method.value)}\b", text, re.I)), state.payment_method)
    state.transaction_status = next((status for status in (PaymentStatus.PARTIALLY_REFUNDED, *PaymentStatus) if re.search(rf"\b{re.escape(status.value)}\b", text, re.I)), state.transaction_status)
    return state, None
