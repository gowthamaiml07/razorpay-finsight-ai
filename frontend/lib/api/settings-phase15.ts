import { z } from "zod";
import { API_BASE_URL, ApiError, requestJson } from "@/lib/api/client";

export const settingsCategorySchema = z.looseObject({});
export const genericRecordSchema = z.record(z.string(), z.unknown());

export const simulationConfigSchema = z.looseObject({
  speed: z.union([z.literal(1), z.literal(2), z.literal(5)]),
  min_amount_paise: z.number().int(),
  max_amount_paise: z.number().int(),
  payment_success_bps: z.number().int(),
  payment_failure_bps: z.number().int(),
  payment_pending_bps: z.number().int(),
  payment_methods: z.array(z.looseObject({ method: z.string(), target_bps: z.number().int() })),
  observed_payment_methods: z
    .array(
      z.looseObject({
        method: z.string(),
        count: z.number().int(),
        observed_bps: z.number().int(),
        difference_bps: z.number().int(),
      }),
    )
    .default([]),
  settlement_batch_size: z.number().int(),
  settlement_delay_seconds: z.number().int(),
  settlement_discrepancy_bps: z.number().int(),
  refund_probability_bps: z.number().int(),
  full_refund_bps: z.number().int(),
  partial_refund_min_bps: z.number().int(),
  partial_refund_max_bps: z.number().int(),
  refund_failure_bps: z.number().int(),
  invoice_probability_bps: z.number().int(),
  invoice_due_days: z.number().int(),
  invoice_paid_bps: z.number().int(),
  invoice_overdue_bps: z.number().int(),
  tax_rates_bps: z.array(z.number().int()),
  max_queued_operations: z.number().int(),
  updated_at: z.string(),
  version: z.number().int(),
  data_mode: z.literal("synthetic"),
  synthetic_data_notice: z.string(),
});
export type SimulationConfig = z.infer<typeof simulationConfigSchema>;

export const simulationSpeedSchema = z.union([z.literal(1), z.literal(2), z.literal(5)]);
export type SimulationSpeed = z.infer<typeof simulationSpeedSchema>;

export const simulationStatusSchema = z.looseObject({
  status: z.string(),
  speed: simulationSpeedSchema,
  event_interval_ms: z.number().int(),
  total_events_generated: z.number().int(),
  last_event_at: z.string().nullable(),
  active_run_id: z.string().nullable(),
  worker_id: z.string().nullable(),
  queued_operations: z.number().int(),
  generated_transactions: z.number().int(),
  generated_operations: z.number().int(),
  failed_operations: z.number().int(),
  circuit_breaker_state: z.enum(["closed", "open", "half_open"]),
  last_error_message: z.string().nullable(),
  started_at: z.string().nullable(),
  paused_at: z.string().nullable(),
  stopped_at: z.string().nullable(),
  recovery_status: z.enum(["healthy", "recovering", "cooldown"]),
  generated_refunds: z.number().int(),
  generated_settlements: z.number().int(),
  generated_invoices: z.number().int(),
  generated_alerts: z.number().int(),
  synthetic_data_notice: z.string(),
});
export type Phase15SimulationStatus = z.infer<typeof simulationStatusSchema>;

export const simulationMetricsSchema = z.looseObject({
  status: z.string(),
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
  db_pool: z.looseObject({ size: z.number().int(), checked_in: z.number().int(), checked_out: z.number().int(), overflow: z.number().int() }),
  circuit_breaker_state: z.enum(["closed", "open", "half_open"]),
  max_transactions: z.number().int(),
  failure_count: z.number().int(),
  recovery_status: z.enum(["healthy", "recovering", "cooldown"]),
  generated_refunds: z.number().int(),
  generated_settlements: z.number().int(),
  generated_invoices: z.number().int(),
  generated_alerts: z.number().int(),
  synthetic_data_notice: z.string(),
});

