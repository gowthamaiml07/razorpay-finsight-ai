import { describe, expect, it } from "vitest";
import {
  computeInvoicePreview,
  invoiceFormToApiItems,
  parsePercentToBps,
  parseRupeesInputToPaise,
  roundHalfUp,
  toApiTimestamp,
} from "@/lib/invoice-math";

describe("invoice integer arithmetic", () => {
  it("parses rupee strings into integer paise without floating point math", () => {
    expect(parseRupeesInputToPaise("125")).toBe(12_500);
    expect(parseRupeesInputToPaise("₹1,250.05")).toBe(125_005);
    expect(parseRupeesInputToPaise("0.99")).toBe(99);
    expect(parseRupeesInputToPaise("0.999")).toBeNull();
    expect(parseRupeesInputToPaise("1e3")).toBeNull();
    expect(parseRupeesInputToPaise("-5")).toBeNull();
  });

  it("parses percentage rates into basis points", () => {
    expect(parsePercentToBps("18")).toBe(1_800);
    expect(parsePercentToBps("18.5%")).toBe(1_850);
    expect(parsePercentToBps("7.25")).toBe(725);
    expect(parsePercentToBps("100.01")).toBeNull();
  });

  it("rounds half up deterministically", () => {
    expect(roundHalfUp(5n, 10n)).toBe(1n);
    expect(roundHalfUp(4n, 10n)).toBe(0n);
    expect(roundHalfUp(-5n, 10n)).toBe(-1n);
  });

  it("matches backend line and invoice totals", () => {
    const preview = computeInvoicePreview([
      { description: "a", quantity: 2, unitPricePaise: 10_000, discountPaise: 1_000, taxRateBps: 1_800 },
      { description: "b", quantity: 1, unitPricePaise: 5_005, discountPaise: 0, taxRateBps: 1_200 },
    ]);
    expect(preview).toEqual({
      lines: [
        { netPaise: 19_000, taxPaise: 3_420, totalPaise: 22_420 },
        { netPaise: 5_005, taxPaise: 601, totalPaise: 5_606 },
      ],
      subtotalPaise: 25_005,
      discountPaise: 1_000,
      taxPaise: 4_021,
      totalPaise: 28_026,
    });
  });

  it("rejects invalid line arithmetic and form items", () => {
    expect(
      computeInvoicePreview([{ description: "a", quantity: 1, unitPricePaise: 100, discountPaise: 101, taxRateBps: 0 }]),
    ).toBeNull();
    expect(
      invoiceFormToApiItems([
        { description: "a", quantity: "1", unitPrice: "100", discount: "100.01", taxRate: "18" },
      ]),
    ).toBeNull();
  });

  it("converts datetime-local values to UTC ISO timestamps", () => {
    expect(toApiTimestamp("2026-11-24T09:30")).toMatch(/^2026-11-24T.*Z$/);
    expect(toApiTimestamp("not-a-date")).toBeNull();
  });
});
