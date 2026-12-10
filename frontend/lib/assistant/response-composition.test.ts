import { describe, expect, it } from "vitest";
import { responseBlockSchema, responseEnvelopeSchema, safeSourcePath } from "./response-composition";

describe("composition contract", () => {
  it("accepts a version-one paragraph and rejects unsupported versions", () => {
    const response = {
      schema_version: "1", message_id: "message", conversation_id: "conversation",
      response_status: "completed", response_mode: "concise", resolved_intent: "definition",
      generated_at: "2026-12-05T12:00:00Z", data_as_of: null,
      blocks: [{ type: "paragraph", id: "intro", text: "A settlement records the payout.", evidence_refs: [] }],
      facts: [], datasets: [], evidence_references: [], validation_summary: "not_applicable",
      generation_origin: "deterministic",
    };
    expect(responseEnvelopeSchema.safeParse(response).success).toBe(true);
    expect(responseEnvelopeSchema.safeParse({ ...response, schema_version: "2" }).success).toBe(false);
    expect(responseBlockSchema.safeParse({ type: "script", id: "bad", evidence_refs: [] }).success).toBe(false);
  });

  it("only links to allowlisted local evidence paths", () => {
    expect(safeSourcePath("/settlements/set-1/breakdown")).toBe("/settlements/set-1/breakdown");
    for (const unsafe of ["//evil.test", "javascript:alert(1)", "/transactions/%2e%2e", "/api/private", "/documents\\evil.test"]) {
      expect(safeSourcePath(unsafe)).toBeUndefined();
    }
  });
});
