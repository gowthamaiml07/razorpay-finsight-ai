import { z } from "zod";
import { financialEventDataSchema } from "@/lib/events/event-schemas";

export const healthSchema = z.object({
  status: z.literal("ok"),
  app_name: z.string(),
  version: z.string(),
  environment: z.string(),
  timestamp: z.string(),
  time_zone: z.string(),
});

export const configSchema = z.object({
  app_name: z.string(),
  api_version: z.string(),
  environment: z.string(),
  simulation_mode: z.string(),
  simulation_timezone: z.string(),
  gemini_configured: z.boolean(),
  gemini_model: z.string(),
  gemini_embedding_model: z.string(),
  database_driver: z.string(),
  redis_configured: z.boolean(),
});

export const databaseHealthSchema = z.object({
  status: z.enum(["ok", "unavailable"]),
  database: z.string(),
  ready: z.boolean(),
  checked_at: z.string(),
  latency_ms: z.number().int(),
  pool_size: z.number().int(),
  checked_database: z.string().nullable(),
});

export const simulationSpeedSchema = z.union([z.literal(1), z.literal(2), z.literal(5)]);

export const simulationStateSchema = z.enum([
  "stopped",
  "starting",
  "running",
  "pausing",
  "paused",
  "stopping",
  "error",
]);

export const simulationCircuitBreakerSchema = z.enum(["closed", "open", "half_open"]);

export const simulationAnomalyScenarioSchema = z.enum([
  "settlement_discrepancy",
  "refund_spike",
  "fee_variance",
]);

export const simulationStatusSchema = z.object({
  status: simulationStateSchema,
  speed: simulationSpeedSchema,
  total_events_generated: z.number().int(),
  last_event_at: z.string().nullable(),
  event_interval_ms: z.number().int().optional(),
  active_run_id: z.string().nullable().optional(),
  worker_id: z.string().nullable().optional(),
  queued_operations: z.number().int().optional(),
  generated_transactions: z.number().int().optional(),
  generated_operations: z.number().int().optional(),
  failed_operations: z.number().int().optional(),
  circuit_breaker_state: simulationCircuitBreakerSchema.optional(),
  last_error_message: z.string().nullable().optional(),
  started_at: z.string().nullable().optional(),
  paused_at: z.string().nullable().optional(),
  stopped_at: z.string().nullable().optional(),
  interval_ms: z.number().int().nullable().optional(),
  supported_event_types: z.array(z.string()).optional(),
  phase_label: z.string().optional(),
});

export const simulationMetricsSchema = z.object({
  status: simulationStateSchema,
  speed: simulationSpeedSchema,
  uptime_seconds: z.number().int(),
  total_events_generated: z.number().int(),
  generated_transactions: z.number().int(),
  generated_operations: z.number().int(),
  failed_operations: z.number().int(),
  queued_operations: z.number().int(),
  operations_per_minute: z.number(),
  events_per_minute: z.number(),
  active_runs: z.number().int(),
  last_event_at: z.string().nullable(),
  db_pool: z.object({
    size: z.number().int(),
    checked_in: z.number().int(),
    checked_out: z.number().int(),
    overflow: z.number().int(),
  }),
  circuit_breaker_state: simulationCircuitBreakerSchema,
  max_transactions: z.number().int().nullable(),
});

export const simulationEventSchema = z.object({
  event_id: z.string(),
  event_type: z.string(),
  merchant_id: z.string(),
  occurred_at: z.string(),
  entity_id: z.string(),
  sequence_number: z.number().int(),
  schema_version: z.string(),
  simulation_run_id: z.string().nullable(),
  payload: z.record(z.string(), z.unknown()),
});

export const simulationEventsResponseSchema = z.object({
  items: z.array(simulationEventSchema),
  next_cursor: z.string().nullable(),
  total: z.number().int(),
});

export const simulationRunSchema = z.object({
  id: z.string(),
  status: simulationStateSchema,
  speed_multiplier: z.number().int(),
  started_at: z.string(),
  paused_at: z.string().nullable(),
  resumed_at: z.string().nullable(),
  stopped_at: z.string().nullable(),
  generated_transactions: z.number().int(),
  generated_operations: z.number().int(),
  generated_events: z.number().int(),
  failed_operations: z.number().int(),
  max_transactions: z.number().int(),
  stop_reason: z.string().nullable(),
  last_error_message: z.string().nullable(),
});

export const simulationRunsResponseSchema = z.object({
  items: z.array(simulationRunSchema),
  total: z.number().int(),
});

export const simulationOperationSchema = z.object({
  id: z.string(),
  operation_type: z.string(),
  status: z.string(),
  due_at: z.string(),
  attempts: z.number().int(),
  run_id: z.string(),
  last_error: z.string().nullable(),
  created_at: z.string(),
});

export const simulationOperationsResponseSchema = z.object({
  items: z.array(simulationOperationSchema),
  total: z.number().int(),
});

export const simulationAnomalyResponseSchema = z.object({
  scheduled: z.boolean(),
  operation_id: z.string().nullable(),
});

export const transactionSchema = z.object({
  id: z.string(),
  merchant_id: z.string(),
  payment_id: z.string(),
  order_id: z.string(),
  customer_reference: z.string(),
  amount_paise: z.number().int(),
  currency: z.string(),
  payment_method: z.string(),
  payment_status: z.string(),
  fee_paise: z.number().int(),
  gst_paise: z.number().int(),
  captured_at: z.string().nullable(),
  created_at: z.string(),
  updated_at: z.string(),
  data_source: z.string(),
  net_paise: z.number().int(),
});

export const settlementSchema = z.object({
  id: z.string(),
  merchant_id: z.string(),
  settlement_reference: z.string(),
  gross_amount_paise: z.number().int(),
  refund_amount_paise: z.number().int(),
  fee_amount_paise: z.number().int(),
  gst_amount_paise: z.number().int(),
  adjustment_amount_paise: z.number().int(),
  expected_payout_paise: z.number().int(),
  actual_payout_paise: z.number().int(),
  settlement_status: z.string(),
  utr_reference: z.string().nullable(),
  settlement_date: z.string(),
  created_at: z.string(),
  updated_at: z.string(),
  data_source: z.string(),
  difference_paise: z.number().int(),
});

export const alertSchema = z.object({
  id: z.string(),
  merchant_id: z.string(),
  alert_type: z.string(),
  severity: z.enum(["info", "warning", "danger"]),
  title: z.string(),
  description: z.string(),
  entity_type: z.string(),
  entity_id: z.string(),
  alert_status: z.string(),
  created_at: z.string(),
  read_at: z.string().nullable(),
  resolved_at: z.string().nullable(),
});

export const refundSchema = z.object({
  id: z.string(),
  merchant_id: z.string(),
  transaction_id: z.string(),
  refund_reference: z.string(),
  amount_paise: z.number().int(),
  refund_status: z.string(),
  refund_reason: z.string(),
  initiated_at: z.string(),
  processed_at: z.string().nullable(),
  created_at: z.string(),
  data_source: z.string(),
});

export const invoiceSchema = z.object({
  id: z.string(),
  merchant_id: z.string(),
  invoice_number: z.string(),
  customer_reference: z.string(),
  subtotal_paise: z.number().int(),
  tax_amount_paise: z.number().int(),
  total_amount_paise: z.number().int(),
  invoice_status: z.string(),
  issued_at: z.string(),
  due_at: z.string(),
  paid_at: z.string().nullable(),
  created_at: z.string(),
  updated_at: z.string(),
  data_source: z.string(),
});

export const taxRecordSchema = z.object({
  id: z.string(),
  merchant_id: z.string(),
  reference_type: z.string(),
  reference_id: z.string(),
  taxable_amount_paise: z.number().int(),
  cgst_paise: z.number().int(),
  sgst_paise: z.number().int(),
  igst_paise: z.number().int(),
  total_tax_paise: z.number().int(),
  tax_period: z.string(),
  created_at: z.string(),
});

export const reportSchema = z.object({
  id: z.string(),
  merchant_id: z.string(),
  report_type: z.string(),
  period_start: z.string(),
  period_end: z.string(),
  report_status: z.string(),
  storage_path: z.string().nullable(),
  created_at: z.string(),
});

export const breakdownItemSchema = z.object({
  label: z.string(),
  amount_paise: z.number().int(),
  color: z.string(),
});

export const monthlyPointSchema = z.object({
  label: z.string(),
  sales_paise: z.number().int(),
  refunds_paise: z.number().int(),
  expected_payout_paise: z.number().int(),
  actual_payout_paise: z.number().int(),
});

export const insightSchema = z.object({
  id: z.string(),
  category: z.string(),
  severity: z.enum(["info", "warning", "danger"]),
  title: z.string(),
  detail: z.string(),
  impact_paise: z.number().int(),
});

