import { z } from "zod";

import { API_BASE_URL, requestJson } from "@/lib/api/client";

const jsonSchema = <T>() => z.any() as z.ZodType<T>;

export type ReportFormat = "csv" | "xlsx" | "pdf";
export type ReportLifecycle = "queued" | "processing" | "completed" | "failed" | "cancelled";

export type ReportTemplate = {
  id: string;
  name: string;
  description: string;
  category: string;
  data_source: string;
  date_bases: string[];
  supported_filters: string[];
  available_columns: { key: string; label: string }[];
  supported_groupings: string[];
  export_formats: ReportFormat[];
  calculation_definitions: string[];
  known_limitations: string[];
  calculation_version: string;
  synthetic_data_notice: string;
};

export type ReportConfig = {
  template_id: string;
  name?: string | null;
  description?: string | null;
  range_key?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  financial_year?: string | null;
  quarter?: "Q1" | "Q2" | "Q3" | "Q4" | null;
  date_basis: string;
  filters: Record<string, string | number | boolean | null>;
  columns: string[];
  grouping: string;
  export_format: ReportFormat;
  include_comparison: boolean;
  idempotency_key?: string | null;
};

export type ReportPeriod = Record<string, string>;

export type ReportPreview = {
  title: string;
  template_id: string;
  template_name: string;
  period: ReportPeriod;
  date_basis: string;
  merchant: Record<string, string>;
  generated_at: string;
  live_preview: boolean;
  summary: Record<string, unknown>;
  comparison: { metrics: Record<string, unknown>[]; basis: string } | null;
  charts: Record<string, unknown>[];
  insights: Record<string, unknown>[];
  columns: { key: string; label: string }[];
  filters: Record<string, unknown>;
  rows: Record<string, unknown>[];
  total_records: number;
  page: number;
  page_size: number;
  grouping: string;
  calculation_definitions: string[];
  limitations: string[];
  evidence_coverage: Record<string, number>;
  synthetic_data_notice: string;
};

export type GeneratedReport = {
  id: string;
  merchant_id: string;
  configuration_id: string | null;
  schedule_id: string | null;
  idempotency_key: string;
  name: string;
  template_id: string;
  report_status: ReportLifecycle;
  export_format: ReportFormat;
  config: Record<string, unknown>;
  period_start: string;
  period_end: string;
  period_label: string;
  date_basis: string;
  currency: string;
  calculation_version: string;
  source_cutoff: string | null;
  generated_at: string | null;
  record_count: number;
  totals: Record<string, unknown>;
  file_name: string | null;
  file_size: number | null;
  checksum: string | null;
  error_message: string | null;
  retry_of: string | null;
  created_at: string;
  updated_at: string;
  has_download: boolean;
};

export type ReportPage<T> = {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
};

export type ReportSummary = {
  total_reports: number;
  reports_this_month: number;
  completed_reports: number;
  pending_reports: number;
  failed_reports: number;
  templates_available: number;
  saved_configurations: number;
  scheduled_reports: number;
  total_export_bytes: number;
  most_recent_report: GeneratedReport | null;
  generated_at: string;
  data_source: string;
  synthetic_data_notice: string;
};

export type ReportConfiguration = {
  id: string;
  merchant_id: string;
  name: string;
  description: string;
  template_id: string;
  config: Record<string, unknown>;
  relative_period: boolean;
  created_at: string;
  updated_at: string;
};

export type ReportSchedule = {
  id: string;
  merchant_id: string;
  configuration_id: string;
  name: string;
  frequency: "daily" | "weekly" | "monthly" | "quarterly";
  time_ist: string;
  next_run_at: string;
  last_run_at: string | null;
  enabled: boolean;
  last_result: string | null;
  created_at: string;
  updated_at: string;
};

export type ReportScheduleRun = {
  id: string;
  schedule_id: string;
  occurrence_key: string;
  report_id: string | null;
  run_status: string;
  started_at: string;
  finished_at: string | null;
  error_message: string | null;
};

