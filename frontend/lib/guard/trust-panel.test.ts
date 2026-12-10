import { describe, expect, it } from "vitest";
import { GUARD_SYNTHETIC_NOTICE } from "@/lib/api/guard";
import {
  GUARD_NOT_EVALUATED_TEXT,
  GUARD_TRUST_NOTICE,
  guardDecisionVariant,
  guardHumanize,
  parseGuardTrustMetadata,
} from "@/lib/guard/trust-panel";

const metadata = {
  validation_id: "guard_1",
  final_decision: "ALLOW_WITH_LIMITATIONS",
  evidence_coverage_bps: 8500,
  amounts_checked: 2,
  citations_checked: 3,
  unsupported_claims_removed: 1,
  limitations: ["Review-only"],
  has_critical_failure: false,
  evaluated_by_current_policy: true,
};

describe("phase 22 guard trust metadata", () => {
  it("uses the exact synthetic notice and legacy response label", () => {
    expect(GUARD_TRUST_NOTICE).toBe(GUARD_SYNTHETIC_NOTICE);
    expect(GUARD_NOT_EVALUATED_TEXT).toBe("Not evaluated by current guard policy");
  });

  it("parses nested assistant validation metadata", () => {
    expect(parseGuardTrustMetadata({ guard: metadata })).toMatchObject(metadata);
  });

  it("parses flat validation metadata and preserves pass-through fields", () => {
    expect(parseGuardTrustMetadata({ ...metadata, policy_version: "guard-policy-v1" })).toMatchObject({
      validation_id: "guard_1",
      policy_version: "guard-policy-v1",
    });
  });

  it("rejects malformed or incomplete metadata", () => {
    expect(parseGuardTrustMetadata(null)).toBeNull();
    expect(parseGuardTrustMetadata({})).toBeNull();
    expect(parseGuardTrustMetadata({ ...metadata, evidence_coverage_bps: 10001 })).toBeNull();
  });

  it("maps decisions to review variants and humanizes literals", () => {
    expect(guardDecisionVariant("ALLOW_SUPPORTED")).toBe("success");
    expect(guardDecisionVariant("REQUIRE_CLARIFICATION")).toBe("warning");
    expect(guardDecisionVariant("ABSTAIN")).toBe("danger");
    expect(guardDecisionVariant("OTHER")).toBe("primary");
    expect(guardHumanize("BLOCK_INVALID_RESPONSE")).toBe("Block Invalid Response");
  });
});
