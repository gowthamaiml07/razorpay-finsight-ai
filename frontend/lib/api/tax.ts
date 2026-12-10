import { z } from "zod";
import { API_BASE_URL, downloadBlob, downloadCsvBlob, pageSchema, requestJson } from "@/lib/api/client";

export const TAX_SYNTHETIC_NOTICE =
  "Synthetic financial data. Tax summaries are informational and intended for accountant review. They are not official GST returns or tax advice.";

export const TAX_RANGES = [
  "today",
  "yesterday",
  "7d",
  "30d",
  "90d",
  "365d",
  "12m",
  "this_month",
  "last_month",
  "custom",
] as const;
export const TAX_DATE_BASIS = [
  "created_at",
  "tax_period",
  "issued_at",
  "captured_at",
  "settlement_date",
  "processed_at",
] as const;
export const TAX_GRANULARITIES = ["day", "week", "month"] as const;
export const TAX_REFERENCE_TYPES = ["payment_processing_fee", "merchant_sale", "invoice"] as const;
export const TAX_RECONCILIATION_STATUSES = ["matched", "variance", "missing", "no_records"] as const;
export const TAX_COMPLIANCE_VIEWS = [
  "overview",
  "processing-fees",
  "invoice-gst",
  "adjustments",
  "reconciliation",
  "compliance",
  "reports",
  "evidence",
] as const;
export const TAX_QUARTERS = ["Q1", "Q2", "Q3", "Q4"] as const;
export const TAX_COMPLIANCE_RECONCILIATION_STATUSES = [
  "matched",
  "difference_detected",
  "missing_evidence",
  "not_applicable",
  "requires_review",
] as const;
export const TAX_DATA_QUALITY_STATUSES = [
  "informational",
  "data_inconsistency",
  "missing_evidence",
  "review_required",
  "satisfied",
  "not_applicable",
] as const;
export const TAX_REVIEW_STATUSES = [
  "not_reviewed",
  "under_review",
  "reviewed_internally",
  "additional_evidence_required",
] as const;
export const TAX_COMPLIANCE_REPORTS = [
  "invoice_gst",
  "processing_fees",
  "settlement_deductions",
  "refund_adjustments",
  "credit_adjustments",
  "reconciliation",
  "missing_evidence",
  "period_summary",
  "accountant_review",
] as const;
export const TAX_SORT_FIELDS = [
  "created_at",
  "tax_period",
  "reference_type",
  "reference_id",
  "taxable_amount_paise",
  "cgst_paise",
  "sgst_paise",
  "igst_paise",
  "total_tax_paise",
  "id",
] as const;
export const TAX_SORT_ORDERS = ["asc", "desc"] as const;
export const TAX_DATA_SOURCES = ["synthetic", "seeded", "import", "simulation"] as const;

export type TaxRangeKey = (typeof TAX_RANGES)[number];
export type TaxDateBasis = (typeof TAX_DATE_BASIS)[number];
export type TaxGranularity = (typeof TAX_GRANULARITIES)[number];
export type TaxReferenceType = (typeof TAX_REFERENCE_TYPES)[number];
export type TaxReconciliationStatus = (typeof TAX_RECONCILIATION_STATUSES)[number];
export type TaxComplianceView = (typeof TAX_COMPLIANCE_VIEWS)[number];
export type TaxQuarter = (typeof TAX_QUARTERS)[number];
export type TaxComplianceReconciliationStatus = (typeof TAX_COMPLIANCE_RECONCILIATION_STATUSES)[number];
export type TaxDataQualityStatus = (typeof TAX_DATA_QUALITY_STATUSES)[number];
export type TaxReviewStatus = (typeof TAX_REVIEW_STATUSES)[number];
export type TaxComplianceReport = (typeof TAX_COMPLIANCE_REPORTS)[number];
export type TaxSortBy = (typeof TAX_SORT_FIELDS)[number];
export type TaxSortOrder = (typeof TAX_SORT_ORDERS)[number];

export type TaxIntelligenceParams = {
  period?: string;
  range?: TaxRangeKey;
  startDate?: string;
  endDate?: string;
  dateBasis?: TaxDateBasis;
  granularity?: TaxGranularity;
  referenceType?: TaxReferenceType;
  search?: string;
  referenceId?: string;
  financialYear?: string;
  quarter?: TaxQuarter;
  paymentMethod?: string;
  invoiceStatus?: string;
  settlementId?: string;
  refundId?: string;
  reconciliationStatus?: TaxComplianceReconciliationStatus;
  dataQualityStatus?: TaxDataQualityStatus;
  minAmountPaise?: number;
  maxAmountPaise?: number;
  page?: number;
  pageSize?: number;
  sortBy?: TaxSortBy | string;
  sortOrder?: TaxSortOrder;
};

