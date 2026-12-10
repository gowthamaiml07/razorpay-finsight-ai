import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { API_BASE_URL } from "@/lib/api/client";
import {
  createReportConfiguration,
  createReportSchedule,
  deleteGeneratedReport,
  deleteReportConfiguration,
  generateReport,
  getGeneratedReport,
  getReportAssistantContext,
  getReportAudit,
  getReportEvidence,
  getReportHistory,
  getReportRecords,
  getReportScheduleRuns,
  getReportSnapshot,
  getReportSummary,
  listReportConfigurations,
  listReportSchedules,
  listReportTemplates,
  patchReportConfiguration,
  patchReportSchedule,
  previewReport,
  reportDownloadPath,
  reportDownloadUrl,
  retryReport,
  runReportSchedule,
} from "@/lib/api/reports";

const fetchMock = vi.fn();

function jsonResponse(data: unknown, ok = true, status = 200) {
  return {
    ok,
    status,
    json: async () => data,
  };
}

function lastCall() {
  const call = fetchMock.mock.calls.at(-1);
  if (!call) throw new Error("fetch was not called");
  return { url: String(call[0]), init: call[1] as RequestInit };
}

const config = {
  template_id: "transaction_report",
  date_basis: "captured_at",
  filters: {},
  columns: [],
  grouping: "none",
  export_format: "csv" as const,
  include_comparison: true,
};

describe("reports API client", () => {
  beforeEach(() => {
    fetchMock.mockReset();
    fetchMock.mockResolvedValue(jsonResponse({ items: [], total: 0 }));
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("uses authoritative GET paths for templates, summary and workspace collections", async () => {
    await listReportTemplates();
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reports/templates`);
    await getReportSummary();
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reports/summary`);
    await listReportConfigurations();
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reports/configurations`);
    await listReportSchedules();
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reports/schedules`);
    await getReportScheduleRuns("schedule-1");
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reports/schedules/schedule-1/runs`);
  });

  it("maps history and record filters to backend snake_case query names", async () => {
    await getReportHistory({
      page: 2,
      pageSize: 50,
      search: "Monthly",
      templateId: "transaction_report",
      status: "completed",
      format: "xlsx",
      sortBy: "record_count",
      sortOrder: "asc",
    });
    const url = new URL(lastCall().url);
    expect(url.pathname).toBe("/api/v1/reports/history");
    expect(Object.fromEntries(url.searchParams)).toEqual({
      page: "2",
      page_size: "50",
      search: "Monthly",
      template_id: "transaction_report",
      report_status: "completed",
      export_format: "xlsx",
      sort_by: "record_count",
      sort_order: "asc",
    });

    await getReportRecords("report%2F1", { page: 3, pageSize: 10, search: "pay" });
    const records = new URL(lastCall().url);
    expect(records.pathname).toBe("/api/v1/reports/report%252F1/records");
    expect(records.searchParams.get("page")).toBe("3");
    expect(records.searchParams.get("page_size")).toBe("10");
    expect(records.searchParams.get("search")).toBe("pay");
  });

  it("sends preview and generation payloads with JSON bodies", async () => {
    await previewReport(config, 2, 25);
    expect(lastCall()).toMatchObject({
      url: `${API_BASE_URL}/api/v1/reports/preview`,
      init: { method: "POST" },
    });
    expect(JSON.parse(String(lastCall().init.body))).toEqual({
      config,
      page: 2,
      page_size: 25,
    });

    await generateReport({ config, idempotency_key: "key-1" });
    expect(lastCall().init.method).toBe("POST");
    expect(JSON.parse(String(lastCall().init.body))).toEqual({
      config,
      idempotency_key: "key-1",
    });
  });

  it("uses PATCH and DELETE for configuration and schedule mutations", async () => {
    await patchReportConfiguration("cfg-1", { name: "Updated" });
    expect(lastCall().init.method).toBe("PATCH");
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reports/configurations/cfg-1`);

    await deleteReportConfiguration("cfg-1");
    expect(lastCall().init.method).toBe("DELETE");

    await patchReportSchedule("schedule-1", { enabled: false });
    expect(lastCall().init.method).toBe("PATCH");
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reports/schedules/schedule-1`);

    await runReportSchedule("schedule-1");
    expect(lastCall().init.method).toBe("POST");
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reports/schedules/schedule-1/run`);

    await deleteGeneratedReport("report-1");
    expect(lastCall().init.method).toBe("DELETE");
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reports/report-1`);
  });

  it("uses authoritative detail subresource paths", async () => {
    await getGeneratedReport("r1");
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reports/r1`);
    await getReportSnapshot("r1");
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reports/r1/snapshot`);
    await getReportEvidence("r1");
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reports/r1/evidence`);
    await getReportAudit("r1");
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reports/r1/audit`);
    await getReportAssistantContext("r1");
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reports/r1/assistant-context`);
    await retryReport("r1");
    expect(lastCall().init.method).toBe("POST");
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reports/r1/retry`);
  });

  it("encodes report ids and exposes the direct download URL", () => {
    expect(reportDownloadPath("report/1")).toBe("/api/v1/reports/report%2F1/download");
    expect(reportDownloadUrl("report/1")).toBe(`${API_BASE_URL}/api/v1/reports/report%2F1/download`);
  });

  it("creates configurations and schedules with exact payloads", async () => {
    await createReportConfiguration({ name: "Monthly", description: "", config });
    expect(lastCall().init.method).toBe("POST");
    expect(JSON.parse(String(lastCall().init.body))).toEqual({ name: "Monthly", description: "", config });

    await createReportSchedule({
      configuration_id: "cfg-1",
      name: "Daily",
      frequency: "daily",
      time_ist: "09:00",
      enabled: true,
    });
    expect(lastCall().init.method).toBe("POST");
    expect(JSON.parse(String(lastCall().init.body))).toEqual({
      configuration_id: "cfg-1",
      name: "Daily",
      frequency: "daily",
      time_ist: "09:00",
      enabled: true,
    });
  });
});
