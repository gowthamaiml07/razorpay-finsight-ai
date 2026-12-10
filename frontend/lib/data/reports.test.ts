import { describe, expect, it } from "vitest";
import type { ReportTemplate } from "@/lib/api/reports";
import {
  DEFAULT_REPORT_STATE,
  parseReportUrlState,
  reportConfigFromState,
  reportConfigKey,
  reportSearchParams,
  reportTemplateState,
} from "@/lib/data/reports";

const transactionTemplate: ReportTemplate = {
  id: "transaction_report",
  name: "Transaction Report",
  description: "Test template",
  category: "payments",
  data_source: "transactions",
  date_bases: ["captured_at", "created_at"],
  supported_filters: ["payment_method", "customer_reference", "min_amount_paise", "max_amount_paise"],
  available_columns: [
    { key: "payment_id", label: "Payment ID" },
    { key: "captured_amount_paise", label: "Captured amount" },
  ],
  supported_groupings: ["none", "month", "payment_method"],
  export_formats: ["csv", "xlsx", "pdf"],
  calculation_definitions: [],
  known_limitations: [],
  calculation_version: "phase13-v1",
  synthetic_data_notice: "Synthetic",
};

describe("reports URL state", () => {
  it("uses authoritative defaults for missing parameters", () => {
    expect(parseReportUrlState(new URLSearchParams())).toEqual(DEFAULT_REPORT_STATE);
    expect(DEFAULT_REPORT_STATE.view).toBe("builder");
    expect(DEFAULT_REPORT_STATE.range).toBe("30d");
  });

  it("round-trips a fully filtered builder state", () => {
    const state = {
      ...DEFAULT_REPORT_STATE,
      view: "history" as const,
      templateId: "transaction_report",
      name: "Cash review",
      range: "custom" as const,
      startDate: "2026-11-01",
      endDate: "2026-11-26",
      dateBasis: "captured_at",
      grouping: "payment_method",
      format: "xlsx" as const,
      comparison: false,
      columns: ["payment_id", "captured_amount_paise"],
      paymentMethod: "UPI",
      transactionStatus: "captured",
      customerReference: "cust-1",
      minAmount: "10.50",
      maxAmount: "5000",
      search: "pay_1",
      status: "completed",
      page: 3,
      pageSize: 50,
      sortBy: "record_count",
      sortOrder: "asc" as const,
      selectedScheduleId: "schedule-1",
    };

    expect(parseReportUrlState(reportSearchParams(state))).toEqual(state);
  });

  it("ignores invalid enums, pagination and malformed values", () => {
    const parsed = parseReportUrlState(
      new URLSearchParams({
        view: "invalid",
        range: "forever",
        format: "docx",
        sort_order: "sideways",
        page: "0",
        page_size: "999",
        quarter: "Q5",
      }),
    );
    expect(parsed).toEqual(DEFAULT_REPORT_STATE);
  });
});

describe("reports config builder", () => {
  it("maps URL filters to backend snake_case fields and integer paise", () => {
    const state = {
      ...DEFAULT_REPORT_STATE,
      templateId: transactionTemplate.id,
      name: "UPI report",
      dateBasis: "captured_at",
      range: "custom" as const,
      startDate: "2026-11-01",
      endDate: "2026-11-26",
      paymentMethod: "UPI",
      customerReference: "cust-1",
      minAmount: "12.34",
      maxAmount: "not-a-number",
      columns: ["payment_id"],
      grouping: "month",
      format: "pdf" as const,
      comparison: true,
    };

    const config = reportConfigFromState(state, transactionTemplate);
    expect(config).toMatchObject({
      template_id: "transaction_report",
      name: "UPI report",
      range_key: "custom",
      start_date: "2026-11-01",
      end_date: "2026-11-26",
      date_basis: "captured_at",
      export_format: "pdf",
      include_comparison: true,
    });
    expect(config.filters).toEqual({
      payment_method: "UPI",
      customer_reference: "cust-1",
      min_amount_paise: 1234,
    });
  });

  it("uses FY and quarter instead of a relative range", () => {
    const config = reportConfigFromState(
      {
        ...DEFAULT_REPORT_STATE,
        range: "30d",
        financialYear: "FY2025-26",
        quarter: "Q2",
        templateId: transactionTemplate.id,
      },
      transactionTemplate,
    );
    expect(config.range_key).toBeNull();
    expect(config.financial_year).toBe("FY2025-26");
    expect(config.quarter).toBe("Q2");
  });

  it("clears filters and groupings unsupported by the selected template", () => {
    const next = reportTemplateState(
      {
        ...DEFAULT_REPORT_STATE,
        templateId: "other",
        settlementStatus: "completed",
        refundStatus: "processed",
        minAmount: "10",
        taxCategory: "GST",
        grouping: "tax_category",
        dateBasis: "tax_period",
        columns: ["payment_id", "unknown"],
      },
      transactionTemplate,
    );
    expect(next.settlementStatus).toBe("");
    expect(next.refundStatus).toBe("");
    expect(next.minAmount).toBe("10");
    expect(next.taxCategory).toBe("");
    expect(next.grouping).toBe("none");
    expect(next.dateBasis).toBe("captured_at");
    expect(next.columns).toEqual(["payment_id"]);
    expect(next.page).toBe(1);
  });

  it("builds deterministic cache keys from report configs", () => {
    const config = reportConfigFromState(DEFAULT_REPORT_STATE, transactionTemplate);
    expect(reportConfigKey(config)).toBe(JSON.stringify(config));
    expect(reportConfigKey({ ...config, export_format: "xlsx" })).not.toBe(reportConfigKey(config));
  });
});
