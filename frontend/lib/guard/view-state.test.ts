import { describe, expect, it } from "vitest";
import {
  DEFAULT_GUARD_URL_STATE,
  GUARD_VIEW_IDS,
  guardDetailHref,
  guardHref,
  guardUrlStateToParams,
  parseGuardSort,
  parseGuardUrlState,
  parseGuardView,
} from "@/lib/guard/view-state";

describe("phase 22 guard view state", () => {
  it("defaults invalid values to the overview state", () => {
    expect(parseGuardView(null)).toBe("overview");
    expect(parseGuardView("not-a-view")).toBe("overview");
    expect(parseGuardSort("newest")).toBe("created_desc");
    expect(parseGuardUrlState(null)).toEqual(DEFAULT_GUARD_URL_STATE);
  });

  it("accepts every declared view", () => {
    expect(GUARD_VIEW_IDS).toEqual([
      "overview",
      "validations",
      "claims",
      "citations",
      "conflicts",
      "evaluation",
      "policies",
      "diagnostics",
    ]);
    for (const view of GUARD_VIEW_IDS) expect(parseGuardView(view)).toBe(view);
  });

  it("parses and serializes filters, paging and validation context", () => {
    const params = new URLSearchParams(
      "view=validations&period=7d&status=supported&decision=ALLOW_SUPPORTED&search=settlement&sort=coverage_desc&page=3&page_size=10&validation=guard_1&run=run_1&outcome=TP",
    );
    const state = parseGuardUrlState(params);
    expect(state).toMatchObject({
      view: "validations",
      period: "7d",
      status: "supported",
      decision: "ALLOW_SUPPORTED",
      search: "settlement",
      sort: "coverage_desc",
      page: 3,
      pageSize: 10,
      validationId: "guard_1",
      runId: "run_1",
      outcome: "TP",
    });
    expect(guardUrlStateToParams(state).toString()).toBe(params.toString());
  });

  it("rejects unsupported filter literals and out-of-range pages", () => {
    const state = parseGuardUrlState(
      new URLSearchParams("status=UNKNOWN&decision=UNKNOWN&outcome=UNKNOWN&page=0&page_size=99&sort=random&period=1y"),
    );
    expect(state).toMatchObject({
      status: "all",
      decision: "all",
      outcome: "all",
      page: 1,
      pageSize: 25,
      sort: "created_desc",
      period: "30d",
    });
  });

  it("builds canonical workspace and detail hrefs", () => {
    expect(guardHref(DEFAULT_GUARD_URL_STATE)).toBe("/guard?view=overview");
    expect(guardHref(DEFAULT_GUARD_URL_STATE, { view: "diagnostics" })).toBe("/guard?view=diagnostics");
    const state = parseGuardUrlState(new URLSearchParams("view=overview&period=7d&page=2&validation=guard_1"));
    expect(guardDetailHref("guard_2", state)).toBe("/guard/guard_2?view=validations&period=7d&page=2");
  });
});