export const dashboardSummarySchema = z.object({
  period_start: z.string(),
  period_end: z.string(),
  gross_sales_paise: z.number().int(),
  refunds_paise: z.number().int(),
  fees_paise: z.number().int(),
  processing_fee_gst_paise: z.number().int(),
  adjustments_paise: z.number().int(),
  expected_payout_paise: z.number().int(),
  actual_payout_paise: z.number().int(),
  settlement_difference_paise: z.number().int(),
  transaction_count: z.number().int(),
  settlement_count: z.number().int(),
  payment_methods: z.array(breakdownItemSchema),
  settlements: z.array(breakdownItemSchema),
  monthly_points: z.array(monthlyPointSchema),
  generated_at: z.string(),
  data_mode: z.literal("synthetic"),
});

export const dashboardActivitySchema = z.object({
  recent_transactions: z.array(transactionSchema),
  insights: z.array(insightSchema),
  alerts: z.array(alertSchema),
  generated_at: z.string(),
  data_mode: z.literal("synthetic"),
});

export const dashboardRangeSchema = z.object({
  key: z.string(),
  label: z.string(),
  start: z.string(),
  end: z.string(),
  comparison_label: z.string(),
  comparison_start: z.string(),
  comparison_end: z.string(),
  granularity: z.enum(["hour", "day", "week", "month"]),
  timezone: z.string(),
});

export const metricComparisonSchema = z.object({
  key: z.string(),
  label: z.string(),
  value: z.number().int(),
  previous_value: z.number().int(),
  change_bps: z.number().int(),
  unit: z.enum(["paise", "bps", "count"]),
  caption: z.string(),
});

export const dashboardTrendPointSchema = z.object({
  label: z.string(),
  start: z.string(),
  sales_paise: z.number().int(),
  refunds_paise: z.number().int(),
  fees_paise: z.number().int(),
  net_payout_paise: z.number().int(),
  transaction_count: z.number().int(),
});

export const dashboardTrendSchema = z.object({
  granularity: z.enum(["hour", "day", "week", "month"]),
  points: z.array(dashboardTrendPointSchema),
});

export const dashboardBreakdownItemSchema = z.object({
  label: z.string(),
  amount_paise: z.number().int(),
  transaction_count: z.number().int(),
  percentage_bps: z.number().int(),
  color: z.string(),
});

export const settlementBreakdownItemSchema = z.object({
  label: z.string(),
  status: z.string(),
  settlement_count: z.number().int(),
  expected_payout_paise: z.number().int(),
  actual_payout_paise: z.number().int(),
  percentage_bps: z.number().int(),
  color: z.string(),
});

export const dashboardDeductionsSchema = z.object({
  gross_sales_paise: z.number().int(),
  refunds_paise: z.number().int(),
  fees_paise: z.number().int(),
  processing_gst_paise: z.number().int(),
  adjustments_paise: z.number().int(),
  expected_payout_paise: z.number().int(),
  actual_payout_paise: z.number().int(),
  variance_paise: z.number().int(),
});

export const dashboardInsightSchema = z.object({
  id: z.string(),
  rule_id: z.string(),
  category: z.string(),
  severity: z.enum(["info", "warning", "danger"]),
  title: z.string(),
  detail: z.string(),
  impact_paise: z.number().int(),
  href: z.string(),
  evidence: z.array(z.string()),
});

export const financialHealthCheckSchema = z.object({
  id: z.string(),
  label: z.string(),
  status: z.enum(["ok", "warning", "danger"]),
  detail: z.string(),
  observed_at: z.string(),
  href: z.string(),
});

export const settlementRangeSchema = z.object({
  key: z.string(),
  label: z.string(),
  start: z.string(),
  end: z.string(),
  date_basis: z.string(),
  granularity: z.string().nullable().optional(),
  timezone: z.string().default("Asia/Kolkata"),
});

export const settlementMetricsSchema = z.object({
  settlement_count: z.number().int(),
  completed_count: z.number().int(),
  pending_count: z.number().int(),
  processing_count: z.number().int(),
  failed_count: z.number().int(),
  completion_rate_bps: z.number().int(),
  expected_payout_paise: z.number().int(),
  actual_payout_paise: z.number().int(),
  gross_amount_paise: z.number().int(),
  processing_fees_paise: z.number().int(),
  processing_gst_paise: z.number().int(),
  refund_deductions_paise: z.number().int(),
  signed_adjustments_paise: z.number().int(),
  net_discrepancy_paise: z.number().int(),
  absolute_discrepancy_paise: z.number().int(),
  next_settlement_at: z.string().nullable(),
  outstanding_pending_paise: z.number().int(),
  outstanding_processing_paise: z.number().int(),
  outstanding_failed_paise: z.number().int(),
});

export const settlementBreakdownBucketSchema = z.object({
  key: z.string(),
  label: z.string(),
  count: z.number().int(),
  amount_paise: z.number().int(),
  percentage_bps: z.number().int(),
});

export const settlementSummarySchema = z.object({
  selected_range: settlementRangeSchema,
  kpis: z.record(z.string(), metricComparisonSchema),
  metrics: settlementMetricsSchema,
  status_breakdown: z.array(settlementBreakdownBucketSchema),
  reconciliation_breakdown: z.array(settlementBreakdownBucketSchema),
  generated_at: z.string(),
  data_mode: z.literal("synthetic"),
});

export const settlementExplorerRowSchema = settlementSchema.extend({
  reconciliation_status: z.string(),
  discrepancy_paise: z.number().int(),
  absolute_discrepancy_paise: z.number().int(),
  evidence_complete: z.boolean(),
  transaction_count: z.number().int(),
  scheduled_status: z.enum(["upcoming", "not_upcoming"]),
  completion_proxy_minutes: z.number().int().nullable(),
});

export const settlementTrendPointSchema = z.object({
  label: z.string(),
  start: z.string(),
  expected_payout_paise: z.number().int(),
  actual_payout_paise: z.number().int(),
  settlement_count: z.number().int(),
  completed_count: z.number().int(),
  discrepancy_count: z.number().int(),
  absolute_discrepancy_paise: z.number().int(),
  processing_fees_paise: z.number().int(),
  processing_gst_paise: z.number().int(),
  average_completion_proxy_minutes: z.number().int(),
});

export const settlementFeeTaxTotalsSchema = z.object({
  processing_fees_paise: z.number().int(),
  processing_gst_paise: z.number().int(),
  refund_deductions_paise: z.number().int(),
  signed_adjustments_paise: z.number().int(),
  absolute_discrepancy_paise: z.number().int(),
});

export const settlementTrendSchema = z.object({
  selected_range: settlementRangeSchema,
  granularity: z.enum(["day", "week", "month"]),
  points: z.array(settlementTrendPointSchema),
  status_distribution: z.array(settlementBreakdownBucketSchema),
  reconciliation_distribution: z.array(settlementBreakdownBucketSchema),
  fee_tax_totals: settlementFeeTaxTotalsSchema,
  generated_at: z.string(),
  data_mode: z.literal("synthetic"),
});

export const settlementBreakdownSchema = z.object({
  gross_captured_paise: z.number().int(),
  refund_deductions_paise: z.number().int(),
  processing_fees_paise: z.number().int(),
  processing_gst_paise: z.number().int(),
  signed_adjustments_paise: z.number().int(),
  expected_payout_paise: z.number().int(),
  actual_payout_paise: z.number().int(),
  discrepancy_paise: z.number().int(),
  absolute_discrepancy_paise: z.number().int(),
  evidence_complete: z.boolean(),
  item_count: z.number().int(),
  item_gross_paise: z.number().int(),
  item_refunds_paise: z.number().int(),
  item_fees_paise: z.number().int(),
  item_gst_paise: z.number().int(),
  item_net_paise: z.number().int(),
  allocation_variance_paise: z.number().int(),
});

export const settlementDetailSchema = z.object({
  settlement: settlementExplorerRowSchema,
  breakdown: settlementBreakdownSchema,
  reconciliation_status: z.string(),
  transaction_count: z.number().int(),
  refund_count: z.number().int(),
  adjustment_count: z.number().int(),
  evidence_count: z.number().int(),
  timeline_count: z.number().int(),
  generated_at: z.string(),
  data_mode: z.literal("synthetic"),
});

export const settlementTransactionRowSchema = z.object({
  id: z.string(),
  transaction_id: z.string(),
  payment_id: z.string(),
  order_id: z.string(),
  payment_method: z.string(),
  payment_status: z.string(),
  captured_at: z.string().nullable(),
  transaction_amount_paise: z.number().int(),
  allocated_amount_paise: z.number().int(),
  fee_paise: z.number().int(),
  gst_paise: z.number().int(),
  refund_deduction_paise: z.number().int(),
  net_contribution_paise: z.number().int(),
  allocation_share_bps: z.number().int(),
  created_at: z.string(),
});