export type ReportEvidenceItem = {
  id: string;
  report_id: string;
  source_type: string;
  source_id: string;
  recorded_value_paise: number | null;
  calculation_definition: string;
  date_cohort: string;
  source_resource: string;
  recorded_at: string | null;
};

export type ReportAuditEvent = {
  event_type: string;
  message: string;
  created_at: string;
};

export type ReportAssistantContext = {
  report_id: string;
  template_id: string;
  period: ReportPeriod;
  suggested_questions: string[];
  context: Record<string, unknown>;
  ai_status: string;
  synthetic_data_notice: string;
};

export type ReportHistoryParams = {
  page?: number;
  pageSize?: number;
  search?: string;
  templateId?: string;
  status?: string;
  format?: ReportFormat;
  startDate?: string;
  endDate?: string;
  sortBy?: string;
  sortOrder?: "asc" | "desc";
};

export type ReportRecordParams = {
  page?: number;
  pageSize?: number;
  search?: string;
};

export type GenerateReportRequest = {
  config: ReportConfig;
  configuration_id?: string | null;
  idempotency_key?: string | null;
};

export type ReportConfigurationInput = {
  name: string;
  description: string;
  config: ReportConfig;
};

export type ReportScheduleInput = {
  configuration_id: string;
  name: string;
  frequency: ReportSchedule["frequency"];
  time_ist: string;
  enabled: boolean;
};

function pathWithParams(path: string, params: Record<string, string | number | boolean | null | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "" || value === "all") continue;
    search.set(key, String(value));
  }
  const query = search.toString();
  return query ? `${path}?${query}` : path;
}

export function listReportTemplates(): Promise<ReportTemplate[]> {
  return requestJson("/api/v1/reports/templates", jsonSchema<ReportTemplate[]>());
}

export function getReportSummary(): Promise<ReportSummary> {
  return requestJson("/api/v1/reports/summary", jsonSchema<ReportSummary>());
}

export function getReportHistory(params: ReportHistoryParams = {}): Promise<ReportPage<GeneratedReport>> {
  return requestJson(
    pathWithParams("/api/v1/reports/history", {
      page: params.page,
      page_size: params.pageSize,
      search: params.search,
      template_id: params.templateId,
      report_status: params.status,
      export_format: params.format,
      start_date: params.startDate,
      end_date: params.endDate,
      sort_by: params.sortBy,
      sort_order: params.sortOrder,
    }),
    jsonSchema<ReportPage<GeneratedReport>>(),
  );
}

export function previewReport(config: ReportConfig, page = 1, pageSize = 25): Promise<ReportPreview> {
  return requestJson("/api/v1/reports/preview", jsonSchema<ReportPreview>(), {
    method: "POST",
    body: { config, page, page_size: pageSize },
  });
}

export function generateReport(body: GenerateReportRequest): Promise<GeneratedReport> {
  return requestJson("/api/v1/reports/generate", jsonSchema<GeneratedReport>(), {
    method: "POST",
    body,
  });
}

export function getGeneratedReport(reportId: string): Promise<GeneratedReport> {
  return requestJson(`/api/v1/reports/${encodeURIComponent(reportId)}`, jsonSchema<GeneratedReport>());
}

export function getReportSnapshot(reportId: string): Promise<Record<string, unknown>> {
  return requestJson(`/api/v1/reports/${encodeURIComponent(reportId)}/snapshot`, jsonSchema<Record<string, unknown>>());
}

export function getReportRecords(reportId: string, params: ReportRecordParams = {}): Promise<ReportPage<Record<string, unknown>>> {
  return requestJson(
    pathWithParams(`/api/v1/reports/${encodeURIComponent(reportId)}/records`, {
      page: params.page,
      page_size: params.pageSize,
      search: params.search,
    }),
    jsonSchema<ReportPage<Record<string, unknown>>>(),
  );
}

