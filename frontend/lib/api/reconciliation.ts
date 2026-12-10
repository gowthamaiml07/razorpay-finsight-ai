import { z } from "zod";

import { API_BASE_URL, requestJson } from "@/lib/api/client";

export const RECONCILIATION_SYNTHETIC_NOTICE =
  "Synthetic financial data. Reconciliation results are deterministic demonstrations for review and do not represent confirmed financial loss, fraud, official filings or real financial corrections.";
export const RECONCILIATION_CALCULATION_VERSION = "phase17-reconciliation-v1";
export const RECONCILIATION_MATCHING_RULE_VERSION = "phase17-matching-v1";

export type ReconciliationFormat = "csv" | "xlsx" | "pdf";
export type ReconciliationExportScope = "summary" | "discrepancies" | "evidence";
export type ReconciliationEngineStatus = "operational" | "unavailable";

export type ReconciliationQueryParams = {
  range?: string;
  startDate?: string;
  endDate?: string;
  granularity?: string;
  status?: string;
  category?: string;
  entityType?: string;
  entityId?: string;
  evidenceStatus?: string;
  priority?: string;
  search?: string;
  minAmountPaise?: number;
  maxAmountPaise?: number;
  page?: number;
  pageSize?: number;
  sortBy?: string;
  sortOrder?: "asc" | "desc";
};

export type ReconciliationRunRequest = {
  trigger_type: "manual" | "entity" | "period" | "incremental" | "scheduled" | "event";
  range_key?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  entity_type?: string | null;
  entity_id?: string | null;
};

export type ReconciliationReviewRequest = {
  review_status: string;
  note?: string | null;
  actor_label?: string | null;
};

export type ReconciliationNoteRequest = {
  note: string;
  actor_label?: string | null;
};

const periodSchema = z.looseObject({
  key: z.string(),
  label: z.string().optional(),
  start: z.string().optional(),
  end: z.string().optional(),
});

const summarySchema = z.looseObject({
  synthetic_data_notice: z.string(),
  calculation_version: z.string(),
  generated_at: z.string(),
  engine_status: z.enum(["operational", "unavailable"]),
  last_successful_reconciliation_at: z.string().nullable(),
  kpis: z.looseObject({
    expected_payout_paise: z.number().int(),
    actual_payout_paise: z.number().int(),
    unreconciled_difference_paise: z.number().int(),
    match_rate_bps: z.number().int().nullable(),
    eligible_records: z.number().int(),
    matched_records: z.number().int(),
    partially_matched_records: z.number().int(),
    unmatched_records: z.number().int(),
    missing_evidence_records: z.number().int(),
    requires_review_records: z.number().int(),
    confirmed_settlement_shortfalls: z.number().int(),
    confirmed_excess_payouts: z.number().int(),
    absolute_discrepancy_exposure_paise: z.number().int(),
    pending_settlement_value_paise: z.number().int(),
  }),
  waterfall: z.looseObject({
    gross_allocated_paise: z.number().int(),
    refund_deduction_paise: z.number().int(),
    processing_fee_paise: z.number().int(),
    gst_deduction_paise: z.number().int(),
    signed_adjustment_paise: z.number().int(),
    expected_payout_paise: z.number().int(),
    actual_payout_paise: z.number().int(),
    reconciliation_difference_paise: z.number().int(),
  }),
});

const trendPointSchema = z.looseObject({
  key: z.string(),
  label: z.string(),
  start: z.string(),
  end: z.string(),
  expected_payout_paise: z.number().int(),
  actual_payout_paise: z.number().int(),
  match_rate_bps: z.number().int().nullable(),
  shortfall_count: z.number().int(),
  excess_count: z.number().int(),
  absolute_discrepancy_paise: z.number().int(),
});

const trendsSchema = z.looseObject({
  synthetic_data_notice: z.string(),
  calculation_version: z.string(),
  granularity: z.string(),
  points: z.array(trendPointSchema),
});

const discrepancySchema = z.looseObject({
  id: z.string(),
  reconciliation_reference: z.string(),
  entity_type: z.string(),
  entity_id: z.string(),
  entity_reference: z.string(),
  discrepancy_category: z.string(),
  expected_amount_paise: z.number().int(),
  actual_amount_paise: z.number().int(),
  signed_difference_paise: z.number().int(),
  absolute_difference_paise: z.number().int(),
  evidence_status: z.string(),
  review_priority: z.string(),
  reconciliation_status: z.string(),
  evaluated_at: z.string(),
  source_path: z.string(),
});

const discrepanciesSchema = z.looseObject({
  synthetic_data_notice: z.string(),
  calculation_version: z.string(),
  items: z.array(discrepancySchema),
  total: z.number().int(),
  page: z.number().int(),
  page_size: z.number().int(),
  sort_by: z.string(),
  sort_order: z.string(),
});

