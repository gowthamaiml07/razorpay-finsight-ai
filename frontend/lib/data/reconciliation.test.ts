import { describe, expect, it } from "vitest";
import {
  DEFAULT_RECONCILIATION_STATE,
  formatPaiseAsRupeesInput,
  parseAmountFilterToPaise,
  parseReconciliationUrlState,
  parseRupeesToPaise,
  reconciliationParamsFromState,
  reconciliationRunRequestFromState,
  reconciliationSearchParams,
} from "@/lib/data/reconciliation";

describe("reconciliation URL state", () => {
  it("uses authoritative defaults for missing parameters", () => {
    expect(parseReconciliationUrlState(new URLSearchParams())).toEqual(DEFAULT_RECONCILIATION_STATE);
    expect(DEFAULT_RECONCILIATION_STATE.view).toBe("overview");
    expect(DEFAULT_RECONCILIATION_STATE.range).toBe("30d");
  });

  it("round-trips a fully filtered workspace state", () => {
    const state = {
      ...DEFAULT_RECONCILIATION_STATE,
      view: "discrepancies" as const,
      range: "custom" as const,
      startDate: "2026-11-01",
      endDate: "2026-11-28",
      status: "shortfall" as const,
      category: "settlement_shortfall" as const,
      entityType: "settlement",
      entityId: "settle-1",
      evidenceStatus: "missing_evidence" as const,
      priority: "high" as const,
      minAmount: "12.34",
      maxAmount: "5000",
      search: "STL-1",
      page: 3,
      pageSize: 50,
      sortBy: "signed_difference_paise" as const,
      sortOrder: "asc" as const,
      resultId: "result-1",
    };
    expect(parseReconciliationUrlState(reconciliationSearchParams(state))).toEqual(state);
  });

  it("ignores invalid enums, dates and pagination", () => {
    const parsed = parseReconciliationUrlState(new URLSearchParams({
      view: "unknown",
      range: "forever",
      status: "not-a-status",
      category: "not-a-category",
      evidence_status: "unknown",
      priority: "urgent",
      start_date: "2026-13-45",
      end_date: "28-11-2026",
      sort_by: "unknown",
      sort_order: "sideways",
      page: "0",
      page_size: "999",
    }));
    expect(parsed).toEqual(DEFAULT_RECONCILIATION_STATE);
  });

  it("maps state filters to integer paise and keeps custom dates authoritative", () => {
    const params = reconciliationParamsFromState({
      ...DEFAULT_RECONCILIATION_STATE,
      range: "custom",
      startDate: "2026-11-01",
      endDate: "2026-11-28",
      status: "shortfall",
      category: "settlement_shortfall",
      entityType: "settlement",
      entityId: "settle-1",
      evidenceStatus: "missing_evidence",
      priority: "high",
      minAmount: "12.34",
      maxAmount: "not-a-number",
      sortBy: "signed_difference_paise",
      sortOrder: "asc",
    });
    expect(params).toEqual({
      range: "custom",
      startDate: "2026-11-01",
      endDate: "2026-11-28",
      status: "shortfall",
      category: "settlement_shortfall",
      entityType: "settlement",
      entityId: "settle-1",
      evidenceStatus: "missing_evidence",
      priority: "high",
      search: undefined,
      minAmountPaise: 1234,
      maxAmountPaise: undefined,
      page: 1,
      pageSize: 25,
      sortBy: "signed_difference_paise",
      sortOrder: "asc",
    });
  });

  it("maps run requests from the active period and entity filters", () => {
    expect(reconciliationRunRequestFromState({
      ...DEFAULT_RECONCILIATION_STATE,
      range: "custom",
      startDate: "2026-11-01",
      endDate: "2026-11-28",
      entityType: "settlement",
      entityId: "settle-1",
    })).toEqual({
      trigger_type: "manual",
      range_key: null,
      start_date: "2026-11-01",
      end_date: "2026-11-28",
      entity_type: "settlement",
      entity_id: "settle-1",
    });
  });
});

describe("reconciliation money parsing", () => {
  it("parses rupee strings to exact integer paise using BigInt", () => {
    expect(parseRupeesToPaise("1234.56")).toBe(123_456n);
    expect(parseRupeesToPaise("0.05")).toBe(5n);
    expect(parseRupeesToPaise("100")).toBe(10_000n);
    expect(parseRupeesToPaise("-12.34", { allowNegative: true })).toBe(-1_234n);
  });

  it("rejects malformed, negative and unsafe amounts", () => {
    expect(parseRupeesToPaise("12.345")).toBeNull();
    expect(parseRupeesToPaise("1e3")).toBeNull();
    expect(parseRupeesToPaise("-1")).toBeNull();
    expect(parseRupeesToPaise("₹100")).toBeNull();
    expect(parseAmountFilterToPaise("99999999999999999999")).toBeNull();
  });

  it("formats integer paise back to a rupee input string", () => {
    expect(formatPaiseAsRupeesInput(123_456)).toBe("1234.56");
    expect(formatPaiseAsRupeesInput(5n)).toBe("0.05");
    expect(formatPaiseAsRupeesInput(-1_200)).toBe("-12");
    expect(formatPaiseAsRupeesInput(null)).toBe("");
  });
});
