import { describe, expect, it } from "vitest";
import {
  taxComplianceExportPath,
  taxComplianceExportUrl,
  taxComplianceCohortSchema,
  taxFinancialYearsSchema,
  taxProcessingFeesSchema,
} from "@/lib/api/tax";

const cohort = {
  key: "fy-2026-27",
  label: "FY 2026-27",
  start: "2026-04-01T00:00:00Z",
  end: "2027-04-01T00:00:00Z",
  timezone: "Asia/Kolkata",
};

function envelope(items: unknown[] = []) {
  return {
    cohort,
    generated_at: "2026-11-27T10:00:00Z",
    data_mode: "synthetic",
    note: "Synthetic data",
    metrics: { record_count: 0 },
    items,
  };
}

describe("tax compliance API", () => {
  it("builds authoritative report export paths with stable report and format parameters", () => {
    const path = taxComplianceExportPath("invoice_gst", "csv", { financialYear: "2026-27", quarter: "Q2" });
    expect(path).toContain("/api/v1/tax/intelligence/reports/export");
    expect(path).toContain("report=invoice_gst");
    expect(path).toContain("format=csv");
    expect(path).toContain("financial_year=2026-27");
    expect(path).toContain("quarter=Q2");
    expect(taxComplianceExportUrl("period_summary", "pdf")).toContain("format=pdf");
  });

  it("accepts loose synthetic cohort envelopes and additional backend fields", () => {
    const parsed = taxProcessingFeesSchema.parse({
      ...envelope([
        {
          dimension: "method",
          key: "upi",
          label: "UPI",
          fee_paise: 100,
          gst_paise: 18,
          combined_paise: 118,
          record_count: 1,
          records_with_fee: 1,
          records_with_gst: 1,
          average_fee_paise: 100,
          effective_fee_rate_bps: 1500,
          effective_tax_rate_bps: 1800,
          source_path: "/settlements/set_1",
          future_field: "preserved",
        },
      ]),
      previous_metrics: { fee_paise: 90 },
    });
    expect(parsed.data_mode).toBe("synthetic");
    expect(parsed.items[0].future_field).toBe("preserved");
    expect(parsed.previous_metrics?.fee_paise).toBe(90);
  });

  it("requires synthetic data mode and integer metric values", () => {
    expect(taxComplianceCohortSchema.parse(cohort).timezone).toBe("Asia/Kolkata");
    expect(taxFinancialYearsSchema.safeParse({ ...envelope(), data_mode: "live" }).success).toBe(false);
    expect(taxFinancialYearsSchema.safeParse({ ...envelope(), metrics: { fee_paise: 1.5 } }).success).toBe(true);
  });
});
