import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { API_BASE_URL } from "@/lib/api/client";
import {
  exportSimulationSessions,
  getSimulationSessions,
  restoreDefaultsSchema,
  scenarioRunSchema,
  simulationConfigPatchSchema,
  simulationSessionsSchema,
} from "@/lib/api/settings-phase15";

const fetchMock = vi.fn();

function lastFetch(): { url: string; init: RequestInit } {
  const call = fetchMock.mock.calls.at(-1);
  if (!call) throw new Error("fetch was not called");
  return { url: String(call[0]), init: call[1] as RequestInit };
}

describe("phase 15 settings API schemas", () => {
  it("accepts integer paise and basis-point patches only", () => {
    const parsed = simulationConfigPatchSchema.safeParse({
      expected_version: 3,
      min_amount_paise: 100,
      max_amount_paise: 10_000_000,
      payment_success_bps: 9_700,
      settlement_discrepancy_bps: 25,
      tax_rates_bps: [1_800, 900, 900],
    });
    expect(parsed.success).toBe(true);

    expect(simulationConfigPatchSchema.safeParse({ min_amount_paise: 100.5 }).success).toBe(false);
    expect(simulationConfigPatchSchema.safeParse({ payment_success_bps: 10_001 }).success).toBe(false);
    expect(simulationConfigPatchSchema.safeParse({ expected_version: 0 }).success).toBe(false);
  });

  it("rejects unknown configuration keys", () => {
    expect(simulationConfigPatchSchema.safeParse({ theme: "dark" }).success).toBe(false);
  });

  it("limits scenarios to the declared deterministic types", () => {
    const scenario = scenarioRunSchema.safeParse({ scenario_type: "mixed_anomalies", max_operations: 20, speed: 5, confirm: true });
    expect(scenario.success).toBe(true);
    expect(scenarioRunSchema.safeParse({ scenario_type: "unsupported", confirm: true }).success).toBe(false);
    expect(scenarioRunSchema.safeParse({ scenario_type: "normal_business", max_operations: 0 }).success).toBe(false);
  });

  it("requires explicit confirmation for restore defaults", () => {
    expect(restoreDefaultsSchema.safeParse({ categories: ["financial"], confirm: true }).success).toBe(true);
    expect(restoreDefaultsSchema.safeParse({ categories: ["financial"], confirm: false }).success).toBe(false);
    expect(restoreDefaultsSchema.safeParse({ categories: [], confirm: true }).success).toBe(false);
  });

  it("validates authoritative session records", () => {
    const parsed = simulationSessionsSchema.safeParse({
      items: [{
        id: "run-1",
        status: "stopped",
        speed_multiplier: 1,
        started_at: "2026-01-01T00:00:00Z",
        stopped_at: "2026-01-01T00:01:00Z",
        generated_transactions: 5,
        generated_operations: 10,
        generated_events: 10,
        failed_operations: 0,
        generated_refunds: 0,
        generated_settlements: 1,
        generated_invoices: 1,
        generated_alerts: 0,
        phase15_metrics_tracked: true,
        legacy_metrics: false,
        stop_reason: "manual",
        last_error_message: null,
        synthetic_data_notice: "Synthetic financial data.",
      }],
      total: 1,
      page: 1,
      page_size: 25,
      total_pages: 1,
      synthetic_data_notice: "Synthetic financial data.",
    });
    expect(parsed.success).toBe(true);
  });
});

describe("phase 15 sessions API integration", () => {
  beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("reads filtered session export as CSV text with the authoritative filename and content type", async () => {
    const csv = "id,status\nrun-1,stopped\n";
    const response = {
      ok: true,
      status: 200,
      headers: {
        get: (name: string) => {
          if (name.toLowerCase() === "content-type") return "text/csv; charset=utf-8";
          if (name.toLowerCase() === "content-disposition") return 'attachment; filename="phase15-simulation-sessions.csv"';
          return null;
        },
      },
      text: vi.fn().mockResolvedValue(csv),
      json: vi.fn(),
    };
    fetchMock.mockResolvedValue(response);

    const result = await exportSimulationSessions({
      status: "stopped",
      start_date: "2026-01-01",
      end_date: "2026-01-31",
      speed: 2,
      requested_by: "simulator",
    });

    const { url, init } = lastFetch();
    expect(url.startsWith(`${API_BASE_URL}/api/v1/simulation/sessions/export?`)).toBe(true);
    const params = new URL(url).searchParams;
    expect(params.get("status")).toBe("stopped");
    expect(params.get("start_date")).toBe("2026-01-01");
    expect(params.get("end_date")).toBe("2026-01-31");
    expect(params.get("speed")).toBe("2");
    expect(params.get("requested_by")).toBe("simulator");
    expect(init.headers).toEqual({ Accept: "text/csv" });
    expect(response.text).toHaveBeenCalledTimes(1);
    expect(response.json).not.toHaveBeenCalled();
    expect(result).toEqual({
      csv,
      filename: "phase15-simulation-sessions.csv",
      contentType: "text/csv; charset=utf-8",
    });
  });

  it("sends every supported session filter to the backend", async () => {
    const payload = {
      items: [],
      total: 0,
      page: 2,
      page_size: 10,
      total_pages: 0,
      synthetic_data_notice: "Synthetic financial data.",
    };
    fetchMock.mockResolvedValue({ ok: true, status: 200, json: vi.fn().mockResolvedValue(payload) });

    await getSimulationSessions({
      page: 2,
      page_size: 10,
      status: "completed",
      start_date: "2026-01-01",
      end_date: "2026-01-31",
      speed: 5,
      requested_by: "simulator",
    });

    const { url } = lastFetch();
    expect(url.startsWith(`${API_BASE_URL}/api/v1/simulation/sessions?`)).toBe(true);
    const params = new URL(url).searchParams;
    expect(params.get("page")).toBe("2");
    expect(params.get("page_size")).toBe("10");
    expect(params.get("status")).toBe("completed");
    expect(params.get("start_date")).toBe("2026-01-01");
    expect(params.get("end_date")).toBe("2026-01-31");
    expect(params.get("speed")).toBe("5");
    expect(params.get("requested_by")).toBe("simulator");
  });
});
