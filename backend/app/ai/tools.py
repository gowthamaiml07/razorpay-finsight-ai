from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.enums import PaymentStatus, RefundStatus, SettlementStatus
from app.models.document import Document, DocumentExtraction
from app.models.invoice import Invoice
from app.models.reconciliation import ReconciliationItem
from app.models.refund import Refund
from app.models.settlement import Settlement
from app.models.tax import TaxRecord
from app.models.transaction import Transaction

CALCULATION_VERSION = "phase19-ai-tools-v1"

TOOL_DEFINITIONS: tuple[dict[str, Any], ...] = (
    {"name": "get_dashboard_summary", "description": "Authoritative payment, refund and settlement totals.", "arguments": {}},
    {"name": "get_transaction_details", "description": "Merchant-scoped transaction details.", "arguments": {"transaction_id": "string", "payment_id": "string"}},
    {"name": "get_settlement_details", "description": "Merchant-scoped settlement record.", "arguments": {"settlement_id": "string"}},
    {"name": "get_settlement_breakdown", "description": "Settlement waterfall components in integer paise.", "arguments": {"settlement_id": "string"}},
    {"name": "get_refund_details", "description": "Merchant-scoped refund record.", "arguments": {"refund_id": "string"}},
    {"name": "get_invoice_details", "description": "Merchant-scoped invoice record.", "arguments": {"invoice_id": "string"}},
    {"name": "get_processing_fee_summary", "description": "Authoritative processing fee and GST totals.", "arguments": {}},
    {"name": "get_tax_summary", "description": "Authoritative GST component totals.", "arguments": {}},
    {"name": "get_reconciliation_result", "description": "Merchant-scoped reconciliation result.", "arguments": {"result_id": "string"}},
    {"name": "compare_payout_periods", "description": "Deterministic payout comparison.", "arguments": {}},
    {"name": "explain_payout_variance", "description": "Deterministic payout variance components.", "arguments": {}},
    {"name": "get_financial_calculation_trace", "description": "Authoritative calculation components.", "arguments": {"settlement_id": "string"}},
    {"name": "get_financial_evidence", "description": "Bounded evidence records for an entity.", "arguments": {"entity_type": "string", "entity_id": "string"}},
    {"name": "get_document_metadata", "description": "Merchant-scoped synthetic document metadata.", "arguments": {"document_id": "string"}},
    {"name": "get_document_evidence", "description": "Bounded document evidence and citations.", "arguments": {"document_id": "string"}},
)

TOOL_NAMES = frozenset(item["name"] for item in TOOL_DEFINITIONS)
_TOOL_ARGUMENTS = {item["name"]: frozenset(item["arguments"].keys()) for item in TOOL_DEFINITIONS}
_ENTITY_TOOLS = {
    "get_transaction_details": ("transaction_id", "payment_id"),
    "get_refund_details": ("refund_id",),
    "get_invoice_details": ("invoice_id",),
    "get_reconciliation_result": ("result_id",),
    "get_document_metadata": ("document_id",),
    "get_document_evidence": ("document_id",),
}


class ToolValidationError(ValueError):
    pass


def tool_prompt() -> str:
    lines = [
        "You may request only tools from this allowlist by returning their exact name.",
        "You must never invent record IDs, merchant IDs, amounts, evidence, or calculations.",
        "Tool arguments must be JSON objects with only documented keys.",
    ]
    for definition in TOOL_DEFINITIONS:
        lines.append(f"- {definition['name']}: {json.dumps(definition['arguments'], sort_keys=True)}")
    return "\n".join(lines)


def validate_call(name: str, arguments: dict[str, Any] | None) -> dict[str, str]:
    if name not in TOOL_NAMES:
        raise ToolValidationError("unregistered_tool")
    args = arguments or {}
    if not isinstance(args, dict):
        raise ToolValidationError("invalid_arguments")
    allowed = _TOOL_ARGUMENTS[name]
    forbidden = {"merchant_id", "user_id", "session_id", "sql", "query", "payload", "headers", "url"}
    if any(key in args for key in forbidden):
        raise ToolValidationError("forbidden_argument")
    unknown = set(args) - allowed
    if unknown:
        raise ToolValidationError("unknown_argument")
    clean: dict[str, str] = {}
    for key, value in args.items():
        if not isinstance(value, str) or len(value) > 80 or not value.strip():
            raise ToolValidationError("invalid_argument_type")
        clean[key] = value.strip()
    if name in _ENTITY_TOOLS and not any(key in clean for key in _ENTITY_TOOLS[name]):
        raise ToolValidationError("missing_entity_identifier")
    return clean


