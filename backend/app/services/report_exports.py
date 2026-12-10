from __future__ import annotations

import csv
import io
import re
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

 
from app.services.report_templates import SYNTHETIC_REPORT_NOTICE

CSV_NUMERIC_PATTERN = re.compile(r"^[+-]?\d+(?:\.\d+)?$")
UNSAFE_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _raw_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    return str(value)


def _cell_text(value: Any) -> str:
    text = _raw_text(value)
    if text and text[0] in UNSAFE_FORMULA_PREFIXES and not CSV_NUMERIC_PATTERN.fullmatch(text):
        return "'" + text
    return text


def _safe_text(value: Any) -> str:
    return _raw_text(value)


def _inr(paise: int) -> str:
    amount = int(paise)
    sign = "-" if amount < 0 else ""
    absolute = abs(amount)
    return f"{sign}{absolute // 100}.{absolute % 100:02d}"


def _stable_headers(columns: list[dict[str, str]], rows: list[dict[str, Any]]) -> tuple[list[str], list[str]]:
    selected = [column["key"] for column in columns]
    labels = [column.get("label") or column["key"] for column in columns]
    if not selected and rows:
        selected = [key for key in rows[0] if not key.startswith("_")]
        labels = list(selected)
    if not labels:
        labels = list(selected)
    return selected, labels


def export_csv(
    columns: list[dict[str, str]],
    rows: list[dict[str, Any]],
    summary: dict[str, Any],
    config: dict[str, Any],
    period: dict[str, str],
) -> bytes:
    keys, labels = _stable_headers(columns, rows)
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["Razorpay FinSight AI — synthetic financial report"])
    writer.writerow(["Report template", config.get("template_id", "")])
    writer.writerow(["Financial period", period.get("label", "")])
    writer.writerow(["Date basis", config.get("date_basis", "")])
    writer.writerow(["Synthetic data notice", config.get("synthetic_data_notice", SYNTHETIC_REPORT_NOTICE)])
    writer.writerow([])
    writer.writerow(labels or keys)
    for row in rows:
        writer.writerow([_cell_text(row.get(key)) for key in keys])
    writer.writerow([])
    writer.writerow(["Record count", len(rows)])
    writer.writerow(["Calculation version", summary.get("calculation_version", "phase13-v1")])
    return output.getvalue().encode("utf-8")


