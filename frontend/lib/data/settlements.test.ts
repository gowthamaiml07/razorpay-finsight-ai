import { describe, expect, it } from "vitest";
import {
  SETTLEMENT_DEFAULT_DATE_BASIS,
  SETTLEMENT_DEFAULT_PAGE,
  SETTLEMENT_DEFAULT_PAGE_SIZE,
  SETTLEMENT_DEFAULT_RANGE,
  SETTLEMENT_GRANULARITY_OPTIONS,
  formatPaiseAsRupeeInput,
  parseRupeesToPaise,
  parseSettlementUrlState,
  settlementActiveFilters,
  settlementApiParams,
  settlementBucketFilter,
  settlementIstBoundary,
  settlementSearchParams,
  settlementToggleFilter,
  validateCustomRange,
  validateSettlementFilters,
} from "@/lib/data/settlements";

describe("settlement URL state", () => {
  it("uses authoritative defaults for an empty URL", () => {
    const state = parseSettlementUrlState(new URLSearchParams());
    expect(state).toMatchObject({
      range: SETTLEMENT_DEFAULT_RANGE,
      dateBasis: SETTLEMENT_DEFAULT_DATE_BASIS,
      status: "all",
      reconciliation: "all",
      discrepancy: "all",
      scheduled: "all",
      page: SETTLEMENT_DEFAULT_PAGE,
      pageSize: SETTLEMENT_DEFAULT_PAGE_SIZE,
      sortOrder: "desc",
      granularity: "day",
    });
  });

  it("parses and sanitizes persisted filters", () => {
    const state = parseSettlementUrlState(
      new URLSearchParams(
        "range=custom&start_date=2026-11-01&end_date=2026-11-24&date_basis=completed_at&status=completed&search=settle&min_amount=1200.50&max_amount=9000&reconciliation=payout_shortfall&discrepancy=shortfall&scheduled=upcoming&page=3&page_size=50&sort_by=actual_payout_paise&sort_order=asc&granularity=week",
      ),
    );
    expect(state).toMatchObject({
      range: "custom",
      startDate: "2026-11-01",
      endDate: "2026-11-24",
      dateBasis: "completed_at",
      status: "completed",
      search: "settle",
      minAmount: "1200.50",
      maxAmount: "9000",
      reconciliation: "payout_shortfall",
      discrepancy: "shortfall",
      scheduled: "upcoming",
      page: 3,
      pageSize: 50,
      sortBy: "actual_payout_paise",
      sortOrder: "asc",
      granularity: "week",
    });
  });

  it("rejects invalid enum, date, page and sort values without throwing", () => {
    const state = parseSettlementUrlState(
      new URLSearchParams(
        "range=unknown&start_date=2026-99-99&end_date=nope&date_basis=nope&status=nope&reconciliation=nope&discrepancy=nope&scheduled=nope&page=-5&page_size=0&sort_by=secret&sort_order=sideways&granularity=hour",
      ),
    );
    expect(state.range).toBe(SETTLEMENT_DEFAULT_RANGE);
    expect(state.startDate).toBe("");
    expect(state.endDate).toBe("");
    expect(state.dateBasis).toBe(SETTLEMENT_DEFAULT_DATE_BASIS);
    expect(state.status).toBe("all");
    expect(state.reconciliation).toBe("all");
    expect(state.discrepancy).toBe("all");
    expect(state.scheduled).toBe("all");
    expect(state.page).toBe(1);
    expect(state.pageSize).toBe(SETTLEMENT_DEFAULT_PAGE_SIZE);
    expect(state.sortBy).toBe("settlement_date");
    expect(state.sortOrder).toBe("desc");
    expect(state.granularity).toBe("day");
  });

  it("writes only non-default values back to the URL", () => {
    const state = parseSettlementUrlState(
      new URLSearchParams("range=30d&status=pending&page=2&sort_order=desc&search=abc"),
    );
    const params = settlementSearchParams(state);
    expect(params.get("range")).toBeNull();
    expect(params.get("sort_order")).toBeNull();
    expect(params.get("status")).toBe("pending");
    expect(params.get("page")).toBe("2");
    expect(params.get("search")).toBe("abc");
  });

  it("exposes active filters for badges", () => {
    const state = parseSettlementUrlState(
      new URLSearchParams("status=completed&min_amount=100&reconciliation=matched&search=SET"),
    );
    expect(settlementActiveFilters(state).map((filter) => filter.key)).toEqual([
      "status",
      "reconciliation",
      "search",
      "minAmount",
    ]);
  });
});

