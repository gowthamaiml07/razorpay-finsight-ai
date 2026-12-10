from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Invoice, Refund, Settlement, Transaction
from app.schemas.documents import TEMPLATES


def _rupees(paise: int) -> str:
    sign = "-" if paise < 0 else ""
    value = abs(int(paise))
    return f"{sign}Rs {value // 100}.{value % 100:02d}"


def _lines(template: str, record: Any) -> tuple[str, list[str]]:
    if isinstance(record, Settlement):
        reference = record.settlement_reference
        mapping = {
            "settlement_report": [
                "SETTLEMENT REPORT",
                f"Settlement ID: {reference}",
                f"Settlement Date: {record.settlement_date.date().isoformat()}",
                f"Gross Amount: {_rupees(record.gross_amount_paise)}",
                f"Processing Fee: {_rupees(record.fee_amount_paise)}",
                f"GST Amount: {_rupees(record.gst_amount_paise)}",
                f"Net Payout: {_rupees(record.expected_payout_paise)}",
            ],
            "payout_summary": [
                "PAYOUT SUMMARY",
                f"Settlement ID: {reference}",
                f"Payout Date: {record.settlement_date.date().isoformat()}",
                f"Gross Amount: {_rupees(record.gross_amount_paise)}",
                f"Net Amount: {_rupees(record.expected_payout_paise)}",
            ],
            "reconciliation_statement": [
                "RECONCILIATION STATEMENT",
                f"Settlement ID: {reference}",
                f"Expected Amount: {_rupees(record.expected_payout_paise)}",
                f"Actual Amount: {_rupees(record.actual_payout_paise)}",
                f"Difference: {_rupees(record.expected_payout_paise - record.actual_payout_paise)}",
            ],
            "fee_note": [
                "FEE NOTE",
                f"Fee Reference: FEE-{reference}",
                f"Processing Fee: {_rupees(record.fee_amount_paise)}",
                f"Fee GST: {_rupees(record.gst_amount_paise)}",
                "Fee Rate: 2.00 %",
            ],
        }
    elif isinstance(record, Invoice):
        reference = record.invoice_number
        mapping = {
            "invoice": [
                "TAX INVOICE",
                f"Invoice Number: {reference}",
                f"Invoice Date: {record.issued_at.date().isoformat()}",
                f"GSTIN: {record.gstin or '27AABCU9603R1ZM'}",
                f"Total Amount: {_rupees(record.total_amount_paise)}",
                f"GST Amount: {_rupees(record.tax_amount_paise)}",
            ],
            "credit_note": [
                "CREDIT NOTE",
                f"Credit Note Number: CN-{reference}",
                f"Invoice Number: {reference}",
                f"Credited Amount: {_rupees(record.total_amount_paise // 10)}",
            ],
            "payment_reminder": [
                "PAYMENT REMINDER",
                f"Invoice Number: {reference}",
                f"Due Date: {record.due_at.date().isoformat()}",
                f"Outstanding Amount: {_rupees(record.total_amount_paise)}",
            ],
            "receipt": [
                "PAYMENT RECEIPT",
                f"Receipt Number: RCP-{reference}",
                f"Payment Reference: {reference}",
                f"Amount Received: {_rupees(record.total_amount_paise)}",
            ],
        }
    elif isinstance(record, Transaction):
        reference = record.payment_id
        mapping = {
            "receipt": [
                "PAYMENT RECEIPT",
                f"Receipt Number: RCP-{reference}",
                f"Payment Reference: {reference}",
                f"Amount Received: {_rupees(record.amount_paise)}",
            ],
            "refund_advice": [
                "REFUND ADVICE",
                f"Refund Reference: RF-{reference}",
                f"Original Payment: {reference}",
                f"Refund Amount: {_rupees(record.amount_paise // 10)}",
            ],
        }
    elif isinstance(record, Refund):
        reference = record.refund_reference
        mapping = {
            "refund_advice": [
                "REFUND ADVICE",
                f"Refund Reference: {reference}",
                f"Original Payment: {record.transaction.payment_id if record.transaction else 'PAY-DEMO'}",
                f"Refund Amount: {_rupees(record.amount_paise)}",
            ],
        }
    else:
        mapping = {}
    return (reference, mapping.get(template, [template.upper(), "Synthetic document generated for review."]))


def _pdf_bytes(lines: list[str]) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    y = 790
    for index, line in enumerate(lines):
        pdf.setFont("Helvetica-Bold" if index == 0 else "Helvetica", 18 if index == 0 else 12)
        pdf.drawString(60, y, line)
        y -= 28
    pdf.save()
    return buffer.getvalue()


