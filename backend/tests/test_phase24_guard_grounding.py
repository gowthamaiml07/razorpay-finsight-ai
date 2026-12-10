from app.knowledge.rag import _flatten_paise
from app.models.guard import GuardPolicy
from app.schemas.guard import GuardValidationIn
from app.services.guard import _validate_core


def test_guard_reads_explicit_paise_after_a_settlement_reference():
    payload = GuardValidationIn.model_validate(
        {
            "answer_summary": "The payout for SET-2026-09-01 was 1777816 paise.",
            "evidence": [
                {
                    "evidence_id": "payout",
                    "source_ref": "SET-2026-09-01",
                    "amount_paise": 1777816,
                    "verification_status": "verified",
                },
                {
                    "evidence_id": "reference-only",
                    "source_ref": "SET-2026-09-01",
                    "excerpt": "Settlement SET-2026-09-01.",
                    "verification_status": "verified",
                },
            ],
        }
    )
    result = _validate_core("test-merchant", payload, GuardPolicy())

    assert result["final_decision"] == "ALLOW_SUPPORTED"
    assert result["claims"][0]["value_paise"] == 1777816
    assert result["conflicts"] == []


def test_guard_distinguishes_identical_tool_fields_from_separate_rows():
    tool_output = {"deductions": [{"amount_paise": 0}, {"amount_paise": 485319}]}
    entries = _flatten_paise(tool_output, "payout", include_path=True)
    evidence = [
        {
            "evidence_id": f"deduction-{index}",
            "source_ref": f"deterministic://payout#{entry['path']}",
            "amount_paise": entry["value_paise"],
            "verification_status": "verified",
        }
        for index, entry in enumerate(entries)
    ]
    payload = GuardValidationIn.model_validate(
        {"answer_summary": "The first deduction was 0 paise.", "evidence": evidence}
    )
    result = _validate_core("test-merchant", payload, GuardPolicy())

    assert result["final_decision"] == "ALLOW_SUPPORTED"
    assert result["conflicts"] == []
