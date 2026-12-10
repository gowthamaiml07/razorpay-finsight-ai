from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

from app.schemas.documents import TEMPLATES

MONEY_RE = re.compile(r"(?:₹|rs\.?|inr)\s*([0-9][0-9,]*(?:\.\d{1,2})?)", re.IGNORECASE)
NUMBER_RE = re.compile(r"([0-9][0-9,]*(?:\.\d{1,2})?)")
DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2}|\d{2}[-/]\d{2}[-/]\d{4})")
GSTIN_RE = re.compile(r"\b[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]\b")
REFERENCE_RE = re.compile(r"\b[A-Z][A-Z0-9][A-Z0-9_-]{3,}\b")
PERCENT_RE = re.compile(r"([0-9]+(?:\.[0-9]{1,2})?)\s*%")

FIELD_LABELS: dict[str, tuple[str, ...]] = {
    "settlement_id": ("settlement id", "settlement reference", "payout id"),
    "settlement_date": ("settlement date", "payout date"),
    "gross_amount": ("gross amount", "gross"),
    "processing_fee": ("processing fee", "fee amount"),
    "net_payout": ("net payout", "net amount", "payout amount"),
    "invoice_number": ("invoice number", "invoice no", "bill number"),
    "invoice_date": ("invoice date", "issued date"),
    "gstin": ("gstin", "gst number"),
    "total_amount": ("total amount", "amount payable", "payable"),
    "gst_amount": ("gst amount", "tax amount"),
    "period": ("period", "statement period"),
    "taxable_value": ("taxable value",),
    "cgst": ("cgst",),
    "sgst": ("sgst",),
    "igst": ("igst",),
    "account_number": ("account number", "a/c number"),
    "statement_date": ("statement date",),
    "opening_balance": ("opening balance",),
    "closing_balance": ("closing balance",),
    "notice_reference": ("notice reference", "reference number"),
    "notice_date": ("notice date",),
    "due_date": ("due date",),
    "receipt_number": ("receipt number", "receipt no"),
    "payment_reference": ("payment reference", "payment id", "original payment"),
    "amount_received": ("amount received",),
    "refund_reference": ("refund reference", "refund id"),
    "refund_amount": ("refund amount",),
    "fee_reference": ("fee reference",),
    "fee_amount": ("fee amount", "processing fee"),
    "fee_gst": ("fee gst", "gst on fee"),
    "credit_note_number": ("credit note number", "credit note no"),
    "credit_amount": ("credited amount", "credit amount"),
    "outstanding_amount": ("outstanding amount", "amount outstanding"),
    "expected_amount": ("expected amount",),
    "actual_amount": ("actual amount",),
    "difference": ("difference", "discrepancy"),
    "fee_rate": ("fee rate",),
}

REFERENCE_FIELDS = {
    "settlement_id",
    "invoice_number",
    "gstin",
    "account_number",
    "notice_reference",
    "receipt_number",
    "payment_reference",
    "refund_reference",
    "fee_reference",
    "credit_note_number",
}
DATE_FIELDS = {
    "settlement_date",
    "invoice_date",
    "period",
    "statement_date",
    "notice_date",
    "due_date",
}
PERCENT_FIELDS = {"fee_rate"}


def _humanize(name: str) -> str:
    return name.replace("_", " ")


def _to_paise(value: str) -> int | None:
    match = MONEY_RE.search(value) or NUMBER_RE.search(value)
    if not match:
        return None
    raw = match.group(1).replace(",", "")
    try:
        amount = Decimal(raw)
    except InvalidOperation:
        return None
    return int((amount * Decimal(100)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _to_date(value: str) -> str | None:
    match = DATE_RE.search(value)
    if not match:
        return None
    raw = match.group(1)
    for pattern in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(raw, pattern).date().isoformat()
        except ValueError:
            continue
    return None


def _to_reference(name: str, value: str) -> str | None:
    if name == "gstin":
        match = GSTIN_RE.search(value.upper())
        return match.group(0) if match else None
    match = REFERENCE_RE.search(value.upper())
    return match.group(0) if match else None


def _citation(value: str, blocks: list[dict[str, Any]]) -> dict[str, Any]:
    for block in blocks:
        if value and value.lower() in str(block.get("text", "")).lower():
            return {
                "source": "document_block",
                "page_number": block.get("page_number"),
                "block_id": block.get("block_id"),
                "table_id": block.get("table_id"),
                "excerpt": str(block.get("text", ""))[:240],
            }
    first = blocks[0] if blocks else {}
    return {
        "source": "document_block",
        "page_number": first.get("page_number", 1),
        "block_id": first.get("block_id", "p1-b1"),
        "table_id": None,
        "excerpt": str(first.get("text", ""))[:240] or "No text evidence extracted",
    }


def _field(
    name: str,
    raw_value: str,
    blocks: list[dict[str, Any]],
    evidence_classification: str = "recorded_financial_value",
) -> dict[str, Any]:
    raw = str(raw_value).strip()
    amount_paise = _to_paise(raw) if name not in DATE_FIELDS | REFERENCE_FIELDS | PERCENT_FIELDS else None
    parsed_date = _to_date(raw) if name in DATE_FIELDS else None
    reference = _to_reference(name, raw) if name in REFERENCE_FIELDS else None
    percent = None
    if name in PERCENT_FIELDS:
        match = PERCENT_RE.search(raw)
        percent = match.group(1) if match else None
    confidence = "high" if (amount_paise is not None or parsed_date or reference or percent) else "low"
    if amount_paise is not None:
        absolute = abs(amount_paise)
        sign = "-" if amount_paise < 0 else ""
        normalized_value = f"{sign}Rs {absolute // 100}.{absolute % 100:02d}"
    else:
        normalized_value = reference or parsed_date or percent or raw[:200]
    return {
        "name": name,
        "label": _humanize(name),
        "raw_value": raw[:200],
        "value": normalized_value,
        "amount_paise": amount_paise,
        "currency": "INR" if amount_paise is not None else None,
        "confidence": confidence,
        "evidence_classification": evidence_classification,
        "citation": _citation(raw, blocks),
    }


def extract_fields(
    text: str,
    tables: list[dict[str, Any]],
    blocks: list[dict[str, Any]],
    normalized_type: str,
) -> list[dict[str, Any]]:
    expected: list[str] = []
    for template in TEMPLATES:
        if template["key"] == normalized_type:
            expected = list(template["expected_fields"])
            break
    if not expected:
        expected = ["settlement_id", "gross_amount", "net_payout"]
    fields: list[dict[str, Any]] = []
    seen: set[str] = set()

    for table in tables:
        headers = [str(value).lower() for value in table.get("headers", [])]
        for row in table.get("rows", []):
            for index, header in enumerate(headers):
                for name in expected:
                    if name in seen:
                        continue
                    labels = FIELD_LABELS.get(name, (_humanize(name),))
                    if index >= len(row):
                        continue
                    if any(label in header or header in label for label in labels):
                        fields.append(_field(name, str(row[index]), blocks))
                        seen.add(name)

    lowered = text.lower()
    for name in expected:
        if name in seen:
            continue
        for label in FIELD_LABELS.get(name, (_humanize(name),)):
            pattern = re.compile(
                rf"{re.escape(label)}\s*(?:is|:|=| rs\.?| ₹| inr)?\s*([^\n]{{1,100}})",
                re.IGNORECASE,
            )
            match = pattern.search(lowered)
            if match:
                raw = text[match.start(1) : match.end(1)].strip()
                fields.append(_field(name, raw, blocks))
                seen.add(name)
                break
    return fields
