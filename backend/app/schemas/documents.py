from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

SYNTHETIC_DATA_NOTICE = (
    "Synthetic financial data. Document processing results are deterministic demonstrations "
    "for review and do not create real financial records, tax filings, bank instructions or "
    "accounting advice."
)
EXTRACTION_VERSION = "phase18-document-extraction-v1"
CLASSIFIER_VERSION = "phase18-classifier-v1"
MATCHING_VERSION = "phase18-matching-v1"
DOCUMENT_VERSION = "1.0.0-phase18"

SUPPORTED_FORMATS = (
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/webp",
    "text/csv",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "text/plain",
    "text/markdown",
)

PROCESSING_STATUSES = (
    "uploaded",
    "processing",
    "processed",
    "failed",
)

PROCESSING_STAGES = (
    "uploaded",
    "queued",
    "classifying",
    "extracting_text",
    "extracting_tables",
    "extracting_fields",
    "normalizing",
    "validating",
    "matching",
    "chunking",
    "indexing",
    "completed",
    "failed",
)

REVIEW_STATUSES = ("unreviewed", "in_review", "accepted", "rejected", "resolved")

NORMALIZED_TYPES = (
    "settlement_report",
    "invoice",
    "gst_statement",
    "bank_statement",
    "notice",
    "receipt",
    "refund_advice",
    "fee_note",
    "credit_note",
    "payment_reminder",
    "payout_summary",
    "reconciliation_statement",
)

EVIDENCE_CLASSIFICATIONS = (
    "recorded_financial_value",
    "deterministically_calculated_value",
    "historical_comparison",
    "statistical_estimate",
    "missing_evidence",
    "explicit_assumption",
)

TEMPLATES: tuple[dict[str, Any], ...] = (
    {
        "key": "settlement_report",
        "label": "Settlement report",
        "description": "Daily payout summary with gross amount, fees, GST and net payout.",
        "document_type": "settlement_report",
        "expected_fields": ["settlement_id", "settlement_date", "gross_amount", "processing_fee", "net_payout"],
        "sample_filename": "settlement-report.pdf",
    },
    {
        "key": "invoice",
        "label": "GST invoice",
        "description": "Tax invoice with GSTIN, invoice number, line items and payable amount.",
        "document_type": "invoice",
        "expected_fields": ["invoice_number", "invoice_date", "gstin", "total_amount", "gst_amount"],
        "sample_filename": "invoice.pdf",
    },
    {
        "key": "gst_statement",
        "label": "GST statement",
        "description": "Monthly tax component summary with CGST, SGST and IGST.",
        "document_type": "gst_statement",
        "expected_fields": ["period", "gstin", "taxable_value", "cgst", "sgst", "igst"],
        "sample_filename": "gst-statement.csv",
    },
    {
        "key": "bank_statement",
        "label": "Bank statement",
        "description": "Credit and debit entries with UTR references and closing balance.",
        "document_type": "bank_statement",
        "expected_fields": ["account_number", "statement_date", "opening_balance", "closing_balance"],
        "sample_filename": "bank-statement.csv",
    },
    {
        "key": "notice",
        "label": "Notice",
        "description": "Unstructured notice with a reference and due date.",
        "document_type": "notice",
        "expected_fields": ["notice_reference", "notice_date", "due_date"],
        "sample_filename": "notice.txt",
    },
    {
        "key": "receipt",
        "label": "Payment receipt",
        "description": "Receipt with payment reference, mode and amount received.",
        "document_type": "receipt",
        "expected_fields": ["receipt_number", "payment_reference", "amount_received"],
        "sample_filename": "receipt.pdf",
    },
    {
        "key": "refund_advice",
        "label": "Refund advice",
        "description": "Refund instruction with original payment reference and refund amount.",
        "document_type": "notice",
        "expected_fields": ["refund_reference", "payment_reference", "refund_amount"],
        "sample_filename": "refund-advice.txt",
    },
    {
        "key": "fee_note",
        "label": "Fee note",
        "description": "Processing fee breakdown with rate and GST component.",
        "document_type": "settlement_report",
        "expected_fields": ["fee_reference", "fee_amount", "fee_gst"],
        "sample_filename": "fee-note.txt",
    },
    {
        "key": "credit_note",
        "label": "Credit note",
        "description": "Credit note with original invoice and credited amount.",
        "document_type": "invoice",
        "expected_fields": ["credit_note_number", "invoice_number", "credit_amount"],
        "sample_filename": "credit-note.txt",
    },
    {
        "key": "payment_reminder",
        "label": "Payment reminder",
        "description": "Overdue invoice reminder with due date and outstanding amount.",
        "document_type": "invoice",
        "expected_fields": ["invoice_number", "due_date", "outstanding_amount"],
        "sample_filename": "payment-reminder.txt",
    },
    {
        "key": "payout_summary",
        "label": "Payout summary",
        "description": "Spreadsheet of payouts with settlement IDs and amounts.",
        "document_type": "settlement_report",
        "expected_fields": ["settlement_id", "gross_amount", "net_payout"],
        "sample_filename": "payout-summary.xlsx",
    },
    {
        "key": "reconciliation_statement",
        "label": "Reconciliation statement",
        "description": "Expected-versus-actual statement with discrepancy values.",
        "document_type": "settlement_report",
        "expected_fields": ["settlement_id", "expected_amount", "actual_amount", "difference"],
        "sample_filename": "reconciliation-statement.csv",
    },
)


class DocumentQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    view: Literal["library", "upload", "processing", "review", "templates", "evidence", "history"] = "library"
    status: str | None = Field(default=None, max_length=40)
    document_type: str | None = Field(default=None, max_length=60)
    review_status: str | None = Field(default=None, max_length=30)
    search: str | None = Field(default=None, max_length=160)
    page: int = Field(default=1, ge=1, le=10000)
    page_size: int = Field(default=25, ge=1, le=200)
    sort_by: str = Field(default="uploaded_at", max_length=60)
    sort_order: Literal["asc", "desc"] = "desc"


class SampleGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    template: str = Field(min_length=3, max_length=60)
    count: int = Field(default=1, ge=1, le=12)
    scanned: bool = False


class ProcessRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    force: bool = False
    trigger: Literal["manual", "upload", "event", "scheduled"] = "manual"


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    review_status: Literal["in_review", "accepted", "rejected", "resolved"]
    note: str | None = Field(default=None, max_length=2000)
    actor_label: str | None = Field(default=None, max_length=120)


class DocumentPeriod(BaseModel):
    start: date | None = None
    end: date | None = None


class CapabilitiesOut(BaseModel):
    synthetic_data_notice: str = SYNTHETIC_DATA_NOTICE
    version: str = DOCUMENT_VERSION
    extraction_version: str = EXTRACTION_VERSION
    classifier_version: str = CLASSIFIER_VERSION
    matching_version: str = MATCHING_VERSION
    ocr_engine: str
    pdf_text_engine: str
    spreadsheet_engine: str
    supported_formats: tuple[str, ...] = SUPPORTED_FORMATS
    limits: dict[str, Any]


class TemplatesOut(BaseModel):
    synthetic_data_notice: str = SYNTHETIC_DATA_NOTICE
    templates: tuple[dict[str, Any], ...] = TEMPLATES