const sourceRowSchema = z.record(z.string(), z.unknown());

const sourceResponseSchema = z.union([
  z.array(sourceRowSchema).transform((items) => ({
    items,
    total: items.length,
    page: 1,
    page_size: items.length,
    synthetic_data_notice: undefined as string | undefined,
    calculation_version: undefined as string | undefined,
  })),
  z.looseObject({
    items: z.array(sourceRowSchema).optional(),
    rows: z.array(sourceRowSchema).optional(),
    data: z.array(sourceRowSchema).optional(),
    total: z.number().int().optional(),
    page: z.number().int().optional(),
    page_size: z.number().int().optional(),
    synthetic_data_notice: z.string().optional(),
    calculation_version: z.string().optional(),
  }).transform((value) => ({
    items: value.items ?? value.rows ?? value.data ?? [],
    total: value.total ?? value.items?.length ?? value.rows?.length ?? value.data?.length ?? 0,
    page: value.page ?? 1,
    page_size: value.page_size ?? value.items?.length ?? value.rows?.length ?? value.data?.length ?? 0,
    synthetic_data_notice: value.synthetic_data_notice,
    calculation_version: value.calculation_version,
  })),
]);

const payoutExplanationSchema = z.looseObject({
  synthetic_data_notice: z.string(),
  calculation_version: z.string(),
  explanation_id: z.string(),
  current_period: periodSchema,
  previous_period: periodSchema.nullable(),
  current_actual_payout_paise: z.number().int(),
  previous_actual_payout_paise: z.number().int(),
  absolute_change_paise: z.number().int(),
  change_bps: z.number().int(),
  contributions: z.array(z.looseObject({
    key: z.string(),
    label: z.string(),
    amount_paise: z.number().int(),
    note: z.string(),
    references: z.array(z.string()),
  })),
  explained_total_paise: z.number().int(),
  residual_paise: z.number().int(),
  evidence_limitations: z.array(z.string()),
  comparison_disclosure: z.string(),
});

const executionSchema = z.looseObject({
  id: z.string(),
  execution_reference: z.string().optional(),
  status: z.string().optional(),
  execution_status: z.string().optional(),
  trigger_type: z.string().optional(),
  range_key: z.string().nullable().optional(),
  started_at: z.string().nullable().optional(),
  completed_at: z.string().nullable().optional(),
  created_at: z.string().optional(),
  records_evaluated: z.number().int().optional(),
  items_evaluated: z.number().int().optional(),
  discrepancies_found: z.number().int().optional(),
  error_message: z.string().nullable().optional(),
  calculation_version: z.string().optional(),
});

const executionsSchema = z.looseObject({
  synthetic_data_notice: z.string().optional(),
  calculation_version: z.string().optional(),
  items: z.array(executionSchema),
  total: z.number().int().optional(),
  page: z.number().int().optional(),
  page_size: z.number().int().optional(),
});

const detailSchema = z.looseObject({
  id: z.string(),
  reconciliation_reference: z.string(),
  merchant_id: z.string(),
  entity_type: z.string(),
  entity_id: z.string(),
  entity_reference: z.string(),
  reconciliation_status: z.string(),
  discrepancy_category: z.string(),
  expected_amount_paise: z.number().int(),
  actual_amount_paise: z.number().int(),
  signed_difference_paise: z.number().int(),
  absolute_difference_paise: z.number().int(),
  matching_method: z.string(),
  matched_amount_paise: z.number().int(),
  unmatched_amount_paise: z.number().int(),
  matching_rule_version: z.string(),
  evidence_status: z.string(),
  review_status: z.string(),
  calculation_version: z.string(),
  evaluated_at: z.string(),
  calculation_breakdown: z.array(z.looseObject({
    key: z.string(),
    label: z.string(),
    amount_paise: z.number().int(),
    note: z.string().optional(),
  })),
  related_records: z.array(z.looseObject({
    entity_type: z.string(),
    entity_id: z.string(),
    reference: z.string(),
    relationship: z.string(),
    source_path: z.string(),
  })),
  review_events: z.array(z.looseObject({
    id: z.string(),
    actor_label: z.string(),
    previous_review_status: z.string().nullable(),
    new_review_status: z.string(),
    note: z.string().nullable(),
    created_at: z.string(),
  })),
  related_alerts: z.array(z.string()),
  source_path: z.string(),
  synthetic_data_notice: z.string(),
});

const evidenceSchema = z.looseObject({
  synthetic_data_notice: z.string(),
  items: z.array(z.looseObject({
    evidence_id: z.string(),
    merchant_id: z.string(),
    source_entity_type: z.string(),
    source_entity_id: z.string(),
    source_field: z.string(),
    recorded_value: z.unknown(),
    amount_paise: z.number().int().nullable(),
    currency: z.string(),
    period_start: z.string().nullable(),
    period_end: z.string().nullable(),
    calculation_reference: z.string().nullable(),
    source_record_at: z.string().nullable(),
    evidence_created_at: z.string(),
    source_navigation_path: z.string(),
    classification: z.string(),
    calculation_version: z.string(),
  })),
});