export const settlementRefundRowSchema = refundSchema.extend({
  payment_id: z.string(),
  deduction_status: z.enum(["deducted_current", "deducted_other", "not_deducted", "requires_review"]),
  deducted_amount_paise: z.number().int(),
  settlement_reference: z.string(),
});

export const settlementAdjustmentRowSchema = z.object({
  id: z.string(),
  settlement_id: z.string(),
  adjustment_type: z.string(),
  signed_amount_paise: z.number().int(),
  reason: z.string(),
  reference: z.string().nullable(),
  created_at: z.string(),
});

export const settlementTimelineEntrySchema = z.object({
  id: z.string(),
  event_type: z.string(),
  label: z.string(),
  detail: z.string(),
  occurred_at: z.string().nullable(),
  scheduled_for: z.string().nullable(),
  source: z.enum(["persisted_event", "recorded_timestamp", "expected_future"]),
  entity_id: z.string(),
});

export const settlementEvidenceSchema = z.object({
  evidence_type: z.string(),
  entity_id: z.string(),
  field: z.string(),
  recorded_value: z.unknown(),
  recorded_at: z.string().nullable(),
  source_table_or_api: z.string(),
  navigation_href: z.string(),
});

export const settlementCauseSchema = z.object({
  rule_id: z.string(),
  label: z.string(),
  detail: z.string(),
  evidence: z.array(z.string()),
});

export const settlementDiscrepancySchema = z.object({
  expected_payout_paise: z.number().int(),
  actual_payout_paise: z.number().int(),
  signed_discrepancy_paise: z.number().int(),
  absolute_discrepancy_paise: z.number().int(),
  reconciliation_status: z.string(),
  evidence_complete: z.boolean(),
  causes: z.array(settlementCauseSchema),
  conclusion: z.string(),
});

export const transactionMetricsSchema = z.record(z.string(), metricComparisonSchema);

export const transactionBreakdownBucketSchema = z.looseObject({
  key: z.string(),
  label: z.string(),
  count: z.number().int().optional(),
  transaction_count: z.number().int().optional(),
  amount_paise: z.number().int().optional(),
  captured_amount_paise: z.number().int().optional(),
  percentage_bps: z.number().int().optional(),
  color: z.string().optional(),
});

export const transactionRangeSchema = z.looseObject({
  key: z.string(),
  label: z.string(),
  start: z.string(),
  end: z.string(),
  date_basis: z.string().optional(),
  granularity: z.string().nullable().optional(),
  timezone: z.string().default("Asia/Kolkata"),
});

export const transactionSummarySchema = z.looseObject({
  selected_range: transactionRangeSchema,
  kpis: z.record(z.string(), metricComparisonSchema),
  metrics: transactionMetricsSchema,
  status_breakdown: z.array(transactionBreakdownBucketSchema).optional(),
  payment_method_breakdown: z.array(transactionBreakdownBucketSchema).optional(),
  failure_breakdown: z.array(transactionBreakdownBucketSchema).optional(),
  refund_breakdown: z.array(transactionBreakdownBucketSchema).optional(),
  generated_at: z.string(),
  data_mode: z.literal("synthetic"),
});

export const transactionTrendPointSchema = z.looseObject({
  start: z.string(),
  label: z.string(),
  transaction_count: z.number().int(),
  successful_count: z.number().int(),
  failed_count: z.number().int(),
  captured_amount_paise: z.number().int(),
  success_rate_bps: z.number().int(),
  failure_rate_bps: z.number().int(),
  average_captured_paise: z.number().int(),
  processing_fees_paise: z.number().int(),
  processing_gst_paise: z.number().int(),
  refund_amount_paise: z.number().int(),
});

export const transactionTrendSchema = z.looseObject({
  selected_range: transactionRangeSchema.optional(),
  granularity: z.enum(["hour", "day", "week", "month"]),
  points: z.array(transactionTrendPointSchema),
  generated_at: z.string().optional(),
  data_mode: z.literal("synthetic").optional(),
});

export const transactionPaymentMethodSchema = z.looseObject({
  key: z.string(),
  label: z.string(),
  transaction_count: z.number().int(),
  captured_amount_paise: z.number().int(),
  successful_count: z.number().int(),
  failed_count: z.number().int(),
  success_rate_bps: z.number().int(),
  average_captured_paise: z.number().int(),
  processing_fees_paise: z.number().int(),
  processing_gst_paise: z.number().int(),
  percentage_bps: z.number().int(),
});

export const transactionPaymentMethodsSchema = z.looseObject({
  items: z.array(transactionPaymentMethodSchema),
  generated_at: z.string().optional(),
  data_mode: z.literal("synthetic").optional(),
});

export const transactionFailureBucketSchema = z.looseObject({
  key: z.string(),
  label: z.string(),
  count: z.number().int().optional(),
  failed_count: z.number().int().optional(),
  failure_count: z.number().int().optional(),
  transaction_count: z.number().int().optional(),
  amount_paise: z.number().int().optional(),
  captured_amount_paise: z.number().int().optional(),
  percentage_bps: z.number().int().optional(),
});

export const transactionFailuresSchema = z.looseObject({
  total_failed_count: z.number().int(),
  failure_rate_bps: z.number().int(),
  categories: z.array(transactionFailureBucketSchema),
  by_payment_method: z.array(transactionFailureBucketSchema),
  recent_failed: z.array(z.looseObject({
    id: z.string().optional(),
    payment_id: z.string().optional(),
    order_id: z.string().optional(),
    customer_reference: z.string().optional(),
    amount_paise: z.number().int().optional(),
    payment_method: z.string().optional(),
    payment_status: z.string().optional(),
    failure_reason: z.string().nullable().optional(),
    failure_category: z.string().nullable().optional(),
    created_at: z.string().optional(),
  })),
  note: z.string(),
  generated_at: z.string().optional(),
  data_mode: z.literal("synthetic").optional(),
});

export const transactionExplorerRowSchema = z.looseObject({
  id: z.string(),
  payment_id: z.string(),
  order_id: z.string(),
  customer_reference: z.string(),
  amount_paise: z.number().int(),
  currency: z.string(),
  payment_method: z.string(),
  payment_status: z.string(),
  fee_paise: z.number().int(),
  gst_paise: z.number().int(),
  captured_at: z.string().nullable(),
  created_at: z.string(),
  updated_at: z.string(),
  data_source: z.string(),
  net_paise: z.number().int(),
  refund_amount_paise: z.number().int(),
  refund_status: z.string().nullable(),
  settlement_allocation_status: z.string(),
  settlement_statuses: z.array(z.string()),
  settlement_references: z.array(z.string()),
  allocated_amount_paise: z.number().int(),
  invoice_reference: z.string().nullable(),
  failure_reason: z.string().nullable(),
  failure_category: z.string().nullable(),
  net_contribution_paise: z.number().int(),
  discrepancy_associated: z.boolean(),
});

export const transactionFinancialBreakdownSchema = z.looseObject({
  gross_captured_paise: z.number().int().optional(),
  processing_fees_paise: z.number().int().optional(),
  processing_gst_paise: z.number().int().optional(),
  processed_refund_paise: z.number().int().optional(),
  pending_refund_paise: z.number().int().optional(),
  eligible_settlement_refund_deduction_paise: z.number().int().optional(),
  signed_adjustment_paise: z.number().int().optional(),
  expected_net_contribution_paise: z.number().int().optional(),
  total_allocated_settlement_contribution_paise: z.number().int().optional(),
  remaining_unallocated_paise: z.number().int().optional(),
  notes: z.array(z.string()).optional(),
  data_mode: z.literal("synthetic").optional(),
});

export const transactionDetailSchema = transactionExplorerRowSchema
  .extend({
    authorized_at: z.string().nullable().optional(),
    failed_at: z.string().nullable().optional(),
    data_freshness_at: z.string().optional(),
  })
  .transform((row) => ({
    payment: row,
    generated_at: row.data_freshness_at,
    data_mode: "synthetic" as const,
  }));

export const transactionTimelineEntrySchema = z.looseObject({
  id: z.string().optional(),
  event_type: z.string().optional(),
  label: z.string().optional(),
  title: z.string().optional(),
  detail: z.string().optional(),
  description: z.string().optional(),
  occurred_at: z.string().nullable().optional(),
  created_at: z.string().nullable().optional(),
  scheduled_for: z.string().nullable().optional(),
  source: z.string().optional(),
  data_source: z.string().optional(),
  entity_id: z.string().optional(),
});