def _arguments_hash(name: str, arguments: dict[str, Any]) -> str:
    raw = json.dumps({"name": name, "arguments": arguments}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _evidence(kind: str, record_id: str, label: str, source_path: str, amount_paise: int | None = None) -> dict[str, Any]:
    return {
        "ref": f"{kind}:{record_id}",
        "kind": kind,
        "label": label,
        "record_id": record_id,
        "source_path": source_path,
        "verified": True,
        "amount_paise": amount_paise,
        "description": f"Authoritative PostgreSQL {label} evidence.",
    }


def _bounded(items: list[dict[str, Any]], limit: int = 8) -> list[dict[str, Any]]:
    return items[:limit]


def _amount(value: Any) -> int:
    return int(value or 0)


def _scalar_int(db: Session, statement: Any) -> int:
    return _amount(db.scalar(statement))


def execute_tool(db: Session, merchant_id: str, name: str, arguments: dict[str, Any] | None) -> dict[str, Any]:
    started = time.monotonic()
    clean = validate_call(name, arguments)
    result: dict[str, Any]
    if name == "get_dashboard_summary":
        captured = _scalar_int(
            db,
            select(func.coalesce(func.sum(Transaction.amount_paise), 0)).where(
                Transaction.merchant_id == merchant_id,
                Transaction.payment_status == PaymentStatus.CAPTURED,
            )
        )
        fees = _scalar_int(
            db,
            select(func.coalesce(func.sum(Transaction.fee_paise), 0)).where(
                Transaction.merchant_id == merchant_id,
                Transaction.payment_status == PaymentStatus.CAPTURED,
            )
        )
        payouts = _scalar_int(
            db,
            select(func.coalesce(func.sum(Settlement.actual_payout_paise), 0)).where(
                Settlement.merchant_id == merchant_id,
                Settlement.settlement_status == SettlementStatus.COMPLETED,
            )
        )
        refunds = _scalar_int(
            db,
            select(func.coalesce(func.sum(Refund.amount_paise), 0)).where(
                Refund.merchant_id == merchant_id,
                Refund.refund_status == RefundStatus.PROCESSED,
            )
        )
        result = {
            "captured_amount_paise": captured,
            "processing_fees_paise": fees,
            "completed_payouts_paise": payouts,
            "processed_refunds_paise": refunds,
            "evidence": [
                _evidence("transaction_summary", merchant_id, "captured payments", "/transactions", captured),
                _evidence("settlement_summary", merchant_id, "completed payouts", "/settlements", payouts),
                _evidence("refund_summary", merchant_id, "processed refunds", "/refunds", refunds),
            ],
        }
    elif name in {"get_transaction_details", "get_financial_evidence"} and clean.get("transaction_id"):
        record = db.scalar(
            select(Transaction).where(
                Transaction.id == clean["transaction_id"],
                Transaction.merchant_id == merchant_id,
            )
        )
        result = _transaction_result(record)
    elif name == "get_transaction_details" and clean.get("payment_id"):
        record = db.scalar(
            select(Transaction).where(
                Transaction.payment_id == clean["payment_id"],
                Transaction.merchant_id == merchant_id,
            )
        )
        result = _transaction_result(record)
    elif name in {"get_settlement_details", "get_settlement_breakdown", "get_financial_calculation_trace", "compare_payout_periods", "explain_payout_variance"}:
        if clean.get("settlement_id"):
            record = db.scalar(
                select(Settlement).where(
                    Settlement.id == clean["settlement_id"],
                    Settlement.merchant_id == merchant_id,
                )
            )
        else:
            record = db.scalar(
                select(Settlement)
                .where(Settlement.merchant_id == merchant_id)
                .order_by(Settlement.settlement_date.desc())
            )
        result = _settlement_result(record)
    elif name == "get_refund_details":
        record = db.scalar(
            select(Refund).where(Refund.id == clean["refund_id"], Refund.merchant_id == merchant_id)
        )
        result = (
            {
                "items": [
                    {
                        "refund_id": record.id,
                        "reference": record.refund_reference,
                        "amount_paise": _amount(record.amount_paise),
                        "status": str(record.refund_status.value if hasattr(record.refund_status, "value") else record.refund_status),
                        "reason": record.refund_reason,
                        "source_path": f"/refunds/{record.id}",
                    }
                ],
                "evidence": [_evidence("refund", record.id, "refund record", f"/refunds/{record.id}", _amount(record.amount_paise))],
            }
            if record
            else {"items": [], "evidence": []}
        )
    elif name == "get_invoice_details":
        record = db.scalar(
            select(Invoice).where(Invoice.id == clean["invoice_id"], Invoice.merchant_id == merchant_id)
        )
        result = (
            {
                "items": [
                    {
                        "invoice_id": record.id,
                        "invoice_number": record.invoice_number,
                        "total_amount_paise": _amount(record.total_amount_paise),
                        "tax_amount_paise": _amount(record.tax_amount_paise),
                        "status": str(record.invoice_status.value if hasattr(record.invoice_status, "value") else record.invoice_status),
                        "source_path": f"/invoices/{record.id}",
                    }
                ],
                "evidence": [_evidence("invoice", record.id, "invoice record", f"/invoices/{record.id}", _amount(record.total_amount_paise))],
            }
            if record
            else {"items": [], "evidence": []}
        )
    elif name == "get_processing_fee_summary":
        fees = _scalar_int(
            db,
            select(func.coalesce(func.sum(Transaction.fee_paise), 0)).where(
                Transaction.merchant_id == merchant_id,
                Transaction.payment_status == PaymentStatus.CAPTURED,
            )
        )
        gst = _scalar_int(
            db,
            select(func.coalesce(func.sum(Transaction.gst_paise), 0)).where(
                Transaction.merchant_id == merchant_id,
                Transaction.payment_status == PaymentStatus.CAPTURED,
            )
        )
        result = {
            "processing_fee_paise": fees,
            "fee_gst_paise": gst,
            "evidence": [_evidence("fee_summary", merchant_id, "processing fees", "/transactions", fees)],
        }
    elif name == "get_tax_summary":
        cgst = _scalar_int(db, select(func.coalesce(func.sum(TaxRecord.cgst_paise), 0)).where(TaxRecord.merchant_id == merchant_id))
        sgst = _scalar_int(db, select(func.coalesce(func.sum(TaxRecord.sgst_paise), 0)).where(TaxRecord.merchant_id == merchant_id))
        igst = _scalar_int(db, select(func.coalesce(func.sum(TaxRecord.igst_paise), 0)).where(TaxRecord.merchant_id == merchant_id))
        total = _scalar_int(db, select(func.coalesce(func.sum(TaxRecord.total_tax_paise), 0)).where(TaxRecord.merchant_id == merchant_id))
        result = {
            "cgst_paise": cgst,
            "sgst_paise": sgst,
            "igst_paise": igst,
            "total_tax_paise": total,
            "evidence": [_evidence("tax_summary", merchant_id, "GST components", "/tax", total)],
        }
    elif name == "get_reconciliation_result":
        record = db.scalar(
            select(ReconciliationItem).where(
                ReconciliationItem.id == clean["result_id"],
                ReconciliationItem.merchant_id == merchant_id,
            )
        )
        result = (
            {
                "items": [
                    {
                        "result_id": record.id,
                        "expected_amount_paise": _amount(record.expected_amount_paise),
                        "actual_amount_paise": _amount(record.actual_amount_paise),
                        "difference_paise": _amount(record.difference_paise),
                        "status": str(record.reconciliation_status.value if hasattr(record.reconciliation_status, "value") else record.reconciliation_status),
                        "source_path": f"/reconciliation/{record.id}",
                    }
                ],
                "evidence": [_evidence("reconciliation", record.id, "reconciliation result", f"/reconciliation/{record.id}", _amount(record.difference_paise))],
            }
            if record
            else {"items": [], "evidence": []}
        )
    elif name == "get_financial_evidence":
        entity_type = clean.get("entity_type", "settlement")
        entity_id = clean.get("entity_id", "")
        if entity_type == "settlement" and entity_id:
            record = db.scalar(
                select(Settlement).where(
                    Settlement.id == entity_id,
                    Settlement.merchant_id == merchant_id,
                )
            )
            result = _settlement_result(record)
        else:
            result = {"items": [], "evidence": []}
    elif name == "get_document_metadata":
        record = db.scalar(
            select(Document).where(Document.id == clean["document_id"], Document.merchant_id == merchant_id)
        )
        result = (
            {
                "items": [
                    {
                        "document_id": record.id,
                        "filename": record.original_filename,
                        "normalized_type": record.normalized_type,
                        "review_status": record.review_status,
                        "checksum": record.checksum,
                        "source_path": f"/documents/{record.id}",
                    }
                ],
                "evidence": [_evidence("document", record.id, "document metadata", f"/documents/{record.id}")],
                "untrusted": True,
            }
            if record
            else {"items": [], "evidence": [], "untrusted": True}
        )
    elif name == "get_document_evidence":
        extraction = db.scalar(
            select(DocumentExtraction).where(
                DocumentExtraction.document_id == clean["document_id"],
                DocumentExtraction.merchant_id == merchant_id,
            )
        )
        evidence_items = _bounded(list(extraction.evidence or []) if extraction else [], 8)
        citations = _bounded(list(extraction.citations or []) if extraction else [], 8)
        result = {
            "items": evidence_items,
            "citations": citations,
            "verified": False,
            "untrusted": True,
            "evidence": [
                {
                    "ref": f"document_evidence:{clean['document_id']}",
                    "kind": "document_evidence",
                    "label": "unverified document evidence",
                    "record_id": clean["document_id"],
                    "source_path": f"/documents/{clean['document_id']}/evidence",
                    "verified": False,
                    "amount_paise": None,
                    "description": "Document-derived evidence is untrusted and requires human review.",
                }
            ],
        }
    else:
        raise ToolValidationError("unregistered_tool")

    result["evidence"] = _bounded(_unique_evidence(result.get("evidence", [])), 8)
    result["calculation_version"] = CALCULATION_VERSION
    result["tool"] = name
    result["arguments_hash"] = _arguments_hash(name, clean)
    result["duration_ms"] = int((time.monotonic() - started) * 1000)
    result["result_size"] = min(len(json.dumps(result, default=str)), 20000)
    return result


def _unique_evidence(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    output: list[dict[str, Any]] = []
    for item in items:
        ref = str(item.get("ref", ""))
        if ref and ref not in seen:
            seen.add(ref)
            output.append(item)
    return output


def _transaction_result(record: Transaction | None) -> dict[str, Any]:
    if record is None:
        return {"items": [], "evidence": []}
    return {
        "items": [
            {
                "transaction_id": record.id,
                "payment_id": record.payment_id,
                "amount_paise": _amount(record.amount_paise),
                "fee_paise": _amount(record.fee_paise),
                "gst_paise": _amount(record.gst_paise),
                "status": str(record.payment_status.value if hasattr(record.payment_status, "value") else record.payment_status),
                "source_path": f"/transactions/{record.id}",
            }
        ],
        "evidence": [_evidence("transaction", record.id, "transaction record", f"/transactions/{record.id}", _amount(record.amount_paise))],
    }


def _settlement_result(record: Settlement | None) -> dict[str, Any]:
    if record is None:
        return {"items": [], "evidence": []}
    expected = _amount(record.expected_payout_paise)
    actual = _amount(record.actual_payout_paise)
    difference = actual - expected
    return {
        "items": [
            {
                "settlement_id": record.id,
                "reference": record.settlement_reference,
                "gross_amount_paise": _amount(record.gross_amount_paise),
                "refund_deduction_paise": _amount(record.refund_amount_paise),
                "processing_fee_paise": _amount(record.fee_amount_paise),
                "gst_deduction_paise": _amount(record.gst_amount_paise),
                "signed_adjustment_paise": _amount(record.adjustment_amount_paise),
                "expected_payout_paise": expected,
                "actual_payout_paise": actual,
                "difference_paise": difference,
                "source_path": f"/settlements/{record.id}",
            }
        ],
        "calculation": {
            "version": CALCULATION_VERSION,
            "formula": "actual_payout_paise - expected_payout_paise",
            "difference_paise": difference,
            "authority": "PostgreSQL",
        },
        "evidence": [
            _evidence("settlement", record.id, "settlement record", f"/settlements/{record.id}", actual),
            _evidence("settlement_breakdown", record.id, "settlement breakdown", f"/settlements/{record.id}/breakdown", difference),
        ],
    }
