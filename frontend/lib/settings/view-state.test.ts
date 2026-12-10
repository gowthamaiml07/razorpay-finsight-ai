import { describe, expect, it } from "vitest";
import { DEFAULT_SETTINGS_VIEW, SETTINGS_VIEWS } from "@/lib/settings/constants";
import { parseSettingsView, parseSettingsViewFromSearch, replaceSettingsView, settingsViewHref } from "@/lib/settings/view-state";

describe("phase 15 settings view state", () => {
  it("defaults to the simulation view when no view is supplied", () => {
    expect(DEFAULT_SETTINGS_VIEW).toBe("simulation");
    expect(parseSettingsView(null)).toBe("simulation");
    expect(parseSettingsView("")).toBe("simulation");
    expect(parseSettingsViewFromSearch("")).toBe("simulation");
  });

  it("accepts all declared views", () => {
    for (const view of SETTINGS_VIEWS) {
      expect(parseSettingsView(view)).toBe(view);
      expect(settingsViewHref(view)).toBe(`/settings?view=${view}`);
    }
  });

  it("falls back for unknown or repeated values", () => {
    expect(parseSettingsView("not-a-view")).toBe("simulation");
    expect(parseSettingsView(["general", "simulation"])).toBe("general");
    expect(parseSettingsViewFromSearch("?view=unknown&page=2")).toBe("simulation");
  });

  it("preserves unrelated query parameters while replacing the view", () => {
    const next = replaceSettingsView("?page=2&sort=recent&view=simulation", "activity");
    const params = new URLSearchParams(next.split("?")[1] ?? "");
    expect(params.get("page")).toBe("2");
    expect(params.get("sort")).toBe("recent");
    expect(params.get("view")).toBe("activity");
  });
});