describe("settlement amount conversion", () => {
  it("converts displayed rupees to integer paise without floating point rounding", () => {
    expect(parseRupeesToPaise("1")).toBe(100);
    expect(parseRupeesToPaise("1.5")).toBe(150);
    expect(parseRupeesToPaise("1200.05")).toBe(120_005);
    expect(parseRupeesToPaise("00012.30")).toBe(1230);
    expect(formatPaiseAsRupeeInput(120_005)).toBe("1200.05");
    expect(formatPaiseAsRupeeInput(150)).toBe("1.50");
    expect(formatPaiseAsRupeeInput(null)).toBe("");
  });

  it("rejects malformed, negative and unsafe amounts", () => {
    expect(parseRupeesToPaise("")).toBeNull();
    expect(parseRupeesToPaise("-1")).toBeNull();
    expect(parseRupeesToPaise("1.234")).toBeNull();
    expect(parseRupeesToPaise("1,000")).toBeNull();
    expect(parseRupeesToPaise("999999999999999999999")).toBeNull();
  });
});

describe("settlement API params", () => {
  it("maps rupee filters and named ranges to the backend contract", () => {
    const state = parseSettlementUrlState(
      new URLSearchParams("range=7d&status=failed&min_amount=99.50&max_amount=500&scheduled=upcoming&granularity=week"),
    );
    expect(settlementApiParams(state)).toMatchObject({
      range: "7d",
      status: "failed",
      minAmountPaise: 9950,
      maxAmountPaise: 50_000,
      scheduledStatus: "upcoming",
      granularity: "week",
    });
  });

  it("omits custom dates for named ranges and converts custom dates to UTC boundaries", () => {
    const named = parseSettlementUrlState(new URLSearchParams("range=30d&start_date=2026-01-01&end_date=2026-01-02"));
    expect(settlementApiParams(named).startDate).toBeUndefined();
    expect(settlementIstBoundary("2026-11-24")).toBe("2026-11-23T18:30:00.000Z");
    expect(settlementIstBoundary("2026-11-24", true)).toBe("2026-11-24T18:30:00.000Z");

    const custom = parseSettlementUrlState(
      new URLSearchParams("range=custom&start_date=2026-11-01&end_date=2026-11-24"),
    );
    expect(settlementApiParams(custom)).toMatchObject({
      range: "custom",
      startDate: "2026-10-31T18:30:00.000Z",
      endDate: "2026-11-24T18:30:00.000Z",
    });
  });

  it("caps persisted page size to the backend limit", () => {
    const state = parseSettlementUrlState(new URLSearchParams("page_size=500"));
    expect(state.pageSize).toBe(200);
    expect(validateCustomRange("2026-11-24", "2026-11-24")).toBeNull();
  });

  it("validates ranges and amount bounds", () => {
    expect(validateCustomRange("2026-11-25", "2026-11-24")).toContain("on or after");
    expect(validateCustomRange("2026-01-01", "2027-03-01")).toContain("366");
    expect(validateCustomRange("2026-11-01", "2026-11-24")).toBeNull();

    const invalidAmounts = parseSettlementUrlState(new URLSearchParams("min_amount=500&max_amount=100"));
    expect(validateSettlementFilters(invalidAmounts)).toContain("Minimum amount");
    const invalidFormat = parseSettlementUrlState(new URLSearchParams("max_amount=abc"));
    expect(validateSettlementFilters(invalidFormat)).toContain("maximum amount");
  });

  it("toggles chart-driven filters back to all", () => {
    expect(settlementToggleFilter("all", "completed")).toBe("completed");
    expect(settlementToggleFilter("completed", "completed")).toBe("all");
    expect(SETTLEMENT_GRANULARITY_OPTIONS.map((option) => option.value)).toEqual(["day", "week", "month"]);
  });

  it("maps trend buckets to inclusive custom date ranges in IST", () => {
    expect(settlementBucketFilter("2026-11-23T18:30:00.000Z", "day")).toEqual({
      range: "custom",
      startDate: "2026-11-24",
      endDate: "2026-11-25",
      page: 1,
    });
    expect(settlementBucketFilter("2026-11-22T18:30:00.000Z", "week")).toMatchObject({
      startDate: "2026-11-23",
      endDate: "2026-11-30",
    });
    expect(settlementBucketFilter("2026-10-31T18:30:00.000Z", "month")).toMatchObject({
      startDate: "2026-11-01",
      endDate: "2026-12-01",
    });
  });
});
