from datetime import date, datetime, timezone

import pytest

from app.knowledge.financial_answer import draft_errors, format_paise, render_facts, resolve_facts
from app.models.guard import GuardPolicy
from app.schemas.financial_answer import FinancialDraft, FinancialFact
from app.schemas.guard import GuardValidationIn
from app.services.guard import _decimal_value, _validate_core


FACT = FinancialFact(
    fact_id="change", metric="Revenue change", amount_paise=-2_061_300,
    start=date(2026, 12, 1), end=date(2026, 12, 4),
    comparison_start=date(2026, 11, 1), comparison_end=date(2026, 11, 30),
    evidence_id="change-evidence", calculation_ref="payment-period-totals",
    data_cutoff=datetime(2026, 12, 4, tzinfo=timezone.utc),
)


@pytest.mark.parametrize("text", ["-2,061,300 paise", "INR -20,613.00", "₹ -20,613.00"])
def test_signed_currency_normalization(text):
    assert _decimal_value(text) == (-2_061_300, "INR", False)
    assert format_paise(-2_061_300) == "INR -20,613.00"


@pytest.mark.parametrize(
    ("ids", "explanation", "expected"),
    [
        (["change"], "This comparison uses the recorded payments for both periods.", []),
        (["elsewhere"], "This comparison uses recorded payments.", ["invalid_fact_reference", "missing_primary_fact"]),
        (["change"], "Revenue rose because demand doubled.", ["unsupported_explanation"]),
        (["change"], "The comparison is for 2023.", ["unsupported_explanation"]),
    ],
)
def test_model_cannot_invent_amount_period_cause_or_reference(ids, explanation, expected):
    assert draft_errors(FinancialDraft(fact_ids=ids, explanation=explanation), [FACT]) == expected


@pytest.mark.parametrize("amount,owner,expected", [
    (-2_061_300, "test-merchant", "ALLOW_SUPPORTED"),
    (2_061_300, "test-merchant", "BLOCK_INVALID_RESPONSE"),
    (-2_061_300, "another-merchant", "BLOCK_UNAUTHORIZED"),
])
def test_signed_fact_is_checked_by_guard(amount, owner, expected):
    response = render_facts([FACT], "This comparison uses recorded payments.")
    payload = GuardValidationIn.model_validate({
        "answer_summary": response.answer_summary,
        "findings": [
            {**finding.model_dump(), "evidence_refs": finding.evidence_ids}
            for finding in response.findings
        ],
        "evidence": [{
            "evidence_id": "change-evidence", "source_ref": "payment-period-totals",
            "merchant_id": owner, "amount_paise": amount, "verification_status": "verified",
        }],
    })
    assert _validate_core("test-merchant", payload, GuardPolicy())["final_decision"] == expected


@pytest.mark.parametrize("text,expected", [
    ("The recorded period ended December 4, 2026.", "ALLOW_SUPPORTED"),
    ("The recorded period ended on 2026-12-09.", "REQUIRE_CLARIFICATION"),
])
def test_full_date_is_checked_as_a_date(text, expected):
    payload = GuardValidationIn.model_validate({
        "answer_summary": text,
        "period": {"start": "2026-12-01", "end": "2026-12-04"},
        "evidence": [{
            "evidence_id": "period", "source_ref": "payment-period-totals",
            "period_start": "2026-12-01", "period_end": "2026-12-04", "verification_status": "verified",
        }],
    })
    result = _validate_core("test-merchant", payload, GuardPolicy())
    assert result["final_decision"] == expected
    assert result["claims"][0]["claim_type"] == "date"


@pytest.mark.parametrize("second_valid,origin", [
    (True, "gemini_repaired"), (False, "deterministic_fallback"),
])
def test_at_most_one_repair_and_fallback_is_validated(second_valid, origin):
    calls, validations = [], []

    def generate(codes):
        calls.append(codes)
        selected = ["change"] if len(calls) == 2 and second_valid else ["unknown"]
        return FinancialDraft(fact_ids=selected, explanation="This comparison uses recorded payments.")

    def validate(answer, attempt):
        validations.append(attempt)
        assert answer.findings[0].amount_paise == FACT.amount_paise
        return {"final_decision": "ALLOW_SUPPORTED"}

    result = resolve_facts([FACT], generate, validate, lambda: False)
    assert len(calls) == 2
    assert calls[1] == ["invalid_fact_reference", "missing_primary_fact"]
    assert result.origin == origin
    assert validations == ([1] if second_valid else [2])
