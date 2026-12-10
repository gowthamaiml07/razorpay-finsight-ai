import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { API_BASE_URL } from "@/lib/api/client";
import {
  acknowledgeAlert,
  alertExportPath,
  getAlertAssistantContext,
  getAlertDetail,
  getAlertEvidence,
  getAlertModelMetrics,
  getAlertModelStatus,
  getAlertRule,
  getAlertSummary,
  getAlertTimeline,
  getAlertsPage,
  getAnomalies,
  getAnomalySummary,
  listAlertNotifications,
  listAlertRules,
  markAlertNotificationRead,
  patchAlertRule,
  restoreAlertRule,
  runAnomalyDetection,
  testAlertRule,
  trainAlertModel,
} from "@/lib/api/alerts";

const fetchMock = vi.fn();

function jsonResponse(data: unknown, ok = true, status = 200) {
  return { ok, status, json: async () => data };
}

function lastCall() {
  const call = fetchMock.mock.calls.at(-1);
  if (!call) throw new Error("fetch was not called");
  return { url: String(call[0]), init: call[1] as RequestInit };
}

const alert = {
  id: "alert-1",
  merchant_id: "merchant_demo",
  alert_type: "settlement_discrepancy",
  severity: "danger",
  title: "Settlement shortfall",
  description: "Observed payout differed from the expected payout.",
  entity_type: "settlement",
  entity_id: "settlement-1",
  alert_status: "open",
  category: "settlements",
  detection_method: "rule",
  fingerprint: "settlements|settlement|settlement-1|2026-11-24",
  rule_id: "rule-1",
  rule_version: "phase14-v1",
  anomaly_id: "anomaly-1",
  severity_level: "critical",
  observed_value_paise: 120000,
  expected_value_paise: 150000,
  deviation_bps: -2000,
  threshold_value: 25000,
  threshold_bps: 500,
  last_occurred_at: "2026-11-24T10:00:00Z",
  occurrence_count: 2,
  snooze_until: null,
  read_at: null,
  resolved_at: null,
  metadata: {},
  created_at: "2026-11-24T10:00:00Z",
  synthetic_data_notice: "notice",
};

const rule = {
  id: "rule-1",
  merchant_id: "merchant_demo",
  rule_key: "settlement_shortfall",
  name: "Settlement shortfall",
  description: "Detects short payouts.",
  category: "settlements",
  metric: "settlement_shortfall_paise",
  operator: "gte",
  threshold_value: 10000,
  threshold_bps: null,
  evaluation_window: "24h",
  min_sample_size: 5,
  severity: "high",
  cooldown_minutes: 60,
  enabled: true,
  rule_version: "phase14-v1",
  config: {},
  created_at: "2026-11-01T00:00:00Z",
  updated_at: "2026-11-01T00:00:00Z",
  last_evaluated_at: null,
  last_triggered_at: null,
};

const modelStatus = {
  trained: true,
  artifact_exists: true,
  model_version: "phase14-iforest-v1",
  algorithm: "IsolationForest",
  execution_backend: "sklearn",
  feature_count: 8,
  training_samples: 240,
  evaluation_samples: 48,
  threshold: 0.82,
  last_trained_at: "2026-11-20T00:00:00Z",
  database_metadata_id: "metadata-1",
  synthetic_data_notice: "notice",
};