export const transactionSettlementAllocationSchema = z.looseObject({
  id: z.string().optional(),
  settlement_id: z.string().optional(),
  item_id: z.string().optional(),
  settlement_reference: z.string().optional(),
  payment_id: z.string().optional(),
  allocated_amount_paise: z.number().int().optional(),
  allocation_share_bps: z.number().int().optional(),
  fee_paise: z.number().int().optional(),
  gst_paise: z.number().int().optional(),
  refund_paise: z.number().int().optional(),
  settlement_status: z.string().optional(),
  reconciliation_status: z.string().optional(),
  net_contribution_paise: z.number().int().optional(),
  difference_paise: z.number().int().optional(),
  settlement_date: z.string().optional(),
  actual_payout_paise: z.number().int().nullable().optional(),
  utr_reference: z.string().nullable().optional(),
  detail_url: z.string().optional(),
  created_at: z.string().optional(),
  updated_at: z.string().optional(),
});

export const transactionRefundRowSchema = z.looseObject({
  id: z.string().optional(),
  refund_reference: z.string().optional(),
  payment_id: z.string().optional(),
  amount_paise: z.number().int().optional(),
  refund_status: z.string().optional(),
  refund_reason: z.string().optional(),
  initiated_at: z.string().nullable().optional(),
  processed_at: z.string().nullable().optional(),
  deduction_status: z.string().optional(),
  deducted_amount_paise: z.number().int().optional(),
  settlement_deduction_paise: z.number().int().optional(),
  settlement_reference: z.string().nullable().optional(),
  data_source: z.string().optional(),
});

export const transactionInvoiceSchema = z.looseObject({
  id: z.string().optional(),
  invoice_number: z.string().optional(),
  customer_reference: z.string().optional(),
  subtotal_paise: z.number().int().optional(),
  tax_amount_paise: z.number().int().optional(),
  total_amount_paise: z.number().int().optional(),
  invoice_status: z.string().optional(),
  issued_at: z.string().nullable().optional(),
  due_at: z.string().nullable().optional(),
  paid_at: z.string().nullable().optional(),
  data_source: z.string().optional(),
  payment_contribution_paise: z.number().int().optional(),
  remaining_paise: z.number().int().optional(),
});

export const transactionInvoiceResponseSchema = z.looseObject({
  invoice: transactionInvoiceSchema.nullable(),
  note: z.string().optional(),
  data_mode: z.literal("synthetic").optional(),
});

export const transactionEvidenceSchema = z.looseObject({
  evidence_type: z.string().optional(),
  type: z.string().optional(),
  entity_id: z.string().optional(),
  reference: z.string().optional(),
  field: z.string().optional(),
  recorded_value: z.unknown().optional(),
  value: z.unknown().optional(),
  recorded_at: z.string().nullable().optional(),
  timestamp: z.string().nullable().optional(),
  source_table_or_api: z.string().optional(),
  source: z.string().optional(),
  navigation_href: z.string().optional(),
  navigation: z.string().optional(),
});

function transactionSubViewSchema<T extends z.ZodTypeAny>(item: T) {
  return z
    .union([z.array(item), z.looseObject({ items: z.array(item) })])
    .transform((value) => (Array.isArray(value) ? value : value.items));
}

export const dashboardOverviewSchema = z.object({
  selected_range: dashboardRangeSchema,
  kpis: z.record(z.string(), metricComparisonSchema),
  trend: dashboardTrendSchema,
  payment_methods: z.array(dashboardBreakdownItemSchema),
  settlement_breakdown: z.array(settlementBreakdownItemSchema),
  deductions: dashboardDeductionsSchema,
  recent_transactions: z.array(transactionSchema),
  upcoming_settlements: z.array(settlementSchema),
  insights: z.array(dashboardInsightSchema),
  health: z.array(financialHealthCheckSchema),
  generated_at: z.string(),
  data_mode: z.literal("synthetic"),
});

export const financialMetricsSchema = z.object({
  period_start: z.string(),
  period_end: z.string(),
  refund_count: z.number().int(),
  processed_refund_count: z.number().int(),
  pending_refund_count: z.number().int(),
  failed_refund_count: z.number().int(),
  refunded_paise: z.number().int(),
  invoice_count: z.number().int(),
  paid_invoice_count: z.number().int(),
  outstanding_invoice_count: z.number().int(),
  billed_paise: z.number().int(),
  invoice_tax_paise: z.number().int(),
  alert_count: z.number().int(),
  open_alert_count: z.number().int(),
  monitoring_alert_count: z.number().int(),
  resolved_alert_count: z.number().int(),
  document_count: z.number().int(),
  processed_document_count: z.number().int(),
  tax_record_count: z.number().int(),
  generated_at: z.string(),
  data_mode: z.literal("synthetic"),
});

export const taxSummarySchema = z.object({
  period: z.string(),
  processing_fee_gst_paise: z.number().int(),
  sales_gst_paise: z.number().int(),
  invoice_gst_paise: z.number().int(),
  total_tax_paise: z.number().int(),
  record_count: z.number().int(),
  generated_at: z.string(),
  note: z.string(),
});

export function pageSchema<T extends z.ZodTypeAny>(item: T) {
  return z.object({
    items: z.array(item),
    total: z.number().int(),
    page: z.number().int(),
    page_size: z.number().int(),
    total_pages: z.number().int(),
  });
}

export const eventStreamStatusSchema = z
  .object({
    status: z.string().optional(),
    connected: z.boolean().optional(),
    active_connections: z.number().int().nonnegative().optional(),
    subscriber_count: z.number().int().nonnegative().optional(),
    replay_cursor: z.number().int().nonnegative().nullable().optional(),
    server_cursor: z.number().int().nonnegative().nullable().optional(),
    last_event_sequence: z.number().int().nonnegative().nullable().optional(),
    last_event_at: z.string().nullable().optional(),
    server_time: z.string().optional(),
    retry_ms: z.number().int().positive().optional(),
    uptime_seconds: z.number().int().nonnegative().optional(),
    data_mode: z.literal("synthetic").optional(),
  })
  .refine((value) => Object.keys(value).length > 0, "Empty event stream status response");

export const eventStreamMetricsSchema = z
  .object({
    active_connections: z.number().int().nonnegative().optional(),
    subscriber_count: z.number().int().nonnegative().optional(),
    peak_connections: z.number().int().nonnegative().optional(),
    connected_at: z.string().nullable().optional(),
    server_time: z.string().optional(),
    uptime_seconds: z.number().int().nonnegative().optional(),
    replay_cursor: z.number().int().nonnegative().nullable().optional(),
    server_cursor: z.number().int().nonnegative().nullable().optional(),
    last_event_sequence: z.number().int().nonnegative().nullable().optional(),
    events_published: z.number().int().nonnegative().optional(),
    events_emitted: z.number().int().nonnegative().optional(),
    events_replayed: z.number().int().nonnegative().optional(),
    events_dropped: z.number().int().nonnegative().optional(),
    queue_size: z.number().int().nonnegative().optional(),
    max_queue_size: z.number().int().nonnegative().optional(),
    data_mode: z.literal("synthetic").optional(),
  })
  .refine((value) => Object.keys(value).length > 0, "Empty event stream metrics response");

export const recentEventSchema = financialEventDataSchema.extend({
  publication_sequence: z.number().int().nonnegative().optional(),
});

export const recentEventsResponseSchema = z.object({
  items: z.array(recentEventSchema),
  next_cursor: z.number().int().nonnegative().nullable(),
  total: z.number().int().nonnegative(),
  has_more: z.boolean(),
});