export const liveMonitorSchema = z.looseObject({
  status: simulationStatusSchema,
  metrics: simulationMetricsSchema,
  config: z.looseObject({
    version: z.number().int(),
    speed: simulationSpeedSchema,
    updated_at: z.string(),
    data_mode: z.literal("synthetic"),
  }),
  recent_events: z.array(
    z.looseObject({
      event_id: z.string(),
      event_type: z.string(),
      entity_id: z.string(),
      occurred_at: z.string(),
      sequence_number: z.number().int(),
      simulation_run_id: z.string().nullable(),
    }),
  ),
  synthetic_data_notice: z.string(),
});
export type LiveMonitor = z.infer<typeof liveMonitorSchema>;

export const simulationSessionSchema = z.looseObject({
  id: z.string(),
  status: z.string(),
  speed_multiplier: z.number().int(),
  started_at: z.string(),
  stopped_at: z.string().nullable(),
  generated_transactions: z.number().int(),
  generated_operations: z.number().int(),
  generated_events: z.number().int(),
  failed_operations: z.number().int(),
  generated_refunds: z.number().int(),
  generated_settlements: z.number().int(),
  generated_invoices: z.number().int(),
  generated_alerts: z.number().int(),
  phase15_metrics_tracked: z.boolean(),
  legacy_metrics: z.boolean(),
  stop_reason: z.string().nullable(),
  last_error_message: z.string().nullable(),
  synthetic_data_notice: z.string(),
});
export type SimulationSession = z.infer<typeof simulationSessionSchema>;

export const simulationSessionsSchema = z.looseObject({
  items: z.array(simulationSessionSchema),
  total: z.number().int(),
  page: z.number().int(),
  page_size: z.number().int(),
  total_pages: z.number().int(),
  synthetic_data_notice: z.string(),
});
export type SimulationSessions = z.infer<typeof simulationSessionsSchema>;

export type SimulationSessionFilters = {
  page?: number;
  page_size?: number;
  status?: string;
  start_date?: string;
  end_date?: string;
  speed?: SimulationSpeed | number;
  requested_by?: string;
};

export type SimulationSessionExportFilters = Omit<SimulationSessionFilters, "page" | "page_size"> & {
  limit?: number;
};

export type SimulationSessionsCsvExport = {
  csv: string;
  filename: string;
  contentType: string;
};

export const scenarioDefinitionSchema = z.looseObject({
  id: z.string(),
  name: z.string(),
  description: z.string(),
  category: z.string(),
  default_max_operations: z.number().int(),
  default_speed: simulationSpeedSchema,
  config_patch: genericRecordSchema,
  supported_effects: z.array(z.string()),
  expected_behavior: z.string(),
  estimated_operations: z.number().int(),
  limitations: z.array(z.string()),
  confirmation_required: z.boolean(),
  anomaly_required: z.boolean(),
  synthetic_data_notice: z.string(),
});
export type ScenarioDefinition = z.infer<typeof scenarioDefinitionSchema>;

export const scenarioDefinitionsSchema = z.looseObject({
  items: z.array(scenarioDefinitionSchema),
  total: z.number().int(),
  synthetic_data_notice: z.string(),
});

const scenarioStatusSchema = z.enum(["pending", "running", "completed", "failed", "cancelled"]);

export const scenarioQueuedSchema = z.looseObject({
  id: z.string(),
  scenario_type: z.string(),
  status: scenarioStatusSchema,
  speed: z.number().int(),
  requested_operations: z.number().int(),
  expected_version: z.number().int(),
  config_version: z.number().int(),
  synthetic_data_notice: z.string(),
});
export type ScenarioQueued = z.infer<typeof scenarioQueuedSchema>;

export const scenarioExecutionSchema = z.looseObject({
  id: z.string(),
  scenario_type: z.string(),
  status: scenarioStatusSchema,
  requested_by: z.string(),
  requested_operations: z.number().int(),
  speed: z.number().int(),
  started_at: z.string().nullable(),
  ended_at: z.string().nullable(),
  configuration_snapshot: genericRecordSchema,
  previous_configuration_snapshot: genericRecordSchema,
  result: genericRecordSchema,
  failure_message: z.string().nullable(),
  generated_record_refs: z.array(genericRecordSchema),
  simulation_run_id: z.string().nullable(),
  confirmation_accepted: z.boolean(),
  created_at: z.string(),
  updated_at: z.string(),
  synthetic_data_notice: z.string(),
});
export type ScenarioExecution = z.infer<typeof scenarioExecutionSchema>;