describe("alerts API client", () => {
  beforeEach(() => {
    fetchMock.mockReset();
    fetchMock.mockResolvedValue(jsonResponse({ items: [], total: 0, page: 1, page_size: 25, total_pages: 0 }));
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("maps alert list filters to backend snake_case query names", async () => {
    await getAlertsPage({
      page: 2,
      pageSize: 50,
      search: "settlement",
      category: "settlements",
      severity: "critical",
      status: "open",
      detectionMethod: "rule",
      startDate: "2026-11-01T00:00:00Z",
      endDate: "2026-11-30T23:59:59Z",
      minAmountPaise: 1000,
      maxAmountPaise: 900000,
      sortBy: "severity_level",
      sortOrder: "asc",
    });
    const url = new URL(lastCall().url);
    expect(url.pathname).toBe("/api/v1/alerts");
    expect(Object.fromEntries(url.searchParams)).toEqual({
      page: "2",
      page_size: "50",
      search: "settlement",
      category: "settlements",
      severity: "critical",
      status: "open",
      detection_method: "rule",
      start_date: "2026-11-01T00:00:00Z",
      end_date: "2026-11-30T23:59:59Z",
      min_amount_paise: "1000",
      max_amount_paise: "900000",
      sort_by: "severity_level",
      sort_order: "asc",
    });
  });

  it("builds export and anomaly query paths with active filters only", () => {
    const path = alertExportPath({ search: "refund", severity: "high", page: 3 });
    expect(path).toContain("/api/v1/alerts/export?");
    expect(path).toContain("search=refund");
    expect(path).not.toContain("page=3");
  });

  it("parses authoritative summary, detail, evidence and timeline responses", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        total_alerts: 10,
        open_alerts: 4,
        acknowledged_alerts: 1,
        under_review_alerts: 1,
        resolved_alerts: 3,
        dismissed_alerts: 1,
        snoozed_alerts: 0,
        critical_alerts: 2,
        unread_notifications: 5,
        by_category: { settlements: 4 },
        by_severity: { critical: 2 },
        by_detection_method: { rule: 6 },
        rule_version: "phase14-v1",
        model_version: "phase14-iforest-v1",
        last_detection: { id: "execution-1", status: "completed" },
        generated_at: "2026-11-24T10:00:00Z",
        synthetic_data_notice: "notice",
      }),
    );
    const summary = await getAlertSummary();
    expect(summary.unread_notifications).toBe(5);
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/alerts/summary`);

    fetchMock.mockResolvedValueOnce(jsonResponse(alert));
    expect((await getAlertDetail("alert%2F1")).id).toBe("alert-1");

    fetchMock.mockResolvedValueOnce(jsonResponse([]));
    await getAlertEvidence("alert-1");
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/alerts/alert-1/evidence`);

    fetchMock.mockResolvedValueOnce(jsonResponse([]));
    await getAlertTimeline("alert-1");
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/alerts/alert-1/timeline`);
  });

  it("uses POST and PATCH bodies for lifecycle and rule mutations", async () => {
    fetchMock.mockResolvedValue(jsonResponse(alert));
    await acknowledgeAlert("alert-1", { note: "Reviewing", actor: "demo-reviewer" });
    expect(lastCall().init.method).toBe("POST");
    expect(JSON.parse(String(lastCall().init.body))).toEqual({ note: "Reviewing", actor: "demo-reviewer" });

    fetchMock.mockResolvedValue(jsonResponse(rule));
    await patchAlertRule("rule-1", { enabled: false, threshold_bps: 600 });
    expect(lastCall().init.method).toBe("PATCH");
    expect(JSON.parse(String(lastCall().init.body))).toEqual({ enabled: false, threshold_bps: 600 });

    await restoreAlertRule("rule-1");
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/alerts/rules/rule-1/restore`);
  });

  it("uses the alert id path for notification read operations", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse([{ id: "notification-1", alert_id: "alert-1", title: "Alert", severity: "high", is_read: false, created_at: "2026-11-24T10:00:00Z", updated_at: "2026-11-24T10:00:00Z", synthetic_data_notice: "notice" }]),
    );
    const notifications = await listAlertNotifications();
    expect(notifications[0]?.alert_id).toBe("alert-1");

    fetchMock.mockResolvedValueOnce(
      jsonResponse({ alert_id: "alert-1", is_read: true, read_at: "2026-11-24T10:05:00Z", synthetic_data_notice: "notice" }),
    );
    await markAlertNotificationRead("alert-1");
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/alerts/notifications/alert-1/read`);
    expect(lastCall().init.method).toBe("POST");
  });

  it("parses anomaly and model responses and posts detection requests", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        items: [],
        total: 0,
        page: 1,
        page_size: 25,
        total_pages: 0,
      }),
    );
    await getAnomalies({ detectionKind: "ml", severity: "medium", page: 2 });
    const url = new URL(lastCall().url);
    expect(url.pathname).toBe("/api/v1/anomalies");
    expect(Object.fromEntries(url.searchParams)).toEqual({
      page: "2",
      detection_kind: "ml",
      severity: "medium",
    });

    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        total_detections: 3,
        by_kind: { ml: 3 },
        by_severity: { medium: 3 },
        by_category: { payments: 3 },
        mean_anomaly_score: 0.7,
        model_version: "phase14-iforest-v1",
        rule_version: "phase14-v1",
        synthetic_data_notice: "notice",
      }),
    );
    expect((await getAnomalySummary()).total_detections).toBe(3);

    fetchMock.mockResolvedValueOnce(jsonResponse(modelStatus));
    expect((await getAlertModelStatus()).trained).toBe(true);

    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        model_version: "phase14-iforest-v1",
        algorithm: "IsolationForest",
        metrics: { precision: 0.8 },
        score_distribution: { "0.8-0.9": 12 },
        training_duration_ms: 30,
        inference_latency_ms: 1.5,
        threshold: 0.82,
        synthetic_data_notice: "notice",
      }),
    );
    expect((await getAlertModelMetrics()).threshold).toBe(0.82);

    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        id: "execution-1",
        merchant_id: "merchant_demo",
        trigger_type: "manual",
        status: "completed",
        started_at: "2026-11-24T10:00:00Z",
        completed_at: "2026-11-24T10:00:10Z",
        records_evaluated: 500,
        alerts_created: 1,
        alerts_updated: 0,
        errors: 0,
        model_version: "phase14-iforest-v1",
        rule_versions: {},
        details: {},
        synthetic_data_notice: "notice",
      }),
    );
    await runAnomalyDetection({ trigger_type: "manual", include_ml: true, limit_records: 5000 });
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/anomalies/detect`);
    expect(JSON.parse(String(lastCall().init.body))).toEqual({
      trigger_type: "manual",
      include_ml: true,
      limit_records: 5000,
    });

    fetchMock.mockResolvedValueOnce(jsonResponse(modelStatus));
    await trainAlertModel(1200);
    expect(JSON.parse(String(lastCall().init.body))).toEqual({ limit_records: 1200 });
  });

  it("parses assistant context and rule preview responses", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        alert_id: "alert-1",
        category: "settlements",
        severity: "critical",
        alert_status: "open",
        suggested_questions: ["Why was this alert generated?"],
        context: { evidence_count: 2 },
        ai_status: "development_not_configured",
        synthetic_data_notice: "notice",
      }),
    );
    const context = await getAlertAssistantContext("alert-1");
    expect(context.ai_status).toBe("development_not_configured");

    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        rule_id: "rule-1",
        rule_key: "settlement_shortfall",
        rule_version: "phase14-v1",
        observations_evaluated: 6,
        matches: [],
        synthetic_data_notice: "notice",
      }),
    );
    expect((await testAlertRule("rule-1")).observations_evaluated).toBe(6);

    fetchMock.mockResolvedValueOnce(jsonResponse(rule));
    expect((await getAlertRule("rule-1")).enabled).toBe(true);

    fetchMock.mockResolvedValueOnce(jsonResponse([rule]));
    expect((await listAlertRules()).length).toBe(1);
  });
});