export type HealthResponse = z.infer<typeof healthSchema>;
export type ConfigResponse = z.infer<typeof configSchema>;
export type DatabaseHealthResponse = z.infer<typeof databaseHealthSchema>;
export type SimulationSpeed = z.infer<typeof simulationSpeedSchema>;
export type SimulationStateStatus = z.infer<typeof simulationStateSchema>;
export type SimulationAnomalyScenario = z.infer<typeof simulationAnomalyScenarioSchema>;
export type SimulationStatusResponse = z.infer<typeof simulationStatusSchema>;
export type SimulationMetricsResponse = z.infer<typeof simulationMetricsSchema>;
export type SimulationEventRecord = z.infer<typeof simulationEventSchema>;
export type SimulationEventsResponse = z.infer<typeof simulationEventsResponseSchema>;
export type SimulationRunRecord = z.infer<typeof simulationRunSchema>;
export type SimulationRunsResponse = z.infer<typeof simulationRunsResponseSchema>;
export type SimulationOperationRecord = z.infer<typeof simulationOperationSchema>;
export type SimulationOperationsResponse = z.infer<typeof simulationOperationsResponseSchema>;
export type SimulationAnomalyResponse = z.infer<typeof simulationAnomalyResponseSchema>;
export type TransactionRecord = z.infer<typeof transactionSchema>;
export type TransactionMetrics = z.infer<typeof transactionMetricsSchema>;
export type TransactionBreakdownBucket = z.infer<typeof transactionBreakdownBucketSchema>;
export type TransactionRange = z.infer<typeof transactionRangeSchema>;
export type TransactionSummary = z.infer<typeof transactionSummarySchema>;
export type TransactionTrendPoint = z.infer<typeof transactionTrendPointSchema>;
export type TransactionTrend = z.infer<typeof transactionTrendSchema>;
export type TransactionPaymentMethod = z.infer<typeof transactionPaymentMethodSchema>;
export type TransactionPaymentMethods = z.infer<typeof transactionPaymentMethodsSchema>;
export type TransactionFailureBucket = z.infer<typeof transactionFailureBucketSchema>;
export type TransactionFailures = z.infer<typeof transactionFailuresSchema>;
export type TransactionExplorerRow = z.infer<typeof transactionExplorerRowSchema>;
export type TransactionFinancialBreakdown = z.infer<typeof transactionFinancialBreakdownSchema>;
export type TransactionDetail = z.infer<typeof transactionDetailSchema>;
export type TransactionTimelineEntry = z.infer<typeof transactionTimelineEntrySchema>;
export type TransactionSettlementAllocation = z.infer<typeof transactionSettlementAllocationSchema>;
export type TransactionRefundRow = z.infer<typeof transactionRefundRowSchema>;
export type TransactionInvoice = z.infer<typeof transactionInvoiceSchema>;
export type TransactionInvoiceResponse = z.infer<typeof transactionInvoiceResponseSchema>;
export type TransactionEvidence = z.infer<typeof transactionEvidenceSchema>;
export type SettlementRecord = z.infer<typeof settlementSchema>;
export type AlertRecord = z.infer<typeof alertSchema>;
export type RefundRecord = z.infer<typeof refundSchema>;
export type InvoiceRecord = z.infer<typeof invoiceSchema>;
export type TaxRecord = z.infer<typeof taxRecordSchema>;
export type ReportRecord = z.infer<typeof reportSchema>;
export type BreakdownItem = z.infer<typeof breakdownItemSchema>;
export type MonthlyPoint = z.infer<typeof monthlyPointSchema>;
export type InsightRecord = z.infer<typeof insightSchema>;
export type DashboardSummary = z.infer<typeof dashboardSummarySchema>;
export type DashboardActivity = z.infer<typeof dashboardActivitySchema>;
export type DashboardRange = z.infer<typeof dashboardRangeSchema>;
export type MetricComparison = z.infer<typeof metricComparisonSchema>;
export type DashboardTrendPoint = z.infer<typeof dashboardTrendPointSchema>;
export type DashboardTrend = z.infer<typeof dashboardTrendSchema>;
export type DashboardBreakdownItem = z.infer<typeof dashboardBreakdownItemSchema>;
export type SettlementBreakdownItem = z.infer<typeof settlementBreakdownItemSchema>;
export type DashboardDeductions = z.infer<typeof dashboardDeductionsSchema>;
export type DashboardInsight = z.infer<typeof dashboardInsightSchema>;
export type FinancialHealthCheck = z.infer<typeof financialHealthCheckSchema>;
export type DashboardOverview = z.infer<typeof dashboardOverviewSchema>;
export type FinancialMetrics = z.infer<typeof financialMetricsSchema>;
export type TaxSummary = z.infer<typeof taxSummarySchema>;
export type EventStreamStatusResponse = z.infer<typeof eventStreamStatusSchema>;
export type EventStreamMetricsResponse = z.infer<typeof eventStreamMetricsSchema>;
export type RecentEventRecord = z.infer<typeof recentEventSchema>;
export type RecentEventsResponse = z.infer<typeof recentEventsResponseSchema>;
export type Page<T> = {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
};

export type SettlementRange = z.infer<typeof settlementRangeSchema>;
export type SettlementMetrics = z.infer<typeof settlementMetricsSchema>;
export type SettlementBreakdownBucket = z.infer<typeof settlementBreakdownBucketSchema>;
export type SettlementSummary = z.infer<typeof settlementSummarySchema>;
export type SettlementExplorerRow = z.infer<typeof settlementExplorerRowSchema>;
export type SettlementTrendPoint = z.infer<typeof settlementTrendPointSchema>;
export type SettlementFeeTaxTotals = z.infer<typeof settlementFeeTaxTotalsSchema>;
export type SettlementTrend = z.infer<typeof settlementTrendSchema>;
export type SettlementBreakdown = z.infer<typeof settlementBreakdownSchema>;
export type SettlementDetail = z.infer<typeof settlementDetailSchema>;
export type SettlementTransactionRow = z.infer<typeof settlementTransactionRowSchema>;
export type SettlementRefundRow = z.infer<typeof settlementRefundRowSchema>;
export type SettlementAdjustmentRow = z.infer<typeof settlementAdjustmentRowSchema>;
export type SettlementTimelineEntry = z.infer<typeof settlementTimelineEntrySchema>;
export type SettlementEvidence = z.infer<typeof settlementEvidenceSchema>;
export type SettlementCause = z.infer<typeof settlementCauseSchema>;
export type SettlementDiscrepancy = z.infer<typeof settlementDiscrepancySchema>;

export type TransactionRangeKey =
  | "today"
  | "yesterday"
  | "7d"
  | "30d"
  | "90d"
  | "365d"
  | "12m"
  | "this_month"
  | "last_month"
  | "custom";
export type TransactionDateBasis = "created_at" | "captured_at" | "updated_at";
export type TransactionGranularity = "hour" | "day" | "week" | "month";
export type TransactionDiscrepancyValue = "all" | "associated" | "none";
export type TransactionSortBy = "created_at" | "captured_at" | "updated_at" | "amount_paise" | "net_paise" | "payment_id" | "id";
export type TransactionSortOrder = "asc" | "desc";

export type TransactionExplorerParams = {
  range?: TransactionRangeKey;
  startDate?: string;
  endDate?: string;
  dateBasis?: TransactionDateBasis;
  search?: string;
  paymentId?: string;
  orderId?: string;
  customerReference?: string;
  invoiceReference?: string;
  settlementReference?: string;
  paymentMethod?: string;
  status?: string;
  refundStatus?: string;
  settlementStatus?: string;
  minAmountPaise?: number;
  maxAmountPaise?: number;
  failureCategory?: string;
  discrepancy?: TransactionDiscrepancyValue;
  page?: number;
  pageSize?: number;
  sortBy?: TransactionSortBy;
  sortOrder?: TransactionSortOrder;
  granularity?: TransactionGranularity;
};

export type SettlementRangeKey =
  | "today"
  | "yesterday"
  | "7d"
  | "30d"
  | "90d"
  | "365d"
  | "this_month"
  | "last_month"
  | "custom";
export type SettlementDateBasis = "settlement_date" | "created_at" | "completed_at";
export type SettlementStatusValue = "all" | "pending" | "processing" | "completed" | "failed";
export type SettlementReconciliationValue =
  | "all"
  | "not_eligible"
  | "matched"
  | "payout_shortfall"
  | "payout_excess"
  | "insufficient_evidence"
  | "requires_review";
export type SettlementDiscrepancyValue = "all" | "none" | "shortfall" | "excess";
export type SettlementScheduledValue = "all" | "upcoming" | "not_upcoming";
export type SettlementSortBy = "settlement_date" | "created_at" | "expected_payout_paise" | "actual_payout_paise" | "id";
export type SettlementSortOrder = "asc" | "desc";
export type SettlementGranularity = "day" | "week" | "month";

export type SettlementExplorerParams = {
  range?: SettlementRangeKey;
  startDate?: string;
  endDate?: string;
  dateBasis?: SettlementDateBasis;
  status?: SettlementStatusValue;
  search?: string;
  minAmountPaise?: number;
  maxAmountPaise?: number;
  reconciliationStatus?: SettlementReconciliationValue;
  discrepancy?: SettlementDiscrepancyValue;
  scheduledStatus?: SettlementScheduledValue;
  page?: number;
  pageSize?: number;
  sortBy?: SettlementSortBy;
  sortOrder?: SettlementSortOrder;
  granularity?: SettlementGranularity;
};

export type SettlementNestedParams = {
  page?: number;
  pageSize?: number;
  search?: string;
  sortBy?: string;
  sortOrder?: "asc" | "desc";
};

export type RangeParam = "today" | "7d" | "30d" | "90d" | "365d" | number;

export type DashboardRangeKey =
  | "today"
  | "yesterday"
  | "7d"
  | "30d"
  | "90d"
  | "365d"
  | "this_month"
  | "last_month"
  | "custom";

export type DashboardGranularity = "auto" | "hour" | "day" | "week" | "month";

export type DashboardOverviewParams = {
  range: DashboardRangeKey;
  startDate?: string;
  endDate?: string;
  granularity?: DashboardGranularity;
  limit?: number;
};

