import { describe, expect, it } from "vitest";
import { taxQuerySuffix } from "@/lib/api/tax";
import {
  DEFAULT_TAX_STATE,
  activeTaxFilterCount,
  hasActiveTaxFilters,
  isTaxStateFiltered,
  isValidTaxCustomRange,
  parseTaxUrlState,
  serializeTaxState,
  taxApiParams,
  taxBucketFilter,
  taxComplianceApiParams,
  taxComplianceParamsWithDefaultFiscal,
  taxDefaultView,
  taxStateToApiParams,
  validateTaxFilters,
  resolveDefaultFinancialYear,
} from "@/lib/data/tax";

describe("tax URL state", () => {
  it("uses authoritative defaults for missing parameters", () => {
    expect(parseTaxUrlState(new URLSearchParams())).toEqual(DEFAULT_TAX_STATE);
    expect(taxDefaultView()).toEqual(DEFAULT_TAX_STATE);
    expect(isTaxStateFiltered(DEFAULT_TAX_STATE)).toBe(false);
    expect(hasActiveTaxFilters(DEFAULT_TAX_STATE)).toBe(false);
  });

  it("round-trips a filtered, sorted and paginated state", () => {
    const state = {
      ...DEFAULT_TAX_STATE,
      period: "2026-11",
      range: "custom" as const,
      startDate: "2026-11-01",
      endDate: "2026-11-26",
      dateBasis: "tax_period" as const,
      granularity: "week" as const,
      referenceType: "invoice" as const,
      search: "GST-102",
      referenceId: "INV-1",
      minAmountPaise: 1_000,
      maxAmountPaise: 50_000,
      sortBy: "total_tax_paise" as const,
      sortOrder: "asc" as const,
      page: 3,
      pageSize: 50 as const,
    };

    const parsed = parseTaxUrlState(serializeTaxState(state));

    expect(parsed).toEqual(state);
    expect(isTaxStateFiltered(parsed)).toBe(true);
    expect(activeTaxFilterCount(parsed)).toBeGreaterThan(0);
    expect(validateTaxFilters(parsed)).toBeNull();
  });

  it("rejects invalid periods, custom ranges and inverted amount bounds", () => {
    expect(validateTaxFilters({ ...DEFAULT_TAX_STATE, period: "2026-13" })).toContain("YYYY-MM");
    expect(isValidTaxCustomRange("2026-11-26", "2026-11-26")).toBe(false);
    expect(isValidTaxCustomRange("2026-11-01", "2026-11-26")).toBe(true);
    expect(validateTaxFilters({ ...DEFAULT_TAX_STATE, range: "custom", startDate: "2026-11-26", endDate: "2026-11-01" })).toContain("Custom range");
    expect(validateTaxFilters({ ...DEFAULT_TAX_STATE, minAmountPaise: 9_000, maxAmountPaise: 1_000 })).toContain("Minimum amount");
  });

  it("ignores malformed enum, amount and pagination values", () => {
    const params = new URLSearchParams({
      range: "invalid",
      date_basis: "updated_at",
      granularity: "year",
      reference_type: "unknown",
      min_amount_paise: "not-a-number",
      page: "0",
      page_size: "999",
      sort_order: "sideways",
    });

    expect(parseTaxUrlState(params)).toEqual(DEFAULT_TAX_STATE);
  });

  it("maps URL filters to exact backend snake_case query names", () => {
    const state = {
      ...DEFAULT_TAX_STATE,
      period: "2026-11",
      referenceType: "invoice" as const,
      search: "GST 1",
      referenceId: "INV-1",
      minAmountPaise: 500,
      maxAmountPaise: 5_000,
      page: 2,
      pageSize: 10 as const,
    };
    const params = taxApiParams(state);
    const suffix = taxQuerySuffix(params);

    expect(params).toEqual(taxStateToApiParams(state));
    expect(params).toMatchObject({
      period: "2026-11",
      referenceType: "invoice",
      search: "GST 1",
      referenceId: "INV-1",
      minAmountPaise: 500,
      maxAmountPaise: 5_000,
      page: 2,
      pageSize: 10,
    });
    expect(suffix).toContain("period=2026-11");
    expect(suffix).toContain("reference_type=invoice");
    expect(suffix).toContain("reference_id=INV-1");
    expect(suffix).toContain("min_amount_paise=500");
    expect(suffix).toContain("search=GST+1");
    expect(suffix).not.toContain("range=");
  });

  it("omits default, empty and all-valued query parameters", () => {
    expect(taxQuerySuffix(taxApiParams(DEFAULT_TAX_STATE))).toBe(
      "?range=30d&date_basis=created_at&granularity=month&page=1&page_size=25&sort_by=created_at&sort_order=desc",
    );
    expect(serializeTaxState(DEFAULT_TAX_STATE).toString()).toBe("");
  });

  it("turns a clicked trend bucket into a custom range", () => {
    expect(taxBucketFilter("2026-11-01T00:00:00Z", "day", DEFAULT_TAX_STATE)).toMatchObject({
      period: "",
      range: "custom",
      startDate: "2026-11-01",
      endDate: "2026-11-02",
      page: 1,
    });
  });
});