export const scenarioExecutionsSchema = z.looseObject({
  items: z.array(scenarioExecutionSchema),
  total: z.number().int(),
  page: z.number().int(),
  page_size: z.number().int(),
  total_pages: z.number().int(),
  synthetic_data_notice: z.string(),
});

export const settingsActivitySchema = z.looseObject({
  items: z.array(
    z.looseObject({
      id: z.string(),
      merchant_id: z.string(),
      category: z.string(),
      field: z.string(),
      previous_value: z.unknown(),
      new_value: z.unknown(),
      actor: z.string(),
      source: z.string(),
      configuration_version: z.number().int(),
      created_at: z.string(),
    }),
  ),
  total: z.number().int(),
  page: z.number().int(),
  page_size: z.number().int(),
  total_pages: z.number().int(),
});
export type SettingsActivity = z.infer<typeof settingsActivitySchema>;

export const systemHealthSchema = z.looseObject({
  status: z.string(),
  checks: z.record(z.string(), z.looseObject({ status: z.string(), latency_ms: z.number().nullable().optional() })),
  liveness: z.boolean(),
  readiness: z.boolean(),
  version: z.string(),
  last_checked_at: z.string(),
  synthetic_data_notice: z.string(),
});

export const dataSummarySchema = z.looseObject({
  counts: z.record(z.string(), z.number().int()),
  earliest_financial_record_at: z.string().nullable(),
  latest_financial_record_at: z.string().nullable(),
  dataset_mode: z.literal("synthetic"),
  validator_result: z.looseObject({ available: z.boolean() }),
  synthetic_data_notice: z.string(),
});

export const diagnosticsSchema = z.looseObject({
  database: z.looseObject({ status: z.string(), probe_latency_ms: z.number() }),
  sse: z.looseObject({
    status: z.string(),
    events_published_total: z.number().int(),
    pending_publications: z.number().int(),
    total_published: z.number().int(),
  }),
  simulation: z.looseObject({
    status: z.string(),
    queued_operations: z.number().int(),
    failed_operations: z.number().int(),
    circuit_breaker_state: z.string(),
  }),
  report_queue_count: z.number().int(),
  anomaly_execution_available: z.boolean(),
  anomaly_execution_duration_ms: z.number().nullable(),
  db_pool: z.looseObject({ size: z.number().int(), checked_in: z.number().int(), checked_out: z.number().int(), overflow: z.number().int() }),
  recent_request_errors: z.looseObject({ available: z.boolean() }),
  synthetic_data_notice: z.string(),
});

export const modelManagementSchema = z.looseObject({
  status: z.looseObject({
    trained: z.boolean(),
    algorithm: z.string().optional(),
    model_version: z.string().optional(),
    execution_backend: z.string().optional(),
  }),
  metrics: z.looseObject({}),
  history: z.array(
    z.looseObject({
      id: z.string(),
      model_version: z.string(),
      algorithm: z.string(),
      feature_count: z.number().int(),
      training_samples: z.number().int(),
      evaluation_samples: z.number().int(),
      training_duration_ms: z.number().int(),
      inference_latency_ms: z.number(),
      threshold: z.number(),
      artifact_path: z.string(),
      is_active: z.boolean(),
      created_at: z.string(),
    }),
  ),
  training_job: z.looseObject({ in_progress: z.boolean() }),
  synthetic_data_notice: z.string(),
});
export type ModelManagement = z.infer<typeof modelManagementSchema>;

const paymentMethodPatchSchema = z.strictObject({ method: z.string(), target_bps: z.number().int().min(0).max(10_000) });

