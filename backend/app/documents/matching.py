from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Invoice, Refund, Settlement, Transaction
from app.schemas.documents import MATCHING_VERSION

_REFERENCE_FIELDS = {
    "settlement_id": "settlement",
    "payout_id": "settlement",
    "invoice_number": "invoice",
    "payment_reference": "transaction",
    "refund_reference": "refund",
}


def _field_map(fields: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {str(field.get("name")): field for field in fields}


def _amount(fields: dict[str, dict[str, Any]], *names: str) -> int | None:
    for name in names:
        field = fields.get(name)
        if field and isinstance(field.get("amount_paise"), int):
            return int(field["amount_paise"])
    return None


def match_fields(db: Session, merchant_id: str, fields: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_name = _field_map(fields)
    matches: list[dict[str, Any]] = []

    settlement_reference = None
    for name in ("settlement_id", "payout_id"):
        field = by_name.get(name)
        if field and field.get("value"):
            settlement_reference = str(field["value"])
            break
    if settlement_reference:
        settlement = db.scalar(
            select(Settlement).where(
                Settlement.merchant_id == merchant_id,
                Settlement.settlement_reference == settlement_reference,
            )
        )
        extracted_amount = _amount(by_name, "net_payout", "gross_amount", "expected_amount", "actual_amount")
        matches.append(
            {
                "id": f"settlement:{settlement.id if settlement else settlement_reference}",
                "entity_type": "settlement",
                "entity_id": settlement.id if settlement else None,
                "entity_reference": settlement_reference,
                "status": "matched" if settlement else "unmatched",
                "method": "exact_reference",
                "confidence": "high" if settlement else "low",
                "matching_version": MATCHING_VERSION,
                "extracted_amount_paise": extracted_amount,
                "recorded_amount_paise": settlement.expected_payout_paise if settlement else None,
                "difference_paise": (
                    extracted_amount - settlement.expected_payout_paise
                    if settlement and extracted_amount is not None
                    else None
                ),
                "evidence_classification": (
                    "recorded_financial_value" if settlement else "missing_evidence"
                ),
                "citation": by_name.get("settlement_id", {}).get("citation"),
                "candidates": [
                    {
                        "entity_id": settlement.id,
                        "reference": settlement.settlement_reference,
                        "amount_paise": settlement.expected_payout_paise,
                    }
                ]
                if settlement
                else [],
            }
        )

    invoice_number = (by_name.get("invoice_number") or {}).get("value")
    if invoice_number:
        invoice = db.scalar(
            select(Invoice).where(
                Invoice.merchant_id == merchant_id,
                Invoice.invoice_number == str(invoice_number),
            )
        )
        extracted_amount = _amount(by_name, "total_amount", "credit_amount", "outstanding_amount")
        matches.append(
            {
                "id": f"invoice:{invoice.id if invoice else invoice_number}",
                "entity_type": "invoice",
                "entity_id": invoice.id if invoice else None,
                "entity_reference": str(invoice_number),
                "status": "matched" if invoice else "unmatched",
                "method": "exact_reference",
                "confidence": "high" if invoice else "low",
                "matching_version": MATCHING_VERSION,
                "extracted_amount_paise": extracted_amount,
                "recorded_amount_paise": invoice.total_amount_paise if invoice else None,
                "difference_paise": (
                    extracted_amount - invoice.total_amount_paise
                    if invoice and extracted_amount is not None
                    else None
                ),
                "evidence_classification": "recorded_financial_value" if invoice else "missing_evidence",
                "citation": by_name.get("invoice_number", {}).get("citation"),
                "candidates": [
                    {
                        "entity_id": invoice.id,
                        "reference": invoice.invoice_number,
                        "amount_paise": invoice.total_amount_paise,
                    }
                ]
                if invoice
                else [],
            }
        )

    payment_reference = (by_name.get("payment_reference") or {}).get("value")
    if payment_reference:
        reference = str(payment_reference)
        transaction = db.scalar(
            select(Transaction).where(
                Transaction.merchant_id == merchant_id,
                (Transaction.payment_id == reference) | (Transaction.order_id == reference),
            )
        )
        extracted_amount = _amount(by_name, "amount_received", "refund_amount")
        matches.append(
            {
                "id": f"transaction:{transaction.id if transaction else reference}",
                "entity_type": "transaction",
                "entity_id": transaction.id if transaction else None,
                "entity_reference": reference,
                "status": "matched" if transaction else "unmatched",
                "method": "exact_reference",
                "confidence": "high" if transaction else "low",
                "matching_version": MATCHING_VERSION,
                "extracted_amount_paise": extracted_amount,
                "recorded_amount_paise": transaction.amount_paise if transaction else None,
                "difference_paise": (
                    extracted_amount - transaction.amount_paise
                    if transaction and extracted_amount is not None
                    else None
                ),
                "evidence_classification": "recorded_financial_value" if transaction else "missing_evidence",
                "citation": by_name.get("payment_reference", {}).get("citation"),
                "candidates": [],
            }
        )

    refund_reference = (by_name.get("refund_reference") or {}).get("value")
    if refund_reference:
        reference = str(refund_reference)
        refund = db.scalar(
            select(Refund).where(
                Refund.merchant_id == merchant_id,
                Refund.refund_reference == reference,
            )
        )
        extracted_amount = _amount(by_name, "refund_amount")
        matches.append(
            {
                "id": f"refund:{refund.id if refund else reference}",
                "entity_type": "refund",
                "entity_id": refund.id if refund else None,
                "entity_reference": reference,
                "status": "matched" if refund else "unmatched",
                "method": "exact_reference",
                "confidence": "high" if refund else "low",
                "matching_version": MATCHING_VERSION,
                "extracted_amount_paise": extracted_amount,
                "recorded_amount_paise": refund.amount_paise if refund else None,
                "difference_paise": (
                    extracted_amount - refund.amount_paise if refund and extracted_amount is not None else None
                ),
                "evidence_classification": "recorded_financial_value" if refund else "missing_evidence",
                "citation": by_name.get("refund_reference", {}).get("citation"),
                "candidates": [],
            }
        )

    if not matches:
        candidate_type = next(
            (
                _REFERENCE_FIELDS[name]
                for name in _REFERENCE_FIELDS
                if by_name.get(name, {}).get("value")
            ),
            None,
        )
        matches.append(
            {
                "id": "none",
                "entity_type": candidate_type or "unknown",
                "entity_id": None,
                "entity_reference": None,
                "status": "not_evaluated",
                "method": "no_reference_extracted",
                "confidence": "low",
                "matching_version": MATCHING_VERSION,
                "extracted_amount_paise": None,
                "recorded_amount_paise": None,
                "difference_paise": None,
                "evidence_classification": "missing_evidence",
                "citation": None,
                "candidates": [],
            }
        )
    return matches
