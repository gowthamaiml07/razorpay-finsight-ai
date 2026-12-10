import { beforeEach, describe, expect, it } from "vitest";
import {
  applySettingsAggregate,
  applyStoredPreferences,
  getFormattingPreferences,
  getPreferencesSnapshot,
  resetPreferences,
} from "@/lib/settings/preferences";

const aggregate = {
  merchant: {
    id: "merchant-synthetic",
    name: "Synthetic Merchant",
    slug: "synthetic-merchant",
    merchant_code: "SYN-001",
    business_name: "Synthetic Store",
    business_category: "retail",
    email: "merchant@example.invalid",
    currency: "INR",
    timezone: "Asia/Kolkata",
    status: "active",
  },
  general: { preferred_financial_period: "Jan-Dec", page_size: 50 },
  appearance: { compact_layout: true, reduced_motion: true },
  financial: { amount_format: "compact", percentage_precision: 2, negative_amount_format: "parentheses" },
  notifications: {
    in_app_enabled: true,
    categories: { payments: true, settlements: true, refunds: true, invoices: true, tax: true, reporting: true, integrity: true, anomaly: true },
    minimum_severity: "info",
    group_similar: false,
    unread_only: false,
    quiet_hours: { enabled: false, start: "22:00", end: "06:00" },
  },
  reports: { default_export_format: "csv", default_period: "30d", comparison: false, retention_days: 90 },
  anomaly_detection: { include_ml: true },
  configuration_version: 7,
  data_mode: "synthetic",
  synthetic_data_notice: "Synthetic financial data.",
};

describe("phase 15 formatting preferences", () => {
  beforeEach(() => {
    resetPreferences();
  });

  it("ignores malformed aggregate payloads", () => {
    applySettingsAggregate({ configuration_version: 99 });
    expect(getPreferencesSnapshot().version).toBe(1);
  });

  it("applies authoritative aggregate values to the local preferences store", () => {
    applySettingsAggregate(aggregate);
    const snapshot = getPreferencesSnapshot();
    expect(snapshot.version).toBe(7);
    expect(snapshot.appearance.compact_layout).toBe(true);
    expect(snapshot.general.page_size).toBe(50);
    expect(snapshot.financial.amount_format).toBe("compact");
  });

  it("derives formatting flags and financial year from saved preferences", () => {
    applySettingsAggregate(aggregate);
    const preferences = getFormattingPreferences();
    expect(preferences.enableCompactAmounts).toBe(true);
    expect(preferences.percentagePrecision).toBe(2);
    expect(preferences.financial_year).toBe("Jan-Dec");
    expect(preferences.negative_amount_format).toBe("parentheses");
  });

  it("restores preferences from a persisted storage value", () => {
    const raw = JSON.stringify({
      appearance: { compact_layout: true },
      financial: { amount_format: "compact" },
      general: { preferred_financial_period: "Jan-Dec" },
      version: 4,
    });
    applyStoredPreferences(raw);
    expect(getFormattingPreferences().enableCompactAmounts).toBe(true);
    expect(getFormattingPreferences().financial_year).toBe("Jan-Dec");
    expect(getPreferencesSnapshot().version).toBe(4);
  });
});
