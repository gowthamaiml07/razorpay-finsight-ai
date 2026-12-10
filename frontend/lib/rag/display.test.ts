import { describe, expect, it } from "vitest";
import { asArray, asRecord, percent, statusVariant, textValue } from "@/lib/rag/display";

describe("phase 20 RAG display helpers", () => {
  it("normalizes records and arrays", () => {
    expect(asRecord({ status: "ok" })).toEqual({ status: "ok" });
    expect(asRecord([])).toEqual({});
    expect(asRecord(null)).toEqual({});
    expect(asRecord("value")).toEqual({});
    expect(asArray([1, 2])).toEqual([1, 2]);
    expect(asArray({})).toEqual([]);
    expect(asArray(null)).toEqual([]);
  });

  it("formats scalar display values and percentages", () => {
    expect(textValue("settlement")).toBe("settlement");
    expect(textValue(42)).toBe("42");
    expect(textValue(false)).toBe("false");
    expect(textValue(null)).toBe("—");
    expect(textValue({})).toBe("—");
    expect(percent(0)).toBe("0.0%");
    expect(percent(0.875)).toBe("87.5%");
    expect(percent(1)).toBe("100.0%");
  });

  it("maps financial and RAG statuses to badge variants", () => {
    expect(statusVariant("completed")).toBe("success");
    expect(statusVariant("VERIFIED")).toBe("success");
    expect(statusVariant("failed")).toBe("danger");
    expect(statusVariant("provider_unavailable")).toBe("danger");
    expect(statusVariant("queued")).toBe("warning");
    expect(statusVariant("partially_supported")).toBe("warning");
    expect(statusVariant("insufficient_evidence")).toBe("neutral");
    expect(statusVariant("cancelled")).toBe("neutral");
    expect(statusVariant("unknown")).toBe("ai");
    expect(statusVariant(null)).toBe("ai");
  });
});