export type TaxComplianceParams = TaxIntelligenceParams;

export type TaxReviewNoteInput = {
  financialYear: string;
  taxPeriod?: string | null;
  status: TaxReviewStatus;
  note: string;
};

export type TaxReviewReminderInput = {
  title: string;
  financialYear: string;
  taxPeriod?: string | null;
  dueDate: string;
};

export type TaxReviewReminderPatch = {
  completed?: boolean;
  title?: string;
  dueDate?: string;
  financialYear?: string;
  taxPeriod?: string | null;
};

const taxValueSchema = z.union([z.string(), z.number().int(), z.null()]);
const reconciliationStatusSchema = z.enum(TAX_RECONCILIATION_STATUSES);
const referenceTypeSchema = z.enum(TAX_REFERENCE_TYPES);

export const taxCohortSchema = z.looseObject({
  key: z.string(),
  label: z.string(),
  start: z.string(),
  end: z.string(),
  timezone: z.string().default("Asia/Kolkata"),
});

export const taxSummarySchema = z.looseObject({
  cohort: taxCohortSchema,
  period: z.string().nullable(),
  date_basis: z.enum(TAX_DATE_BASIS),
  kpis: z.record(z.string(), z.number().int()),
  metrics: z.record(z.string(), z.number().int()),
  note: z.string(),
  generated_at: z.string(),
  data_mode: z.literal("synthetic"),
});

export const taxTrendPointSchema = z.looseObject({
  start: z.string(),
  label: z.string(),
  taxable_amount_paise: z.number().int(),
  cgst_paise: z.number().int(),
  sgst_paise: z.number().int(),
  igst_paise: z.number().int(),
  total_tax_paise: z.number().int(),
  signed_adjustment_paise: z.number().int(),
  adjusted_tax_paise: z.number().int(),
  record_count: z.number().int(),
});

export const taxTrendSchema = z.looseObject({
  cohort: taxCohortSchema,
  period: z.string().nullable(),
  date_basis: z.enum(TAX_DATE_BASIS),
  granularity: z.enum(TAX_GRANULARITIES),
  points: z.array(taxTrendPointSchema),
  note: z.string(),
  generated_at: z.string(),
  data_mode: z.literal("synthetic"),
});

export const taxReferenceBreakdownSchema = z.looseObject({
  reference_type: referenceTypeSchema,
  record_count: z.number().int(),
  taxable_amount_paise: z.number().int(),
  cgst_paise: z.number().int(),
  sgst_paise: z.number().int(),
  igst_paise: z.number().int(),
  total_tax_paise: z.number().int(),
  signed_adjustment_paise: z.number().int(),
  adjusted_tax_paise: z.number().int(),
  share_bps: z.number().int(),
});

export const taxPeriodBreakdownSchema = z.looseObject({
  tax_period: z.string(),
  record_count: z.number().int(),
  total_tax_paise: z.number().int(),
  signed_adjustment_paise: z.number().int(),
  adjusted_tax_paise: z.number().int(),
});

export const taxBreakdownSchema = z.looseObject({
  cohort: taxCohortSchema,
  components: z.record(z.string(), z.number().int()),
  by_reference_type: z.array(taxReferenceBreakdownSchema),
  by_tax_period: z.array(taxPeriodBreakdownSchema),
  note: z.string(),
  generated_at: z.string(),
  data_mode: z.literal("synthetic"),
});

export const taxPeriodSchema = z.looseObject({
  tax_period: z.string(),
  record_count: z.number().int(),
  taxable_amount_paise: z.number().int(),
  cgst_paise: z.number().int(),
  sgst_paise: z.number().int(),
  igst_paise: z.number().int(),
  total_tax_paise: z.number().int(),
  signed_adjustment_paise: z.number().int(),
  adjusted_tax_paise: z.number().int(),
  first_recorded_at: z.string(),
  last_recorded_at: z.string(),
});

export const taxPeriodsSchema = z.looseObject({
  cohort: taxCohortSchema,
  items: z.array(taxPeriodSchema),
  note: z.string(),
  generated_at: z.string(),
  data_mode: z.literal("synthetic"),
});

