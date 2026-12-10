import { z } from "zod";
import { API_BASE_URL, requestJson } from "@/lib/api/client";

const nullableString = z.string().nullable();
const nullableInt = z.number().int().nullable();
const nullableNumber = z.number().nullable();

export const alertSchema = z.looseObject({
  id: z.string(),
  merchant_id: z.string(),
  alert_type: z.string(),
  severity: z.string(),
  title: z.string(),
  description: z.string(),
  entity_type: z.string(),
  entity_id: z.string(),
  alert_status: z.string(),
  category: z.string(),
  detection_method: z.string(),
  fingerprint: nullableString.optional(),
  rule_id: nullableString.optional(),
  rule_version: nullableString.optional(),
  anomaly_id: nullableString.optional(),
  severity_level: z.string(),
  observed_value_paise: nullableInt.optional(),
  expected_value_paise: nullableInt.optional(),
  deviation_bps: nullableInt.optional(),
  threshold_value: nullableInt.optional(),
  threshold_bps: nullableInt.optional(),
  last_occurred_at: nullableString.optional(),
  occurrence_count: z.number().int(),
  snooze_until: nullableString.optional(),
  read_at: nullableString.optional(),
  resolved_at: nullableString.optional(),
  metadata: z.record(z.string(), z.unknown()),
  created_at: z.string(),
});

export const alertPageSchema = z.looseObject({
  items: z.array(alertSchema),
  total: z.number().int(),
  page: z.number().int(),
  page_size: z.number().int(),
  total_pages: z.number().int(),
});

export const alertSummarySchema = z.looseObject({
  total_alerts: z.number().int(),
  open_alerts: z.number().int(),
  acknowledged_alerts: z.number().int(),
  under_review_alerts: z.number().int(),
  resolved_alerts: z.number().int(),
  dismissed_alerts: z.number().int(),
  snoozed_alerts: z.number().int(),
  critical_alerts: z.number().int(),
  unread_notifications: z.number().int(),
  by_category: z.record(z.string(), z.number().int()),
  by_severity: z.record(z.string(), z.number().int()),
  by_detection_method: z.record(z.string(), z.number().int()),
  rule_version: z.string(),
  model_version: z.string(),
  last_detection: z.record(z.string(), z.unknown()).nullable().optional(),
  generated_at: z.string(),
});

export const alertTrendPointSchema = z.looseObject({
  bucket: z.string(),
  total: z.number(),
  critical: z.number(),
  high: z.number(),
  medium: z.number(),
  low: z.number(),
  info: z.number(),
});

export const alertTrendSchema = z.looseObject({
  granularity: z.enum(["day", "week", "month"]),
  points: z.array(alertTrendPointSchema),
  timezone: z.string(),
});

const categoryCountSchema = z.looseObject({ category: z.string(), count: z.number().int() });
const severityCountSchema = z.looseObject({ severity: z.string(), count: z.number().int() });

export const alertCategoriesSchema = z.looseObject({
  items: z.array(categoryCountSchema),
});

export const alertSeveritiesSchema = z.looseObject({
  items: z.array(severityCountSchema),
});

export const alertRuleSchema = z.looseObject({
  id: z.string(),
  merchant_id: z.string(),
  rule_key: z.string(),
  name: z.string(),
  description: z.string(),
  category: z.string(),
  metric: z.string(),
  operator: z.string(),
  threshold_value: z.number().int(),
  threshold_bps: nullableInt.optional(),
  evaluation_window: z.string(),
  min_sample_size: z.number().int(),
  severity: z.string(),
  cooldown_minutes: z.number().int(),
  enabled: z.boolean(),
  rule_version: z.string(),
  config: z.record(z.string(), z.unknown()),
  created_at: z.string(),
  updated_at: z.string(),
  last_evaluated_at: nullableString.optional(),
  last_triggered_at: nullableString.optional(),
});

export const rulePreviewSchema = z.looseObject({
  rule_id: z.string(),
  rule_key: z.string(),
  rule_version: z.string(),
  observations_evaluated: z.number().int(),
  matches: z.array(z.record(z.string(), z.unknown())),
});

export const ruleVersionSchema = z.looseObject({
  id: z.string(),
  rule_id: z.string(),
  version: z.number().int(),
  config: z.record(z.string(), z.unknown()),
  actor: z.string(),
  created_at: z.string(),
});

export const detectionExecutionSchema = z.looseObject({
  id: z.string(),
  merchant_id: z.string(),
  trigger_type: z.string(),
  status: z.string(),
  started_at: z.string(),
  completed_at: nullableString.optional(),
  records_evaluated: z.number().int(),
  alerts_created: z.number().int(),
  alerts_updated: z.number().int(),
  errors: z.number().int(),
  model_version: nullableString.optional(),
  rule_versions: z.record(z.string(), z.unknown()),
  details: z.record(z.string(), z.unknown()),
});

