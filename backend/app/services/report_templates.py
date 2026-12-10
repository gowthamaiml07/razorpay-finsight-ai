from __future__ import annotations

from dataclasses import dataclass, field

from app.core.errors import APIError

CALCULATION_VERSION = "phase13-v1"
SYNTHETIC_REPORT_NOTICE = (
    "Synthetic financial data. Reports are informational demonstrations and are not official "
    "financial statements, tax returns or accounting advice."
)
RECONCILIATION_REPORT_NOTICE = (
    "Synthetic financial data. Reconciliation results are deterministic demonstrations for review "
    "and do not represent confirmed financial loss, fraud, official filings or real financial corrections."
)
RECONCILIATION_CALCULATION_VERSION = "phase17-reconciliation-v1"


@dataclass(frozen=True)
class ReportTemplate:
    id: str
    name: str
    description: str
    category: str
    data_source: str
    date_bases: tuple[str, ...]
    filters: tuple[str, ...]
    columns: tuple[tuple[str, str], ...]
    groupings: tuple[str, ...]
    formats: tuple[str, ...] = ("csv", "xlsx", "pdf")
    calculation_definitions: tuple[str, ...] = field(default_factory=tuple)
    limitations: tuple[str, ...] = field(default_factory=tuple)
    calculation_version: str = CALCULATION_VERSION
    synthetic_data_notice: str = SYNTHETIC_REPORT_NOTICE

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "category": self.category,
            "data_source": self.data_source,
            "date_bases": list(self.date_bases),
            "supported_filters": list(self.filters),
            "available_columns": [{"key": key, "label": label} for key, label in self.columns],
            "supported_groupings": list(self.groupings),
            "export_formats": list(self.formats),
            "calculation_definitions": list(self.calculation_definitions),
            "known_limitations": list(self.limitations),
            "calculation_version": self.calculation_version,
            "synthetic_data_notice": self.synthetic_data_notice,
        }


_TRANSACTION_COLUMNS = (
    ("payment_id", "Payment ID"),
    ("order_reference", "Order reference"),
    ("customer_reference", "Customer reference"),
    ("payment_method", "Payment method"),
    ("currency", "Currency"),
    ("captured_amount_paise", "Captured amount (paise)"),
    ("payment_status", "Payment status"),
    ("created_at", "Created at"),
    ("captured_at", "Captured at"),
    ("processing_fee_paise", "Processing fee (paise)"),
    ("processing_fee_gst_paise", "GST on fee (paise)"),
    ("processed_refunds_paise", "Processed refunds (paise)"),
    ("net_captured_amount_paise", "Net captured amount (paise)"),
    ("settlement_allocation_status", "Settlement allocation"),
    ("invoice_reference", "Invoice reference"),
    ("failure_reason", "Recorded failure reason"),
)
_SETTLEMENT_COLUMNS = (
    ("settlement_reference", "Settlement ID"),
    ("settlement_status", "Settlement status"),
    ("created_at", "Creation date"),
    ("settlement_date", "Scheduled payout date"),
    ("actual_payout_at", "Actual payout date"),
    ("gross_amount_paise", "Gross allocated amount (paise)"),
    ("refund_amount_paise", "Refund deductions (paise)"),
    ("fee_amount_paise", "Processing fees (paise)"),
    ("gst_amount_paise", "GST on fees (paise)"),
    ("adjustment_amount_paise", "Signed adjustments (paise)"),
    ("expected_payout_paise", "Expected payout (paise)"),
    ("actual_payout_paise", "Actual payout (paise)"),
    ("signed_discrepancy_paise", "Signed discrepancy (paise)"),
    ("absolute_discrepancy_paise", "Absolute discrepancy (paise)"),
    ("reconciliation_status", "Reconciliation status"),
    ("transaction_count", "Associated transaction count"),
)
_REFUND_COLUMNS = (
    ("refund_reference", "Refund ID"),
    ("payment_id", "Original payment ID"),
    ("amount_paise", "Refund amount (paise)"),
    ("refund_type", "Refund type"),
    ("refund_status", "Processing status"),
    ("refund_reason", "Recorded reason"),
    ("initiated_at", "Created date"),
    ("processed_at", "Processed date"),
    ("failure_reason", "Recorded failure reason"),
    ("settlement_deduction_status", "Settlement deduction status"),
    ("invoice_adjustment_reference", "Invoice adjustment reference"),
    ("processing_duration_seconds", "Processing duration (seconds)"),
)
_INVOICE_COLUMNS = (
    ("invoice_id", "Invoice ID"),
    ("invoice_number", "Invoice number"),
    ("customer_reference", "Customer reference"),
    ("issued_at", "Issue date"),
    ("due_at", "Due date"),
    ("subtotal_paise", "Taxable value (paise)"),
    ("discount_paise", "Recorded discount (paise)"),
    ("tax_amount_paise", "Recorded tax (paise)"),
    ("total_amount_paise", "Invoice total (paise)"),
    ("allocated_paise", "Eligible payment allocations (paise)"),
    ("credit_paise", "Recorded credit adjustments (paise)"),
    ("outstanding_paise", "Outstanding balance (paise)"),
    ("invoice_status", "Lifecycle status"),
    ("collection_status", "Collection status"),
)
_TAX_COLUMNS = (
    ("reference_type", "Tax category"),
    ("reference_id", "Source reference"),
    ("tax_period", "Tax period"),
    ("taxable_amount_paise", "Taxable value (paise)"),
    ("cgst_paise", "CGST (paise)"),
    ("sgst_paise", "SGST (paise)"),
    ("igst_paise", "IGST (paise)"),
    ("total_tax_paise", "Recorded tax (paise)"),
    ("calculation_definition", "Calculation definition"),
)

