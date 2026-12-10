import { describe, expect, it } from "vitest";
import {
  ALERT_SYNTHETIC_NOTICE,
  DEFAULT_ALERT_STATE,
  alertAmountBoundsValid,
  alertApiParams,
  alertDateBounds,
  alertPageCount,
  alertSearchParams,
  anomalyApiParams,
  clearAlertFilters,
  hasAlertFilters,
  parseAlertUrlState,
  withAlertFilters,
  withAlertView,
} from "@/lib/data/alerts";

describe("alert URL state", () => {
  it("keeps defaults for missing and invalid values", () => {
    expect(parseAlertUrlState(new URLSearchParams())).toEqual(DEFAULT_ALERT_STATE);
    const parsed = parseAlertUrlState(
      new URLSearchParams("view=unknown&range=bad&page=0&page_size=7&sort_order=sideways&min_amount_paise=-5"),
    );
    expect(parsed.view).toBe("overview");
    expect(parsed.range).toBe("365d");
    expect(parsed.page).toBe(1);
    expect(parsed.pageSize).toBe(25);
    expect(parsed.sortOrder).toBe("desc");
    expect(parsed.minAmount).toBe("");
  });

  it("restores filters and view from a URL", () => {
    const params = new URLSearchParams(
      "view=anomalies&range=custom&start_date=2026-11-01&end_date=2026-11-24&search=settlement&category=settlements&severity=high&status=open&detection_method=rule&min_amount_paise=1000&max_amount_paise=900000&sort_by=severity_level&sort_order=asc&page=3&page_size=50&anomaly_kind=ml&anomaly_severity=medium&granularity=week&rule=rule-1&alert=alert-1",
    );
    const state = parseAlertUrlState(params);
    expect(state).toMatchObject({
      view: "anomalies",
      range: "custom",
      startDate: "2026-11-01",
      endDate: "2026-11-24",
      search: "settlement",
      category: "settlements",
      severity: "high",
      status: "open",
      detectionMethod: "rule",
      minAmount: "1000",
      maxAmount: "900000",
      sortBy: "severity_level",
      sortOrder: "asc",
      page: 3,
      pageSize: 50,
      anomalyKind: "ml",
      anomalySeverity: "medium",
      granularity: "week",
      selectedRuleId: "rule-1",
      selectedAlertId: "alert-1",
    });
    expect(alertSearchParams(state).get("view")).toBe("anomalies");
    expect(alertSearchParams(state).get("anomaly_kind")).toBe("ml");
  });

  it("produces authoritative API params and Asia/Kolkata custom bounds", () => {
    const state = withAlertFilters(DEFAULT_ALERT_STATE, {
      range: "custom",
      startDate: "2026-11-01",
      endDate: "2026-11-24",
      search: "refund",
      severity: "critical",
      minAmount: "1200",
      maxAmount: "500000",
    });
    expect(alertDateBounds(state)).toEqual({
      startDate: "2026-11-01T00:00:00+05:30",
      endDate: "2026-11-24T23:59:59+05:30",
    });
    expect(alertApiParams(state)).toMatchObject({
      search: "refund",
      severity: "critical",
      startDate: "2026-11-01T00:00:00+05:30",
      minAmountPaise: 1200,
      maxAmountPaise: 500000,
    });
    expect(anomalyApiParams(state)).toMatchObject({
      severity: "critical",
      startDate: "2026-11-01T00:00:00+05:30",
      sortBy: "occurred_at",
    });
  });

  it("validates amounts, active filters and pagination helpers", () => {
    expect(alertAmountBoundsValid({ ...DEFAULT_ALERT_STATE, minAmount: "500", maxAmount: "100" })).toBe(false);
    expect(alertAmountBoundsValid(DEFAULT_ALERT_STATE)).toBe(true);
    expect(hasAlertFilters(DEFAULT_ALERT_STATE)).toBe(false);
    expect(hasAlertFilters(withAlertFilters(DEFAULT_ALERT_STATE, { status: "open" }))).toBe(true);
    expect(withAlertFilters({ ...DEFAULT_ALERT_STATE, page: 4 }, { status: "open" }).page).toBe(1);
    expect(withAlertFilters({ ...DEFAULT_ALERT_STATE, page: 1 }, { page: 2 }).page).toBe(2);
    expect(withAlertView({ ...DEFAULT_ALERT_STATE, page: 4 }, "rules").page).toBe(1);
    expect(clearAlertFilters({ ...DEFAULT_ALERT_STATE, view: "history", search: "x" })).toMatchObject({
      view: "history",
      search: "",
      range: DEFAULT_ALERT_STATE.range,
    });
    expect(alertPageCount(51, 25)).toBe(3);
    expect(alertPageCount(0, 25)).toBe(1);
    expect(ALERT_SYNTHETIC_NOTICE).toContain("not confirmed fraud");
  });
});