const calculationSchema = z.looseObject({
  synthetic_data_notice: z.string(),
  calculation: z.looseObject({
    calculation_id: z.string(),
    calculation_name: z.string(),
    formula_version: z.string(),
    inputs: z.union([z.array(z.unknown()), z.record(z.string(), z.unknown())]),
    intermediate_totals: z.union([z.array(z.unknown()), z.record(z.string(), z.unknown())]),
    operations: z.array(z.unknown()),
    final_result_paise: z.number().int(),
    missing_inputs: z.array(z.string()),
    rounding_rules: z.array(z.string()),
    executed_at: z.string(),
  }),
});

const relationshipsSchema = z.looseObject({
  synthetic_data_notice: z.string(),
  nodes: z.array(z.looseObject({
    id: z.string(),
    type: z.string(),
    label: z.string(),
    reference: z.string(),
    source_path: z.string(),
  })),
  edges: z.array(z.looseObject({
    from_id: z.string(),
    to_id: z.string(),
    relationship: z.string(),
    amount_paise: z.number().int().nullable(),
  })),
});

const assistantContextSchema = z.looseObject({
  synthetic_data_notice: z.string(),
  suggested_questions: z.array(z.string()),
  deterministic_findings: z.array(z.looseObject({
    label: z.string(),
    value: z.string(),
    evidence_ids: z.array(z.string()),
  })),
  evidence_state: z.string(),
  gemini_configured: z.literal(false),
  articles: z.array(z.unknown()),
});

export type ReconciliationSummary = z.infer<typeof summarySchema>;
export type ReconciliationTrends = z.infer<typeof trendsSchema>;
export type ReconciliationDiscrepancy = z.infer<typeof discrepancySchema>;
export type ReconciliationDiscrepancies = z.infer<typeof discrepanciesSchema>;
export type ReconciliationSourceData = z.infer<typeof sourceResponseSchema>;
export type ReconciliationPayoutExplanation = z.infer<typeof payoutExplanationSchema>;
export type ReconciliationExecution = z.infer<typeof executionSchema>;
export type ReconciliationExecutions = z.infer<typeof executionsSchema>;
export type ReconciliationDetail = z.infer<typeof detailSchema>;
export type ReconciliationEvidence = z.infer<typeof evidenceSchema>;
export type ReconciliationCalculation = z.infer<typeof calculationSchema>;
export type ReconciliationRelationships = z.infer<typeof relationshipsSchema>;
export type ReconciliationAssistantContext = z.infer<typeof assistantContextSchema>;

