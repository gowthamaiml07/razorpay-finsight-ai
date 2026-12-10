import { describe, expect, it } from "vitest";
import {
  invoiceActiveFilters,
  invoiceApiParams,
  invoiceBucketFilter,
  invoiceDefaultView,
  invoiceSearchParams,
  parseInvoiceUrlState,
  validateInvoiceFilters,
} from "@/lib/data/invoices";

describe("invoice URL state", () => {
  it("uses authoritative defaults for an empty query", () => {
    const state = parseInvoiceUrlState(new URLSearchParams());
    expect(state).toMatchObject({
      range: "30d",
      dateBasis: "issued_at",
      granularity: "day",
      page: 1,
      pageSize: 25,
      sortBy: "issued_at",
      sortOrder: "desc",
      status: "all",
    });
    expect(invoiceDefaultView(state)).toBe(true);
  });

  it("ignores invalid enum and pagination values", () => {
    const state = parseInvoiceUrlState(
      new URLSearchParams("range=decade&date_basis=arbitrary&sort_by=invalid&page=-4&page_size=99999&sort_order=sideways"),
    );
    expect(state.range).toBe("30d");
    expect(state.dateBasis).toBe("issued_at");
    expect(state.sortBy).toBe("issued_at");
    expect(state.sortOrder).toBe("desc");
    expect(state.page).toBe(1);
    expect(state.pageSize).toBe(200);
  });

  it("round-trips filters and omits defaults", () => {
    const state = parseInvoiceUrlState(
      new URLSearchParams("range=7d&status=overdue&min_amount=125.50&page=3&sort_order=asc"),
    );
    const params = invoiceSearchParams(state);
    expect(params.get("range")).toBe("7d");
    expect(params.get("status")).toBe("overdue");
    expect(params.get("min_amount")).toBe("125.50");
    expect(params.get("page")).toBe("3");
    expect(params.has("date_basis")).toBe(false);
    expect(invoiceApiParams(state)).toMatchObject({
      range: "7d",
      status: "overdue",
      minAmountPaise: 12_550,
      page: 3,
    });
    expect(invoiceActiveFilters(state).map((filter) => filter.key)).toEqual(["status", "minAmount"]);
    expect(invoiceDefaultView(state)).toBe(false);
  });

  it("validates custom ranges and amount bounds", () => {
    const invalidAmount = parseInvoiceUrlState(new URLSearchParams("min_amount=120.999"));
    expect(validateInvoiceFilters(invalidAmount)).toContain("valid minimum amount");
    const reversed = parseInvoiceUrlState(
      new URLSearchParams("range=custom&start_date=2026-11-25&end_date=2026-11-24"),
    );
    expect(validateInvoiceFilters(reversed)).toBe("End date must be on or after start date.");
  });

  it("maps chart bucket clicks to custom explorer ranges", () => {
    expect(invoiceBucketFilter("2026-11-24T00:00:00Z", "day")).toEqual({
      range: "custom",
      startDate: "2026-11-24",
      endDate: "2026-11-25",
      page: 1,
    });
  });
});