export function getReportEvidence(reportId: string): Promise<ReportEvidenceItem[]> {
  return requestJson(`/api/v1/reports/${encodeURIComponent(reportId)}/evidence`, jsonSchema<ReportEvidenceItem[]>());
}

export function getReportAudit(reportId: string): Promise<ReportAuditEvent[]> {
  return requestJson(`/api/v1/reports/${encodeURIComponent(reportId)}/audit`, jsonSchema<ReportAuditEvent[]>());
}

export function getReportAssistantContext(reportId: string): Promise<ReportAssistantContext> {
  return requestJson(
    `/api/v1/reports/${encodeURIComponent(reportId)}/assistant-context`,
    jsonSchema<ReportAssistantContext>(),
  );
}

export function reportDownloadPath(reportId: string): string {
  return `/api/v1/reports/${encodeURIComponent(reportId)}/download`;
}

export function reportDownloadUrl(reportId: string): string {
  return `${API_BASE_URL}${reportDownloadPath(reportId)}`;
}

export function listReportConfigurations(): Promise<ReportConfiguration[]> {
  return requestJson("/api/v1/reports/configurations", jsonSchema<ReportConfiguration[]>());
}

export function createReportConfiguration(body: ReportConfigurationInput): Promise<ReportConfiguration> {
  return requestJson("/api/v1/reports/configurations", jsonSchema<ReportConfiguration>(), {
    method: "POST",
    body,
  });
}

export function patchReportConfiguration(
  configurationId: string,
  body: Partial<ReportConfigurationInput>,
): Promise<ReportConfiguration> {
  return requestJson(
    `/api/v1/reports/configurations/${encodeURIComponent(configurationId)}`,
    jsonSchema<ReportConfiguration>(),
    { method: "PATCH", body },
  );
}

export function deleteReportConfiguration(configurationId: string): Promise<{ status: string; configuration_id: string }> {
  return requestJson(`/api/v1/reports/configurations/${encodeURIComponent(configurationId)}`, jsonSchema<{ status: string; configuration_id: string }>(), {
    method: "DELETE",
  });
}

export function listReportSchedules(): Promise<ReportSchedule[]> {
  return requestJson("/api/v1/reports/schedules", jsonSchema<ReportSchedule[]>());
}

export function createReportSchedule(body: ReportScheduleInput): Promise<ReportSchedule> {
  return requestJson("/api/v1/reports/schedules", jsonSchema<ReportSchedule>(), {
    method: "POST",
    body,
  });
}

export function patchReportSchedule(scheduleId: string, body: Partial<ReportScheduleInput>): Promise<ReportSchedule> {
  return requestJson(`/api/v1/reports/schedules/${encodeURIComponent(scheduleId)}`, jsonSchema<ReportSchedule>(), {
    method: "PATCH",
    body,
  });
}

export function runReportSchedule(scheduleId: string): Promise<{ occurrence_key: string; report_id: string; status: string }> {
  return requestJson(`/api/v1/reports/schedules/${encodeURIComponent(scheduleId)}/run`, jsonSchema<{ occurrence_key: string; report_id: string; status: string }>(), {
    method: "POST",
  });
}

export function listReportScheduleRuns(scheduleId: string): Promise<ReportScheduleRun[]> {
  return requestJson(`/api/v1/reports/schedules/${encodeURIComponent(scheduleId)}/runs`, jsonSchema<ReportScheduleRun[]>());
}

export const getReportScheduleRuns = listReportScheduleRuns;

export function retryReport(reportId: string): Promise<GeneratedReport> {
  return requestJson(`/api/v1/reports/${encodeURIComponent(reportId)}/retry`, jsonSchema<GeneratedReport>(), {
    method: "POST",
  });
}

export function deleteGeneratedReport(reportId: string): Promise<{ status: string; report_id: string }> {
  return requestJson(`/api/v1/reports/${encodeURIComponent(reportId)}`, jsonSchema<{ status: string; report_id: string }>(), {
    method: "DELETE",
  });
}