export const taxAnomalySchema = z.looseObject({
  id: z.string(),
  anomaly_type: z.string(),
  severity: z.string(),
  reference_type: referenceTypeSchema,
  record_id: z.string().nullable(),
  reference_id: z.string(),
  tax_period: z.string(),
  message: z.string(),
  observed_paise: z.number().int(),
  expected_paise: z.number().int(),
  difference_paise: z.number().int(),
  source: z.string(),
});

export const taxAnomaliesSchema = z.looseObject({
  cohort: taxCohortSchema,
  items: z.array(taxAnomalySchema),
  total: z.number().int(),
  note: z.string(),
  generated_at: z.string(),
  data_mode: z.literal("synthetic"),
});

export const taxReconciliationRowSchema = z.looseObject({
  reference_type: referenceTypeSchema,
  record_count: z.number().int(),
  declared_taxable_paise: z.number().int(),
  declared_tax_paise: z.number().int(),
  transaction_gst_paise: z.number().int(),
  settlement_gst_paise: z.number().int(),
  expected_tax_paise: z.number().int(),
  signed_adjustment_paise: z.number().int(),
  adjusted_declared_paise: z.number().int(),
  difference_paise: z.number().int(),
  status: reconciliationStatusSchema,
  note: z.string(),
});

export const taxReconciliationSchema = z.looseObject({
  cohort: taxCohortSchema,
  rows: z.array(taxReconciliationRowSchema),
  overall_status: reconciliationStatusSchema,
  note: z.string(),
  generated_at: z.string(),
  data_mode: z.literal("synthetic"),
});

export const taxFilingChecklistItemSchema = z.looseObject({
  key: z.string(),
  label: z.string(),
  status: z.enum(["ready", "review", "unavailable"]),
  detail: z.string(),
  evidence: z.string(),
});

export const taxFilingChecklistSchema = z.looseObject({
  cohort: taxCohortSchema,
  period: z.string().nullable(),
  items: z.array(taxFilingChecklistItemSchema),
  ready_count: z.number().int(),
  review_count: z.number().int(),
  note: z.string(),
  generated_at: z.string(),
  data_mode: z.literal("synthetic"),
});

export const taxRecordRowSchema = z.looseObject({
  id: z.string(),
  merchant_id: z.string(),
  reference_type: referenceTypeSchema,
  reference_id: z.string(),
  taxable_amount_paise: z.number().int(),
  cgst_paise: z.number().int(),
  sgst_paise: z.number().int(),
  igst_paise: z.number().int(),
  total_tax_paise: z.number().int(),
  tax_period: z.string(),
  created_at: z.string(),
  signed_adjustment_paise: z.number().int(),
  adjusted_tax_paise: z.number().int(),
  reconciliation_status: reconciliationStatusSchema,
  linked_reference: z.string().nullable(),
});

export const taxPageSchema = pageSchema(taxRecordRowSchema);

export const taxLinkedSourceSchema = z.looseObject({
  reference_type: referenceTypeSchema,
  reference_id: z.string(),
  source_kind: z.enum(["transaction", "invoice", "unavailable"]),
  source_id: z.string().nullable(),
  display_reference: z.string().nullable(),
  fields: z.record(z.string(), taxValueSchema),
  navigation_action: z.string().nullable(),
  note: z.string(),
});

export const taxDetailSchema = taxRecordRowSchema.extend({
  linked_source: taxLinkedSourceSchema,
  anomaly_count: z.number().int(),
  adjustment_count: z.number().int(),
  note: z.string(),
  data_freshness_at: z.string(),
});

export const taxEvidenceSchema = z.looseObject({
  type: z.string(),
  reference: z.string(),
  field: z.string(),
  value: taxValueSchema,
  timestamp: z.string().nullable(),
  source: z.string(),
  navigation_action: z.string(),
  recorded: z.boolean().default(true),
});

export const taxTimelineEntrySchema = z.looseObject({
  id: z.string(),
  event_type: z.string(),
  title: z.string(),
  description: z.string(),
  occurred_at: z.string(),
  entity_id: z.string(),
  source: z.string(),
  recorded: z.boolean().default(true),
});

export const taxTimelineSchema = z.looseObject({
  record_id: z.string(),
  items: z.array(taxTimelineEntrySchema),
  total: z.number().int(),
  note: z.string(),
});

export const taxAdjustmentSchema = z.looseObject({
  id: z.string(),
  merchant_id: z.string(),
  transaction_id: z.string(),
  refund_id: z.string(),
  tax_record_id: z.string(),
  allocation_sequence: z.number().int(),
  adjustment_type: z.string(),
  taxable_amount_paise: z.number().int(),
  cgst_paise: z.number().int(),
  sgst_paise: z.number().int(),
  igst_paise: z.number().int(),
  total_tax_paise: z.number().int(),
  tax_period: z.string(),
  reason: z.string(),
  created_at: z.string(),
  data_source: z.enum(TAX_DATA_SOURCES),
});

