import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { API_BASE_URL, setCsrfToken } from "@/lib/api/client";
import {
  GUARD_ANSWER_STATUSES,
  GUARD_CLAIM_STATUSES,
  GUARD_DECISIONS,
  GUARD_MUTATIONS,
  GUARD_SYNTHETIC_NOTICE,
  guardExportUrl,
  guardPolicyPatchInputSchema,
  guardValidationInputSchema,
  getGuardSummary,
  listGuardValidations,
  patchGuardPolicy,
  validateGuard,
} from "@/lib/api/guard";

const fetchMock = vi.fn();

function jsonResponse(data: unknown, ok = true, status = 200) {
  return { ok, status, json: async () => data };
}

function lastCall() {
  const call = fetchMock.mock.calls.at(-1);
  if (!call) throw new Error("fetch was not called");
  return { url: String(call[0]), init: call[1] as RequestInit };
}

const summaryPayload = {
  notice: GUARD_SYNTHETIC_NOTICE,
  version: "phase22-guard-v1",
  app_version: "1.0.0-phase22",
  period: "30d",
  sample_size: 4,
  total_validations: 4,
  supported_rate_bps: 7500,
  unsupported_claims_removed: 1,
  conflicts_detected: 1,
  average_coverage_bps: 9000,
  critical_failures: 0,
  decision_counts: { ALLOW_SUPPORTED: 3 },
  status_counts: { supported: 3 },
  trend: [],
  charts: {},
};

const validationPayload = {
  notice: GUARD_SYNTHETIC_NOTICE,
  validation_id: "guard_validation_1",
  final_decision: "ALLOW_WITH_LIMITATIONS",
  answer_status: "partially_supported",
  claims: [],
  citations: [],
  conflicts: [],
  metrics: { amounts_checked: 1 },
  limitations: [],
  repaired_response: {},
  evidence_coverage_bps: 8500,
  validation_duration_ms: 12,
  policy_version: "guard-policy-v1",
  evaluated_by_current_policy: true,
  data_cutoff: "2026-11-30T00:00:00Z",
};

describe("guard API client", () => {
  beforeEach(() => {
    fetchMock.mockReset();
    setCsrfToken("node-test-csrf");
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("uses the exact Phase 22 notice and declared literals", () => {
    expect(GUARD_SYNTHETIC_NOTICE).toBe(
      "Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.",
    );
    expect(GUARD_CLAIM_STATUSES).toContain("UNAUTHORIZED_EVIDENCE");
    expect(GUARD_DECISIONS).toContain("BLOCK_INVALID_RESPONSE");
    expect(GUARD_ANSWER_STATUSES).toContain("conflicting_evidence");
    expect(GUARD_MUTATIONS).toContain("cross_merchant_evidence");
    expect(guardExportUrl()).toBe("/api/v1/guard/export?format=csv");
  });

  it("builds authoritative summary and validation URLs", async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(summaryPayload));
    await getGuardSummary("30d");
    expect(lastCall()).toMatchObject({
      url: `${API_BASE_URL}/api/v1/guard/summary?period=30d`,
      init: { method: "GET" },
    });

    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        notice: GUARD_SYNTHETIC_NOTICE,
        items: [],
        total: 0,
        page: 2,
        page_size: 10,
      }),
    );
    await listGuardValidations({
      page: 2,
      page_size: 10,
      status: "supported",
      decision: "ALLOW_SUPPORTED",
      search: "settlement",
      period: "7d",
    });
    expect(lastCall().url).toBe(
      `${API_BASE_URL}/api/v1/guard/validations?page=2&page_size=10&status=supported&decision=ALLOW_SUPPORTED&search=settlement&period=7d`,
    );
  });

  it("validates controlled payload defaults and authoritative output", async () => {
    const parsed = guardValidationInputSchema.parse({
      question: "Check this answer",
      answer_summary: "Payout is 125000 paise.",
      test_mutation: "fabricated_amount",
    });
    expect(parsed.findings).toEqual([]);
    expect(parsed.evidence).toEqual([]);
    expect(parsed.citations).toEqual([]);

    fetchMock.mockResolvedValueOnce(jsonResponse(validationPayload));
    const result = await validateGuard({
      question: "Check this answer",
      answer_summary: "Payout is 125000 paise.",
      test_mutation: "fabricated_amount",
      request_id: "guard-test-1",
    });
    expect(result.notice).toBe(GUARD_SYNTHETIC_NOTICE);
    expect(result.validation_id).toBe("guard_validation_1");
    const call = lastCall();
    expect(call.url).toBe(`${API_BASE_URL}/api/v1/guard/validate`);
    expect(call.init.method).toBe("POST");
    expect((call.init.headers as Record<string, string>)["X-CSRF-Token"]).toBe("node-test-csrf");
    expect(JSON.parse(String(call.init.body))).toMatchObject({
      request_id: "guard-test-1",
      test_mutation: "fabricated_amount",
      findings: [],
    });
  });

  it("allows bounded policy patches only", () => {
    expect(guardPolicyPatchInputSchema.parse({ editable_limits: { max_claims: 32 } })).toEqual({
      editable_limits: { max_claims: 32 },
    });
    expect(() => guardPolicyPatchInputSchema.parse({ critical_rules: [] })).toThrow();
  });

  it("parses policy patch responses from the authoritative endpoint", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        notice: GUARD_SYNTHETIC_NOTICE,
        policy_version: "guard-policy-v2",
        critical_rules: [],
        editable_limits: { max_claims: 32 },
        is_active: true,
        updated_by: "owner@example.com",
        updated_at: "2026-11-30T00:00:00Z",
      }),
    );
    const policy = await patchGuardPolicy("guard-policy-v1", { editable_limits: { max_claims: 32 } });
    expect(policy.policy_version).toBe("guard-policy-v2");
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/guard/policies/guard-policy-v1`);
  });
});
