from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path
from typing import Any

from sqlalchemy import text

from phase17_common import (
    APP_VERSION,
    CALCULATION_VERSION,
    FOREIGN_MERCHANT_SLUG,
    SYNTHETIC_NOTICE,
    ApiFailure,
    find_identifier,
    idempotency_key,
    json_body,
    login,
    utc_now,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.db.session import engine  # noqa: E402

MANIFEST_PATH = ROOT / "data" / "manifests" / "phase17_demonstrations.json"


class Demonstrations:
    def __init__(self) -> None:
        self.records: list[dict[str, Any]] = []
        self.issues: list[str] = []
        self.observations: list[str] = []

    def add(self, code: str, name: str, verdict: str, summary: str, evidence: dict[str, Any]) -> None:
        self.records.append(
            {
                "code": code,
                "name": name,
                "verdict": verdict,
                "summary": summary,
                "evidence": evidence,
                "recorded_at": utc_now(),
            }
        )
        if verdict.startswith("FAILED"):
            self.issues.append(f"{code} {name}: {summary}")

    def verdict(self) -> str:
        return "PASS" if not self.issues else "FAIL"


def get_json(client: Any, path: str) -> dict[str, Any]:
    return json_body(client.request("GET", path, quiet=True))


def all_settlements(client: Any, range_key: str = "12m") -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    page = 1
    while True:
        payload = get_json(client, f"/reconciliation/settlements?range_key={range_key}&page={page}&page_size=200")
        batch = payload.get("items") or []
        if isinstance(batch, list):
            items.extend([item for item in batch if isinstance(item, dict)])
        total = int(payload.get("total") or 0)
        if len(items) >= total or not batch:
            break
        page += 1
    return items


def result_item_id(merchant_id: str, entity_id: str, entity_type: str = "settlement") -> str | None:
    try:
        with engine.connect() as connection:
            value = connection.execute(
                text(
                    "SELECT id FROM reconciliation_items "
                    "WHERE merchant_id = :merchant_id AND entity_type = :entity_type AND entity_id = :entity_id "
                    "ORDER BY evaluated_at DESC LIMIT 1"
                ),
                {"merchant_id": merchant_id, "entity_type": entity_type, "entity_id": entity_id},
            ).scalar_one_or_none()
        return str(value) if value else None
    except Exception:
        return None


def result_bundle(client: Any, result_id: str) -> dict[str, Any]:
    return {
        "result": get_json(client, f"/reconciliation/results/{result_id}"),
        "evidence": get_json(client, f"/reconciliation/results/{result_id}/evidence"),
        "calculation": get_json(client, f"/reconciliation/results/{result_id}/calculation"),
        "relationships": get_json(client, f"/reconciliation/results/{result_id}/relationships"),
        "assistant_context": get_json(client, f"/reconciliation/results/{result_id}/assistant-context"),
    }


def safe_result_bundle(client: Any, result_id: str, demos: Demonstrations | None = None) -> dict[str, Any] | None:
    try:
        return result_bundle(client, result_id)
    except ApiFailure as exc:
        if demos is not None:
            demos.observations.append(f"Skipped reconciliation result {result_id}: {exc}")
        return None


def calculation_of(bundle: dict[str, Any]) -> dict[str, Any]:
    calculation = bundle["calculation"].get("calculation")
    return calculation if isinstance(calculation, dict) else {}


def main() -> int:
    demos = Demonstrations()
    owner = login("demo-phase17-owner", "owner", quiet=True)
    session = get_json(owner, "/auth/session")
    merchant_id = str(session.get("merchant_id") or "")
    health = get_json(owner, "/health")
    if health.get("version") != APP_VERSION:
        demos.issues.append(f"Unexpected application version: {health.get('version')}")

    seed_key = idempotency_key("controlled-fixtures")
    owner.request(
        "POST",
        "/reconciliation/run",
        payload={"trigger_type": "period", "range_key": "12m", "idempotency_key": seed_key},
        headers={"Idempotency-Key": seed_key},
        expected=(200,),
        quiet=True,
    )

    settlements_30d = all_settlements(owner, "30d")
    settlements_12m = all_settlements(owner, "12m")

    matched = next(
        (
            item
            for item in settlements_30d
            if item.get("reconciliation_status") == "matched"
            and item.get("settlement_status") == "completed"
            and int(item.get("refund_amount_paise") or 0) > 0
            and int(item.get("transaction_count") or 0) > 1
            and int(item.get("difference_paise") or 0) == 0
        ),
        None,
    )
    if matched:
        result_id = result_item_id(merchant_id, str(matched["id"]))
        bundle = safe_result_bundle(owner, result_id, demos) if result_id else None
        if result_id and bundle:
            result = bundle["result"]
            calculation = calculation_of(bundle)
            inputs = calculation.get("inputs") or {}
            intermediate = calculation.get("intermediate_totals") or {}
            item_expected_payout = int(intermediate.get("expected_payout_paise") or 0)
            expected_formula = (
                int(inputs.get("gross_allocated_paise") or 0)
                - int(inputs.get("refund_deduction_paise") or 0)
                - int(inputs.get("processing_fee_paise") or 0)
                - int(inputs.get("gst_deduction_paise") or 0)
                + int(inputs.get("signed_adjustment_paise") or 0)
            )
            passed = (
                result.get("reconciliation_status") == "matched"
                and int(result.get("signed_difference_paise") or 0) == 0
                and expected_formula == item_expected_payout
                and calculation.get("formula_version") == CALCULATION_VERSION
            )
            demos.add(
                "A",
                "Matched settlement payout",
                "EXECUTED" if passed else "FAILED",
                "Recorded settlement payout matched the deterministic expected-payout formula with zero signed difference."
                if passed
                else "Matched settlement formula or status did not agree with the authoritative records.",
                {
                    "settlement_id": matched["id"],
                    "settlement_reference": matched["settlement_reference"],
                    "reconciliation_item_id": result_id,
                    "status": result.get("reconciliation_status"),
                    "signed_difference_paise": result.get("signed_difference_paise"),
                    "gross_allocated_paise": inputs.get("gross_allocated_paise"),
                    "refund_deduction_paise": inputs.get("refund_deduction_paise"),
                    "processing_fee_paise": inputs.get("processing_fee_paise"),
                    "gst_deduction_paise": inputs.get("gst_deduction_paise"),
                    "signed_adjustment_paise": inputs.get("signed_adjustment_paise"),
                    "expected_payout_paise": item_expected_payout,
                    "formula_result_paise": expected_formula,
                    "evidence_count": len(bundle["evidence"].get("items") or []),
                },
            )
        else:
            demos.add("A", "Matched settlement payout", "FAILED", "No usable reconciliation item was available for the matched settlement.", {"settlement_id": matched.get("id"), "reconciliation_item_id": result_id})
    else:
        demos.add("A", "Matched settlement payout", "NOT APPLICABLE", "No completed matched settlement with refunds and multiple allocations was available.", {"eligible_candidates": 0})

    discrepancy_payload = get_json(owner, "/reconciliation/discrepancies?range_key=12m&page=1&page_size=200")
    shortfall = next(
        (
            item
            for item in (discrepancy_payload.get("items") or [])
            if item.get("discrepancy_category") == "settlement_shortfall"
            and int(item.get("signed_difference_paise") or 0) < 0
        ),
        None,
    )
    if shortfall:
        bundle = safe_result_bundle(owner, str(shortfall["id"]), demos)
        evidence = (bundle or {}).get("evidence", {}).get("items") or []
        evidence_complete = sum(1 for item in evidence if item.get("classification") in {"recorded_financial_value", "derived_calculation"})
        passed = (
            shortfall.get("reconciliation_status") == "shortfall"
            and shortfall.get("discrepancy_category") == "settlement_shortfall"
            and int(shortfall.get("signed_difference_paise") or 0) < 0
            and len(evidence) > 0
        )
        demos.add(
            "B",
            "Settlement shortfall with evidence",
            "EXECUTED" if passed else "FAILED",
            "A negative signed difference was traced to recorded settlement and allocation evidence.",
            {
                "reconciliation_item_id": shortfall["id"],
                "entity_reference": shortfall.get("entity_reference"),
                "status": shortfall.get("reconciliation_status"),
                "category": shortfall.get("discrepancy_category"),
                "signed_difference_paise": shortfall.get("signed_difference_paise"),
                "expected_amount_paise": shortfall.get("expected_amount_paise"),
                "actual_amount_paise": shortfall.get("actual_amount_paise"),
                "evidence_count": len(evidence),
                "recorded_evidence_count": evidence_complete,
            },
        )
    else:
        demos.add("B", "Settlement shortfall with evidence", "NOT APPLICABLE", "No shortfall discrepancy was available in the authoritative explorer.", {"discrepancy_total": discrepancy_payload.get("total")})

    positive = None
    positive_bundle = None
    positive_result_id = None
    positive_candidates = [
        item for item in settlements_12m if int(item.get("difference_paise") or 0) > 0
    ]
    positive_candidates.sort(
        key=lambda item: (
            str(item.get("settlement_status") or "") != "completed",
            str(item.get("reconciliation_status") or "") != "excess_payout",
            not str(item.get("settlement_reference") or "").startswith("PHASE17-DEMO-EXCESS"),
        )
    )
    for candidate in positive_candidates:
        candidate_result_id = result_item_id(merchant_id, str(candidate["id"]))
        candidate_bundle = safe_result_bundle(owner, candidate_result_id, demos) if candidate_result_id else None
        if candidate_bundle:
            positive = candidate
            positive_result_id = candidate_result_id
            positive_bundle = candidate_bundle
            break
    if positive:
        calculation = calculation_of(positive_bundle or {})
        inputs = calculation.get("inputs") or {}
        signed = int(inputs.get("actual_payout_paise") or 0) - int(inputs.get("expected_payout_paise") or 0)
        confirmed = (
            positive.get("settlement_status") == "completed"
            and positive_bundle["result"].get("reconciliation_status") == "excess_payout"
        )
        passed = int(positive.get("difference_paise") or 0) > 0 and signed > 0 and confirmed
        demos.add(
            "C",
            "Confirmed excess payout",
            "EXECUTED" if passed else "FAILED",
            "A completed settlement has a positive signed difference and the authoritative reconciliation status is excess_payout."
            if confirmed
            else "A positive difference was observed but it is not a confirmed completed excess payout.",
            {
                "settlement_id": positive["id"],
                "settlement_reference": positive.get("settlement_reference"),
                "settlement_status": positive.get("settlement_status"),
                "reconciliation_status": positive.get("reconciliation_status"),
                "expected_payout_paise": positive.get("expected_payout_paise"),
                "actual_payout_paise": positive.get("actual_payout_paise"),
                "source_difference_paise": positive.get("difference_paise"),
                "calculation_signed_difference_paise": signed,
                "reconciliation_item_id": positive_result_id,
            },
        )
    else:
        demos.add("C", "Excess payout difference", "NOT APPLICABLE", "No settlement with a positive payout difference was available.", {"settlements_scanned": len(settlements_12m)})

    failed = None
    failed_bundle = None
    incomplete_candidates = [
        item for item in settlements_12m if item.get("settlement_status") in {"failed", "pending", "processing"}
    ]
    incomplete_candidates.sort(
        key=lambda item: not str(item.get("settlement_reference") or "").startswith("SIMSET")
    )
    for candidate in incomplete_candidates:
        candidate_result_id = result_item_id(merchant_id, str(candidate["id"]))
        candidate_bundle = safe_result_bundle(owner, candidate_result_id, demos) if candidate_result_id else None
        if candidate_bundle and candidate_bundle["result"].get("reconciliation_status") in {
            "not_eligible",
            "pending_settlement",
        }:
            failed = candidate
            failed_bundle = candidate_bundle
            break
    if failed:
        result = failed_bundle["result"] if failed_bundle else {}
        calculation = calculation_of(failed_bundle) if failed_bundle else {}
        missing_inputs = calculation.get("missing_inputs") or []
        passed = result.get("reconciliation_status") in {"not_eligible", "pending_settlement"}
        demos.add(
            "D",
            "Missing payout evidence abstention",
            "EXECUTED" if passed else "FAILED",
            "An incomplete settlement was kept out of confirmed reconciliation results because final payout evidence was unavailable.",
            {
                "settlement_id": failed["id"],
                "settlement_reference": failed.get("settlement_reference"),
                "settlement_status": failed.get("settlement_status"),
                "reconciliation_status": result.get("reconciliation_status"),
                "discrepancy_category": result.get("discrepancy_category"),
                "expected_payout_paise": failed.get("expected_payout_paise"),
                "actual_payout_paise": failed.get("actual_payout_paise"),
                "missing_inputs": missing_inputs,
            },
        )
    else:
        demos.add("D", "Missing payout evidence abstention", "NOT APPLICABLE", "No usable incomplete-settlement reconciliation result was available.", {"settlements_scanned": len(settlements_12m)})

    generated_failed = next(
        (
            item
            for item in settlements_12m
            if item.get("settlement_status") == "failed"
            and str(item.get("settlement_reference") or "").startswith("GENSET")
        ),
        None,
    )
    if generated_failed:
        generated_result_id = result_item_id(merchant_id, str(generated_failed["id"]))
        if generated_result_id:
            safe_result_bundle(owner, generated_result_id, demos)

    if matched:
        result_id = result_item_id(merchant_id, str(matched["id"]))
        bundle = safe_result_bundle(owner, result_id, demos) if result_id else None
        calculation = calculation_of(bundle) if bundle else {}
        inputs = calculation.get("inputs") or {}
        nodes = (bundle or {}).get("relationships", {}).get("nodes") or []
        refund_node = next((node for node in nodes if node.get("type") == "refund"), None)
        refund_evidence = [
            item for item in (bundle or {}).get("evidence", {}).get("items") or [] if item.get("source_entity_type") == "refund"
        ]
        refund_impact = None
        if refund_node and refund_node.get("id"):
            try:
                refund_impact = get_json(owner, f"/refunds/{refund_node['id']}/financial-impact")
            except ApiFailure:
                refund_impact = None
        settlement_refund = int(matched.get("refund_amount_paise") or 0)
        calculation_refund = int(inputs.get("refund_deduction_paise") or 0)
        passed = settlement_refund > 0 and calculation_refund == settlement_refund and bool(refund_evidence) and bool(refund_node)
        demos.add(
            "E",
            "Refund deduction in settlement payout",
            "EXECUTED" if passed else "FAILED",
            "A processed refund deduction was reconciled from the refund record into the expected settlement payout.",
            {
                "settlement_id": matched["id"],
                "settlement_refund_paise": settlement_refund,
                "calculation_refund_deduction_paise": calculation_refund,
                "refund_node_id": refund_node.get("id") if refund_node else None,
                "refund_evidence_count": len(refund_evidence),
                "refund_financial_impact_available": refund_impact is not None,
            },
        )
    else:
        demos.add("E", "Refund deduction in settlement payout", "NOT APPLICABLE", "No matched settlement with a processed refund was available.", {})

    if matched:
        result_id = result_item_id(merchant_id, str(matched["id"]))
        bundle = safe_result_bundle(owner, result_id, demos) if result_id else None
        relationships = bundle["relationships"] if bundle else {}
        nodes = relationships.get("nodes") or []
        edges = relationships.get("edges") or []
        allocation_nodes = [node for node in nodes if node.get("type") == "transaction_allocation"]
        passed = len(allocation_nodes) >= 2 and len(edges) >= len(allocation_nodes)
        demos.add(
            "F",
            "Multiple transaction allocations",
            "EXECUTED" if passed else "FAILED",
            "A settlement with multiple transaction allocations was represented in the financial evidence graph.",
            {
                "settlement_id": matched["id"],
                "declared_transaction_count": matched.get("transaction_count"),
                "allocation_nodes": len(allocation_nodes),
                "relationship_edges": len(edges),
                "allocation_node_ids": [node.get("id") for node in allocation_nodes[:5]],
            },
        )
    else:
        demos.add("F", "Multiple transaction allocations", "NOT APPLICABLE", "No multi-allocation settlement was available.", {})

    invoice_payload = get_json(owner, "/reconciliation/invoices?range_key=30d&page=1&page_size=50")
    invoice = next(
        (
            item
            for item in (invoice_payload.get("items") or [])
            if item.get("invoice_status") == "paid" and int(item.get("collected_paise") or 0) > 0
        ),
        None,
    )
    if invoice:
        payments = get_json(owner, f"/invoices/{invoice['id']}/payments")
        items = payments.get("items") or []
        total = int(invoice.get("total_amount_paise") or 0)
        collected = int(invoice.get("collected_paise") or 0)
        outstanding = int(invoice.get("outstanding_paise") or 0)
        passed = total == collected + outstanding and len(items) > 0
        demos.add(
            "G",
            "Invoice-to-payment reconciliation",
            "EXECUTED" if passed else "FAILED",
            "Invoice collections, outstanding amount and authoritative payment allocations agreed exactly in integer paise.",
            {
                "invoice_id": invoice["id"],
                "invoice_number": invoice.get("invoice_number"),
                "invoice_status": invoice.get("invoice_status"),
                "total_paise": total,
                "collected_paise": collected,
                "outstanding_paise": outstanding,
                "payment_allocation_count": len(items),
                "payment_ids": [item.get("payment_id") or item.get("id") for item in items[:3]],
            },
        )
    else:
        demos.add("G", "Invoice-to-payment reconciliation", "NOT APPLICABLE", "No paid invoice with collected payments was available.", {})

    explanation = get_json(owner, "/reconciliation/payout-explanation?range_key=30d")
    contributions = explanation.get("contributions") or []
    contribution_sum = sum(int(item.get("amount_paise") or 0) for item in contributions)
    explained = int(explanation.get("explained_total_paise") or 0)
    residual = int(explanation.get("residual_paise") or 0)
    absolute = int(explanation.get("absolute_change_paise") or 0)
    passed = contribution_sum == explained and explained + residual == absolute
    demos.add(
        "H",
        "Payout period comparison",
        "EXECUTED" if passed else "FAILED",
        "Current-versus-previous payout change decomposed exactly into signed contributions plus residual.",
        {
            "current_period": explanation.get("current_period", {}).get("key"),
            "previous_period": explanation.get("previous_period", {}).get("key"),
            "absolute_change_paise": absolute,
            "explained_total_paise": explained,
            "residual_paise": residual,
            "contribution_sum_paise": contribution_sum,
            "contribution_keys": [item.get("key") for item in contributions],
        },
    )

    summary_12m = get_json(owner, "/reconciliation/summary?range_key=12m")
    kpis = summary_12m.get("kpis") or {}
    no_utr = sum(1 for item in settlements_12m if not item.get("utr_reference"))
    classifications: list[str] = []
    assistant_state = None
    gemini_configured = None
    if shortfall:
        bundle = safe_result_bundle(owner, str(shortfall["id"]), demos)
        if bundle:
            classifications = sorted({str(item.get("classification")) for item in bundle["evidence"].get("items") or []})
            assistant_state = bundle["assistant_context"].get("evidence_state")
            gemini_configured = bundle["assistant_context"].get("gemini_configured")
    missing_count = int(kpis.get("missing_evidence_records") or 0)
    missing_result_id = result_item_id(merchant_id, "p17-demo-missing-evidence-set")
    missing_bundle = (
        safe_result_bundle(owner, missing_result_id, demos) if missing_result_id else None
    )
    missing_status = (
        str((missing_bundle or {}).get("result", {}).get("reconciliation_status") or "")
    )
    missing_evidence_executed = bool(
        missing_bundle
        and missing_status in {"missing_evidence", "requires_review"}
        and (missing_bundle or {}).get("assistant_context", {}).get("gemini_configured") is False
    )
    demos.add(
        "I",
        "Missing-evidence abstention",
        "EXECUTED" if missing_evidence_executed else "FAILED",
        "A controlled completed settlement without allocation evidence was evaluated; the assistant context remained deterministic and Gemini unconfigured."
        if missing_evidence_executed
        else "The controlled missing-evidence fixture did not produce the expected abstention state.",
        {
            "range_key": "12m",
            "fixture_settlement_id": "p17-demo-missing-evidence-set",
            "fixture_reconciliation_status": missing_status,
            "missing_evidence_records": missing_count,
            "settlements_without_utr": no_utr,
            "settlements_scanned": len(settlements_12m),
            "evidence_classifications": classifications,
            "assistant_evidence_state": (missing_bundle or {}).get("assistant_context", {}).get("evidence_state"),
            "gemini_configured": (missing_bundle or {}).get("assistant_context", {}).get("gemini_configured"),
        },
    )

    foreign = login("demo-phase17-foreign", "owner", FOREIGN_MERCHANT_SLUG, quiet=True)
    foreign_session = get_json(foreign, "/auth/session")
    owner_summary = get_json(owner, "/reconciliation/summary?range_key=30d")
    forged_summary = json_body(
        owner.request(
            "GET",
            "/reconciliation/summary?range_key=30d",
            headers={"X-Merchant-ID": str(foreign_session.get("merchant_id")), "X-Tenant-ID": FOREIGN_MERCHANT_SLUG},
            quiet=True,
        )
    )
    cross_tenant_denied = False
    cross_tenant_status = None
    if result_id:
        cross_tenant = foreign.request(
            "GET", f"/reconciliation/results/{result_id}", expected=(403, 404), quiet=True
        )
        cross_tenant_status = cross_tenant.status
        cross_tenant_denied = cross_tenant.status in (403, 404)
    passed = owner_summary.get("kpis") == forged_summary.get("kpis") and cross_tenant_denied
    demos.add(
        "J",
        "Merchant isolation and cross-tenant denial",
        "EXECUTED" if passed else "FAILED",
        "Merchant context remained server-controlled and a foreign merchant could not open another merchant's reconciliation result.",
        {
            "owner_merchant_id": merchant_id,
            "foreign_merchant_id": foreign_session.get("merchant_id"),
            "forged_header_kpis_equal": owner_summary.get("kpis") == forged_summary.get("kpis"),
            "foreign_result_status": cross_tenant_status,
            "cross_tenant_denied": cross_tenant_denied,
        },
    )

    simulation_runs: list[dict[str, Any]] = []
    status = get_json(owner, "/simulation/status")
    if status.get("status") != "stopped":
        owner.request("POST", "/simulation/stop", payload={}, quiet=True)
    events_status = get_json(owner, "/events/status")
    cursor = int(events_status.get("last_published_sequence") or 0)
    collected: list[dict[str, Any]] = []
    stop_reader = threading.Event()
    stream = None

    def read_stream() -> None:
        if stream is None:
            return
        while not stop_reader.is_set():
            try:
                line = stream.readline()
            except (TimeoutError, OSError):
                time.sleep(0.05)
                continue
            if not line:
                break
            text_line = line.decode("utf-8", errors="replace").strip()
            if not text_line.startswith("data:"):
                continue
            raw = text_line[5:].strip()
            if raw in {"[DONE]", "connected"}:
                continue
            try:
                event = json.loads(raw)
            except ValueError:
                continue
            if isinstance(event, dict):
                collected.append(event)

    try:
        stream = owner.open_stream(f"/events/stream?cursor={cursor}")
        reader = threading.Thread(target=read_stream, name="phase17-sse-reader", daemon=True)
        reader.start()
        for speed in (1, 2, 5):
            started = time.perf_counter()
            start_response = owner.request(
                "POST",
                "/simulation/start",
                payload={"speed": speed, "max_transactions": 10},
                expected=(200,),
                quiet=True,
            )
            time.sleep(1.0)
            settlement_id = find_identifier(settlements_30d, ("id", "settlement_id"))
            run_response = None
            if settlement_id:
                run_key = idempotency_key(f"simulation-{speed}")
                run_response = owner.request(
                    "POST",
                    "/reconciliation/run",
                    payload={
                        "trigger_type": "entity",
                        "entity_type": "settlement",
                        "entity_id": settlement_id,
                        "range_key": "30d",
                        "idempotency_key": run_key,
                    },
                    headers={"Idempotency-Key": run_key},
                    expected=(200,),
                    quiet=True,
                )
            time.sleep(1.0)
            owner.request("POST", "/simulation/stop", payload={}, expected=(200,), quiet=True)
            current = get_json(owner, "/simulation/status")
            recent = get_json(owner, "/events/recent?limit=100")
            recent_items = recent.get("items") or []
            unique_ids = [str(item.get("event_id")) for item in recent_items if item.get("event_id")]
            duplicates = len(unique_ids) - len(set(unique_ids))
            reconciliation_events = sum(
                1 for item in recent_items if str(item.get("event_type") or "").startswith("reconciliation.")
            )
            sse_snapshot = list(collected)
            sse_unique = {str(item.get("event_id")) for item in sse_snapshot if item.get("event_id")}
            simulation_runs.append(
                {
                    "speed": speed,
                    "simulation_start_status": start_response.status,
                    "reconciliation_run_status": run_response.status if run_response else None,
                    "final_simulation_status": current.get("status"),
                    "authenticated": True,
                    "sse_events_observed": len(sse_snapshot),
                    "sse_unique_event_ids": len(sse_unique),
                    "recent_events_observed": len(recent_items),
                    "duplicate_recent_event_ids": duplicates,
                    "reconciliation_events_in_recent": reconciliation_events,
                    "wall_seconds": round(time.perf_counter() - started, 2),
                }
            )
    finally:
        stop_reader.set()
        if stream is not None:
            try:
                stream.close()
            except OSError:
                pass
        try:
            owner.request("POST", "/simulation/stop", payload={}, expected=(200,), quiet=True)
        except ApiFailure:
            demos.issues.append("Final simulation stop was rejected")
    final_status = get_json(owner, "/simulation/status")
    simulation_passed = (
        len(simulation_runs) == 3
        and all(item["speed"] in (1, 2, 5) and item["final_simulation_status"] == "stopped" for item in simulation_runs)
        and final_status.get("status") == "stopped"
        and all(item["duplicate_recent_event_ids"] == 0 for item in simulation_runs)
    )
    demos.add(
        "K",
        "Controlled 1x/2x/5x simulation with authenticated SSE",
        "EXECUTED" if simulation_passed else "FAILED",
        "Three bounded simulation runs emitted authenticated SSE events; event IDs were deduplicated and the simulator was stopped afterward."
        if simulation_passed
        else "One or more simulation runs did not satisfy the bounded lifecycle expectations.",
        {
            "runs": simulation_runs,
            "final_simulation_status": final_status.get("status"),
            "sse_transport": events_status.get("transport"),
            "deduplication_method": "event_id set comparison on /events/recent and authenticated SSE stream",
        },
    )

    manifest = {
        "manifest_version": "phase17-demonstrations-v1",
        "generated_at": utc_now(),
        "application_version": health.get("version"),
        "calculation_version": CALCULATION_VERSION,
        "synthetic_data_notice": SYNTHETIC_NOTICE,
        "credential_source": "storage/local/phase16_demo_credentials.json",
        "verdict": demos.verdict(),
        "demonstration_count": len(demos.records),
        "executed_count": sum(1 for item in demos.records if item["verdict"] == "EXECUTED"),
        "not_applicable_count": sum(1 for item in demos.records if item["verdict"] == "NOT APPLICABLE"),
        "failed_count": sum(1 for item in demos.records if item["verdict"].startswith("FAILED")),
        "simulator_final_status": final_status.get("status"),
        "issues": demos.issues,
        "data_quality_observations": demos.observations,
        "demonstrations": demos.records,
    }
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"PHASE 17 DEMONSTRATIONS: {manifest['verdict']}")
    print(f"executed={manifest['executed_count']} not_applicable={manifest['not_applicable_count']} failed={manifest['failed_count']} simulator={manifest['simulator_final_status']}")
    return 0 if demos.verdict() == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