export const alertEvidenceSchema = z.looseObject({
  id: z.string(),
  alert_id: z.string(),
  evidence_id: z.string(),
  record_type: z.string(),
  entity_reference: z.string(),
  recorded_field: z.string(),
  observed_value: z.union([z.string(), z.number()]).nullable().optional(),
  baseline_value: z.union([z.string(), z.number()]).nullable().optional(),
  evaluation_period: nullableString.optional(),
  detection_method: z.string(),
  rule_or_model_version: z.string(),
  source_resource: z.string(),
  occurred_at: nullableString.optional(),
  created_at: z.string(),
});

export const alertTimelineSchema = z.looseObject({
  id: z.string(),
  alert_id: z.string(),
  previous_status: z.string(),
  new_status: z.string(),
  note: nullableString.optional(),
  actor: z.string(),
  supporting_evidence: z.record(z.string(), z.unknown()),
  created_at: z.string(),
});

export const alertAssistantContextSchema = z.looseObject({
  alert_id: z.string(),
  category: z.string(),
  severity: z.string(),
  alert_status: z.string(),
  suggested_questions: z.array(z.string()),
  context: z.record(z.string(), z.unknown()),
  ai_status: z.string(),
});

export const alertNotificationSchema = z.looseObject({
  id: z.string(),
  alert_id: z.string(),
  title: z.string(),
  severity: z.string(),
  is_read: z.boolean(),
  read_at: nullableString.optional(),
  created_at: z.string(),
  updated_at: z.string(),
});

export const notificationReadSchema = z.looseObject({
  alert_id: z.string(),
  is_read: z.boolean(),
  read_at: nullableString.optional(),
});

export const notificationReadAllSchema = z.looseObject({
  updated: z.number().int(),
  is_read: z.boolean(),
  read_at: z.string(),
});

export const anomalySchema = z.looseObject({
  id: z.string(),
  merchant_id: z.string(),
  detection_kind: z.string(),
  category: z.string(),
  entity_type: z.string(),
  entity_id: z.string(),
  anomaly_score: nullableNumber.optional(),
  threshold: nullableNumber.optional(),
  severity: z.string(),
  model_version: nullableString.optional(),
  rule_version: nullableString.optional(),
  observed_value_paise: nullableInt.optional(),
  baseline_value_paise: nullableInt.optional(),
  deviation_bps: nullableInt.optional(),
  details: z.record(z.string(), z.unknown()),
  occurred_at: z.string(),
  created_at: z.string(),
});

export const anomalyPageSchema = z.looseObject({
  items: z.array(anomalySchema),
  total: z.number().int(),
  page: z.number().int(),
  page_size: z.number().int(),
  total_pages: z.number().int(),
});

export const anomalySummarySchema = z.looseObject({
  total_detections: z.number().int(),
  by_kind: z.record(z.string(), z.number().int()),
  by_severity: z.record(z.string(), z.number().int()),
  by_category: z.record(z.string(), z.number().int()),
  mean_anomaly_score: nullableNumber.optional(),
  model_version: z.string(),
  rule_version: z.string(),
});

export const modelStatusSchema = z.looseObject({
  trained: z.boolean(),
  artifact_exists: z.boolean(),
  model_version: z.string(),
  algorithm: z.string(),
  execution_backend: z.string(),
  feature_count: z.number().int(),
  training_samples: z.number().int(),
  evaluation_samples: z.number().int(),
  threshold: z.number(),
  last_trained_at: nullableString.optional(),
  database_metadata_id: nullableString.optional(),
});

export const modelMetricsSchema = z.looseObject({
  model_version: z.string(),
  algorithm: z.string(),
  metrics: z.record(z.string(), z.unknown()),
  score_distribution: z.record(z.string(), z.number()),
  training_duration_ms: z.number().int(),
  inference_latency_ms: z.number(),
  threshold: z.number(),
});