def _scanned_pdf_bytes(lines: list[str]) -> bytes:
    import pypdfium2 as pdfium
    from PIL import Image

    text_pdf = _pdf_bytes(lines)
    source = pdfium.PdfDocument(text_pdf)
    image = source[0].render(scale=2).to_pil().convert("RGB")
    source.close()
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)
    output = io.BytesIO()
    pdf = canvas.Canvas(output, pagesize=A4)
    from reportlab.lib.utils import ImageReader

    pdf.drawImage(ImageReader(buffer), 0, 0, width=A4[0], height=A4[1])
    pdf.save()
    return output.getvalue()


def _csv_bytes(template: str, lines: list[str]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    if template == "gst_statement":
        writer.writerow(["Period", "GSTIN", "Taxable Value", "CGST", "SGST", "IGST"])
        writer.writerow(["2026-11", "27AABCU9603R1ZM", "100000.00", "9000.00", "9000.00", "0.00"])
    elif template == "bank_statement":
        writer.writerow(["Statement Date", "Account Number", "Description", "Debit", "Credit", "Closing Balance"])
        writer.writerow(["2026-11-25", "000000123456", "SETTLEMENT CREDIT", "0.00", "50000.00", "125000.00"])
    else:
        writer.writerow(["Field", "Value"])
        for line in lines[1:]:
            if ":" in line:
                key, value = line.split(":", 1)
                writer.writerow([key.strip(), value.strip()])
    return buffer.getvalue().encode("utf-8")


def _xlsx_bytes(template: str, lines: list[str]) -> bytes:
    from openpyxl import Workbook

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Synthetic"
    rows: list[list[str]] = [["Field", "Value"]]
    for line in lines[1:]:
        if ":" in line:
            key, value = line.split(":", 1)
            rows.append([key.strip(), value.strip()])
    for row in rows:
        sheet.append(row)
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


def _text_bytes(lines: list[str]) -> bytes:
    return ("\n".join(lines) + "\n").encode("utf-8")


def _select_records(db: Session, merchant_id: str, template: str, count: int) -> list[Any]:
    if template in {"invoice", "credit_note", "payment_reminder", "gst_statement"}:
        return list(db.scalars(select(Invoice).where(Invoice.merchant_id == merchant_id).limit(count)).all())
    if template == "refund_advice":
        refunds = list(db.scalars(select(Refund).where(Refund.merchant_id == merchant_id).limit(count)).all())
        if refunds:
            return refunds
        return list(db.scalars(select(Transaction).where(Transaction.merchant_id == merchant_id).limit(count)).all())
    if template in {"receipt", "bank_statement"}:
        return list(db.scalars(select(Transaction).where(Transaction.merchant_id == merchant_id).limit(count)).all())
    return list(db.scalars(select(Settlement).where(Settlement.merchant_id == merchant_id).limit(count)).all())


def generate_sample(
    db: Session,
    merchant_id: str,
    template: str,
    index: int = 0,
    scanned: bool = False,
) -> dict[str, Any]:
    template_info = next((item for item in TEMPLATES if item["key"] == template), None)
    if template_info is None:
        raise ValueError("unknown_template")
    records = _select_records(db, merchant_id, template, index + 1)
    if len(records) <= index:
        raise ValueError("no_financial_records")
    reference, lines = _lines(template, records[index])
    filename_template = str(template_info["sample_filename"])
    suffix = filename_template.rsplit(".", 1)[-1].lower()
    if scanned:
        suffix = "pdf"
        content = _scanned_pdf_bytes(lines)
        filename = f"scanned-{template}-{reference}.pdf"
        mime = "application/pdf"
    elif suffix == "pdf":
        content = _pdf_bytes(lines)
        filename = f"{template}-{reference}.pdf"
        mime = "application/pdf"
    elif suffix == "csv":
        content = _csv_bytes(template, lines)
        filename = f"{template}-{reference}.csv"
        mime = "text/csv"
    elif suffix == "xlsx":
        content = _xlsx_bytes(template, lines)
        filename = f"{template}-{reference}.xlsx"
        mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        content = _text_bytes(lines)
        filename = f"{template}-{reference}.txt"
        mime = "text/plain"
    return {
        "filename": filename,
        "content": content,
        "mime_type": mime,
        "template": template,
        "reference": reference,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


def generate_all_templates(db: Session, merchant_id: str) -> list[dict[str, Any]]:
    samples: list[dict[str, Any]] = []
    for index, template in enumerate(TEMPLATES):
        try:
            samples.append(generate_sample(db, merchant_id, str(template["key"]), index % 3))
        except ValueError:
            continue
    return samples