describe("tax compliance URL state", () => {
  it("round-trips workspace view, financial year, quarter and compliance filters", () => {
    const state = {
      ...DEFAULT_TAX_STATE,
      view: "reconciliation" as const,
      financialYear: "2026-27",
      quarter: "Q2" as const,
      dateBasis: "issued_at" as const,
      paymentMethod: "upi",
      invoiceStatus: "paid",
      settlementId: "set_1",
      refundId: "rfnd_1",
      reconciliationStatus: "difference_detected" as const,
      dataQualityStatus: "missing_evidence" as const,
      reviewStatus: "under_review" as const,
    };
    const parsed = parseTaxUrlState(serializeTaxState(state));

    expect(parsed).toEqual(state);
    expect(validateTaxFilters(parsed)).toBeNull();
    expect(serializeTaxState(parsed).get("view")).toBe("reconciliation");
    expect(serializeTaxState(parsed).get("quarter")).toBe("Q2");
  });

  it("uses financial year as authoritative over period and range filters", () => {
    const params = taxComplianceApiParams({
      ...DEFAULT_TAX_STATE,
      period: "2026-10",
      range: "custom",
      startDate: "2026-10-01",
      endDate: "2026-10-31",
      financialYear: "2026-27",
      quarter: "Q2",
      paymentMethod: "card",
      invoiceStatus: "paid",
      settlementId: "set_2",
      refundId: "rfnd_2",
      reconciliationStatus: "requires_review",
      dataQualityStatus: "review_required",
    });
    const suffix = taxQuerySuffix(params);

    expect(params.period).toBeUndefined();
    expect(params.range).toBeUndefined();
    expect(params.startDate).toBeUndefined();
    expect(params.endDate).toBeUndefined();
    expect(suffix).toContain("financial_year=2026-27");
    expect(suffix).toContain("quarter=Q2");
    expect(suffix).toContain("payment_method=card");
    expect(suffix).toContain("invoice_status=paid");
    expect(suffix).toContain("settlement_id=set_2");
    expect(suffix).toContain("refund_id=rfnd_2");
    expect(suffix).toContain("reconciliation_status=requires_review");
    expect(suffix).toContain("data_quality_status=review_required");
  });

  it("applies a default financial year without combining it with range filters", () => {
    const params = taxComplianceParamsWithDefaultFiscal(taxComplianceApiParams(DEFAULT_TAX_STATE), "2026-27");
    const suffix = taxQuerySuffix(params);

    expect(params.financialYear).toBe("2026-27");
    expect(params.range).toBeUndefined();
    expect(params.period).toBeUndefined();
    expect(params.startDate).toBeUndefined();
    expect(params.endDate).toBeUndefined();
    expect(suffix).toContain("financial_year=2026-27");
    expect(suffix).not.toContain("range=");
  });

  it("validates financial year and quarter combinations", () => {
    expect(validateTaxFilters({ ...DEFAULT_TAX_STATE, quarter: "Q1" })).toContain("financial year");
    expect(validateTaxFilters({ ...DEFAULT_TAX_STATE, financialYear: "2026-27", period: "2026-10" })).toContain("cannot be combined");
    expect(validateTaxFilters({ ...DEFAULT_TAX_STATE, financialYear: "2026-27", range: "365d" })).toContain("cannot be combined");
    expect(validateTaxFilters({ ...DEFAULT_TAX_STATE, financialYear: "2026-27" })).toBeNull();
  });

  it("resolves the current financial year from authoritative cohort metrics", () => {
    expect(resolveDefaultFinancialYear({ metrics: { current_financial_year: "2026-27" }, items: [] })).toBe("2026-27");
    expect(resolveDefaultFinancialYear({ metrics: {}, items: [{ key: "2025-26" }] })).toBe("2025-26");
    expect(resolveDefaultFinancialYear(null)).toBe("");
  });
});