export type AlertRecord = z.infer<typeof alertSchema>;
export type AlertPage = z.infer<typeof alertPageSchema>;
export type AlertSummary = z.infer<typeof alertSummarySchema>;
export type AlertTrend = z.infer<typeof alertTrendSchema>;
export type AlertCategoryCount = z.infer<typeof categoryCountSchema>;
export type AlertSeverityCount = z.infer<typeof severityCountSchema>;
export type AlertRule = z.infer<typeof alertRuleSchema>;
export type AlertRulePatch = {
  name?: string;
  description?: string;
  category?: string;
  metric?: string;
  operator?: string;
  threshold_value?: number;
  threshold_bps?: number | null;
  evaluation_window?: string;
  min_sample_size?: number;
  severity?: string;
  cooldown_minutes?: number;
  enabled?: boolean;
  config?: Record<string, unknown>;
};
export type AlertEvidence = z.infer<typeof alertEvidenceSchema>;
export type AlertTimelineEntry = z.infer<typeof alertTimelineSchema>;
export type AlertAssistantContext = z.infer<typeof alertAssistantContextSchema>;
export type AlertNotification = z.infer<typeof alertNotificationSchema>;
export type AnomalyRecord = z.infer<typeof anomalySchema>;
export type AnomalyPage = z.infer<typeof anomalyPageSchema>;
export type AnomalySummary = z.infer<typeof anomalySummarySchema>;
export type AlertModelStatus = z.infer<typeof modelStatusSchema>;
export type AlertModelMetrics = z.infer<typeof modelMetricsSchema>;
export type DetectionExecution = z.infer<typeof detectionExecutionSchema>;
export type RulePreview = z.infer<typeof rulePreviewSchema>;
export type RuleVersion = z.infer<typeof ruleVersionSchema>;

export type AlertQueryParams = {
  page?: number;
  pageSize?: number;
  search?: string;
  category?: string;
  severity?: string;
  status?: string;
  detectionMethod?: string;
  startDate?: string;
  endDate?: string;
  minAmountPaise?: number;
  maxAmountPaise?: number;
  sortBy?: string;
  sortOrder?: "asc" | "desc";
};

export type AnomalyQueryParams = {
  page?: number;
  pageSize?: number;
  detectionKind?: string;
  category?: string;
  severity?: string;
  startDate?: string;
  endDate?: string;
  sortBy?: string;
  sortOrder?: "asc" | "desc";
};

export type AlertLifecyclePayload = {
  note?: string;
  actor: string;
};

export type DetectionRequest = {
  trigger_type: "manual" | "scheduled" | "event" | "test";
  rule_keys?: string[];
  include_ml?: boolean;
  limit_records?: number;
};

function querySuffix(params: Record<string, string | number | undefined | null>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "" || value === "all") continue;
    search.set(key, String(value));
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

export function alertQuerySuffix(params: AlertQueryParams = {}): string {
  return querySuffix({
    page: params.page,
    page_size: params.pageSize,
    search: params.search,
    category: params.category,
    severity: params.severity,
    status: params.status,
    detection_method: params.detectionMethod,
    start_date: params.startDate,
    end_date: params.endDate,
    min_amount_paise: params.minAmountPaise,
    max_amount_paise: params.maxAmountPaise,
    sort_by: params.sortBy,
    sort_order: params.sortOrder,
  });
}

export function anomalyQuerySuffix(params: AnomalyQueryParams = {}): string {
  return querySuffix({
    page: params.page,
    page_size: params.pageSize,
    detection_kind: params.detectionKind,
    category: params.category,
    severity: params.severity,
    start_date: params.startDate,
    end_date: params.endDate,
    sort_by: params.sortBy,
    sort_order: params.sortOrder,
  });
}

export function getAlertSummary(): Promise<AlertSummary> {
  return requestJson("/api/v1/alerts/summary", alertSummarySchema);
}

export function getAlertsPage(params: AlertQueryParams = {}): Promise<AlertPage> {
  return requestJson(`/api/v1/alerts${alertQuerySuffix(params)}`, alertPageSchema);
}

export function getAlertTrends(granularity: "day" | "week" | "month" = "day"): Promise<AlertTrend> {
  return requestJson(`/api/v1/alerts/trends?granularity=${granularity}`, alertTrendSchema);
}

export function getAlertCategories(): Promise<AlertCategoryCount[]> {
  return requestJson("/api/v1/alerts/categories", alertCategoriesSchema).then((value) => value.items);
}

export function getAlertSeverities(): Promise<AlertSeverityCount[]> {
  return requestJson("/api/v1/alerts/severity", alertSeveritiesSchema).then((value) => value.items);
}

export function listAlertRules(): Promise<AlertRule[]> {
  return requestJson("/api/v1/alerts/rules", z.array(alertRuleSchema));
}

export function getAlertRule(ruleId: string): Promise<AlertRule> {
  return requestJson(`/api/v1/alerts/rules/${encodeURIComponent(ruleId)}`, alertRuleSchema);
}

export function patchAlertRule(ruleId: string, patch: AlertRulePatch): Promise<AlertRule> {
  return requestJson(`/api/v1/alerts/rules/${encodeURIComponent(ruleId)}`, alertRuleSchema, {
    method: "PATCH",
    body: patch,
  });
}

export function testAlertRule(ruleId: string): Promise<RulePreview> {
  return requestJson(`/api/v1/alerts/rules/${encodeURIComponent(ruleId)}/test`, rulePreviewSchema, {
    method: "POST",
  });
}