export const simulationConfigPatchSchema = z.strictObject({
  expected_version: z.number().int().min(1).optional(),
  speed: simulationSpeedSchema.optional(),
  min_amount_paise: z.number().int().min(100).max(10_000_000).optional(),
  max_amount_paise: z.number().int().min(100).max(10_000_000).optional(),
  payment_success_bps: z.number().int().min(0).max(10_000).optional(),
  payment_failure_bps: z.number().int().min(0).max(10_000).optional(),
  payment_pending_bps: z.number().int().min(0).max(10_000).optional(),
  payment_methods: z.array(paymentMethodPatchSchema).optional(),
  settlement_batch_size: z.number().int().min(1).max(20).optional(),
  settlement_delay_seconds: z.number().int().min(0).max(60).optional(),
  settlement_discrepancy_bps: z.number().int().min(0).max(5_000).optional(),
  refund_probability_bps: z.number().int().min(0).max(10_000).optional(),
  full_refund_bps: z.number().int().min(0).max(10_000).optional(),
  partial_refund_min_bps: z.number().int().min(0).max(10_000).optional(),
  partial_refund_max_bps: z.number().int().min(0).max(10_000).optional(),
  refund_failure_bps: z.number().int().min(0).max(10_000).optional(),
  invoice_probability_bps: z.number().int().min(0).max(10_000).optional(),
  invoice_due_days: z.number().int().min(1).max(90).optional(),
  invoice_paid_bps: z.number().int().min(0).max(10_000).optional(),
  invoice_overdue_bps: z.number().int().min(0).max(10_000).optional(),
  tax_rates_bps: z.array(z.number().int().min(0).max(5_000)).min(1).max(8).optional(),
  max_queued_operations: z.number().int().min(20).max(2_000).optional(),
});
export type SimulationConfigPatch = z.infer<typeof simulationConfigPatchSchema>;

export const scenarioRunSchema = z.strictObject({
  scenario_type: z.enum([
    "normal_business",
    "high_volume",
    "payment_failure_spike",
    "increased_refunds",
    "settlement_delay",
    "settlement_discrepancy",
    "overdue_invoices",
    "unusual_amounts",
    "fee_variance",
    "tax_data_quality_review",
    "mixed_anomalies",
  ]),
  duration_seconds: z.number().int().min(10).max(300).optional(),
  max_operations: z.number().int().min(1).max(1_000).optional(),
  speed: simulationSpeedSchema.optional(),
  confirm: z.boolean().optional(),
  expected_version: z.number().int().min(1).optional(),
});
export type ScenarioRun = z.infer<typeof scenarioRunSchema>;

export const restoreDefaultsSchema = z.strictObject({
  categories: z.array(z.enum(["general", "appearance", "financial", "notifications", "reports", "anomaly-detection"])).min(1),
  confirm: z.literal(true),
});

export const confirmSchema = z.strictObject({ confirm: z.literal(true) });

export const modelTrainSchema = z.strictObject({
  limit_records: z.number().int().min(100).max(50_000).default(5_000),
  confirm: z.literal(true),
});

function querySuffix(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== "") search.set(key, String(value));
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

export function getSettingsAggregate(): Promise<Record<string, unknown>> {
  return requestJson("/api/v1/settings", settingsCategorySchema);
}

export function getSettingsCategory(category: string): Promise<Record<string, unknown>> {
  return requestJson(`/api/v1/settings/${encodeURIComponent(category)}`, settingsCategorySchema);
}

export function patchSettingsCategory(category: string, body: Record<string, unknown>): Promise<Record<string, unknown>> {
  return requestJson(`/api/v1/settings/${encodeURIComponent(category)}`, settingsCategorySchema, { method: "PATCH", body });
}

export function restoreSettingsDefaults(categories: string[]): Promise<Record<string, unknown>> {
  return requestJson("/api/v1/settings/restore-defaults", settingsCategorySchema, {
    method: "POST",
    body: restoreDefaultsSchema.parse({ categories, confirm: true }),
  });
}

export function getSettingsExport(categories?: string[]): Promise<Record<string, unknown>> {
  return requestJson(`/api/v1/settings/export${querySuffix(categories ? { categories: categories.join(",") } : {})}`, settingsCategorySchema);
}

