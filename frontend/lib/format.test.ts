import { describe, expect, it } from "vitest";
import {
  formatBps,
  formatCompactINR,
  formatDateIST,
  formatDateTimeIST,
  formatINR,
  formatPaise,
  formatPercent,
  formatReference,
  formatRelativeTime,
  formatSignedPaise,
} from "@/lib/format";

describe("financial formatting", () => {
  it("formats integer paise without floating-point drift", () => {
    expect(formatINR(123456789)).toBe("₹12,34,567.89");
    expect(formatINR(123456700)).toBe("₹12,34,567");
    expect(formatINR(-250050)).toBe("-₹2,500.50");
    expect(formatPaise(150)).toBe("₹1.50");
  });

  it("formats compact and signed values deterministically", () => {
    expect(formatCompactINR(12345678900)).toBe("₹12.3Cr");
    expect(formatCompactINR(250000000)).toBe("₹25L");
    expect(formatSignedPaise(245099)).toBe("+₹2,450.99");
    expect(formatSignedPaise(-245099)).toBe("-₹2,450.99");
    expect(formatPercent(8.42)).toBe("8.4%");
    expect(formatPercent(8.42, { signed: true, digits: 2 })).toBe("+8.42%");
  });

  it("formats integer basis points as exact percentages", () => {
    expect(formatBps(0)).toBe("0.00%");
    expect(formatBps(50)).toBe("0.50%");
    expect(formatBps(1234)).toBe("12.34%");
    expect(formatBps(1234, { signed: true })).toBe("+12.34%");
    expect(formatBps(-1234)).toBe("-12.34%");
    expect(formatBps(1234, { digits: 1 })).toBe("12.3%");
  });

  it("formats references and nullish values safely", () => {
    expect(formatReference(null)).toBe("—");
    expect(formatReference("UTR-42")).toBe("UTR-42");
    expect(formatDateTimeIST(null)).toBe("—");
    expect(formatDateIST(undefined)).toBe("—");
  });

  it("renders IST dates and relative time", () => {
    const instant = new Date("2026-01-15T09:30:00.000Z");
    expect(formatDateTimeIST(instant)).toContain("15 Jan");
    expect(formatDateTimeIST(instant)).toContain("03:00");
    expect(formatRelativeTime(new Date("2026-01-15T10:00:00.000Z"), new Date("2026-01-15T10:01:00.000Z").getTime())).toContain("minute");
  });
});
