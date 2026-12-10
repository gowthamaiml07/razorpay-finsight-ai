import { describe, expect, it } from "vitest";
import {
  DEFAULT_KNOWLEDGE_VIEW,
  KNOWLEDGE_VIEW_IDS,
  knowledgeViewHref,
  parseKnowledgeView,
} from "@/lib/rag/view-state";

describe("phase 20 knowledge view state", () => {
  it("defaults to overview when no view is supplied", () => {
    expect(DEFAULT_KNOWLEDGE_VIEW).toBe("overview");
    expect(parseKnowledgeView(null)).toBe("overview");
    expect(parseKnowledgeView(undefined)).toBe("overview");
    expect(parseKnowledgeView("")).toBe("overview");
    expect(parseKnowledgeView("not-a-view")).toBe("overview");
  });

  it("accepts every declared view and builds canonical hrefs", () => {
    expect(KNOWLEDGE_VIEW_IDS).toEqual(["overview", "sources", "retrieval", "answers", "evaluation", "diagnostics"]);
    for (const view of KNOWLEDGE_VIEW_IDS) {
      expect(parseKnowledgeView(view)).toBe(view);
      expect(knowledgeViewHref(view)).toBe(`/knowledge?view=${view}`);
    }
  });
});