export function exportSettings(categories?: string[]): Promise<Record<string, unknown>> {
  return requestJson("/api/v1/settings/export", settingsCategorySchema, {
    method: "POST",
    body: categories ? { categories } : {},
  });
}

export function getSettingsActivity(params: {
  page?: number;
  page_size?: number;
  category?: string;
  start_date?: string;
  end_date?: string;
}): Promise<SettingsActivity> {
  return requestJson(`/api/v1/settings/activity${querySuffix(params)}`, settingsActivitySchema);
}

export function getSettingsActivityDetail(changeId: string): Promise<Record<string, unknown>> {
  return requestJson(`/api/v1/settings/activity/${encodeURIComponent(changeId)}`, settingsCategorySchema);
}

export function getSettingsSystemHealth(): Promise<z.infer<typeof systemHealthSchema>> {
  return requestJson("/api/v1/settings/system-health", systemHealthSchema);
}

export function getSettingsDataSummary(): Promise<z.infer<typeof dataSummarySchema>> {
  return requestJson("/api/v1/settings/data-summary", dataSummarySchema);
}

export function getSettingsDiagnostics(): Promise<z.infer<typeof diagnosticsSchema>> {
  return requestJson("/api/v1/settings/diagnostics", diagnosticsSchema);
}

export function getModelManagement(): Promise<ModelManagement> {
  return requestJson("/api/v1/settings/model-management", modelManagementSchema);
}

export function trainAnomalyModel(limitRecords = 5_000): Promise<Record<string, unknown>> {
  return requestJson("/api/v1/settings/model-management/train", settingsCategorySchema, {
    method: "POST",
    body: modelTrainSchema.parse({ limit_records: limitRecords, confirm: true }),
  });
}

export function activateModelVersion(metadataId: string): Promise<Record<string, unknown>> {
  return requestJson(`/api/v1/settings/model-management/${encodeURIComponent(metadataId)}/activate`, settingsCategorySchema, {
    method: "POST",
    body: confirmSchema.parse({ confirm: true }),
  });
}

export function restoreModelVersion(metadataId: string): Promise<Record<string, unknown>> {
  return requestJson(`/api/v1/settings/model-management/${encodeURIComponent(metadataId)}/restore`, settingsCategorySchema, {
    method: "POST",
    body: confirmSchema.parse({ confirm: true }),
  });
}

export function getSimulationConfig(): Promise<SimulationConfig> {
  return requestJson("/api/v1/simulation/config", simulationConfigSchema);
}

export function patchSimulationConfig(patch: SimulationConfigPatch): Promise<SimulationConfig> {
  return requestJson("/api/v1/simulation/config", simulationConfigSchema, {
    method: "PATCH",
    body: simulationConfigPatchSchema.parse(patch),
  });
}

export function restoreSimulationConfig(): Promise<Record<string, unknown>> {
  return requestJson("/api/v1/simulation/config/restore", settingsCategorySchema, {
    method: "POST",
    body: confirmSchema.parse({ confirm: true }),
  });
}

export function getSimulationStatus(): Promise<Phase15SimulationStatus> {
  return requestJson("/api/v1/simulation/status", simulationStatusSchema);
}

export function startSimulation(speed: SimulationSpeed, maxTransactions?: number): Promise<Phase15SimulationStatus> {
  return requestJson("/api/v1/simulation/start", simulationStatusSchema, {
    method: "POST",
    body: { speed, ...(maxTransactions === undefined ? {} : { max_transactions: maxTransactions }) },
  });
}

export function pauseSimulation(): Promise<Phase15SimulationStatus> {
  return requestJson("/api/v1/simulation/pause", simulationStatusSchema, { method: "POST" });
}

export function resumeSimulation(): Promise<Phase15SimulationStatus> {
  return requestJson("/api/v1/simulation/resume", simulationStatusSchema, { method: "POST" });
}

export function stopSimulation(): Promise<Phase15SimulationStatus> {
  return requestJson("/api/v1/simulation/stop", simulationStatusSchema, { method: "POST" });
}