export function reconciliationQuerySuffix(params: ReconciliationQueryParams = {}): string {
  const search = new URLSearchParams();
  const values: Record<string, string | number | undefined> = {
    range_key: params.range,
    start_date: params.startDate,
    end_date: params.endDate,
    granularity: params.granularity,
    status: params.status,
    category: params.category,
    entity_type: params.entityType,
    entity_id: params.entityId,
    evidence_status: params.evidenceStatus,
    priority: params.priority,
    search: params.search,
    min_amount_paise: params.minAmountPaise,
    max_amount_paise: params.maxAmountPaise,
    page: params.page,
    page_size: params.pageSize,
    sort_by: params.sortBy,
    sort_order: params.sortOrder,
  };
  for (const [key, value] of Object.entries(values)) {
    if (value === undefined || value === "" || value === "all") continue;
    search.set(key, String(value));
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

export function reconciliationExportPath(params: ReconciliationQueryParams & {
  format: ReconciliationFormat;
  scope: ReconciliationExportScope;
}): string {
  const search = new URLSearchParams();
  search.set("format", params.format);
  search.set("scope", params.scope);
  const base = reconciliationQuerySuffix(params).replace(/^\?/, "");
  if (base) {
    for (const [key, value] of new URLSearchParams(base)) search.set(key, value);
  }
  return `/api/v1/reconciliation/export?${search.toString()}`;
}

export function reconciliationExportUrl(params: ReconciliationQueryParams & {
  format: ReconciliationFormat;
  scope: ReconciliationExportScope;
}): string {
  return `${API_BASE_URL}${reconciliationExportPath(params)}`;
}

export function getReconciliationSummary(params: ReconciliationQueryParams = {}): Promise<ReconciliationSummary> {
  return requestJson(`/api/v1/reconciliation/summary${reconciliationQuerySuffix(params)}`, summarySchema);
}

export function getReconciliationTrends(params: ReconciliationQueryParams = {}): Promise<ReconciliationTrends> {
  return requestJson(`/api/v1/reconciliation/trends${reconciliationQuerySuffix(params)}`, trendsSchema);
}

export function getReconciliationSettlements(params: ReconciliationQueryParams = {}): Promise<ReconciliationSourceData> {
  return requestJson(`/api/v1/reconciliation/settlements${reconciliationQuerySuffix(params)}`, sourceResponseSchema);
}

export function getReconciliationTransactions(params: ReconciliationQueryParams = {}): Promise<ReconciliationSourceData> {
  return requestJson(`/api/v1/reconciliation/transactions${reconciliationQuerySuffix(params)}`, sourceResponseSchema);
}

export function getReconciliationRefunds(params: ReconciliationQueryParams = {}): Promise<ReconciliationSourceData> {
  return requestJson(`/api/v1/reconciliation/refunds${reconciliationQuerySuffix(params)}`, sourceResponseSchema);
}

export function getReconciliationInvoices(params: ReconciliationQueryParams = {}): Promise<ReconciliationSourceData> {
  return requestJson(`/api/v1/reconciliation/invoices${reconciliationQuerySuffix(params)}`, sourceResponseSchema);
}

export function getReconciliationFees(params: ReconciliationQueryParams = {}): Promise<ReconciliationSourceData> {
  return requestJson(`/api/v1/reconciliation/fees${reconciliationQuerySuffix(params)}`, sourceResponseSchema);
}

export function getReconciliationTax(params: ReconciliationQueryParams = {}): Promise<ReconciliationSourceData> {
  return requestJson(`/api/v1/reconciliation/tax${reconciliationQuerySuffix(params)}`, sourceResponseSchema);
}

export function getReconciliationDiscrepancies(params: ReconciliationQueryParams = {}): Promise<ReconciliationDiscrepancies> {
  return requestJson(`/api/v1/reconciliation/discrepancies${reconciliationQuerySuffix(params)}`, discrepanciesSchema);
}

export function getReconciliationPayoutAnalysis(params: ReconciliationQueryParams = {}): Promise<ReconciliationPayoutExplanation> {
  return requestJson(`/api/v1/reconciliation/payout-analysis${reconciliationQuerySuffix(params)}`, payoutExplanationSchema);
}

export function getReconciliationPayoutExplanation(params: ReconciliationQueryParams = {}): Promise<ReconciliationPayoutExplanation> {
  return requestJson(`/api/v1/reconciliation/payout-explanation${reconciliationQuerySuffix(params)}`, payoutExplanationSchema);
}

export function runReconciliation(body: ReconciliationRunRequest): Promise<ReconciliationExecution> {
  return requestJson("/api/v1/reconciliation/run", executionSchema, { method: "POST", body });
}

export function getReconciliationExecutions(params: ReconciliationQueryParams = {}): Promise<ReconciliationExecutions> {
  return requestJson(`/api/v1/reconciliation/executions${reconciliationQuerySuffix(params)}`, executionsSchema);
}

export function getReconciliationExecution(executionId: string): Promise<ReconciliationExecution> {
  return requestJson(`/api/v1/reconciliation/executions/${encodeURIComponent(executionId)}`, executionSchema);
}

export function getReconciliationResult(resultId: string): Promise<ReconciliationDetail> {
  return requestJson(`/api/v1/reconciliation/results/${encodeURIComponent(resultId)}`, detailSchema);
}

export function getReconciliationEvidence(resultId: string): Promise<ReconciliationEvidence> {
  return requestJson(`/api/v1/reconciliation/results/${encodeURIComponent(resultId)}/evidence`, evidenceSchema);
}

export function getReconciliationCalculation(resultId: string): Promise<ReconciliationCalculation> {
  return requestJson(`/api/v1/reconciliation/results/${encodeURIComponent(resultId)}/calculation`, calculationSchema);
}

export function getReconciliationRelationships(resultId: string): Promise<ReconciliationRelationships> {
  return requestJson(`/api/v1/reconciliation/results/${encodeURIComponent(resultId)}/relationships`, relationshipsSchema);
}

export function getReconciliationAssistantContext(resultId: string): Promise<ReconciliationAssistantContext> {
  return requestJson(`/api/v1/reconciliation/results/${encodeURIComponent(resultId)}/assistant-context`, assistantContextSchema);
}

export function reviewReconciliationResult(
  resultId: string,
  body: ReconciliationReviewRequest,
): Promise<ReconciliationDetail> {
  return requestJson(`/api/v1/reconciliation/results/${encodeURIComponent(resultId)}/review`, detailSchema, {
    method: "POST",
    body,
  });
}

export function addReconciliationNote(
  resultId: string,
  body: ReconciliationNoteRequest,
): Promise<ReconciliationDetail> {
  return requestJson(`/api/v1/reconciliation/results/${encodeURIComponent(resultId)}/notes`, detailSchema, {
    method: "POST",
    body,
  });
}
