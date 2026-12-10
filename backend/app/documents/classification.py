from __future__ import annotations

from typing import Any

from app.core.enums import DocumentType
from app.schemas.documents import NORMALIZED_TYPES

_KEYWORDS: dict[str, tuple[str, ...]] = {
    "settlement_report": ("settlement report", "settlement id", "net payout", "gross amount", "payout"),
    "invoice": ("tax invoice", "invoice number", "bill to", "gstin", "payable"),
    "gst_statement": ("gst statement", "cgst", "sgst", "igst", "taxable value"),
    "bank_statement": ("bank statement", "account number", "ifsc", "opening balance", "closing balance", "utr"),
    "notice": ("notice", "reference number", "due date"),
    "receipt": ("receipt", "amount received", "payment mode", "received from"),
    "refund_advice": ("refund advice", "refund reference", "original payment", "refund amount"),
    "fee_note": ("fee note", "processing fee", "fee rate", "fee gst"),
    "credit_note": ("credit note", "credited amount", "original invoice"),
    "payment_reminder": ("payment reminder", "overdue", "outstanding amount"),
    "payout_summary": ("payout summary", "settlement id", "payout date", "net amount"),
    "reconciliation_statement": ("reconciliation statement", "expected amount", "actual amount", "difference"),
}

_COARSE_TYPE: dict[str, DocumentType] = {
    "settlement_report": DocumentType.SETTLEMENT_REPORT,
    "payout_summary": DocumentType.SETTLEMENT_REPORT,
    "reconciliation_statement": DocumentType.SETTLEMENT_REPORT,
    "fee_note": DocumentType.SETTLEMENT_REPORT,
    "invoice": DocumentType.INVOICE,
    "receipt": DocumentType.INVOICE,
    "credit_note": DocumentType.INVOICE,
    "payment_reminder": DocumentType.INVOICE,
    "gst_statement": DocumentType.GST_STATEMENT,
    "bank_statement": DocumentType.BANK_STATEMENT,
    "notice": DocumentType.NOTICE,
    "refund_advice": DocumentType.NOTICE,
}


def classify_document(text: str, filename: str, tables: list[dict[str, Any]]) -> dict[str, Any]:
    lowered = f"{filename}\n{text}".lower()
    scores: dict[str, int] = {}
    for key in NORMALIZED_TYPES:
        score = 0
        for keyword in _KEYWORDS.get(key, ()):
            if keyword in lowered:
                score += 3 if len(keyword.split()) > 1 else 1
        if key == "bank_statement" and any("debit" in row and "credit" in row for row in _header_strings(tables)):
            score += 2
        if key in {"payout_summary", "reconciliation_statement"} and tables:
            score += 1
        scores[key] = score
    best = max(scores, key=lambda key: (scores[key], -NORMALIZED_TYPES.index(key)))
    total = sum(scores.values())
    top = scores[best]
    if top == 0:
        best = "notice"
        confidence = "low"
    elif total == 0 or top / max(total, 1) < 0.35:
        confidence = "low"
    elif top / max(total, 1) < 0.6:
        confidence = "medium"
    else:
        confidence = "high"
    return {
        "document_type": _COARSE_TYPE[best].value,
        "normalized_type": best,
        "confidence": confidence,
        "source": "deterministic_keyword_scoring",
        "scores": scores,
        "runner_up": next((key for key in NORMALIZED_TYPES if key != best and scores[key] == top), None),
    }


def _header_strings(tables: list[dict[str, Any]]) -> list[str]:
    return [" ".join(str(value) for value in table.get("headers", [])).lower() for table in tables]