export function resetCircuitBreaker(): Promise<Phase15SimulationStatus> {
  return requestJson("/api/v1/simulation/circuit-breaker/reset", simulationStatusSchema, {
    method: "POST",
    body: confirmSchema.parse({ confirm: true }),
  });
}

export function getLiveMonitor(): Promise<LiveMonitor> {
  return requestJson("/api/v1/simulation/live-monitor", liveMonitorSchema);
}

export function getSimulationSessions(params: SimulationSessionFilters = {}): Promise<SimulationSessions> {
  return requestJson(
    `/api/v1/simulation/sessions${querySuffix({
      page: params.page,
      page_size: params.page_size,
      status: params.status && params.status !== "all" ? params.status : undefined,
      start_date: params.start_date,
      end_date: params.end_date,
      speed: params.speed,
      requested_by: params.requested_by,
    })}`,
    simulationSessionsSchema,
  );
}

export function getSimulationSession(runId: string): Promise<SimulationSession> {
  return requestJson(`/api/v1/simulation/sessions/${encodeURIComponent(runId)}`, simulationSessionSchema);
}

export async function exportSimulationSessions(filters: SimulationSessionExportFilters = {}): Promise<SimulationSessionsCsvExport> {
  const path = `/api/v1/simulation/sessions/export${querySuffix({
    status: filters.status && filters.status !== "all" ? filters.status : undefined,
    start_date: filters.start_date,
    end_date: filters.end_date,
    speed: filters.speed,
    requested_by: filters.requested_by,
    limit: filters.limit,
  })}`;
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method: "GET",
      cache: "no-store",
      headers: { Accept: "text/csv" },
    });
  } catch {
    throw new ApiError("Backend is unreachable. Check that the FastAPI service is running.", 0, path);
  }

  if (!response.ok) {
    const detail = (await response.text()).trim();
    throw new ApiError(detail || `Backend request failed with status ${response.status}.`, response.status, path);
  }

  const csv = await response.text();
  const disposition = response.headers.get("content-disposition") ?? "";
  const filename = /filename="?([^";]+)"?/i.exec(disposition)?.[1] ?? "phase15-simulation-sessions.csv";
  const contentType = response.headers.get("content-type") ?? "text/csv; charset=utf-8";
  return { csv, filename, contentType };
}

export function getScenarioDefinitions(): Promise<z.infer<typeof scenarioDefinitionsSchema>> {
  return requestJson("/api/v1/simulation/scenarios", scenarioDefinitionsSchema);
}

export function queueScenario(payload: ScenarioRun): Promise<ScenarioQueued> {
  return requestJson("/api/v1/simulation/scenarios", scenarioQueuedSchema, {
    method: "POST",
    body: scenarioRunSchema.parse(payload),
  });
}

export function listScenarioExecutions(params: { page?: number; page_size?: number; status?: string } = {}): Promise<z.infer<typeof scenarioExecutionsSchema>> {
  return requestJson(`/api/v1/simulation/scenarios/executions${querySuffix(params)}`, scenarioExecutionsSchema);
}

export function getScenarioExecution(executionId: string): Promise<ScenarioExecution> {
  return requestJson(`/api/v1/simulation/scenarios/${encodeURIComponent(executionId)}`, scenarioExecutionSchema);
}

export function cancelScenarioExecution(executionId: string): Promise<Record<string, unknown>> {
  return requestJson(`/api/v1/simulation/scenarios/${encodeURIComponent(executionId)}/cancel`, settingsCategorySchema, { method: "POST" });
}

export function triggerSimulationAnomaly(scenario: "settlement_discrepancy" | "refund_spike" | "fee_variance" = "settlement_discrepancy"): Promise<Record<string, unknown>> {
  return requestJson("/api/v1/simulation/anomaly/trigger", settingsCategorySchema, { method: "POST", body: { scenario } });
}

export function getSimulationMetrics(): Promise<z.infer<typeof simulationMetricsSchema>> {
  return requestJson("/api/v1/simulation/metrics", simulationMetricsSchema);
}