export function restoreAlertRule(ruleId: string): Promise<AlertRule> {
  return requestJson(`/api/v1/alerts/rules/${encodeURIComponent(ruleId)}/restore`, alertRuleSchema, {
    method: "POST",
  });
}

export function listAlertRuleVersions(ruleId: string): Promise<RuleVersion[]> {
  return requestJson(`/api/v1/alerts/rules/${encodeURIComponent(ruleId)}/versions`, z.array(ruleVersionSchema));
}

export function getAlertDetail(alertId: string): Promise<AlertRecord> {
  return requestJson(`/api/v1/alerts/${encodeURIComponent(alertId)}`, alertSchema);
}

export function getAlertEvidence(alertId: string): Promise<AlertEvidence[]> {
  return requestJson(`/api/v1/alerts/${encodeURIComponent(alertId)}/evidence`, z.array(alertEvidenceSchema));
}

export function getAlertTimeline(alertId: string): Promise<AlertTimelineEntry[]> {
  return requestJson(`/api/v1/alerts/${encodeURIComponent(alertId)}/timeline`, z.array(alertTimelineSchema));
}

export function getAlertAssistantContext(alertId: string): Promise<AlertAssistantContext> {
  return requestJson(
    `/api/v1/alerts/${encodeURIComponent(alertId)}/assistant-context`,
    alertAssistantContextSchema,
  );
}

function alertAction(alertId: string, action: string, payload: AlertLifecyclePayload): Promise<AlertRecord> {
  return requestJson(`/api/v1/alerts/${encodeURIComponent(alertId)}/${action}`, alertSchema, {
    method: "POST",
    body: payload,
  });
}

export function acknowledgeAlert(alertId: string, payload: AlertLifecyclePayload): Promise<AlertRecord> {
  return alertAction(alertId, "acknowledge", payload);
}

export function reviewAlert(alertId: string, payload: AlertLifecyclePayload): Promise<AlertRecord> {
  return alertAction(alertId, "review", payload);
}

export function resolveAlert(alertId: string, payload: AlertLifecyclePayload): Promise<AlertRecord> {
  return alertAction(alertId, "resolve", payload);
}

export function dismissAlert(alertId: string, payload: AlertLifecyclePayload): Promise<AlertRecord> {
  return alertAction(alertId, "dismiss", payload);
}

export function reopenAlert(alertId: string, payload: AlertLifecyclePayload): Promise<AlertRecord> {
  return alertAction(alertId, "reopen", payload);
}

export function addAlertNote(alertId: string, note: string, actor: string): Promise<AlertRecord> {
  return alertAction(alertId, "notes", { note, actor });
}

export function listAlertNotifications(): Promise<AlertNotification[]> {
  return requestJson("/api/v1/alerts/notifications", z.array(alertNotificationSchema));
}

export function markAlertNotificationRead(alertId: string): Promise<z.infer<typeof notificationReadSchema>> {
  return requestJson(
    `/api/v1/alerts/notifications/${encodeURIComponent(alertId)}/read`,
    notificationReadSchema,
    { method: "POST" },
  );
}

export function markAllAlertNotificationsRead() {
  return requestJson("/api/v1/alerts/notifications/read-all", notificationReadAllSchema, {
    method: "POST",
  });
}

export function alertExportPath(params: AlertQueryParams = {}): string {
  const filters = { ...params };
  delete filters.page;
  delete filters.pageSize;
  return `/api/v1/alerts/export${alertQuerySuffix(filters)}`;
}

export function alertExportUrl(params: AlertQueryParams = {}): string {
  return `${API_BASE_URL}${alertExportPath(params)}`;
}

export function getAnomalies(params: AnomalyQueryParams = {}): Promise<AnomalyPage> {
  return requestJson(`/api/v1/anomalies${anomalyQuerySuffix(params)}`, anomalyPageSchema);
}

export function getAnomalySummary(): Promise<AnomalySummary> {
  return requestJson("/api/v1/anomalies/summary", anomalySummarySchema);
}

export function getAlertModelStatus(): Promise<AlertModelStatus> {
  return requestJson("/api/v1/anomalies/model/status", modelStatusSchema);
}

export function getAlertModelMetrics(): Promise<AlertModelMetrics> {
  return requestJson("/api/v1/anomalies/model/metrics", modelMetricsSchema);
}

export function runAnomalyDetection(payload: DetectionRequest): Promise<DetectionExecution> {
  return requestJson("/api/v1/anomalies/detect", detectionExecutionSchema, { method: "POST", body: payload });
}

export function trainAlertModel(limitRecords = 5000): Promise<AlertModelStatus> {
  return requestJson("/api/v1/anomalies/model/train", modelStatusSchema, {
    method: "POST",
    body: { limit_records: limitRecords },
  });
}