def export_xlsx(
    columns: list[dict[str, str]],
    rows: list[dict[str, Any]],
    summary: dict[str, Any],
    totals: dict[str, Any],
    config: dict[str, Any],
    period: dict[str, str],
    evidence: list[dict[str, Any]],
    limitations: list[str],
) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    workbook = Workbook()
    header_fill = PatternFill("solid", fgColor="2563EB")
    header_font = Font(color="FFFFFF", bold=True)
    title_font = Font(bold=True, size=14, color="0F172A")

    def style_header(sheet: Any, row_number: int, width: int) -> None:
        for index in range(1, width + 1):
            cell = sheet.cell(row=row_number, column=index)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(vertical="center")
        sheet.freeze_panes = f"A{row_number + 1}"

    def auto_size(sheet: Any, width: int) -> None:
        for index in range(1, width + 1):
            longest = max((len(str(sheet.cell(row=row, column=index).value or "")) for row in range(1, min(sheet.max_row, 60) + 1)), default=8)
            sheet.column_dimensions[get_column_letter(index)].width = min(max(longest + 2, 12), 42)

    summary_sheet = workbook.active
    summary_sheet.title = "Report Summary"
    summary_sheet.append(["Razorpay FinSight AI", "Synthetic financial report"])
    summary_sheet["A1"].font = title_font
    summary_sheet.append(["Template", config.get("template_id", "")])
    summary_sheet.append(["Financial period", period.get("label", "")])
    summary_sheet.append(["Date basis", config.get("date_basis", "")])
    summary_sheet.append(["Generated at", _cell_text(config.get("generated_at"))])
    summary_sheet.append(["Record count", len(rows)])
    summary_sheet.append(["Synthetic data notice", config.get("synthetic_data_notice", SYNTHETIC_REPORT_NOTICE)])
    summary_sheet.append([])
    summary_sheet.append(["Metric", "Value"])
    style_header(summary_sheet, 9, 2)
    summary_sheet.freeze_panes = "A10"
    for key, value in totals.items():
        if isinstance(value, int) and not isinstance(value, bool):
            summary_sheet.append([key, value])
            cell = summary_sheet.cell(row=summary_sheet.max_row, column=2)
            cell.number_format = "Rs. #,##0.00"
        else:
            summary_sheet.append([key, _cell_text(value)])
    auto_size(summary_sheet, 2)

    keys, labels = _stable_headers(columns, rows)
    detail = workbook.create_sheet("Detailed Records")
    detail.append(labels or keys)
    style_header(detail, 1, len(keys))
    for row in rows:
        values: list[Any] = []
        for key in keys:
            value = row.get(key)
            if isinstance(value, int) and not isinstance(value, bool) and key.endswith("_paise"):
                values.append(float(Decimal(value) / Decimal(100)))
            elif isinstance(value, datetime):
                values.append(value.isoformat())
            else:
                values.append(_safe_text(value))
        detail.append(values)
        for index, key in enumerate(keys, start=1):
            if key.endswith("_paise") and isinstance(row.get(key), int):
                detail.cell(row=detail.max_row, column=index).number_format = "Rs. #,##0.00"
    detail.auto_filter.ref = f"A1:{get_column_letter(max(1, len(keys)))}{max(1, detail.max_row)}"
    auto_size(detail, max(1, len(keys)))

    breakdown = workbook.create_sheet("Financial Breakdown")
    breakdown.append(["Metric", "Value (paise)", "Value (INR)"])
    style_header(breakdown, 1, 3)
    for key, value in totals.items():
        if isinstance(value, int) and not isinstance(value, bool):
            breakdown.append([key, value, float(Decimal(value) / Decimal(100))])
            breakdown.cell(row=breakdown.max_row, column=3).number_format = "Rs. #,##0.00"
    auto_size(breakdown, 3)

    filters_sheet = workbook.create_sheet("Applied Filters")
    filters_sheet.append(["Setting", "Value"])
    style_header(filters_sheet, 1, 2)
    for key, value in config.items():
        if key == "filters":
            continue
        filters_sheet.append([key, _cell_text(value)])
    for key, value in (config.get("filters") or {}).items():
        filters_sheet.append([f"filter.{key}", _cell_text(value)])
    auto_size(filters_sheet, 2)

    definitions = workbook.create_sheet("Calculation Definitions")
    definitions.append(["Definition"])
    style_header(definitions, 1, 1)
    definitions.append([config.get("synthetic_data_notice", SYNTHETIC_REPORT_NOTICE)])
    for item in config.get("calculation_definitions") or []:
        definitions.append([_safe_text(item)])
    for item in limitations:
        definitions.append([f"Limitation: {_safe_text(item)}"])
    auto_size(definitions, 1)

    evidence_sheet = workbook.create_sheet("Financial Evidence")
    evidence_sheet.append(["Source type", "Source ID", "Recorded value (paise)", "Calculation definition", "Date cohort", "Source resource"])
    style_header(evidence_sheet, 1, 6)
    for item in evidence:
        evidence_sheet.append(
            [
                _safe_text(item.get("source_type")),
                _safe_text(item.get("source_id")),
                item.get("recorded_value_paise") if isinstance(item.get("recorded_value_paise"), int) else None,
                _safe_text(item.get("calculation_definition")),
                _safe_text(item.get("date_cohort")),
                _safe_text(item.get("source_resource")),
            ]
        )
    auto_size(evidence_sheet, 6)

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def export_pdf(
    title: str,
    columns: list[dict[str, str]],
    rows: list[dict[str, Any]],
    totals: dict[str, Any],
    config: dict[str, Any],
    period: dict[str, str],
    insights: list[dict[str, Any]],
    limitations: list[str],
) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    styles = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=styles["BodyText"], fontSize=8, leading=10, alignment=TA_LEFT)
    small = ParagraphStyle("small", parent=body, fontSize=7, leading=9, textColor=colors.HexColor("#64748B"))
    heading = ParagraphStyle("heading", parent=styles["Heading2"], fontSize=14, textColor=colors.HexColor("#0F172A"))
    buffer = io.BytesIO()

    def decorate(canvas: Any, document: Any) -> None:
        canvas.saveState()
        canvas.setFillColor(colors.HexColor("#E2E8F0"))
        canvas.setFont("Helvetica", 7)
        canvas.drawString(18 * mm, 10 * mm, "SYNTHETIC DEMONSTRATION — not an official financial statement")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {document.page}")
        canvas.restoreState()

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
        title=title,
        author="Razorpay FinSight AI",
    )
    story: list[Any] = [Paragraph("Razorpay FinSight AI", heading), Paragraph(title, styles["Heading3"])]
    story.append(Paragraph(config.get("synthetic_data_notice", SYNTHETIC_REPORT_NOTICE), small))
    story.append(Spacer(1, 6))
    meta = [
        ["Merchant", str(config.get("merchant_name", "Demo merchant"))],
        ["Financial period", str(period.get("label", ""))],
        ["Date basis", str(config.get("date_basis", ""))],
        ["Generated at", str(config.get("generated_at", ""))],
        ["Record count", str(len(rows))],
    ]
    meta_table = Table(meta, colWidths=[45 * mm, 120 * mm])
    meta_table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#E2E8F0")), ("FONTSIZE", (0, 0), (-1, -1), 8)]))
    story.append(meta_table)
    story.append(Spacer(1, 8))
    story.append(Paragraph("Executive financial summary", styles["Heading4"]))
    summary_data: list[list[str]] = [["Metric", "Value (INR)"]]
    for key, value in totals.items():
        if isinstance(value, int) and not isinstance(value, bool):
            summary_data.append([key.replace("_", " "), _inr(value)])
    summary_table = Table(summary_data, colWidths=[105 * mm, 60 * mm], repeatRows=1)
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563EB")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#E2E8F0")),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F5F7FB")]),
            ]
        )
    )
    story.append(summary_table)
    if insights:
        story.append(Spacer(1, 8))
        story.append(Paragraph("Deterministic insights", styles["Heading4"]))
        for insight in insights[:6]:
            story.append(Paragraph(f"• {insight['title']}: {insight['description']}", body))
    if limitations:
        story.append(Spacer(1, 6))
        story.append(Paragraph("Data limitations", styles["Heading4"]))
        for limitation in limitations[:8]:
            story.append(Paragraph(f"• {_safe_text(limitation)}", small))
    story.append(PageBreak())
    story.append(Paragraph("Supporting records", styles["Heading4"]))
    story.append(Paragraph("Large datasets are summarized here; CSV and XLSX exports contain the detailed records.", small))
    keys, labels = _stable_headers(columns, rows)
    display_keys = keys[:8]
    display_labels = (labels or keys)[:8]
    if rows:
        table_rows: list[list[str]] = [[str(label) for label in display_labels]]
        for row in rows[:120]:
            table_rows.append([_cell_text(row.get(key))[:42] for key in display_keys])
        detail_table = Table(table_rows, colWidths=[165 / max(1, len(display_keys)) * mm] * len(display_keys), repeatRows=1)
        detail_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0B1428")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#E2E8F0")),
                    ("FONTSIZE", (0, 0), (-1, -1), 6),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        story.append(detail_table)
        if len(rows) > 120:
            story.append(Spacer(1, 5))
            story.append(Paragraph(f"{len(rows) - 120} additional records are present in the CSV/XLSX export. This PDF does not silently truncate the report snapshot.", small))
    document.build(story, onFirstPage=decorate, onLaterPages=decorate)
    return buffer.getvalue()


def export_bytes(
    export_format: str,
    columns: list[dict[str, str]],
    rows: list[dict[str, Any]],
    summary: dict[str, Any],
    totals: dict[str, Any],
    config: dict[str, Any],
    period: dict[str, str],
    evidence: list[dict[str, Any]],
    insights: list[dict[str, Any]],
    limitations: list[str],
    title: str,
) -> bytes:
    if export_format == "csv":
        return export_csv(columns, rows, summary, config, period)
    if export_format == "xlsx":
        return export_xlsx(columns, rows, summary, totals, config, period, evidence, limitations)
    if export_format == "pdf":
        return export_pdf(title, columns, rows, totals, config, period, insights, limitations)
    raise ValueError("Unsupported export format.")
