"""Select presentation blocks from the Assistant's guarded answer and scoped facts."""

from datetime import datetime

from app.schemas.assistant import AssistantStructuredResponse
from app.schemas.financial_answer import FinancialFact
from app.schemas.response_composition import (
    Calculation, Chart, Dataset, DateCell, Evidence, FactCell, Heading, LinkCell, ListBlock, Metric, PercentageCell,
    Prose, ResponseEnvelope, Table, TextCell, percentage_basis_points,
)
from app.services.conversation_intelligence import Depth

COMPOSED_DECISIONS = {"ALLOW_SUPPORTED", "ALLOW_WITH_LIMITATIONS"}


def compose_response(
    *, message_id: str, conversation_id: str, status: str, content: str,
    intent: str, mode: Depth, created_at: datetime,
    response: AssistantStructuredResponse | None = None,
    scoped_facts: tuple[FinancialFact, ...] = (),
) -> ResponseEnvelope:
    blocks = []
    facts = []
    refs = []
    datasets = []
    decision = "not_applicable"
    origin = "deterministic"
    cutoff = None

    def ident(name: str) -> str:
        return f"{message_id}:{name}"

    if response is None:
        blocks.append(Prose(id=ident("text"), type="paragraph", text=content[:2400]))
    else:
        cutoff = response.data_cutoff
        guard = response.validation.get("guard") or {}
        decision = str(guard.get("final_decision") or "not_evaluated")
        allowed = status in {"supported", "partially_supported"} and decision in COMPOSED_DECISIONS
        origin = str(response.validation.get("answer_origin") or (
            "gemini_generated" if response.provider_model and allowed else "deterministic"
        )) if allowed else "abstained"
        if allowed:
            evidence = {item.evidence_id: item for item in response.evidence}
            refs = list(dict.fromkeys(
                item.evidence_id for item in response.citations if item.evidence_id in evidence
            ))[:32]
            facts = [
                fact for fact in scoped_facts if fact.evidence_id in refs
                and not evidence[fact.evidence_id].untrusted
                and evidence[fact.evidence_id].verification_status == "verified"
                and evidence[fact.evidence_id].signals.get("amount_paise") == fact.amount_paise
                and evidence[fact.evidence_id].period_start == fact.start
                and evidence[fact.evidence_id].period_end == fact.end
            ]
            by_id = {fact.fact_id: fact for fact in facts}
            if "fact-current" in by_id and "fact-comparison" in by_id:
                rows = [
                    [TextCell(kind="text", value=fact.metric),
                     TextCell(kind="text", value=f"{fact.start} to {fact.end}"),
                     FactCell(kind="currency", fact_id=fact.fact_id)]
                    for fact in facts
                ]
                change = by_id.get("fact-change")
                baseline = by_id["fact-comparison"]
                if change and baseline.amount_paise:
                    rows.append([
                        TextCell(kind="text", value="Percentage change"),
                        TextCell(kind="text", value="Compared periods"),
                        PercentageCell(
                            kind="percentage", change_fact_id=change.fact_id,
                            baseline_fact_id=baseline.fact_id,
                            basis_points=percentage_basis_points(change.amount_paise, baseline.amount_paise),
                        ),
                    ])
                blocks.append(Table(id=ident("comparison"), type="comparison_table", title="Period comparison",
                                    columns=["Metric", "Period", "Value"], rows=rows, evidence_refs=refs[:16]))
            elif facts and all(fact.fact_id.startswith("fact-trend-") for fact in facts):
                dataset = Dataset(
                    id=ident("revenue-data"),
                    labels=[f"{fact.start} to {fact.end}" for fact in facts],
                    series={"Revenue": list(by_id)},
                )
                datasets.append(dataset)
                blocks.append(Chart(
                    id=ident("trend"), type="line_chart", title="Revenue trend", dataset_id=dataset.id,
                    summary="Revenue grouped by capture date in India Standard Time.",
                    x_field="label", y_fields=["Revenue"], evidence_refs=refs[:16],
                ))
            elif facts and all(fact.fact_id.startswith("fact-transaction-") for fact in facts):
                blocks.append(Table(
                    id=ident("transactions"), type="data_table", title="Recent failed transactions",
                    columns=["Record", "Date", "Status", "Amount"], evidence_refs=refs[:16],
                    rows=[[LinkCell(kind="record", evidence_id=fact.evidence_id),
                           DateCell(kind="date", value=fact.start), TextCell(kind="status", value="Failed"),
                           FactCell(kind="currency", fact_id=fact.fact_id)] for fact in facts],
                ))
            elif facts and all(fact.fact_id.startswith("fact-refund-method-") for fact in facts):
                blocks.append(Table(
                    id=ident("refunds"), type="comparison_table", title="Processed refunds by payment method",
                    columns=["Payment method", "Amount"], evidence_refs=refs[:16],
                    rows=[[TextCell(kind="text", value=fact.metric.removeprefix("Processed refunds via ")),
                           FactCell(kind="currency", fact_id=fact.fact_id)] for fact in facts],
                ))
            elif facts and facts[0].fact_id.startswith("fact-settlement-"):
                blocks.append(Calculation(
                    id=ident("breakdown"), type="financial_breakdown", title="Settlement calculation",
                    trace_id=facts[0].calculation_ref, fact_ids=list(by_id),
                    formula="Gross payments − refunds − processing fees − GST + signed adjustments = expected payout",
                    evidence_refs=refs[:16],
                ))
            elif facts:
                blocks.append(Metric(id=ident("metric"), type="metric_card" if len(facts) == 1 else "metric_grid",
                                     fact_ids=list(by_id)[:8], evidence_refs=refs[:16]))
            else:
                blocks.append(Prose(id=ident("summary"), type="paragraph", text=(response.answer_summary or content)[:2400]))
            if response.detailed_explanation and response.detailed_explanation != response.answer_summary:
                if mode in {"detailed", "deep_analysis"} and facts:
                    blocks.append(Heading(id=ident("context-heading"), type="heading", text="How to read this"))
                blocks.append(Prose(id=ident("explanation"), type="paragraph", text=response.detailed_explanation[:2400]))
            if refs and blocks[0].type != "data_table":
                blocks.append(Evidence(id=ident("sources"), type="evidence" if mode == "deep_analysis" else "citation",
                                       evidence_refs=refs[:8]))
            if mode in {"detailed", "deep_analysis"} and facts and response.suggested_followups:
                blocks.append(ListBlock(id=ident("follow-ups"), type="follow_up_questions",
                                        items=response.suggested_followups[:3]))
        else:
            message = {
                "provider_unavailable": "The provider is temporarily unavailable. A verified answer could not be prepared.",
                "conflicting_evidence": "The available records contain conflicting evidence.",
                "clarification_required": "Clarify the record or financial period to continue.",
            }.get(status, "There is insufficient verified evidence to answer this financial question.")
            blocks.append(Prose(id=ident("warning"), type="warning", text=message))
        for index, limitation in enumerate(dict.fromkeys(response.limitations[:8])):
            if limitation:
                blocks.append(Prose(id=ident(f"limit-{index}"), type="limitation", text=limitation[:2400]))
    return ResponseEnvelope(
        message_id=message_id, conversation_id=conversation_id, response_status=status,
        response_mode=mode, resolved_intent=intent, generated_at=created_at, data_as_of=cutoff,
        blocks=blocks, facts=facts, datasets=datasets, evidence_references=refs, validation_summary=decision,
        generation_origin=origin,
    )