export type ListParams = {
  page?: number;
  pageSize?: number;
  search?: string;
  status?: string;
  startDate?: string;
  endDate?: string;
  paymentMethod?: string;
  sortBy?: string;
  sortOrder?: "asc" | "desc";
};

export type SimulationEventsParams = {
  limit?: number;
  eventType?: string;
  simulationRunId?: string;
  cursor?: string;
};

export type SimulationRunsParams = {
  limit?: number;
};

export type SimulationOperationsParams = {
  limit?: number;
  status?: string;
};

export type SimulationStartInput = {
  speed?: SimulationSpeed;
  maxTransactions?: number;
};

export type SimulationConfigInput = {
  speed: SimulationSpeed;
};

export type SimulationAnomalyInput = {
  scenario?: SimulationAnomalyScenario;
};

export type RecentEventsParams = {
  limit?: number;
  cursor?: number;
  eventType?: string;
};

export const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8010";

const CSRF_PATH = "/api/v1/auth/csrf";
const REQUESTED_WITH = "XMLHttpRequest";

let csrfToken: string | null = null;
let csrfRequest: Promise<string> | null = null;
let unauthorizedHandler: (() => void) | null = null;
let forbiddenHandler: (() => void) | null = null;

export function requestBaseUrl(): string {
  return typeof window === "undefined" || process.env.NEXT_PUBLIC_DIRECT_API === "true" ? API_BASE_URL : "";
}

export function setCsrfToken(token: string | null): void {
  csrfToken = token;
}

export function getCsrfToken(): string | null {
  return csrfToken;
}

export function setAuthUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

export function setAuthForbiddenHandler(handler: (() => void) | null): void {
  forbiddenHandler = handler;
}

