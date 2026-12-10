from datetime import date, datetime, timezone

import pytest
from pydantic import ValidationError

from app.schemas.financial_answer import FinancialFact
from app.schemas.response_composition import ResponseEnvelope, percentage_basis_points
from app.services.response_composition import compose_response


NOW = datetime(2026, 12, 5, tzinfo=timezone.utc)
DAY = date(2026, 12, 5)


def payload(block):
    return {
        "message_id": "message", "conversation_id": "conversation",
        "response_status": "supported", "response_mode": "detailed", "resolved_intent": "revenue",
        "generated_at": NOW, "validation_summary": "ALLOW_SUPPORTED", "generation_origin": "gemini_generated",
        "blocks": [{"id": "block", **block}], "evidence_references": ["source"],
        "facts": [FinancialFact(fact_id="fact", metric="Revenue", amount_paise=125,
                                start=DAY, end=DAY, evidence_id="source", calculation_ref="trace", data_cutoff=NOW)],
        "datasets": [{"id": "dataset", "labels": ["Date"], "series": {"Revenue": ["fact"]}}],
    }


@pytest.mark.parametrize("block", [
    *({"type": kind, "text": "Recorded activity"} for kind in
      ["paragraph", "insight", "recommendation", "warning", "limitation", "heading"]),
    *({"type": kind, "items": ["Review recorded activity"]} for kind in
      ["bullet_list", "numbered_list", "follow_up_questions"]),
    *({"type": kind, "fact_ids": ["fact"]} for kind in ["metric_card", "metric_grid"]),
    *({"type": kind, "title": "Values", "columns": ["Amount"],
       "rows": [[{"kind": "currency", "fact_id": "fact"}]]} for kind in ["data_table", "comparison_table"]),
    *({"type": kind, "title": "Total", "trace_id": "trace", "fact_ids": ["fact"], "formula": "Sum"}
      for kind in ["calculation", "financial_breakdown"]),
    *({"type": kind, "evidence_refs": ["source"]} for kind in ["evidence", "citation"]),
    {"type": "divider"},
    *({"type": kind, "dataset_id": "dataset", "title": "Trend", "summary": "Recorded figures",
       "x_field": "label", "y_fields": ["Revenue"]} for kind in
      ["line_chart", "bar_chart", "donut_chart", "waterfall_chart"]),
])
def test_supported_blocks_round_trip(block):
    envelope = ResponseEnvelope.model_validate(payload(block))
    assert ResponseEnvelope.model_validate_json(envelope.model_dump_json()) == envelope


@pytest.mark.parametrize("block", [
    {"type": "html", "html": "<script>"},
    {"type": "paragraph"},
    {"type": "paragraph", "text": "[[fact:foreign]]"},
    {"type": "metric_card", "fact_ids": ["foreign"]},
    {"type": "citation", "evidence_refs": ["foreign"]},
    {"type": "calculation", "title": "Total", "trace_id": "wrong", "formula": "Sum", "fact_ids": ["fact"]},
    {"type": "line_chart", "title": "Trend", "summary": "Amounts", "dataset_id": "dataset",
     "x_field": "label", "y_fields": ["Wrong field"]},
    {"type": "line_chart", "title": "Trend", "summary": "Amounts", "dataset_id": "foreign",
     "x_field": "label", "y_fields": ["Revenue"]},
    {"type": "comparison_table", "title": "Comparison", "columns": ["Change"], "rows": [[
        {"kind": "percentage", "change_fact_id": "fact", "baseline_fact_id": "fact", "basis_points": 9}
    ]]},
    {"type": "follow_up_questions", "items": ["Question"] * 4},
])
def test_rejects_invalid_blocks(block):
    with pytest.raises(ValidationError):
        ResponseEnvelope.model_validate(payload(block))


def test_unsupported_schema_and_sign_preserving_rounding():
    with pytest.raises(ValidationError):
        ResponseEnvelope.model_validate({**payload({"type": "divider"}), "schema_version": "9"})
    assert percentage_basis_points(-1, 32) == -313


def test_definition_is_one_plain_paragraph():
    envelope = compose_response(
        message_id="message", conversation_id="conversation", status="completed", content="A settlement records a payout.",
        intent="general_explanation", mode="concise", created_at=NOW,
    )
    assert [block.type for block in envelope.blocks] == ["paragraph"]
    assert envelope.facts == []


@pytest.mark.parametrize(("text", "contains_figures"), [
    ("The document itemizes billed goods and records payment terms.", False),
    ("This invoice was issued on the second of May [1].", True),
    ("The document shows ₹ without a verified amount.", True),
])
def test_document_scope_rejects_unverified_figures(text, contains_figures):
    from app.knowledge.rag import RAGGenerationService
    from app.schemas.rag import RAGModelOutput

    answer = RAGModelOutput(answer_status="supported", answer_summary=text, detailed_explanation="")
    assert RAGGenerationService._has_document_figures(answer) is contains_figures
