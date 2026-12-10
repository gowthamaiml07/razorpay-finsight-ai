import { z } from "zod";
import { API_BASE_URL, pageSchema, requestJson } from "@/lib/api/client";

export const REFUND_RANGES = [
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
export const REFUND_DATE_BASIS = ["created_at", "processed_at", "status_updated_at"] as const;
export const REFUND_RATE_BASIS = ["amount", "count"] as const;
export const REFUND_GRANULARITIES = ["day", "week", "month"] as const;
export const REFUND_STATUSES = ["pending", "processed", "failed"] as const;
export const REFUND_TYPES = ["full", "partial"] as const;
export const REFUND_DEDUCTION_STATUSES = [
  "deducted_current",
  "requires_review",
  "deducted_other",
  "not_deducted",
] as const;
export const REFUND_SORT_FIELDS = [
  "created_at",
  "initiated_at",
  "processed_at",
  "status_updated_at",
  "amount_paise",
  "captured_amount_paise",
  "refund_reference",
  "payment_id",
  "refund_status",
  "refund_type",
  "deduction_status",
  "processing_duration_seconds",
  "id",
] as const;
export const REFUND_PAYMENT_METHODS = ["UPI", "Credit Card", "Debit Card", "Net Banking", "Wallet"] as const;

export type RefundRangeKey = (typeof REFUND_RANGES)[number];
export type RefundDateBasis = (typeof REFUND_DATE_BASIS)[number];
export type RefundRateBasis = (typeof REFUND_RATE_BASIS)[number];
export type RefundGranularity = (typeof REFUND_GRANULARITIES)[number];
export type RefundStatusValue = (typeof REFUND_STATUSES)[number];
export type RefundTypeValue = (typeof REFUND_TYPES)[number];
export type RefundDeductionStatus = (typeof REFUND_DEDUCTION_STATUSES)[number];
export type RefundSortBy = (typeof REFUND_SORT_FIELDS)[number];
export type RefundSortOrder = "asc" | "desc";

export type RefundIntelligenceParams = {
  range?: RefundRangeKey;
  startDate?: string;
  endDate?: string;
  dateBasis?: RefundDateBasis;
  rateBasis?: RefundRateBasis;
  granularity?: RefundGranularity;
  search?: string;
  refundId?: string;
  refundReference?: string;
  paymentId?: string;
  orderReference?: string;
  customerReference?: string;
  invoiceReference?: string;
  settlementReference?: string;
  refundStatus?: RefundStatusValue;
  refundType?: RefundTypeValue;
  paymentMethod?: string;
  reason?: string;
  minAmountPaise?: number;
  maxAmountPaise?: number;
  deductionStatus?: RefundDeductionStatus;
  page?: number;
  pageSize?: number;
  sortBy?: RefundSortBy;
  sortOrder?: RefundSortOrder;
};

const moneySchema = z.number().int().nonnegative();
const statusSchema = z.enum(REFUND_STATUSES);
const deductionStatusSchema = z.enum(REFUND_DEDUCTION_STATUSES);

export const refundCohortSchema = z.looseObject({
  key: z.string(),
  label: z.string(),
  start: z.string(),
  end: z.string(),
  timezone: z.string().default("Asia/Kolkata"),
});

export const refundSummarySchema = z.looseObject({
  cohort: refundCohortSchema,
  date_basis: z.enum(REFUND_DATE_BASIS),
  rate_basis: z.enum(REFUND_RATE_BASIS),
  kpis: z.record(z.string(), z.number().int()),
  metrics: z.record(z.string(), z.number().int()),
  generated_at: z.string(),
  data_mode: z.literal("synthetic"),
});

export const refundTrendPointSchema = z.looseObject({
  start: z.string(),
  label: z.string(),
  processed_refund_amount_paise: z.number().int(),
  request_count: z.number().int(),
  processed_refund_count: z.number().int(),
  failed_refund_count: z.number().int(),
  pending_refund_count: z.number().int(),
  refund_rate_bps: z.number().int(),
  amount_refund_rate_bps: z.number().int(),
  count_refund_rate_bps: z.number().int(),
  average_processing_duration_seconds: z.number().int(),
  full_refund_count: z.number().int(),
  partial_refund_count: z.number().int(),
});

export const refundTrendSchema = z.looseObject({
  cohort: refundCohortSchema,
  date_basis: z.enum(REFUND_DATE_BASIS),
  rate_basis: z.enum(REFUND_RATE_BASIS),
  granularity: z.enum(REFUND_GRANULARITIES),
  points: z.array(refundTrendPointSchema),
  generated_at: z.string(),
  data_mode: z.literal("synthetic"),
});

export const refundPaymentMethodShareSchema = z.looseObject({
  payment_method: z.string(),
  count: z.number().int(),
  amount_paise: z.number().int(),
  share_bps: z.number().int(),
});

export const refundReasonItemSchema = z.looseObject({
  key: z.string(),
  label: z.string(),
  count: z.number().int(),
  processed_amount_paise: z.number().int(),
  share_bps: z.number().int(),
  average_amount_paise: z.number().int(),
  payment_methods: z.array(refundPaymentMethodShareSchema),
});

export const refundReasonsSchema = z.looseObject({
  cohort: refundCohortSchema,
  items: z.array(refundReasonItemSchema),
  request_count: z.number().int(),
  note: z.string(),
  generated_at: z.string(),
  data_mode: z.literal("synthetic"),
});

export const refundFailurePointSchema = z.looseObject({
  start: z.string(),
  label: z.string(),
  count: z.number().int(),
  amount_paise: z.number().int(),
});

export const refundFailedRowSchema = z.looseObject({
  id: z.string(),
  refund_reference: z.string(),
  payment_id: z.string(),
  order_reference: z.string(),
  amount_paise: z.number().int(),
  refund_reason: z.string(),
  failure_reason: z.string(),
  initiated_at: z.string(),
  status_updated_at: z.string().nullable(),
});

export const refundFailureItemSchema = z.looseObject({
  key: z.string(),
  label: z.string(),
  count: z.number().int(),
  amount_paise: z.number().int(),
  share_bps: z.number().int(),
});

export const refundFailuresSchema = z.looseObject({
  cohort: refundCohortSchema,
  total_failed_count: z.number().int(),
  failed_amount_paise: z.number().int(),
  items: z.array(refundFailureItemSchema),
  trend: z.array(refundFailurePointSchema),
  recent_failed: z.array(refundFailedRowSchema),
  note: z.string(),
  generated_at: z.string(),
  data_mode: z.literal("synthetic"),
});

export const refundAgingBucketSchema = z.looseObject({
  key: z.string(),
  label: z.string(),
  count: z.number().int(),
  amount_paise: z.number().int(),
});

export const refundAgingSchema = z.looseObject({
  cohort: refundCohortSchema,
  buckets: z.array(refundAgingBucketSchema),
  pending_count: z.number().int(),
  pending_amount_paise: z.number().int(),
  oldest_refund_id: z.string().nullable(),
  oldest_age_seconds: z.number().int(),
  average_age_seconds: z.number().int(),
  generated_at: z.string(),
  data_mode: z.literal("synthetic"),
});

export const refundRowSchema = z.looseObject({
  id: z.string(),
  merchant_id: z.string(),
  transaction_id: z.string(),
  refund_reference: z.string(),
  payment_id: z.string(),
  order_reference: z.string(),
  customer_reference: z.string(),
  invoice_reference: z.string().nullable(),
  settlement_references: z.array(z.string()),
  amount_paise: z.number().int(),
  currency: z.string(),
  payment_method: z.string(),
  payment_status: z.string(),
  refund_status: statusSchema,
  refund_type: z.enum(REFUND_TYPES).nullable(),
  refund_reason: z.string(),
  failure_reason: z.string().nullable(),
  initiated_at: z.string(),
  processed_at: z.string().nullable(),
  status_updated_at: z.string().nullable(),
  created_at: z.string(),
  data_source: z.string(),
  captured_amount_paise: z.number().int(),
  previously_refunded_paise: z.number().int(),
  remaining_refundable_paise: z.number().int(),
  processing_duration_seconds: z.number().int().nullable(),
  deduction_status: deductionStatusSchema,
  deducted_amount_paise: z.number().int(),
});

export const refundPageSchema = pageSchema(refundRowSchema);

export const refundDetailSchema = refundRowSchema.extend({
  captured_at: z.string().nullable(),
  fee_paise: z.number().int(),
  gst_paise: z.number().int(),
  net_paise: z.number().int(),
  current_refund_status: z.string(),
  associated_refund_count: z.number().int(),
  customer_context: z.looseObject({
    customer_reference: z.string(),
    email: z.string().nullable(),
    gstin: z.string().nullable(),
    invoice_reference: z.string().nullable(),
  }),
  merchant_context: z.looseObject({
    merchant_id: z.string(),
    currency: z.string(),
    timezone: z.string().default("Asia/Kolkata"),
  }),
  data_freshness_at: z.string(),
});

export const refundTimelineEntrySchema = z.looseObject({
  id: z.string(),
  event_type: z.string(),
  title: z.string(),
  description: z.string(),
  occurred_at: z.string().nullable(),
  entity_id: z.string(),
  source: z.enum(["persisted_event", "recorded_timestamp"]),
  data_source: z.string(),
  recorded: z.boolean(),
});

export const refundTimelineSchema = z.looseObject({
  refund_id: z.string(),
  items: z.array(refundTimelineEntrySchema),
  total: z.number().int(),
  note: z.string(),
  data_mode: z.literal("synthetic"),
});

export const refundFinancialImpactSchema = z.looseObject({
  refund_id: z.string(),
  original_captured_paise: z.number().int(),
  processing_fee_paise: z.number().int(),
  processing_gst_paise: z.number().int(),
  current_refund_amount_paise: z.number().int(),
  previous_processed_refund_paise: z.number().int(),
  current_pending_reservation_paise: z.number().int(),
  remaining_refundable_paise: z.number().int(),
  net_captured_paise: z.number().int(),
  fee_reversal_paise: z.number().int().nullable(),
  tax_adjustment_paise: z.number().int().nullable(),
  fee_reversal_available: z.boolean(),
  tax_adjustment_available: z.boolean(),
  settlement_deduction_paise: z.number().int(),
  estimated_future_deduction_paise: z.number().int(),
  deduction_status: deductionStatusSchema,
  notes: z.array(z.string()),
  data_mode: z.literal("synthetic"),
});

export const refundSettlementSchema = z.looseObject({
  settlement_id: z.string(),
  settlement_reference: z.string(),
  settlement_status: z.string(),
  item_id: z.string(),
  payment_allocation_refund_paise: z.number().int(),
  deduction_amount_paise: z.number().int(),
  deduction_timestamp: z.string(),
  remaining_unallocated_paise: z.number().int(),
  payout_date: z.string(),
  utr_reference: z.string().nullable(),
  duplicate_prevention_evidence: z.boolean(),
  deduction_status: deductionStatusSchema,
  detail_url: z.string(),
});

export const refundSettlementsSchema = z.looseObject({
  refund_id: z.string(),
  items: z.array(refundSettlementSchema),
  total: z.number().int(),
  deducted_amount_paise: z.number().int(),
  remaining_unallocated_paise: z.number().int(),
  note: z.string(),
  data_mode: z.literal("synthetic"),
});

export const refundInvoiceLinkSchema = z.looseObject({
  id: z.string(),
  invoice_number: z.string(),
  customer_reference: z.string(),
  invoice_status: z.string(),
  total_amount_paise: z.number().int(),
  collected_paise: z.number().int(),
  credited_paise: z.number().int(),
  refunded_amount_paise: z.number().int(),
  outstanding_paise: z.number().int(),
  issued_at: z.string(),
  due_at: z.string(),
  paid_at: z.string().nullable(),
});

export const refundInvoiceAllocationSchema = z.looseObject({
  id: z.string(),
  invoice_id: z.string(),
  transaction_id: z.string(),
  amount_paise: z.number().int(),
  refunded_amount_paise: z.number().int(),
  created_at: z.string(),
});

export const refundCreditSchema = z.looseObject({
  id: z.string(),
  invoice_id: z.string(),
  amount_paise: z.number().int(),
  reason: z.string(),
  created_at: z.string(),
  data_source: z.string(),
});

export const refundInvoiceSchema = z.looseObject({
  refund_id: z.string(),
  invoice: refundInvoiceLinkSchema.nullable(),
  allocations: z.array(refundInvoiceAllocationSchema),
  credits: z.array(refundCreditSchema),
  note: z.string(),
  data_mode: z.literal("synthetic"),
});

export const refundEvidenceSchema = z.looseObject({
  type: z.string(),
  reference: z.string(),
  field: z.string(),
  value: z.unknown(),
  timestamp: z.string().nullable(),
  source: z.string(),
  navigation_action: z.string(),
});

export const refundEligibilitySchema = z.looseObject({
  payment_id: z.string(),
  transaction_id: z.string().nullable(),
  captured_amount_paise: z.number().int(),
  processed_refund_amount_paise: z.number().int(),
  active_pending_reservation_paise: z.number().int(),
  available_refund_amount_paise: z.number().int(),
  eligible: z.boolean(),
  payment_status: z.string().nullable(),
  refund_status: statusSchema.nullable(),
  currency: z.string(),
  related_invoice_reference: z.string().nullable(),
  settlement_allocations: z.array(z.string()),
  reason: z.string(),
  data_mode: z.literal("synthetic"),
});

export const refundCreatedSchema = z.looseObject({
  id: z.string(),
  merchant_id: z.string(),
  transaction_id: z.string(),
  refund_reference: z.string(),
  amount_paise: moneySchema,
  refund_status: statusSchema,
  refund_reason: z.string(),
  initiated_at: z.string(),
  processed_at: z.string().nullable(),
  created_at: z.string(),
  data_source: z.string(),
});

export const refundMutationSchema = z.looseObject({
  id: z.string(),
  merchant_id: z.string(),
  transaction_id: z.string(),
  payment_id: z.string(),
  refund_reference: z.string(),
  amount_paise: moneySchema,
  currency: z.string(),
  refund_status: statusSchema,
  refund_type: z.enum(REFUND_TYPES).nullable(),
  refund_reason: z.string(),
  failure_reason: z.string().nullable(),
  idempotency_key: z.string().nullable(),
  payment_status: z.string(),
  initiated_at: z.string(),
  processed_at: z.string().nullable(),
  status_updated_at: z.string().nullable(),
  created_at: z.string(),
  data_source: z.string(),
  event_type: z.string(),
  event_types: z.array(z.string()),
  idempotent_replay: z.boolean().default(false),
});

export const refundCreateRequestSchema = z.looseObject({
  transaction_id: z.string().min(1).max(36),
  refund_reference: z.string().min(1).max(80),
  amount_paise: z.number().int().positive(),
  refund_reason: z.string().trim().min(1).max(300),
  refund_status: z.literal("pending").default("pending"),
  initiated_at: z.string().min(1),
  processed_at: z.string().nullable().default(null),
  data_source: z.literal("synthetic").default("synthetic"),
  idempotency_key: z.string().min(1).max(120),
  currency: z.literal("INR").default("INR"),
  refund_type: z.enum(REFUND_TYPES),
});

export const refundFailRequestSchema = z.looseObject({
  failure_reason: z.string().trim().min(1).max(300),
});

export type RefundSummary = z.infer<typeof refundSummarySchema>;
export type RefundTrend = z.infer<typeof refundTrendSchema>;
export type RefundTrendPoint = z.infer<typeof refundTrendPointSchema>;
export type RefundReasons = z.infer<typeof refundReasonsSchema>;
export type RefundReasonItem = z.infer<typeof refundReasonItemSchema>;
export type RefundFailures = z.infer<typeof refundFailuresSchema>;
export type RefundFailureItem = z.infer<typeof refundFailureItemSchema>;
export type RefundFailedRow = z.infer<typeof refundFailedRowSchema>;
export type RefundAging = z.infer<typeof refundAgingSchema>;
export type RefundAgingBucket = z.infer<typeof refundAgingBucketSchema>;
export type RefundRow = z.infer<typeof refundRowSchema>;
export type RefundPage = z.infer<typeof refundPageSchema>;
export type RefundDetail = z.infer<typeof refundDetailSchema>;
export type RefundTimeline = z.infer<typeof refundTimelineSchema>;
export type RefundTimelineEntry = z.infer<typeof refundTimelineEntrySchema>;
export type RefundFinancialImpact = z.infer<typeof refundFinancialImpactSchema>;
export type RefundSettlements = z.infer<typeof refundSettlementsSchema>;
export type RefundSettlement = z.infer<typeof refundSettlementSchema>;
export type RefundInvoice = z.infer<typeof refundInvoiceSchema>;
export type RefundEvidence = z.infer<typeof refundEvidenceSchema>;
export type RefundEligibility = z.infer<typeof refundEligibilitySchema>;
export type RefundCreated = z.infer<typeof refundCreatedSchema>;
export type RefundMutation = z.infer<typeof refundMutationSchema>;
export type RefundCreateRequest = z.infer<typeof refundCreateRequestSchema>;
export type RefundFailRequest = z.infer<typeof refundFailRequestSchema>;

export function refundQuerySuffix(params: RefundIntelligenceParams = {}): string {
  const search = new URLSearchParams();
  const mapping: Record<keyof RefundIntelligenceParams, string> = {
    range: "range",
    startDate: "start_date",
    endDate: "end_date",
    dateBasis: "date_basis",
    rateBasis: "rate_basis",
    granularity: "granularity",
    search: "search",
    refundId: "refund_id",
    refundReference: "refund_reference",
    paymentId: "payment_id",
    orderReference: "order_reference",
    customerReference: "customer_reference",
    invoiceReference: "invoice_reference",
    settlementReference: "settlement_reference",
    refundStatus: "refund_status",
    refundType: "refund_type",
    paymentMethod: "payment_method",
    reason: "reason",
    minAmountPaise: "min_amount_paise",
    maxAmountPaise: "max_amount_paise",
    deductionStatus: "deduction_status",
    page: "page",
    pageSize: "page_size",
    sortBy: "sort_by",
    sortOrder: "sort_order",
  };
  for (const [key, apiKey] of Object.entries(mapping) as [keyof RefundIntelligenceParams, string][]) {
    const value = params[key];
    if (value === undefined || value === null || value === "" || value === "all") continue;
    search.set(apiKey, String(value));
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

function refundViewPath(view: string, params: RefundIntelligenceParams): string {
  return `/api/v1/refunds/${view}${refundQuerySuffix(params)}`;
}

function refundDetailPath(refundId: string, view: string): string {
  return `/api/v1/refunds/${encodeURIComponent(refundId)}/${view}`;
}

export function refundExportUrl(params: RefundIntelligenceParams = {}): string {
  return `${API_BASE_URL}${refundViewPath("export", params)}`;
}

export function refundExportPath(params: RefundIntelligenceParams = {}): string {
  return refundViewPath("export", params);
}

export function getRefundSummary(params: RefundIntelligenceParams): Promise<RefundSummary> {
  return requestJson(refundViewPath("summary", params), refundSummarySchema);
}

export function getRefundTrends(params: RefundIntelligenceParams): Promise<RefundTrend> {
  return requestJson(refundViewPath("trends", params), refundTrendSchema);
}

export function getRefundReasons(params: RefundIntelligenceParams): Promise<RefundReasons> {
  return requestJson(refundViewPath("reasons", params), refundReasonsSchema);
}

export function getRefundFailures(params: RefundIntelligenceParams): Promise<RefundFailures> {
  return requestJson(refundViewPath("failures", params), refundFailuresSchema);
}

export function getRefundAging(params: RefundIntelligenceParams): Promise<RefundAging> {
  return requestJson(refundViewPath("aging", params), refundAgingSchema);
}

export function getRefundExplorer(params: RefundIntelligenceParams): Promise<RefundPage> {
  return requestJson(refundViewPath("explorer", params), refundPageSchema);
}

export function getRefundDetail(refundId: string): Promise<RefundDetail> {
  return requestJson(refundDetailPath(refundId, "detail"), refundDetailSchema);
}

export function getRefundTimeline(refundId: string): Promise<RefundTimeline> {
  return requestJson(refundDetailPath(refundId, "timeline"), refundTimelineSchema);
}

export function getRefundFinancialImpact(refundId: string): Promise<RefundFinancialImpact> {
  return requestJson(refundDetailPath(refundId, "financial-impact"), refundFinancialImpactSchema);
}

export function getRefundSettlements(refundId: string): Promise<RefundSettlements> {
  return requestJson(refundDetailPath(refundId, "settlements"), refundSettlementsSchema);
}

export function getRefundInvoice(refundId: string): Promise<RefundInvoice> {
  return requestJson(refundDetailPath(refundId, "invoice"), refundInvoiceSchema);
}

export function getRefundEvidence(refundId: string): Promise<RefundEvidence[]> {
  return requestJson(refundDetailPath(refundId, "evidence"), z.array(refundEvidenceSchema));
}

export function getRefundEligibility(paymentId: string): Promise<RefundEligibility> {
  return requestJson(
    `/api/v1/refunds/eligibility/${encodeURIComponent(paymentId)}`,
    refundEligibilitySchema,
  );
}

export function createRefund(body: RefundCreateRequest): Promise<RefundCreated> {
  return requestJson("/api/v1/refunds", refundCreatedSchema, { method: "POST", body });
}

export function processRefund(refundId: string): Promise<RefundMutation> {
  return requestJson(refundDetailPath(refundId, "process"), refundMutationSchema, { method: "POST" });
}

export function failRefund(refundId: string, body: RefundFailRequest): Promise<RefundMutation> {
  return requestJson(refundDetailPath(refundId, "fail"), refundMutationSchema, { method: "POST", body });
}