export async function ensureCsrfToken(force = false): Promise<string> {
  if (csrfToken && !force) return csrfToken;
  if (!force && csrfRequest) return csrfRequest;
  csrfRequest = (async () => {
    let response: Response;
    try {
      response = await fetch(`${requestBaseUrl()}${CSRF_PATH}`, {
        method: "GET",
        cache: "no-store",
        credentials: "include",
        headers: { Accept: "application/json", "X-Requested-With": REQUESTED_WITH },
      });
    } catch {
      throw new ApiError("Unable to establish a secure session. Check that the backend is running.", 0, CSRF_PATH);
    }
    if (!response.ok) {
      throw new ApiError("Unable to establish a secure session. Please try again.", response.status, CSRF_PATH);
    }
    const raw: unknown = await response.json();
    const parsed = z.object({ csrf_token: z.string().min(1) }).safeParse(raw);
    if (!parsed.success) {
      throw new ApiError("The backend returned an invalid CSRF response.", response.status, CSRF_PATH);
    }
    setCsrfToken(parsed.data.csrf_token);
    return parsed.data.csrf_token;
  })().finally(() => {
    csrfRequest = null;
  });
  return csrfRequest;
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly path: string,
    readonly code: string | null = null,
    readonly details: unknown = null,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type ErrorEnvelope = {
  error?: string;
  message?: string;
  detail?: string | { msg?: string };
  details?: unknown;
};

function parseErrorEnvelope(raw: unknown): ErrorEnvelope {
  return raw && typeof raw === "object" ? (raw as ErrorEnvelope) : {};
}

function friendlyErrorMessage(status: number, payload: ErrorEnvelope): string {
  if (typeof payload.message === "string" && payload.message.length > 0) return payload.message;
  if (typeof payload.detail === "string" && payload.detail.length > 0) return payload.detail;
  if (payload.detail && typeof payload.detail === "object" && typeof payload.detail.msg === "string") return payload.detail.msg;
  if (status === 401) return "Your session is no longer active. Sign in again to continue.";
  if (status === 403) return "Your role does not allow this operation.";
  if (status === 429) return "Too many attempts. Please try again shortly.";
  if (status === 0) return "Backend is unreachable. Check that the FastAPI service is running.";
  return `Backend request failed with status ${status}.`;
}

async function apiErrorFromResponse(response: Response, path: string): Promise<ApiError> {
  let payload: ErrorEnvelope = {};
  try {
    payload = parseErrorEnvelope(await response.json());
  } catch {
    payload = {};
  }
  return new ApiError(
    friendlyErrorMessage(response.status, payload),
    response.status,
    path,
    payload.error ?? null,
    payload.details ?? null,
  );
}

function buildPath(path: string, params?: ListParams): string {
  if (!params) return path;
  const search = new URLSearchParams();
  if (params.page) search.set("page", String(params.page));
  if (params.pageSize) search.set("page_size", String(params.pageSize));
  if (params.search) search.set("search", params.search);
  if (params.status && params.status !== "all") search.set("status", params.status);
  if (params.startDate) search.set("start_date", params.startDate);
  if (params.endDate) search.set("end_date", params.endDate);
  if (params.paymentMethod && params.paymentMethod !== "all") search.set("payment_method", params.paymentMethod);
  if (params.sortBy) search.set("sort_by", params.sortBy);
  if (params.sortOrder) search.set("sort_order", params.sortOrder);
  const query = search.toString();
  return query ? `${path}?${query}` : path;
}

type RequestOptions = {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  skipCsrfRetry?: boolean;
  skipAuthCallbacks?: boolean;
};

function simulationQuerySuffix(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== "") search.set(key, String(value));
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

const UNSAFE_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

function isNodeTestEnvironment(): boolean {
  return typeof window === "undefined" && process.env.NODE_ENV === "test";
}

function isAuthPath(path: string): boolean {
  return path.startsWith("/api/v1/auth/");
}

export async function requestJson<T>(path: string, schema: z.ZodType<T>, options: RequestOptions = {}): Promise<T> {
  const { method = "GET", body } = options;
  const unsafe = UNSAFE_METHODS.has(method);
  const headers: Record<string, string> = {
    Accept: "application/json",
    "X-Requested-With": REQUESTED_WITH,
    ...(body === undefined ? {} : { "Content-Type": "application/json" }),
  };
  if (unsafe) {
    if (isNodeTestEnvironment() && !csrfToken) setCsrfToken("node-test-csrf");
    try {
      headers["X-CSRF-Token"] = await ensureCsrfToken();
    } catch {
      throw new ApiError("A secure session could not be established. Please reload and try again.", 0, path);
    }
  }

  let response: Response;
  try {
    response = await fetch(`${requestBaseUrl()}${path}`, {
      method,
      cache: "no-store",
      credentials: "include",
      headers,
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    });
  } catch {
    throw new ApiError("Backend is unreachable. Check that the FastAPI service is running.", 0, path);
  }

  if (!response.ok) {
    const error = await apiErrorFromResponse(response, path);
    if (!options.skipAuthCallbacks && !isAuthPath(path)) {
      if (error.status === 401) unauthorizedHandler?.();
      if (error.status === 403) forbiddenHandler?.();
    }
    if (error.code === "csrf_invalid" && unsafe && !options.skipCsrfRetry) {
      try {
        await ensureCsrfToken(true);
        return await requestJson(path, schema, { ...options, skipCsrfRetry: true });
      } catch {
        throw error;
      }
    }
    throw error;
  }

  const raw: unknown = await response.json();
  if (raw && typeof raw === "object") {
    const token = (raw as { csrf_token?: unknown }).csrf_token;
    if (typeof token === "string" && token.length > 0) setCsrfToken(token);
  }
  const parsed = schema.safeParse(raw);
  if (!parsed.success) {
    throw new ApiError("Backend returned an unexpected response shape.", response.status, path);
  }
  return parsed.data;
}

export async function requestFormData<T>(
  path: string,
  formData: FormData,
  schema: z.ZodType<T>,
  options: RequestOptions = {},
): Promise<T> {
  const method = options.method ?? "POST";
  const unsafe = UNSAFE_METHODS.has(method);
  const headers: Record<string, string> = {
    Accept: "application/json",
    "X-Requested-With": REQUESTED_WITH,
  };
  if (unsafe) {
    if (isNodeTestEnvironment() && !csrfToken) setCsrfToken("node-test-csrf");
    try {
      headers["X-CSRF-Token"] = await ensureCsrfToken();
    } catch {
      throw new ApiError("A secure session could not be established. Please reload and try again.", 0, path);
    }
  }

  let response: Response;
  try {
    response = await fetch(`${requestBaseUrl()}${path}`, {
      method,
      cache: "no-store",
      credentials: "include",
      headers,
      body: formData,
    });
  } catch {
    throw new ApiError("Backend is unreachable. Check that the FastAPI service is running.", 0, path);
  }

  if (!response.ok) {
    const error = await apiErrorFromResponse(response, path);
    if (!options.skipAuthCallbacks && !isAuthPath(path)) {
      if (error.status === 401) unauthorizedHandler?.();
      if (error.status === 403) forbiddenHandler?.();
    }
    if (error.code === "csrf_invalid" && unsafe && !options.skipCsrfRetry) {
      try {
        await ensureCsrfToken(true);
        return await requestFormData(path, formData, schema, { ...options, skipCsrfRetry: true });
      } catch {
        throw error;
      }
    }
    throw error;
  }

  const raw: unknown = await response.json();
  if (raw && typeof raw === "object") {
    const token = (raw as { csrf_token?: unknown }).csrf_token;
    if (typeof token === "string" && token.length > 0) setCsrfToken(token);
  }
  const parsed = schema.safeParse(raw);
  if (!parsed.success) {
    throw new ApiError("Backend returned an unexpected response shape.", response.status, path);
  }
  return parsed.data;
}

export function getHealth(): Promise<HealthResponse> {
  return requestJson("/health", healthSchema);
}

export function getConfig(): Promise<ConfigResponse> {
  return requestJson("/api/v1/config", configSchema);
}

export function getVersionedHealth(): Promise<HealthResponse> {
  return requestJson("/api/v1/health", healthSchema);
}

export function getDatabaseHealth(): Promise<DatabaseHealthResponse> {
  return requestJson("/api/v1/health/database", databaseHealthSchema);
}

export function getSimulationStatus(): Promise<SimulationStatusResponse> {
  return requestJson("/api/v1/simulation/status", simulationStatusSchema);
}

export function getSimulationMetrics(): Promise<SimulationMetricsResponse> {
  return requestJson("/api/v1/simulation/metrics", simulationMetricsSchema);
}

export function getSimulationEvents(params: SimulationEventsParams = {}): Promise<SimulationEventsResponse> {
  return requestJson(
    `/api/v1/simulation/events${simulationQuerySuffix({
      limit: params.limit,
      event_type: params.eventType,
      simulation_run_id: params.simulationRunId,
      cursor: params.cursor,
    })}`,
    simulationEventsResponseSchema,
  );
}

export function getSimulationRuns(params: SimulationRunsParams = {}): Promise<SimulationRunsResponse> {
  return requestJson(
    `/api/v1/simulation/runs${simulationQuerySuffix({ limit: params.limit })}`,
    simulationRunsResponseSchema,
  );
}

export function getSimulationOperations(params: SimulationOperationsParams = {}): Promise<SimulationOperationsResponse> {
  return requestJson(
    `/api/v1/simulation/operations${simulationQuerySuffix({ limit: params.limit, status: params.status })}`,
    simulationOperationsResponseSchema,
  );
}

export function startSimulation(input: SimulationStartInput = {}): Promise<SimulationStatusResponse> {
  return requestJson("/api/v1/simulation/start", simulationStatusSchema, {
    method: "POST",
    body: { speed: input.speed, max_transactions: input.maxTransactions },
  });
}

export function pauseSimulation(): Promise<SimulationStatusResponse> {
  return requestJson("/api/v1/simulation/pause", simulationStatusSchema, { method: "POST" });
}

export function resumeSimulation(): Promise<SimulationStatusResponse> {
  return requestJson("/api/v1/simulation/resume", simulationStatusSchema, { method: "POST" });
}

export function stopSimulation(): Promise<SimulationStatusResponse> {
  return requestJson("/api/v1/simulation/stop", simulationStatusSchema, { method: "POST" });
}

export function updateSimulationConfig(input: SimulationConfigInput): Promise<SimulationStatusResponse> {
  return requestJson("/api/v1/simulation/config", simulationStatusSchema, {
    method: "PUT",
    body: { speed: input.speed },
  });
}

export function triggerSimulationAnomaly(input: SimulationAnomalyInput = {}): Promise<SimulationAnomalyResponse> {
  return requestJson("/api/v1/simulation/anomaly/trigger", simulationAnomalyResponseSchema, {
    method: "POST",
    body: { scenario: input.scenario },
  });
}

function rangeSuffix(range: RangeParam): string {
  return typeof range === "number" ? `period_days=${range}` : `range=${range}`;
}

export function getDashboardOverview(params: DashboardOverviewParams): Promise<DashboardOverview> {
  const search = new URLSearchParams();
  search.set("range", params.range);
  if (params.startDate) search.set("start_date", params.startDate);
  if (params.endDate) search.set("end_date", params.endDate);
  search.set("granularity", params.granularity ?? "auto");
  if (params.limit !== undefined) search.set("limit", String(params.limit));
  return requestJson(`/api/v1/dashboard/overview?${search.toString()}`, dashboardOverviewSchema);
}

export function getDashboardSummary(range: RangeParam): Promise<DashboardSummary> {
  return requestJson(`/api/v1/dashboard/summary?${rangeSuffix(range)}`, dashboardSummarySchema);
}

export function getDashboardActivity(range: RangeParam): Promise<DashboardActivity> {
  return requestJson(`/api/v1/dashboard/activity?${rangeSuffix(range)}`, dashboardActivitySchema);
}

export function getFinancialMetrics(range: RangeParam): Promise<FinancialMetrics> {
  return requestJson(`/api/v1/metrics?${rangeSuffix(range)}`, financialMetricsSchema);
}

export function getTaxSummary(period: string): Promise<TaxSummary> {
  return requestJson(`/api/v1/tax/summary?period=${period}`, taxSummarySchema);
}

export function getTransactions(params: ListParams = {}): Promise<Page<TransactionRecord>> {
  return requestJson(buildPath("/api/v1/transactions", params), pageSchema(transactionSchema));
}

function transactionQuerySuffix(params: TransactionExplorerParams = {}): string {
  const search = new URLSearchParams();
  const values = params as Record<string, string | number | undefined>;
  const mapping: Record<string, string> = {
    range: "range",
    startDate: "start_date",
    endDate: "end_date",
    dateBasis: "date_basis",
    search: "search",
    paymentId: "payment_id",
    orderId: "order_id",
    customerReference: "customer_reference",
    invoiceReference: "invoice_reference",
    settlementReference: "settlement_reference",
    paymentMethod: "payment_method",
    status: "status",
    refundStatus: "refund_status",
    settlementStatus: "settlement_status",
    minAmountPaise: "min_amount_paise",
    maxAmountPaise: "max_amount_paise",
    failureCategory: "failure_category",
    discrepancy: "discrepancy",
    page: "page",
    pageSize: "page_size",
    sortBy: "sort_by",
    sortOrder: "sort_order",
    granularity: "granularity",
  };
  for (const [key, apiKey] of Object.entries(mapping)) {
    const value = values[key];
    if (value === undefined || value === null || value === "" || value === "all") continue;
    search.set(apiKey, String(value));
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

function transactionPaymentPath(paymentId: string, view: string): string {
  return `/api/v1/transactions/${encodeURIComponent(paymentId)}/${view}`;
}

export function getTransactionSummary(params: TransactionExplorerParams): Promise<TransactionSummary> {
  return requestJson(`/api/v1/transactions/summary${transactionQuerySuffix(params)}`, transactionSummarySchema);
}

export function getTransactionTrends(params: TransactionExplorerParams): Promise<TransactionTrend> {
  return requestJson(`/api/v1/transactions/trends${transactionQuerySuffix(params)}`, transactionTrendSchema);
}

export function getTransactionPaymentMethods(params: TransactionExplorerParams): Promise<TransactionPaymentMethods> {
  return requestJson(`/api/v1/transactions/payment-methods${transactionQuerySuffix(params)}`, transactionPaymentMethodsSchema);
}

export function getTransactionFailures(params: TransactionExplorerParams): Promise<TransactionFailures> {
  return requestJson(`/api/v1/transactions/failures${transactionQuerySuffix(params)}`, transactionFailuresSchema);
}

export function getTransactionExplorer(params: TransactionExplorerParams): Promise<Page<TransactionExplorerRow>> {
  return requestJson(
    `/api/v1/transactions/explorer${transactionQuerySuffix(params)}`,
    pageSchema(transactionExplorerRowSchema),
  );
}

export function getTransactionDetail(paymentId: string): Promise<TransactionDetail> {
  return requestJson(transactionPaymentPath(paymentId, "detail"), transactionDetailSchema);
}

export function getTransactionTimeline(paymentId: string): Promise<TransactionTimelineEntry[]> {
  return requestJson(transactionPaymentPath(paymentId, "timeline"), transactionSubViewSchema(transactionTimelineEntrySchema));
}

export function getTransactionBreakdown(paymentId: string): Promise<TransactionFinancialBreakdown | null> {
  return requestJson(transactionPaymentPath(paymentId, "breakdown"), transactionFinancialBreakdownSchema.nullable());
}

export function getTransactionSettlements(paymentId: string): Promise<TransactionSettlementAllocation[]> {
  return requestJson(
    transactionPaymentPath(paymentId, "settlements"),
    transactionSubViewSchema(transactionSettlementAllocationSchema),
  );
}

export function getTransactionRefunds(paymentId: string): Promise<TransactionRefundRow[]> {
  return requestJson(transactionPaymentPath(paymentId, "refunds"), transactionSubViewSchema(transactionRefundRowSchema));
}

export function getTransactionInvoice(paymentId: string): Promise<TransactionInvoice | null> {
  return requestJson(
    transactionPaymentPath(paymentId, "invoice"),
    transactionInvoiceResponseSchema.transform((value) => value.invoice),
  );
}

export function getTransactionEvidence(paymentId: string): Promise<TransactionEvidence[]> {
  return requestJson(transactionPaymentPath(paymentId, "evidence"), transactionSubViewSchema(transactionEvidenceSchema));
}

export function transactionExportPath(params: TransactionExplorerParams): string {
  const suffix = transactionQuerySuffix(params).replace(/^\?/, "&");
  return `/api/v1/transactions/export?scope=transactions${suffix}`;
}

export function getSettlements(params: ListParams = {}): Promise<Page<SettlementRecord>> {
  return requestJson(buildPath("/api/v1/settlements", params), pageSchema(settlementSchema));
}

function settlementQuerySuffix(params: SettlementExplorerParams | SettlementNestedParams = {}): string {
  const search = new URLSearchParams();
  const values = params as Record<string, string | number | undefined>;
  const mapping: Record<string, string> = {
    range: "range",
    startDate: "start_date",
    endDate: "end_date",
    dateBasis: "date_basis",
    status: "status",
    search: "search",
    minAmountPaise: "min_amount_paise",
    maxAmountPaise: "max_amount_paise",
    reconciliationStatus: "reconciliation_status",
    discrepancy: "discrepancy",
    scheduledStatus: "scheduled_status",
    page: "page",
    pageSize: "page_size",
    sortBy: "sort_by",
    sortOrder: "sort_order",
    granularity: "granularity",
  };
  for (const [key, apiKey] of Object.entries(mapping)) {
    const value = values[key];
    if (value === undefined || value === null || value === "" || value === "all") continue;
    search.set(apiKey, String(value));
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

export function getSettlementSummary(params: SettlementExplorerParams): Promise<SettlementSummary> {
  return requestJson(`/api/v1/settlements/summary${settlementQuerySuffix(params)}`, settlementSummarySchema);
}

export function getSettlementTrends(params: SettlementExplorerParams): Promise<SettlementTrend> {
  return requestJson(`/api/v1/settlements/trends${settlementQuerySuffix(params)}`, settlementTrendSchema);
}

export function getSettlementExplorer(params: SettlementExplorerParams): Promise<Page<SettlementExplorerRow>> {
  return requestJson(`/api/v1/settlements/explorer${settlementQuerySuffix(params)}`, pageSchema(settlementExplorerRowSchema));
}

export function getSettlementDetail(settlementId: string): Promise<SettlementDetail> {
  return requestJson(
    `/api/v1/settlements/${encodeURIComponent(settlementId)}/detail`,
    settlementDetailSchema,
  );
}

export function getSettlementBreakdown(settlementId: string): Promise<SettlementBreakdown> {
  return requestJson(
    `/api/v1/settlements/${encodeURIComponent(settlementId)}/breakdown`,
    settlementBreakdownSchema,
  );
}

export function getSettlementTransactions(
  settlementId: string,
  params: SettlementNestedParams = {},
): Promise<Page<SettlementTransactionRow>> {
  return requestJson(
    `/api/v1/settlements/${encodeURIComponent(settlementId)}/transactions${settlementQuerySuffix(params)}`,
    pageSchema(settlementTransactionRowSchema),
  );
}

export function getSettlementRefunds(
  settlementId: string,
  params: SettlementNestedParams = {},
): Promise<Page<SettlementRefundRow>> {
  return requestJson(
    `/api/v1/settlements/${encodeURIComponent(settlementId)}/refunds${settlementQuerySuffix(params)}`,
    pageSchema(settlementRefundRowSchema),
  );
}

export function getSettlementAdjustments(
  settlementId: string,
  params: SettlementNestedParams = {},
): Promise<Page<SettlementAdjustmentRow>> {
  return requestJson(
    `/api/v1/settlements/${encodeURIComponent(settlementId)}/adjustments${settlementQuerySuffix(params)}`,
    pageSchema(settlementAdjustmentRowSchema),
  );
}

export function getSettlementTimeline(settlementId: string): Promise<SettlementTimelineEntry[]> {
  return requestJson(
    `/api/v1/settlements/${encodeURIComponent(settlementId)}/timeline`,
    z.array(settlementTimelineEntrySchema),
  );
}

export function getSettlementEvidence(settlementId: string): Promise<SettlementEvidence[]> {
  return requestJson(
    `/api/v1/settlements/${encodeURIComponent(settlementId)}/evidence`,
    z.array(settlementEvidenceSchema),
  );
}

export function getSettlementDiscrepancy(settlementId: string): Promise<SettlementDiscrepancy> {
  return requestJson(
    `/api/v1/settlements/${encodeURIComponent(settlementId)}/discrepancy`,
    settlementDiscrepancySchema,
  );
}

export function settlementExportPath(params: SettlementExplorerParams): string {
  return `/api/v1/settlements/export?scope=settlements${settlementQuerySuffix(params).replace(/^\?/, "&")}`;
}

export function settlementDetailExportPath(settlementId: string, scope: "breakdown" | "transactions"): string {
  return `/api/v1/settlements/${encodeURIComponent(settlementId)}/export?scope=${scope}`;
}

export async function downloadBlob(path: string, fallbackFilename: string, accept = "application/octet-stream"): Promise<void> {
  let response: Response;
  try {
    response = await fetch(`${requestBaseUrl()}${path}`, {
      method: "GET",
      cache: "no-store",
      credentials: "include",
      headers: { Accept: accept, "X-Requested-With": REQUESTED_WITH },
    });
  } catch {
    throw new ApiError("Backend is unreachable. Check that the FastAPI service is running.", 0, path);
  }
  if (!response.ok) {
    const error = await apiErrorFromResponse(response, path);
    if (error.status === 401) unauthorizedHandler?.();
    if (error.status === 403) forbiddenHandler?.();
    throw error;
  }
  const blob = await response.blob();
  const disposition = response.headers.get("content-disposition") ?? "";
  const filename = /filename="?([^";]+)"?/i.exec(disposition)?.[1] ?? fallbackFilename;
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export async function downloadCsvBlob(path: string, fallbackFilename: string): Promise<void> {
  return downloadBlob(path, fallbackFilename, "text/csv");
}

export function getAlerts(params: ListParams = {}): Promise<Page<AlertRecord>> {
  return requestJson(buildPath("/api/v1/alerts", params), pageSchema(alertSchema));
}

export function getRefunds(params: ListParams = {}): Promise<Page<RefundRecord>> {
  return requestJson(buildPath("/api/v1/refunds", params), pageSchema(refundSchema));
}

export function getInvoices(params: ListParams = {}): Promise<Page<InvoiceRecord>> {
  return requestJson(buildPath("/api/v1/invoices", params), pageSchema(invoiceSchema));
}

export function getTaxRecords(params: ListParams = {}): Promise<Page<TaxRecord>> {
  return requestJson(buildPath("/api/v1/tax/records", params), pageSchema(taxRecordSchema));
}

export function getReports(params: ListParams = {}): Promise<Page<ReportRecord>> {
  return requestJson(buildPath("/api/v1/reports", params), pageSchema(reportSchema));
}

export function eventStreamUrl(options: { cursor?: number; eventType?: string } = {}): string {
  const search = new URLSearchParams();
  if (typeof options.cursor === "number" && Number.isSafeInteger(options.cursor) && options.cursor >= 0) {
    search.set("cursor", String(options.cursor));
  }
  if (options.eventType) search.set("event_type", options.eventType);
  const query = search.toString();
  return `${requestBaseUrl()}/api/v1/events/stream${query ? `?${query}` : ""}`;
}

export function getEventStreamStatus(): Promise<EventStreamStatusResponse> {
  return requestJson("/api/v1/events/status", eventStreamStatusSchema);
}

export function getEventStreamMetrics(): Promise<EventStreamMetricsResponse> {
  return requestJson("/api/v1/events/metrics", eventStreamMetricsSchema);
}

export function getRecentEvents(params: RecentEventsParams = {}): Promise<RecentEventsResponse> {
  return requestJson(
    `/api/v1/events/recent${simulationQuerySuffix({
      limit: params.limit,
      cursor: params.cursor,
      event_type: params.eventType,
    })}`,
    recentEventsResponseSchema,
  );
}
