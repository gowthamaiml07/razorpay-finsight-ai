import { describe, expect, it } from "vitest";
import {
  ASSISTANT_VIEW_IDS,
  DEFAULT_ASSISTANT_VIEW,
  assistantViewHref,
  parseAssistantView,
} from "@/lib/assistant/view-state";

describe("assistant view state", () => {
  it("exposes only the approved workspace views", () => {
    expect(ASSISTANT_VIEW_IDS).toEqual(["conversation", "activity", "saved", "diagnostics"]);
    expect(DEFAULT_ASSISTANT_VIEW).toBe("conversation");
  });

  it("falls back safely for invalid view values", () => {
    for (const value of [null, undefined, "", "unknown", "CONVERSATION"]) {
      expect(parseAssistantView(value)).toBe("conversation");
    }
    for (const view of ASSISTANT_VIEW_IDS) {
      expect(parseAssistantView(view)).toBe(view);
    }
  });

  it("builds URL-persisted assistant links", () => {
    expect(assistantViewHref("activity")).toBe("/assistant?view=activity");
    expect(assistantViewHref("saved")).toBe("/assistant?view=saved");
    expect(assistantViewHref("conversation", "conv/1")).toBe(
      "/assistant/conv%2F1?view=conversation",
    );
  });
});
