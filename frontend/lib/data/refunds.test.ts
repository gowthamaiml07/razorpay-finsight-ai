import { describe, expect, it } from "vitest";
import { refundQuerySuffix } from "@/lib/api/refunds";
import {
  DEFAULT_REFUND_STATE,
  isRefundStateFiltered,
  isValidCustomRange,
  parseRefundState,
  refundStateToApiParams,
  serializeRefundState,
  validateRefundState,
} from "@/lib/data/refunds";

describe("refund URL state", () => {
  it("uses authoritative defaults for missing parameters", () => {
    expect(parseRefundState(new URLSearchParams())).toEqual(DEFAULT_REFUND_STATE);
    expect(isRefundStateFiltered(DEFAULT_REFUND_STATE)).toBe(false);
  });

  it("round-trips a filtered, sorted and paginated state", () => {
    const state = {
      ...DEFAULT_REFUND_STATE,
      range: "custom" as const,
      startDate: "2026-11-01",
      endDate: "2026-11-26",
      dateBasis: "processed_at" as const,
      rateBasis: "count" as const,
      granularity: "week" as const,
      search: "RFD-102",
      status: "failed" as const,
      refundType: "partial" as const,
      paymentMethod: "UPI",
      reason: "Duplicate payment",
      paymentId: "pay_1",
      settlementReference: "set_1",
      invoiceReference: "INV-1",
      minAmountPaise: 1_000,
      maxAmountPaise: 50_000,
      deductionStatus: "requires_review" as const,
      sortBy: "amount_paise" as const,
      sortOrder: "asc" as const,
      page: 3,
      pageSize: 50 as const,
    };

    const parsed = parseRefundState(serializeRefundState(state));

    expect(parsed).toEqual(state);
    expect(isRefundStateFiltered(parsed)).toBe(true);
    expect(validateRefundState(parsed)).toBeNull();
  });

  it("rejects invalid custom ranges and inverted amount bounds", () => {
    expect(isValidCustomRange("2026-11-26", "2026-11-26")).toBe(false);
    expect(isValidCustomRange("2026-11-01", "2026-11-26")).toBe(true);

    const invalidRange = { ...DEFAULT_REFUND_STATE, range: "custom" as const, startDate: "2026-11-26", endDate: "2026-11-01" };
    expect(validateRefundState(invalidRange)).toContain("Custom range");

    const invalidAmounts = { ...DEFAULT_REFUND_STATE, minAmountPaise: 9_000, maxAmountPaise: 1_000 };
    expect(validateRefundState(invalidAmounts)).toContain("Minimum amount");
  });

  it("ignores malformed enum, amount and pagination values", () => {
    const params = new URLSearchParams({
      range: "invalid",
      status: "unknown",
      min_amount_paise: "not-a-number",
      page: "0",
      page_size: "999",
      sort_order: "sideways",
    });

    expect(parseRefundState(params)).toEqual(DEFAULT_REFUND_STATE);
  });

  it("maps URL filters to exact backend snake_case query names", () => {
    const state = {
      ...DEFAULT_REFUND_STATE,
      range: "7d" as const,
      dateBasis: "status_updated_at" as const,
      rateBasis: "count" as const,
      status: "pending" as const,
      refundType: "full" as const,
      paymentId: "pay 1",
      minAmountPaise: 500,
      page: 2,
      pageSize: 10 as const,
    };

    expect(refundStateToApiParams(state)).toMatchObject({
      range: "7d",
      dateBasis: "status_updated_at",
      rateBasis: "count",
      refundStatus: "pending",
      refundType: "full",
      paymentId: "pay 1",
      minAmountPaise: 500,
      page: 2,
      pageSize: 10,
    });
    expect(refundQuerySuffix(refundStateToApiParams(state))).toContain("refund_status=pending");
    expect(refundQuerySuffix(refundStateToApiParams(state))).toContain("payment_id=pay+1");
    expect(refundQuerySuffix(refundStateToApiParams(state))).not.toMatch(/[?&]status=pending/);
  });

  it("omits default, empty and all-valued query parameters", () => {
    expect(refundQuerySuffix(refundStateToApiParams(DEFAULT_REFUND_STATE))).toBe(
      "?range=30d&date_basis=created_at&rate_basis=amount&granularity=day&page=1&page_size=25&sort_by=initiated_at&sort_order=desc",
    );
  });
});
