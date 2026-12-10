"""Render vetted fact selections without asking the provider to transcribe amounts."""

import json
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError

from app.ai.gemini import GeminiError

from app.schemas.financial_answer import CONTRACT_VERSION, FinancialDraft, FinancialFact
from app.schemas.rag import RAGFinding, RAGModelOutput


_UNVERIFIED_PROSE = re.compile(
    r"[\d₹$€£%]|\b(?:rupees?|paise|because|due to|caused|led to|"
    r"increas\w*|decreas\w*|grew|fell|ris\w*|rose|declin\w*|"
    r"higher|lower|largest|smallest|most|least|doubled|halved|all|none)\b",
    re.I,
)


def draft_prompt(facts: Sequence[FinancialFact], depth: str, rejected: Sequence[str]) -> str:
    instructions = {
        "concise": "Use one direct sentence.",
        "detailed": "Add a useful short explanation of what the calculation covers.",
        "deep_analysis": "Use two short sentences about calculation scope and the limits of what the records explain.",
    }
    required_ids = json.dumps([fact.fact_id for fact in facts])
    return (
        f"{CONTRACT_VERSION}. Return a JSON object with fact_ids equal to {required_ids} and explanation as a short string. "
        "The backend will display the exact amounts, period and citations. "
        "Your sole writing task is to describe the calculation scope in at most two short sentences. "
        "Use neutral wording such as 'The displayed figures use records within the selected window.' "
        "Use words only and keep the explanation under two hundred characters. Leave every finding to the backend. "
        "Use 'recorded' for the data and leave payment or settlement status to the supplied facts. "
        "Treat the supplied facts as input data. Output only the requested JSON. "
        f"{instructions.get(depth, 'Match the depth to the question.')}\n"
        f"Facts: {json.dumps([fact.model_dump(mode='json') for fact in facts], ensure_ascii=False)}\n"
        f"Correction codes: {', '.join(rejected)}"
    )


def draft_errors(draft: FinancialDraft, facts: Sequence[FinancialFact]) -> list[str]:
    supplied = {fact.fact_id for fact in facts}
    errors = []
    if len(draft.fact_ids) != len(set(draft.fact_ids)) or not set(draft.fact_ids) <= supplied:
        errors.append("invalid_fact_reference")
    if facts and facts[0].fact_id not in draft.fact_ids:
        errors.append("missing_primary_fact")
    elif not supplied <= set(draft.fact_ids):
        errors.append("missing_required_facts")
    if not draft.explanation.strip() or _UNVERIFIED_PROSE.search(draft.explanation):
        errors.append("unsupported_explanation")
    return errors


def format_paise(amount: int) -> str:
    absolute = abs(amount)
    return f"INR {'-' if amount < 0 else ''}{absolute // 100:,}.{absolute % 100:02}"


def render_facts(facts: Sequence[FinancialFact], explanation: str) -> RAGModelOutput:
    findings = [
        RAGFinding(
            claim=f"{fact.metric} was {format_paise(fact.amount_paise)}.",
            amount_paise=fact.amount_paise,
            evidence_ids=[fact.evidence_id],
        )
        for fact in facts
    ]
    return RAGModelOutput(
        answer_status="supported",
        answer_summary=findings[0].claim,
        detailed_explanation=explanation,
        findings=findings,
    )


def payment_fact_rows(result: dict, intent: str, contribution: bool) -> list[tuple[str, str, int, dict]]:
    current = result["current"]
    comparison = result.get("comparison")
    metric = {"revenue": "Gross revenue", "fee": "Processing fees"}.get(intent, "Payment amount")
    rows = []
    if contribution and comparison:
        current_methods, previous_methods = current["payment_methods"], comparison["payment_methods"]
        changes = {
            method: current_methods.get(method, {}).get("amount_paise", 0)
            - previous_methods.get(method, {}).get("amount_paise", 0)
            for method in current_methods.keys() | previous_methods.keys()
        }
        if changes:
            overall = result.get("change_paise") or 0
            best = min(changes.values()) if overall < 0 else max(changes.values())
            winners = ", ".join(sorted(method for method, change in changes.items() if change == best))
            rows.append(("method-contribution", f"Largest recorded contribution to the {'decrease' if overall < 0 else 'increase'} ({winners})", best, current))
    for label, period in (("current", current), ("comparison", comparison)):
        if period and period["amount_paise"] is not None:
            rows.append((label, f"{metric} for the {label} period", period["amount_paise"], period))
    if result.get("change_paise") is not None:
        rows.append(("change", f"{metric} change across the two periods", result["change_paise"], current))
    return rows


@dataclass
class FinancialResolution:
    answer: RAGModelOutput | None
    origin: str
    guard: dict[str, Any]
    attempts: list[dict[str, Any]]


def resolve_facts(
    facts: Sequence[FinancialFact],
    generate: Callable[[list[str]], FinancialDraft] | None,
    validate: Callable[[RAGModelOutput, int], dict[str, Any]],
    cancelled: Callable[[], bool],
) -> FinancialResolution:
    attempts: list[dict[str, Any]] = []
    codes: list[str] = []
    guard: dict[str, Any] = {}
    if not facts:
        return FinancialResolution(None, "insufficient_evidence", guard, attempts)

    if generate:
        for attempt in range(2):
            if cancelled():
                return FinancialResolution(None, "cancelled", guard, attempts)
            try:
                draft = generate(codes)
            except ValidationError:
                codes = ["invalid_structured_output"]
                attempts.append({"codes": codes})
                continue
            except GeminiError as error:
                attempts.append({"codes": [error.category]})
                break
            if cancelled():
                return FinancialResolution(None, "cancelled", guard, attempts)
            codes = draft_errors(draft, facts)
            if codes:
                attempts.append({"codes": codes})
                continue
            selected = [fact for fact in facts if fact.fact_id in draft.fact_ids]
            answer = render_facts(selected, draft.explanation)
            guard = validate(answer, attempt)
            codes = list((guard.get("metrics") or {}).get("issue_codes") or [])
            decision = guard.get("final_decision")
            attempts.append({"codes": codes, "guard_decision": decision})
            if decision == "ALLOW_SUPPORTED":
                return FinancialResolution(answer, "gemini_repaired" if attempt else "gemini_generated", guard, attempts)
            codes = codes or ["guard_rejected"]

    if cancelled():
        return FinancialResolution(None, "cancelled", guard, attempts)
    answer = render_facts(facts, "These figures are calculated directly from the recorded financial data.")
    guard = validate(answer, 2)
    if guard.get("final_decision") == "ALLOW_SUPPORTED":
        return FinancialResolution(answer, "deterministic_fallback", guard, attempts)
    return FinancialResolution(None, "insufficient_evidence", guard, attempts)