export const taxAdjustmentsSchema = z.looseObject({
  record_id: z.string(),
  items: z.array(taxAdjustmentSchema),
  total: z.number().int(),
  signed_total_paise: z.number().int(),
  note: z.string(),
});

export type TaxSummary = z.infer<typeof taxSummarySchema>;
export type TaxTrend = z.infer<typeof taxTrendSchema>;
export type TaxTrendPoint = z.infer<typeof taxTrendPointSchema>;
export type TaxBreakdown = z.infer<typeof taxBreakdownSchema>;
export type TaxReferenceBreakdown = z.infer<typeof taxReferenceBreakdownSchema>;
export type TaxPeriodBreakdown = z.infer<typeof taxPeriodBreakdownSchema>;
export type TaxPeriods = z.infer<typeof taxPeriodsSchema>;
export type TaxPeriod = z.infer<typeof taxPeriodSchema>;
export type TaxAnomalies = z.infer<typeof taxAnomaliesSchema>;
export type TaxAnomaly = z.infer<typeof taxAnomalySchema>;
export type TaxReconciliation = z.infer<typeof taxReconciliationSchema>;
export type TaxReconciliationRow = z.infer<typeof taxReconciliationRowSchema>;
export type TaxFilingChecklist = z.infer<typeof taxFilingChecklistSchema>;
export type TaxFilingChecklistItem = z.infer<typeof taxFilingChecklistItemSchema>;
export type TaxRow = z.infer<typeof taxRecordRowSchema>;
export type TaxPage = z.infer<typeof taxPageSchema>;
export type TaxDetail = z.infer<typeof taxDetailSchema>;
export type TaxLinkedSource = z.infer<typeof taxLinkedSourceSchema>;
export type TaxEvidence = z.infer<typeof taxEvidenceSchema>;
export type TaxTimeline = z.infer<typeof taxTimelineSchema>;
export type TaxTimelineEntry = z.infer<typeof taxTimelineEntrySchema>;
export type TaxAdjustments = z.infer<typeof taxAdjustmentsSchema>;
export type TaxAdjustment = z.infer<typeof taxAdjustmentSchema>;

