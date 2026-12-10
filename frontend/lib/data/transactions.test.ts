import { describe, expect, it } from "vitest";
import {
  parseRupeesToPaise,
  parseTransactionUrlState,
  transactionActiveFilters,
  transactionApiParams,
  transactionBucketFilter,
  transactionDefaultView,
  transactionIstBoundary,
  transactionSearchParams,
  validateCustomRange,
  validateTransactionFilters,
} from "@/lib/data/transactions";

describe("transaction URL state", () => {
  it("uses authoritative defaults for an empty query", () => {
    const state = parseTransactionUrlState(new URLSearchParams());
    expect(state).toMatchObject({
      range: "30d",
      dateBasis: "created_at",
      page: 1,
      pageSize: 25,
      sortBy: "created_at",
      sortOrder: "desc",
      granularity: "day",
      discrepancy: "all",
    });
    expect(transactionDefaultView(state)).toBe(true);
  });

  it("ignores invalid enum and pagination values", () => {
    const state = parseTransactionUrlState(
      new URLSearchParams("range=decade&date_basis=arbitrary&sort_by=invalid&page=-4&page_size=99999&sort_order=sideways"),
    );
    expect(state.range).toBe("30d");
    expect(state.dateBasis).toBe("created_at");
    expect(state.sortBy).toBe("created_at");
    expect(state.sortOrder).toBe("desc");
    expect(state.page).toBe(1);
    expect(state.pageSize).toBe(200);
  });

  it("round-trips filters while omitting defaults", () => {
    const state = parseTransactionUrlState(
      new URLSearchParams("range=7d&status=Failed&payment_method=UPI&min_amount=125.50&page=3&sort_order=asc"),
    );
    const params = transactionSearchParams(state);
    expect(params.get("range")).toBe("7d");
    expect(params.get("status")).toBe("Failed");
    expect(params.get("payment_method")).toBe("UPI");
    expect(params.get("min_amount")).toBe("125.50");
    expect(params.get("page")).toBe("3");
    expect(params.get("sort_order")).toBe("asc");
    expect(params.has("date_basis")).toBe(false);
    expect(params.has("page_size")).toBe(false);
    expect(params.has("discrepancy")).toBe(false);
    expect(transactionDefaultView(state)).toBe(false);
  });

  it("reports active filters and deep-link payment IDs", () => {
    const state = parseTransactionUrlState(new URLSearchParams("payment_id=pay_123&discrepancy=associated"));
    expect(state.paymentId).toBe("pay_123");
    expect(transactionActiveFilters(state).map((filter) => filter.key)).toEqual(["paymentId", "discrepancy"]);
    expect(transactionDefaultView(state)).toBe(false);
  });
});

describe("transaction amounts and validation", () => {
  it("converts rupees to integer paise without floating point arithmetic", () => {
    expect(parseRupeesToPaise("0")).toBe(0);
    expect(parseRupeesToPaise("125")).toBe(12_500);
    expect(parseRupeesToPaise("125.5")).toBe(12_550);
    expect(parseRupeesToPaise("125.05")).toBe(12_505);
    expect(parseRupeesToPaise("125.055")).toBeNull();
    expect(parseRupeesToPaise("-1")).toBeNull();
    expect(parseRupeesToPaise("1e3")).toBeNull();
  });

  it("validates custom ranges and amount bounds", () => {
    expect(validateCustomRange("2026-11-25", "2026-11-25")).toBeNull();
    expect(validateCustomRange("2026-11-26", "2026-11-25")).toBe("End date must be on or after start date.");
    expect(validateCustomRange("2026-11-25", "2028-11-25")).toBe("A custom range may span at most 366 days.");
    expect(validateCustomRange("", "2026-11-25")).toBe("Select both a valid start and end date.");
    const state = parseTransactionUrlState(new URLSearchParams("range=custom&start_date=2026-11-25&end_date=2026-11-25&min_amount=500&max_amount=100"));
    expect(validateTransactionFilters(state)).toBe("Minimum amount must be less than or equal to maximum amount.");
  });
});

describe("transaction date boundaries", () => {
  it("converts a custom IST calendar range to UTC boundaries", () => {
    expect(transactionIstBoundary("2026-11-25")).toBe("2026-11-24T18:30:00.000Z");
    expect(transactionIstBoundary("2026-11-25", true)).toBe("2026-11-25T18:30:00.000Z");
  });

  it("maps chart buckets back to custom IST ranges", () => {
    expect(transactionBucketFilter("2026-11-25T00:30:00Z", "day")).toEqual({
      range: "custom",
      startDate: "2026-11-25",
      endDate: "2026-11-26",
      page: 1,
    });
    expect(transactionBucketFilter("2026-11-25T00:30:00Z", "month")).toEqual({
      range: "custom",
      startDate: "2026-11-25",
      endDate: "2026-12-01",
      page: 1,
    });
  });

  it("sends custom boundaries and integer paise to the API", () => {
    const state = parseTransactionUrlState(
      new URLSearchParams("range=custom&start_date=2026-11-25&end_date=2026-11-25&min_amount=12.50&status=Captured"),
    );
    expect(transactionApiParams(state)).toMatchObject({
      range: "custom",
      startDate: "2026-11-24T18:30:00.000Z",
      endDate: "2026-11-25T18:30:00.000Z",
      minAmountPaise: 1_250,
      status: "Captured",
    });
  });
});