TEMPLATES: dict[str, ReportTemplate] = {
    template.id: template
    for template in (
        ReportTemplate(
            id="financial_performance_summary",
            name="Financial Performance Summary",
            description="Authoritative captured, refunded, invoiced, settled and tax position for one financial cohort.",
            category="summary",
            data_source="transactions, refunds, settlements, invoices, tax records and adjustments",
            date_bases=("captured_at", "created_at", "settlement_date", "issued_at", "processed_at"),
            filters=("payment_method", "transaction_status", "settlement_status", "refund_status", "invoice_status", "customer_reference", "min_amount_paise", "max_amount_paise"),
            columns=(("metric", "Metric"), ("value_paise", "Value (paise)"), ("value_count", "Count"), ("definition", "Definition")),
            groupings=("day", "week", "month", "quarter", "year", "payment_method"),
            calculation_definitions=(
                "Captured revenue is the sum of eligible transaction amounts; invoiced revenue is never added to captured revenue.",
                "Net captured amount is captured amount minus processed refunds only.",
                "Expected and actual payouts are reported from settlement records; pending settlements are not shortfalls.",
            ),
            limitations=("Revenue cohorts are reported separately and are not interchangeable.",),
        ),
        ReportTemplate(
            id="transaction_report",
            name="Transaction Report",
            description="Detailed payment records with fees, refunds, settlement allocation and recorded failure reasons.",
            category="payments",
            data_source="transactions with linked refunds, settlement items and invoice allocations",
            date_bases=("captured_at", "created_at"),
            filters=("payment_method", "transaction_status", "customer_reference", "min_amount_paise", "max_amount_paise"),
            columns=_TRANSACTION_COLUMNS,
            groupings=("day", "week", "month", "quarter", "year", "payment_method", "financial_status"),
            calculation_definitions=(
                "Net captured amount is max(0, captured amount - processed refunds).",
                "Failed and pending refunds are excluded from processed refund deductions.",
            ),
            limitations=("Failure reasons are shown only when recorded in PostgreSQL.",),
        ),
        ReportTemplate(
            id="settlement_report",
            name="Settlement Report",
            description="Settlement payout waterfall with expected, actual and signed discrepancy values.",
            category="settlements",
            data_source="settlements, settlement items and signed adjustments",
            date_bases=("settlement_date", "created_at", "actual_payout_at"),
            filters=("settlement_status", "reconciliation_status", "min_amount_paise", "max_amount_paise"),
            columns=_SETTLEMENT_COLUMNS,
            groupings=("day", "week", "month", "quarter", "year", "financial_status"),
            calculation_definitions=(
                "Expected payout is gross minus refund deductions, fees, fee GST plus signed adjustments.",
                "Signed discrepancy is actual minus expected only when an actual payout is recorded.",
            ),
            limitations=("A pending settlement without an actual payout is not classified as a confirmed shortfall.",),
        ),
        ReportTemplate(
            id="settlement_discrepancy_report",
            name="Settlement Discrepancy Report",
            description="Payout differences, evidence coverage and records requiring review without inferred root causes.",
            category="settlements",
            data_source="settlements, reconciliation items, signed adjustments and supporting documents",
            date_bases=("settlement_date", "created_at", "actual_payout_at"),
            filters=("settlement_status", "reconciliation_status", "min_amount_paise", "max_amount_paise"),
            columns=(
                ("settlement_reference", "Settlement reference"),
                ("expected_payout_paise", "Expected payout (paise)"),
                ("actual_payout_paise", "Actual payout (paise)"),
                ("signed_discrepancy_paise", "Signed difference (paise)"),
                ("absolute_discrepancy_paise", "Absolute difference (paise)"),
                ("reconciliation_status", "Reconciliation status"),
                ("evidence_reference", "Supporting evidence"),
                ("related_adjustments", "Related adjustments"),
                ("missing_evidence", "Missing evidence"),
            ),
            groupings=("day", "week", "month", "quarter", "year", "financial_status"),
            calculation_definitions=("Discrepancy is computed from recorded expected and actual payouts only.",),
            limitations=("Root causes are not inferred. Full reconciliation intelligence remains a later phase.",),
        ),
        ReportTemplate(
            id="refund_report",
            name="Refund Report",
            description="Refund lifecycle, processing status, settlement deductions and invoice adjustment evidence.",
            category="refunds",
            data_source="refunds with payment, settlement deduction and invoice adjustment links",
            date_bases=("processed_at", "initiated_at", "created_at"),
            filters=("refund_status", "payment_method", "customer_reference", "min_amount_paise", "max_amount_paise"),
            columns=_REFUND_COLUMNS,
            groupings=("day", "week", "month", "quarter", "year", "financial_status", "payment_method"),
            calculation_definitions=("Only processed refunds are treated as financial deductions.",),
            limitations=("Pending and failed refunds are retained as lifecycle evidence, not as processed deductions.",),
        ),
        ReportTemplate(
            id="invoice_report",
            name="Invoice Report",
            description="Invoice issuance, collections, credits and outstanding receivables by customer.",
            category="invoices",
            data_source="invoices, invoice allocations and credit adjustments",
            date_bases=("issued_at", "due_at", "created_at"),
            filters=("invoice_status", "customer_reference", "min_amount_paise", "max_amount_paise"),
            columns=_INVOICE_COLUMNS,
            groupings=("day", "week", "month", "quarter", "year", "financial_status", "customer_reference"),
            calculation_definitions=(
                "Outstanding balance is max(0, invoice total - eligible allocations - recorded credits).",
                "Drafts and cancelled invoices are excluded from collectible receivables.",
            ),
            limitations=("Invoice issuance and payment collection are separate financial cohorts.",),
        ),
        ReportTemplate(
            id="accounts_receivable_aging_report",
            name="Accounts Receivable Aging Report",
            description="Outstanding receivables grouped into Indian-standard overdue buckets.",
            category="invoices",
            data_source="invoices with sequential payment allocations and credits",
            date_bases=("due_at", "issued_at"),
            filters=("invoice_status", "customer_reference", "min_amount_paise", "max_amount_paise"),
            columns=(("aging_bucket", "Aging bucket"), ("invoice_count", "Invoice count"), ("outstanding_paise", "Outstanding (paise)")),
            groupings=("financial_status", "customer_reference"),
            calculation_definitions=("Aging is measured at the selected period end in Asia/Kolkata.",),
            limitations=("Drafts and cancelled invoices are not collectible receivables.",),
        ),
        ReportTemplate(
            id="payment_method_performance_report",
            name="Payment Method Performance Report",
            description="Revenue, success, fee, tax and refund metrics grouped by recorded payment method.",
            category="payments",
            data_source="transactions, processing-fee tax records and processed refunds",
            date_bases=("captured_at", "created_at"),
            filters=("payment_method", "transaction_status", "min_amount_paise", "max_amount_paise"),
            columns=(
                ("payment_method", "Payment method"),
                ("transaction_count", "Transaction count"),
                ("captured_amount_paise", "Captured amount (paise)"),
                ("successful_count", "Successful payments"),
                ("failed_count", "Failed payments"),
                ("success_rate_bps", "Success rate (bps)"),
                ("average_captured_amount_paise", "Average captured amount (paise)"),
                ("processing_fee_paise", "Processing fees (paise)"),
                ("processing_fee_gst_paise", "GST on fees (paise)"),
                ("processed_refunds_paise", "Processed refunds (paise)"),
                ("net_captured_amount_paise", "Net captured amount (paise)"),
            ),
            groupings=("payment_method", "day", "week", "month", "quarter", "year"),
            calculation_definitions=("Success rate uses integer basis points and returns zero for an empty denominator.",),
            limitations=("Unrecorded payment methods are grouped as 'Not recorded'.",),
        ),
        ReportTemplate(
            id="failed_payment_analysis_report",
            name="Failed Payment Analysis Report",
            description="Failed payment counts and amounts using only recorded failure reasons.",
            category="payments",
            data_source="failed transactions",
            date_bases=("created_at", "captured_at"),
            filters=("payment_method", "customer_reference", "min_amount_paise", "max_amount_paise"),
            columns=(
                ("payment_id", "Payment ID"),
                ("payment_method", "Payment method"),
                ("amount_paise", "Amount (paise)"),
                ("failure_reason", "Recorded failure reason"),
                ("failure_category", "Failure category"),
                ("failed_at", "Failure timestamp"),
                ("order_reference", "Order reference"),
            ),
            groupings=("day", "week", "month", "quarter", "year", "payment_method", "financial_status"),
            calculation_definitions=("Failure rate is failed count divided by all transactions in the cohort, in basis points.",),
            limitations=("No gateway codes, fraud conclusions or causes are inferred.",),
        ),
        ReportTemplate(
            id="processing_fee_report",
            name="Processing Fee Report",
            description="Recorded processing fees and fee GST from payment tax records and settlements.",
            category="tax",
            data_source="payment processing fee tax records and settlement fee declarations",
            date_bases=("created_at", "settlement_date"),
            filters=("payment_method", "tax_category", "min_amount_paise", "max_amount_paise"),
            columns=(
                ("reference_id", "Source reference"),
                ("tax_period", "Tax period"),
                ("taxable_amount_paise", "Fee amount (paise)"),
                ("gst_paise", "Fee GST (paise)"),
                ("combined_charges_paise", "Combined charges (paise)"),
                ("source_resource", "Source resource"),
            ),
            groupings=("day", "week", "month", "quarter", "year", "tax_category"),
            calculation_definitions=("Combined charges equal recorded fee plus recorded GST; settlement header GST is never re-added to item GST.",),
            limitations=("No unsupported GST liability or input tax credit eligibility is inferred.",),
        ),
        ReportTemplate(
            id="gst_tax_summary_report",
            name="GST and Tax Summary Report",
            description="Recorded invoice GST, processing-fee GST, components and signed tax adjustments.",
            category="tax",
            data_source="tax records, invoices, processing fees and signed tax adjustments",
            date_bases=("created_at", "issued_at", "tax_period"),
            filters=("tax_category", "min_amount_paise", "max_amount_paise"),
            columns=_TAX_COLUMNS,
            groupings=("day", "week", "month", "quarter", "year", "tax_category"),
            calculation_definitions=("Components sum to total tax. Signed adjustments are negative reversals and are never represented as new tax.",),
            limitations=("Not an official GST return. Place of supply and input tax credit eligibility are not modelled.",),
        ),
        ReportTemplate(
            id="refund_adjustment_report",
            name="Refund Adjustment Report",
            description="Signed refund-driven tax reversals and their sequential allocation evidence.",
            category="tax",
            data_source="signed tax adjustments linked to refunds and tax records",
            date_bases=("created_at", "tax_period"),
            filters=("refund_status", "tax_category", "min_amount_paise", "max_amount_paise"),
            columns=(
                ("adjustment_id", "Adjustment ID"),
                ("refund_reference", "Refund reference"),
                ("tax_record_id", "Tax record"),
                ("allocation_sequence", "Allocation sequence"),
                ("taxable_amount_paise", "Taxable reversal (paise)"),
                ("total_tax_paise", "Tax reversal (paise)"),
                ("reason", "Reason"),
                ("source_resource", "Source resource"),
            ),
            groupings=("day", "week", "month", "quarter", "year", "tax_category"),
            calculation_definitions=("Allocations are consumed in deterministic order; a refund share is applied at most once.",),
            limitations=("Tax records remain non-negative; reversals are stored as separate signed rows.",),
        ),
        ReportTemplate(
            id="merchant_financial_review_report",
            name="Merchant Financial Review Report",
            description="Cross-module evidence pack for accountant review of one financial period.",
            category="summary",
            data_source="all authoritative merchant financial records",
            date_bases=("captured_at", "created_at", "settlement_date", "issued_at"),
            filters=("payment_method", "transaction_status", "settlement_status", "refund_status", "invoice_status", "customer_reference", "reconciliation_status"),
            columns=(("record_type", "Record type"), ("reference", "Reference"), ("recorded_value_paise", "Recorded value (paise)"), ("record_status", "Status"), ("recorded_at", "Recorded at"), ("source_resource", "Source resource")),
            groupings=("day", "week", "month", "quarter", "year", "financial_status"),
            calculation_definitions=("Every row links to an authoritative source record; no derived values replace recorded values.",),
            limitations=("This is an evidence index, not an audited financial statement.",),
        ),
        ReportTemplate(
            id="reconciliation_summary",
            name="Reconciliation Summary",
            description="Authoritative expected-versus-actual payout waterfall, match rate and evidence coverage.",
            category="reconciliation",
            data_source="settlements, settlement items, refunds, fees, tax records and signed adjustments",
            date_bases=("settlement_date", "created_at", "updated_at"),
            filters=("status", "category", "evidence_status", "min_amount_paise", "max_amount_paise"),
            columns=_SETTLEMENT_COLUMNS,
            groupings=("day", "week", "month", "financial_status"),
            calculation_definitions=(
                "Expected payout is gross minus refund deductions, fees and fee GST plus signed adjustments.",
                "Reconciliation results are deterministic and do not confirm financial loss.",
            ),
            limitations=("Pending settlements are not evaluated as confirmed payout shortfalls.",),
            calculation_version=RECONCILIATION_CALCULATION_VERSION,
            synthetic_data_notice=RECONCILIATION_REPORT_NOTICE,
        ),
        ReportTemplate(
            id="settlement_reconciliation",
            name="Settlement Reconciliation",
            description="Settlement-level reconciliation status, discrepancy and supporting allocation evidence.",
            category="reconciliation",
            data_source="settlements, settlement items and settlement adjustments",
            date_bases=("settlement_date", "created_at", "updated_at"),
            filters=("status", "category", "min_amount_paise", "max_amount_paise"),
            columns=_SETTLEMENT_COLUMNS,
            groupings=("day", "week", "month", "reconciliation_status"),
            calculation_definitions=("Signed difference is actual payout minus expected payout in integer paise.",),
            limitations=("Root causes are limited to recorded financial relationships.",),
            calculation_version=RECONCILIATION_CALCULATION_VERSION,
            synthetic_data_notice=RECONCILIATION_REPORT_NOTICE,
        ),
        ReportTemplate(
            id="transaction_allocation",
            name="Transaction Allocation Reconciliation",
            description="Transaction allocation rows, duplicates and missing settlement evidence.",
            category="reconciliation",
            data_source="settlement items and transaction records",
            date_bases=("created_at", "settlement_date"),
            filters=("entity_type", "entity_id", "status", "search"),
            columns=_TRANSACTION_COLUMNS,
            groupings=("day", "week", "month", "payment_method"),
            calculation_definitions=("Allocation status is derived only from persisted settlement item rows.",),
            limitations=("Gateway-level settlement files are not imported.",),
            calculation_version=RECONCILIATION_CALCULATION_VERSION,
            synthetic_data_notice=RECONCILIATION_REPORT_NOTICE,
        ),
        ReportTemplate(
            id="refund_deduction_reconciliation",
            name="Refund Deduction Reconciliation",
            description="Processed refunds compared with recorded settlement refund deductions.",
            category="reconciliation",
            data_source="refunds, transactions and settlement items",
            date_bases=("processed_at", "created_at", "settlement_date"),
            filters=("status", "category", "min_amount_paise", "max_amount_paise"),
            columns=_REFUND_COLUMNS,
            groupings=("day", "week", "month", "refund_status"),
            calculation_definitions=("Only processed refunds are compared as settlement deductions.",),
            limitations=("Pending and failed refunds are lifecycle evidence, not deductions.",),
            calculation_version=RECONCILIATION_CALCULATION_VERSION,
            synthetic_data_notice=RECONCILIATION_REPORT_NOTICE,
        ),
        ReportTemplate(
            id="invoice_reconciliation",
            name="Invoice Reconciliation",
            description="Invoice totals compared with recorded eligible allocations and credits.",
            category="reconciliation",
            data_source="invoices, invoice allocations and credit adjustments",
            date_bases=("issued_at", "due_at", "created_at"),
            filters=("status", "category", "min_amount_paise", "max_amount_paise"),
            columns=_INVOICE_COLUMNS,
            groupings=("day", "week", "month", "invoice_status"),
            calculation_definitions=("Outstanding balance uses integer paise and never double-counts credits.",),
            limitations=("Invoice issuance and payment collection are separate cohorts.",),
            calculation_version=RECONCILIATION_CALCULATION_VERSION,
            synthetic_data_notice=RECONCILIATION_REPORT_NOTICE,
        ),
        ReportTemplate(
            id="payout_variance_analysis",
            name="Payout Variance Analysis",
            description="Deterministic period-over-period actual payout movement and residual disclosure.",
            category="reconciliation",
            data_source="settlement payout cohorts across current and previous periods",
            date_bases=("settlement_date", "created_at"),
            filters=("range_key", "start_date", "end_date"),
            columns=(("component", "Component"), ("amount_paise", "Amount (paise)"), ("note", "Note")),
            groupings=("day", "week", "month"),
            calculation_definitions=("Contribution residual is disclosed instead of being attributed to unsupported causes.",),
            limitations=("Comparison windows are deterministic and never imply real losses.",),
            calculation_version=RECONCILIATION_CALCULATION_VERSION,
            synthetic_data_notice=RECONCILIATION_REPORT_NOTICE,
        ),
        ReportTemplate(
            id="discrepancy_review",
            name="Discrepancy Review Pack",
            description="Prioritized reconciliation discrepancies with evidence state and review notes.",
            category="reconciliation",
            data_source="reconciliation results, evidence records and review events",
            date_bases=("evaluated_at", "settlement_date"),
            filters=("status", "category", "priority", "evidence_status"),
            columns=(
                ("entity_reference", "Entity reference"),
                ("reconciliation_status", "Status"),
                ("discrepancy_category", "Category"),
                ("signed_difference_paise", "Signed difference (paise)"),
                ("absolute_difference_paise", "Absolute difference (paise)"),
                ("evidence_status", "Evidence status"),
                ("review_priority", "Priority"),
            ),
            groupings=("day", "week", "month", "reconciliation_status"),
            calculation_definitions=("Priority is derived from absolute difference and evidence completeness.",),
            limitations=("Review state is local and does not represent an official correction.",),
            calculation_version=RECONCILIATION_CALCULATION_VERSION,
            synthetic_data_notice=RECONCILIATION_REPORT_NOTICE,
        ),
        ReportTemplate(
            id="financial_evidence",
            name="Financial Evidence Index",
            description="Evidence index linking reconciliation values to authoritative PostgreSQL records.",
            category="reconciliation",
            data_source="settlements, transactions, refunds, invoices, tax records and financial events",
            date_bases=("created_at", "settlement_date", "evaluated_at"),
            filters=("entity_type", "entity_id", "status", "search"),
            columns=(
                ("evidence_id", "Evidence ID"),
                ("source_entity_type", "Source type"),
                ("source_entity_id", "Source ID"),
                ("source_field", "Source field"),
                ("recorded_value", "Recorded value"),
                ("classification", "Classification"),
                ("source_navigation_path", "Source path"),
            ),
            groupings=("day", "week", "month", "source_entity_type"),
            calculation_definitions=("Evidence is classified as recorded, calculated, historical, estimated, missing or assumed.",),
            limitations=("No evidence is treated as verified without its authoritative source record.",),
            calculation_version=RECONCILIATION_CALCULATION_VERSION,
            synthetic_data_notice=RECONCILIATION_REPORT_NOTICE,
        ),
    )
}


def list_templates(category: str | None = None, search: str | None = None) -> list[dict[str, object]]:
    items = [template.to_dict() for template in TEMPLATES.values()]
    if category and category != "all":
        items = [item for item in items if item["category"] == category]
    if search:
        needle = search.strip().casefold()
        items = [
            item
            for item in items
            if needle in str(item["name"]).casefold() or needle in str(item["description"]).casefold()
        ]
    return sorted(items, key=lambda item: str(item["name"]))


def get_template(template_id: str) -> ReportTemplate:
    template = TEMPLATES.get(template_id)
    if template is None:
        raise APIError(404, "template_not_found", "The report template was not found.", {"template_id": template_id})
    return template