export function taxQuerySuffix(params: TaxIntelligenceParams = {}): string {
  const search = new URLSearchParams();
  const mapping: Record<keyof TaxIntelligenceParams, string> = {
    period: "period",
    range: "range",
    startDate: "start_date",
    endDate: "end_date",
    dateBasis: "date_basis",
    granularity: "granularity",
    referenceType: "reference_type",
    search: "search",
    referenceId: "reference_id",
    financialYear: "financial_year",
    quarter: "quarter",
    paymentMethod: "payment_method",
    invoiceStatus: "invoice_status",
    settlementId: "settlement_id",
    refundId: "refund_id",
    reconciliationStatus: "reconciliation_status",
    dataQualityStatus: "data_quality_status",
    minAmountPaise: "min_amount_paise",
    maxAmountPaise: "max_amount_paise",
    page: "page",
    pageSize: "page_size",
    sortBy: "sort_by",
    sortOrder: "sort_order",
  };
  for (const [key, apiKey] of Object.entries(mapping) as [keyof TaxIntelligenceParams, string][]) {
    const value = params[key];
    if (value === undefined || value === null || value === "" || value === "all") continue;
    search.set(apiKey, String(value));
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

function taxViewPath(view: string, params: TaxIntelligenceParams): string {
  return `/api/v1/tax/intelligence/${view}${taxQuerySuffix(params)}`;
}

function taxRecordPath(recordId: string, view: string): string {
  return `/api/v1/tax/intelligence/records/${encodeURIComponent(recordId)}/${view}`;
}

export function taxExportPath(params: TaxIntelligenceParams = {}): string {
  return taxViewPath("export", params);
}

export function taxExportUrl(params: TaxIntelligenceParams = {}): string {
  return `${API_BASE_URL}${taxExportPath(params)}`;
}

export function getTaxSummary(params: TaxIntelligenceParams): Promise<TaxSummary> {
  return requestJson(taxViewPath("summary", params), taxSummarySchema);
}

export function getTaxTrends(params: TaxIntelligenceParams): Promise<TaxTrend> {
  return requestJson(taxViewPath("trends", params), taxTrendSchema);
}

export function getTaxBreakdown(params: TaxIntelligenceParams): Promise<TaxBreakdown> {
  return requestJson(taxViewPath("breakdown", params), taxBreakdownSchema);
}

export function getTaxPeriods(params: TaxIntelligenceParams): Promise<TaxPeriods> {
  return requestJson(taxViewPath("periods", params), taxPeriodsSchema);
}

export function getTaxAnomalies(params: TaxIntelligenceParams): Promise<TaxAnomalies> {
  return requestJson(taxViewPath("anomalies", params), taxAnomaliesSchema);
}

export function getTaxReconciliation(params: TaxIntelligenceParams): Promise<TaxReconciliation> {
  return requestJson(taxViewPath("reconciliation", params), taxReconciliationSchema);
}

export function getTaxFilingChecklist(params: TaxIntelligenceParams): Promise<TaxFilingChecklist> {
  return requestJson(taxViewPath("filing-checklist", params), taxFilingChecklistSchema);
}

export function getTaxExplorer(params: TaxIntelligenceParams): Promise<TaxPage> {
  return requestJson(taxViewPath("explorer", params), taxPageSchema);
}

export function getTaxDetail(recordId: string): Promise<TaxDetail> {
  return requestJson(taxRecordPath(recordId, "detail"), taxDetailSchema);
}

export function getTaxEvidence(recordId: string): Promise<TaxEvidence[]> {
  return requestJson(taxRecordPath(recordId, "evidence"), z.array(taxEvidenceSchema));
}

export function getTaxLinkedSource(recordId: string): Promise<TaxLinkedSource> {
  return requestJson(taxRecordPath(recordId, "linked-source"), taxLinkedSourceSchema);
}

export function getTaxTimeline(recordId: string): Promise<TaxTimeline> {
  return requestJson(taxRecordPath(recordId, "timeline"), taxTimelineSchema);
}

export function getTaxAdjustments(recordId: string): Promise<TaxAdjustments> {
  return requestJson(taxRecordPath(recordId, "adjustments"), taxAdjustmentsSchema);
}

export function getTaxExportCsv(params: TaxIntelligenceParams = {}): Promise<void> {
  return downloadCsvBlob(taxExportPath(params), "tax-intelligence.csv");
}

export const taxComplianceCohortSchema = z.looseObject({
  key: z.string(),
  label: z.string(),
  start: z.string(),
  end: z.string(),
  timezone: z.string().default("Asia/Kolkata"),
  financial_year: z.string().nullable().optional(),
  quarter: z.string().nullable().optional(),
  period: z.string().nullable().optional(),
  date_basis: z.string().optional(),
  window_source: z.string().optional(),
  start_inclusive: z.string().optional(),
  end_exclusive: z.string().optional(),
  description: z.string().optional(),
  commercial_month_basis: z.string().optional(),
});

function taxComplianceEnvelopeSchema<T extends z.ZodTypeAny>(item: T) {
  return z.looseObject({
    cohort: taxComplianceCohortSchema,
    generated_at: z.string(),
    data_mode: z.literal("synthetic"),
    note: z.string(),
    metrics: z.record(z.string(), z.unknown()),
    items: z.array(item),
    previous_metrics: z.record(z.string(), z.unknown()).nullable().optional(),
  });
}

const taxFinancialYearItemSchema = z.looseObject({
  key: z.string(),
  label: z.string(),
  start: z.string(),
  end: z.string(),
});

const taxProcessingFeeItemSchema = z.looseObject({
  dimension: z.string(),
  key: z.string(),
  label: z.string(),
  fee_paise: z.number().int(),
  gst_paise: z.number().int(),
  combined_paise: z.number().int(),
  record_count: z.number().int(),
  records_with_fee: z.number().int(),
  records_with_gst: z.number().int(),
  average_fee_paise: z.number().int(),
  effective_fee_rate_bps: z.number().int(),
  effective_tax_rate_bps: z.number().int(),
  source_path: z.string(),
});

const taxInvoiceGstItemSchema = z.looseObject({
  invoice_id: z.string(),
  invoice_number: z.string(),
  customer_reference: z.string().nullable(),
  invoice_status: z.string(),
  issued_at: z.string().nullable(),
  taxable_value_paise: z.number().int(),
  tax_amount_paise: z.number().int(),
  recorded_rate_bps: z.number().int().nullable(),
  component_breakdown_available: z.boolean(),
  source_path: z.string(),
});

const taxGstComponentItemSchema = z.looseObject({
  reference_type: z.string(),
  taxable_amount_paise: z.number().int(),
  cgst_paise: z.number().int(),
  sgst_paise: z.number().int(),
  igst_paise: z.number().int(),
  total_tax_paise: z.number().int(),
  record_count: z.number().int(),
  source_type: z.string(),
});

const taxGstRateItemSchema = z.looseObject({
  rate_bps: z.number().int().nullable(),
  label: z.string(),
  taxable_amount_paise: z.number().int(),
  tax_amount_paise: z.number().int(),
  record_count: z.number().int(),
  share_bps: z.number().int(),
  source_path: z.string(),
});

const taxSettlementDeductionItemSchema = z.looseObject({
  settlement_id: z.string(),
  settlement_reference: z.string(),
  settlement_date: z.string().nullable(),
  status: z.string(),
  gross_amount_paise: z.number().int(),
  fee_paise: z.number().int(),
  gst_paise: z.number().int(),
  declared_item_gst_paise: z.number().int(),
  unallocated_gst_paise: z.number().int(),
  refund_paise: z.number().int(),
  expected_payout_paise: z.number().int(),
  actual_payout_paise: z.number().int(),
  source_path: z.string(),
});

const taxRefundAdjustmentItemSchema = z.looseObject({
  refund_id: z.string(),
  refund_reference: z.string(),
  refund_amount_paise: z.number().int(),
  processed_at: z.string().nullable(),
  transaction_id: z.string().nullable(),
  payment_id: z.string().nullable(),
  adjustment_count: z.number().int(),
  fee_reversal_paise: z.number().int(),
  gst_reversal_paise: z.number().int(),
  sale_reversal_paise: z.number().int(),
  invoice_reversal_paise: z.number().int(),
  signed_total_paise: z.number().int(),
  source_path: z.string(),
});

const taxCreditAdjustmentItemSchema = z.looseObject({
  adjustment_id: z.string(),
  invoice_id: z.string(),
  invoice_number: z.string(),
  customer_reference: z.string().nullable(),
  amount_paise: z.number().int(),
  reason: z.string(),
  created_at: z.string().nullable(),
  source_path: z.string(),
});

const taxReconciliationV2ItemSchema = z.looseObject({
  check: z.string(),
  status: z.enum(TAX_COMPLIANCE_RECONCILIATION_STATUSES),
  record_count: z.number().int(),
  recorded_paise: z.number().int(),
  expected_paise: z.number().int(),
  difference_paise: z.number().int(),
  evidence: z.string(),
  record_ids: z.array(z.string()),
  note: z.string(),
  source_path: z.string(),
});

const taxDataQualityItemSchema = z.looseObject({
  check: z.string(),
  category: z.string(),
  status: z.enum(TAX_DATA_QUALITY_STATUSES),
  applicable: z.boolean(),
  satisfied: z.boolean(),
  observed_count: z.number().int(),
  expected_count: z.number().int(),
  detail: z.string(),
  note: z.string(),
  source_path: z.string(),
});

const taxInsightItemSchema = z.looseObject({
  id: z.string(),
  title: z.string(),
  description: z.string(),
  severity: z.string(),
  rule: z.string(),
  recorded_paise: z.number().int(),
  previous_paise: z.number().int(),
  change_bps: z.number().int(),
  count: z.number().int(),
  evidence: z.string(),
  action: z.string(),
  source_path: z.string(),
  navigation: z.string().optional(),
});

const taxEvidenceFeedItemSchema = z.looseObject({
  id: z.string(),
  type: z.string(),
  reference: z.string().nullable(),
  field: z.string(),
  value: z.unknown(),
  timestamp: z.string().nullable(),
  source: z.string(),
  navigation_action: z.string(),
  recorded: z.boolean(),
});

export const taxFinancialYearsSchema = taxComplianceEnvelopeSchema(taxFinancialYearItemSchema);
export const taxProcessingFeesSchema = taxComplianceEnvelopeSchema(taxProcessingFeeItemSchema);
export const taxInvoiceGstSchema = taxComplianceEnvelopeSchema(taxInvoiceGstItemSchema);
export const taxGstComponentsSchema = taxComplianceEnvelopeSchema(taxGstComponentItemSchema);
export const taxGstRatesSchema = taxComplianceEnvelopeSchema(taxGstRateItemSchema);
export const taxSettlementDeductionsSchema = taxComplianceEnvelopeSchema(taxSettlementDeductionItemSchema);
export const taxRefundAdjustmentsSchema = taxComplianceEnvelopeSchema(taxRefundAdjustmentItemSchema);
export const taxCreditAdjustmentsSchema = taxComplianceEnvelopeSchema(taxCreditAdjustmentItemSchema);
export const taxReconciliationV2Schema = taxComplianceEnvelopeSchema(taxReconciliationV2ItemSchema);
export const taxDataQualitySchema = taxComplianceEnvelopeSchema(taxDataQualityItemSchema);
export const taxInsightsSchema = taxComplianceEnvelopeSchema(taxInsightItemSchema);
export const taxEvidenceFeedSchema = taxComplianceEnvelopeSchema(taxEvidenceFeedItemSchema);

export const taxReviewNoteSchema = z.looseObject({
  merchant_id: z.string(),
  financial_year: z.string(),
  tax_period: z.string().nullable(),
  status: z.enum(TAX_REVIEW_STATUSES),
  note: z.string(),
  created_at: z.string(),
  updated_at: z.string(),
});

export const taxReviewReminderSchema = z.looseObject({
  id: z.string(),
  merchant_id: z.string(),
  title: z.string(),
  financial_year: z.string(),
  tax_period: z.string().nullable(),
  due_date: z.string(),
  completed: z.boolean(),
  created_at: z.string(),
  updated_at: z.string(),
});

export type TaxComplianceCohort = z.infer<typeof taxComplianceCohortSchema>;
export type TaxComplianceEnvelope<T extends Record<string, unknown> = Record<string, unknown>> = {
  cohort: TaxComplianceCohort;
  generated_at: string;
  data_mode: "synthetic";
  note: string;
  metrics: Record<string, unknown>;
  items: T[];
  previous_metrics?: Record<string, unknown> | null;
};
export type TaxFinancialYears = z.infer<typeof taxFinancialYearsSchema>;
export type TaxProcessingFees = z.infer<typeof taxProcessingFeesSchema>;
export type TaxInvoiceGst = z.infer<typeof taxInvoiceGstSchema>;
export type TaxGstComponents = z.infer<typeof taxGstComponentsSchema>;
export type TaxGstRates = z.infer<typeof taxGstRatesSchema>;
export type TaxSettlementDeductions = z.infer<typeof taxSettlementDeductionsSchema>;
export type TaxRefundAdjustments = z.infer<typeof taxRefundAdjustmentsSchema>;
export type TaxCreditAdjustments = z.infer<typeof taxCreditAdjustmentsSchema>;
export type TaxReconciliationV2 = z.infer<typeof taxReconciliationV2Schema>;
export type TaxDataQuality = z.infer<typeof taxDataQualitySchema>;
export type TaxInsights = z.infer<typeof taxInsightsSchema>;
export type TaxEvidenceFeed = z.infer<typeof taxEvidenceFeedSchema>;
export type TaxReviewNote = z.infer<typeof taxReviewNoteSchema>;
export type TaxReviewReminder = z.infer<typeof taxReviewReminderSchema>;

function taxCompliancePath(view: string, params: TaxComplianceParams = {}): string {
  return `/api/v1/tax/intelligence/${view}${taxQuerySuffix(params)}`;
}

export function taxComplianceExportPath(
  report: TaxComplianceReport,
  format: "csv" | "pdf" = "csv",
  params: TaxComplianceParams = {},
): string {
  const search = new URLSearchParams(taxQuerySuffix(params).replace(/^\?/, ""));
  search.set("report", report);
  search.set("format", format);
  return `/api/v1/tax/intelligence/reports/export?${search.toString()}`;
}

export function taxComplianceExportUrl(
  report: TaxComplianceReport,
  format: "csv" | "pdf" = "csv",
  params: TaxComplianceParams = {},
): string {
  return `${API_BASE_URL}${taxComplianceExportPath(report, format, params)}`;
}

function taxReviewNotePath(financialYear: string, taxPeriod?: string | null): string {
  const search = new URLSearchParams({ financial_year: financialYear });
  if (taxPeriod) search.set("tax_period", taxPeriod);
  return `/api/v1/tax/intelligence/review-note?${search.toString()}`;
}

function taxReviewRemindersPath(financialYear?: string): string {
  const search = new URLSearchParams();
  if (financialYear) search.set("financial_year", financialYear);
  const query = search.toString();
  return `/api/v1/tax/intelligence/review-reminders${query ? `?${query}` : ""}`;
}

export function getTaxFinancialYears(params: TaxComplianceParams = {}): Promise<TaxFinancialYears> {
  return requestJson(taxCompliancePath("financial-years", params), taxFinancialYearsSchema);
}

export function getTaxProcessingFees(params: TaxComplianceParams = {}): Promise<TaxProcessingFees> {
  return requestJson(taxCompliancePath("processing-fees", params), taxProcessingFeesSchema);
}

export function getTaxInvoiceGst(params: TaxComplianceParams = {}): Promise<TaxInvoiceGst> {
  return requestJson(taxCompliancePath("invoice-gst", params), taxInvoiceGstSchema);
}

export function getTaxGstComponents(params: TaxComplianceParams = {}): Promise<TaxGstComponents> {
  return requestJson(taxCompliancePath("gst-components", params), taxGstComponentsSchema);
}

export function getTaxGstRates(params: TaxComplianceParams = {}): Promise<TaxGstRates> {
  return requestJson(taxCompliancePath("gst-rates", params), taxGstRatesSchema);
}

export function getTaxSettlementDeductions(params: TaxComplianceParams = {}): Promise<TaxSettlementDeductions> {
  return requestJson(taxCompliancePath("settlement-deductions", params), taxSettlementDeductionsSchema);
}

export function getTaxRefundAdjustments(params: TaxComplianceParams = {}): Promise<TaxRefundAdjustments> {
  return requestJson(taxCompliancePath("refund-adjustments", params), taxRefundAdjustmentsSchema);
}

export function getTaxCreditAdjustments(params: TaxComplianceParams = {}): Promise<TaxCreditAdjustments> {
  return requestJson(taxCompliancePath("credit-adjustments", params), taxCreditAdjustmentsSchema);
}

export function getTaxReconciliationV2(params: TaxComplianceParams = {}): Promise<TaxReconciliationV2> {
  return requestJson(taxCompliancePath("reconciliation-v2", params), taxReconciliationV2Schema);
}

export function getTaxDataQuality(params: TaxComplianceParams = {}): Promise<TaxDataQuality> {
  return requestJson(taxCompliancePath("data-quality", params), taxDataQualitySchema);
}

export function getTaxInsights(params: TaxComplianceParams = {}): Promise<TaxInsights> {
  return requestJson(taxCompliancePath("insights", params), taxInsightsSchema);
}

export function getTaxEvidenceFeed(params: TaxComplianceParams = {}): Promise<TaxEvidenceFeed> {
  return requestJson(taxCompliancePath("evidence", params), taxEvidenceFeedSchema);
}

export function getTaxReviewNote(financialYear: string, taxPeriod?: string | null): Promise<TaxReviewNote> {
  return requestJson(taxReviewNotePath(financialYear, taxPeriod), taxReviewNoteSchema);
}

export function putTaxReviewNote(body: TaxReviewNoteInput): Promise<TaxReviewNote> {
  return requestJson("/api/v1/tax/intelligence/review-note", taxReviewNoteSchema, {
    method: "PUT",
    body: {
      financial_year: body.financialYear,
      tax_period: body.taxPeriod || null,
      status: body.status,
      note: body.note,
    },
  });
}

export function getTaxReviewReminders(financialYear?: string): Promise<TaxReviewReminder[]> {
  return requestJson(taxReviewRemindersPath(financialYear), z.array(taxReviewReminderSchema));
}

export function createTaxReviewReminder(body: TaxReviewReminderInput): Promise<TaxReviewReminder> {
  return requestJson("/api/v1/tax/intelligence/review-reminders", taxReviewReminderSchema, {
    method: "POST",
    body: {
      title: body.title,
      financial_year: body.financialYear,
      tax_period: body.taxPeriod || null,
      due_date: body.dueDate,
    },
  });
}

export function patchTaxReviewReminder(id: string, patch: TaxReviewReminderPatch): Promise<TaxReviewReminder> {
  const body: Record<string, unknown> = {};
  if (patch.completed !== undefined) body.completed = patch.completed;
  if (patch.title !== undefined) body.title = patch.title;
  if (patch.dueDate !== undefined) body.due_date = patch.dueDate;
  if (patch.financialYear !== undefined) body.financial_year = patch.financialYear;
  if (patch.taxPeriod !== undefined) body.tax_period = patch.taxPeriod || null;
  return requestJson(`/api/v1/tax/intelligence/review-reminders/${encodeURIComponent(id)}`, taxReviewReminderSchema, {
    method: "PATCH",
    body,
  });
}

export async function downloadTaxReport(
  report: TaxComplianceReport,
  format: "csv" | "pdf",
  params: TaxComplianceParams = {},
): Promise<void> {
  const path = taxComplianceExportPath(report, format, params);
  if (format === "csv") await downloadCsvBlob(path, `tax-${report}.csv`);
  else await downloadBlob(path, `tax-${report}.pdf`, "application/pdf");
}
