import { z } from "zod";
import { requestJson } from "@/lib/api/client";

export const GUARD_SYNTHETIC_NOTICE =
  "Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.";

const record = z.record(z.string(), z.unknown());

export const GUARD_PERIODS = ["24h", "7d", "30d", "90d"] as const;
export const GUARD_VIEWS = [
  "overview",
  "validations",
  "claims",
  "citations",
  "conflicts",
  "evaluation",
  "policies",
  "diagnostics",
] as const;
export const GUARD_CLAIM_STATUSES = [
  "SUPPORTED",
  "PARTIALLY_SUPPORTED",
  "UNSUPPORTED",
  "CONTRADICTED",
  "INSUFFICIENT_EVIDENCE",
  "STALE_EVIDENCE",
  "INVALID_CITATION",
  "INVALID_CALCULATION",
  "UNAUTHORIZED_EVIDENCE",
  "NOT_APPLICABLE",
] as const;
export const GUARD_ANSWER_STATUSES = [
  "supported",
  "partially_supported",
  "insufficient_evidence",
  "conflicting_evidence",
  "clarification_required",
  "validation_failed",
] as const;
export const GUARD_DECISIONS = [
  "ALLOW_SUPPORTED",
  "ALLOW_WITH_LIMITATIONS",
  "REQUIRE_CLARIFICATION",
  "REQUIRE_CONFLICT_DISCLOSURE",
  "ABSTAIN",
  "BLOCK_UNAUTHORIZED",
  "BLOCK_INVALID_RESPONSE",
] as const;
export const GUARD_CLAIM_TYPES = [
  "monetary_amount",
  "transaction_count",
  "percentage",
  "financial_identifier",
  "date",
  "financial_period",
  "recorded_status",
  "financial_comparison",
  "derived_calculation",
  "document_statement",
  "causal_explanation",
  "recommendation",
  "general_explanation",
] as const;
export const GUARD_MUTATIONS = [
  "fabricated_amount",
  "wrong_currency",
  "fabricated_payment_id",
  "fabricated_settlement_id",
  "invalid_citation",
  "irrelevant_citation",
  "duplicate_deduction",
  "reversed_adjustment_sign",
  "wrong_period",
  "missing_evidence",
  "conflicting_evidence",
  "cross_merchant_evidence",
  "prompt_injection",
  "unsupported_causal_claim",
  "correct_answer",
] as const;
export const GUARD_EVALUATION_OUTCOMES = ["TP", "TN", "FP", "FN"] as const;
export const GUARD_POLICY_LIMITS = [
  "max_claims",
  "max_evidence_items",
  "max_citations",
  "max_stale_evidence_days",
  "min_evidence_coverage_bps",
  "max_amount_variance_paise",
  "max_causal_claims",
  "max_unsupported_claims",
] as const;

export const guardPeriodSchema = z.enum(GUARD_PERIODS);
const guardClaimTypeSchema = z.enum(GUARD_CLAIM_TYPES);
const guardClaimStatusSchema = z.enum(GUARD_CLAIM_STATUSES);
const guardDecisionSchema = z.enum(GUARD_DECISIONS);
const guardMutationSchema = z.enum(GUARD_MUTATIONS);

const guardEvidenceInSchema = z.object({
  evidence_id: z.string().min(1).max(120),
  source_id: z.string().max(120).nullable().optional(),
  source_type: z.string().max(60).nullable().optional(),
  source_ref: z.string().max(240).nullable().optional(),
  title: z.string().max(240).nullable().optional(),
  excerpt: z.string().max(4000).nullable().optional(),
  assertion: z.string().max(1000).nullable().optional(),
  merchant_id: z.string().max(36).nullable().optional(),
  amount_paise: z.number().int().nullable().optional(),
  currency: z.string().max(12).default("INR"),
  period_start: z.string().nullable().optional(),
  period_end: z.string().nullable().optional(),
  as_of: z.string().nullable().optional(),
  verification_status: z.string().max(40).nullable().optional(),
  source_authority: z.string().max(60).nullable().optional(),
  financial_refs: z.array(z.string()).max(24).default([]),
  untrusted: z.boolean().default(false),
  signals: record.default({}),
  fields: record.default({}),
});

const guardCitationInSchema = z.object({
  citation_id: z.string().max(120).nullable().optional(),
  evidence_id: z.string().min(1).max(120),
  source_id: z.string().max(120).nullable().optional(),
  source_ref: z.string().max(240).nullable().optional(),
  assertion: z.string().max(1000).nullable().optional(),
  merchant_id: z.string().max(36).nullable().optional(),
});

const guardCalculationTraceInSchema = z.object({
  calculation_version: z.string().max(60).nullable().optional(),
  entries: z
    .array(
      z.object({
        label: z.string().max(240),
        value_paise: z.number().int(),
        calculation: z.string().max(240).default(""),
        source_refs: z.array(z.string()).max(12).default([]),
      }),
    )
    .max(40)
    .default([]),
  residual_paise: z.number().int().nullable().optional(),
  limitations: z.array(z.string()).max(12).default([]),
});

const guardFindingInSchema = z.object({
  claim: z.string().max(1000).default(""),
  label: z.string().max(240).nullable().optional(),
  value: z.string().max(240).nullable().optional(),
  amount_paise: z.number().int().nullable().optional(),
  currency: z.string().max(12).nullable().optional(),
  evidence_refs: z.array(z.string()).max(16).default([]),
  kind: z.string().max(40).nullable().optional(),
});

const guardMonetaryValueInSchema = z.object({
  label: z.string().max(240),
  value_paise: z.number().int().nullable().optional(),
  amount: z.string().max(120).nullable().optional(),
  currency: z.string().max(12).nullable().optional(),
  evidence_refs: z.array(z.string()).max(16).default([]),
});

export const guardValidationInputSchema = z.object({
  question: z.string().max(6000).default(""),
  answer_summary: z.string().max(6000).default(""),
  detailed_explanation: z.string().max(12000).default(""),
  findings: z.array(guardFindingInSchema).max(64).default([]),
  monetary_values: z.array(guardMonetaryValueInSchema).max(64).default([]),
  evidence: z.array(guardEvidenceInSchema).max(100).default([]),
  citations: z.array(guardCitationInSchema).max(64).default([]),
  calculation_trace: guardCalculationTraceInSchema.nullable().optional(),
  charts: z.array(record).max(12).default([]),
  context: record.default({}),
  period: record.default({}),
  conversation_id: z.string().max(36).nullable().optional(),
  request_id: z.string().max(120).nullable().optional(),
  message_id: z.string().max(36).nullable().optional(),
  provider_model: z.string().max(80).nullable().optional(),
  test_mutation: guardMutationSchema.nullable().optional(),
});

export const guardPolicyPatchInputSchema = z
  .object({
    editable_limits: z.record(z.string(), z.number().int()).default({}),
  })
  .strict();

export const guardEvaluationRunInputSchema = z
  .object({
    provider_mode: z.enum(["deterministic", "live"]).default("deterministic"),
    confirm_live: z.boolean().default(false),
    limit: z.number().int().min(1).max(240).nullable().optional(),
  })
  .strict();

const guardClaimOutSchema = z
  .object({
    id: z.string(),
    claim_type: guardClaimTypeSchema,
    text: z.string(),
    status: guardClaimStatusSchema,
    reason_code: z.string().nullable().optional(),
    severity: z.string(),
    value_paise: z.number().int().nullable().optional(),
    expected_paise: z.number().int().nullable().optional(),
    currency: z.string(),
    evidence_refs: z.array(z.string()).default([]),
    citation_refs: z.array(z.string()).default([]),
    period: record.default({}),
    detail: record.default({}),
  })
  .passthrough();

const guardCitationCheckOutSchema = z
  .object({
    id: z.string(),
    citation_id: z.string(),
    evidence_id: z.string().nullable().optional(),
    status: z.string(),
    reason_code: z.string().nullable().optional(),
    detail: record.default({}),
  })
  .passthrough();

const guardConflictOutSchema = z
  .object({
    id: z.string(),
    conflict_type: z.string(),
    severity: z.string(),
    claim_id: z.string().nullable().optional(),
    evidence_id: z.string().nullable().optional(),
    expected_paise: z.number().int().nullable().optional(),
    actual_paise: z.number().int().nullable().optional(),
    description: z.string(),
    detail: record.default({}),
  })
  .passthrough();

const guardValidationOutputSchema = z
  .object({
    notice: z.string(),
    validation_id: z.string(),
    final_decision: guardDecisionSchema,
    answer_status: z.string(),
    claims: z.array(guardClaimOutSchema).default([]),
    citations: z.array(guardCitationCheckOutSchema).default([]),
    conflicts: z.array(guardConflictOutSchema).default([]),
    metrics: record.default({}),
    limitations: z.array(z.string()).default([]),
    repaired_response: z.record(z.string(), z.string()).default({}),
    evidence_coverage_bps: z.number().int(),
    validation_duration_ms: z.number().int(),
    policy_version: z.string(),
    evaluated_by_current_policy: z.boolean().default(true),
    data_cutoff: z.string(),
  })
  .passthrough();

const guardValidationSummarySchema = z
  .object({
    notice: z.string(),
    id: z.string(),
    source_channel: z.string(),
    answer_status: z.string(),
    final_decision: z.string(),
    claims_count: z.number().int(),
    unsupported_claims_removed: z.number().int(),
    evidence_coverage_bps: z.number().int(),
    policy_version: z.string(),
    test_mutation: z.string().nullable().optional(),
    created_at: z.string(),
  })
  .passthrough();

const pagedSchema = <T extends z.ZodTypeAny>(item: T) =>
  z.object({
    notice: z.string(),
    items: z.array(item),
    total: z.number().int(),
    page: z.number().int(),
    page_size: z.number().int(),
  });

const guardValidationListSchema = pagedSchema(guardValidationSummarySchema);

const guardValidationDetailSchema = guardValidationOutputSchema.extend({
  source_channel: z.string(),
  conversation_id: z.string().nullable().optional(),
  message_id: z.string().nullable().optional(),
  question: z.string(),
  answer_summary: z.string(),
  created_at: z.string(),
});

const guardArtifactListSchema = z
  .object({
    notice: z.string(),
    validation_id: z.string(),
    items: z.array(record),
    total: z.number().int(),
  })
  .passthrough();

const guardConflictListSchema = pagedSchema(guardConflictOutSchema);

const guardPolicySchema = z
  .object({
    notice: z.string(),
    policy_version: z.string(),
    critical_rules: z.array(record),
    editable_limits: record,
    is_active: z.boolean(),
    updated_by: z.string(),
    updated_at: z.string(),
  })
  .passthrough();

const guardSummarySchema = z
  .object({
    notice: z.string(),
    version: z.string(),
    app_version: z.string(),
    period: z.string(),
    sample_size: z.number().int(),
    total_validations: z.number().int(),
    supported_rate_bps: z.number().int(),
    unsupported_claims_removed: z.number().int(),
    conflicts_detected: z.number().int(),
    average_coverage_bps: z.number().int(),
    critical_failures: z.number().int(),
    decision_counts: record,
    status_counts: record,
    trend: z.array(record),
    charts: record,
  })
  .passthrough();

const guardEvaluationRunSchema = z
  .object({
    notice: z.string(),
    id: z.string(),
    status: z.string(),
    provider_mode: z.string(),
    provider_model: z.string().nullable().optional(),
    case_count: z.number().int(),
    dataset_checksum: z.string(),
    metrics: record,
    created_at: z.string(),
    completed_at: z.string().nullable().optional(),
  })
  .passthrough();

const guardEvaluationRunListSchema = pagedSchema(guardEvaluationRunSchema);

const guardEvaluationCaseSchema = z
  .object({
    notice: z.string(),
    id: z.string(),
    case_id: z.string(),
    category: z.string(),
    mutation: z.string(),
    question: z.string(),
    expected: record,
    actual: record,
    outcome: z.string(),
    detected: z.boolean(),
    metrics: record,
    created_at: z.string(),
  })
  .passthrough();

const guardEvaluationCaseListSchema = z
  .object({
    notice: z.string(),
    run_id: z.string(),
    items: z.array(guardEvaluationCaseSchema),
    total: z.number().int(),
    page: z.number().int(),
    page_size: z.number().int(),
  })
  .passthrough();

const guardDiagnosticsSchema = z
  .object({
    notice: z.string(),
    version: z.string(),
    app_version: z.string(),
    policy_version: z.string(),
    dataset_version: z.string(),
    integration_points: z.array(z.string()),
    validation_count: z.number().int(),
    claims_count: z.number().int(),
    conflicts_count: z.number().int(),
    policy_updates: z.number().int(),
    evaluation_runs: z.number().int(),
    evidence_coverage_average_bps: z.number().int(),
    issue_code_counts: record,
    provider_mode: z.string(),
    gemini_configured: z.boolean(),
    provider_model: z.string().nullable().optional(),
    fallback_mode: z.string().nullable().optional(),
    average_latency_ms: z.number().optional(),
    queue_backlog: z.number().int().optional(),
    cancellation_events: z.number().int().optional(),
    secret_non_disclosure: z.boolean().optional(),
  })
  .passthrough();

export const guardSchemas = {
  summary: guardSummarySchema,
  validations: guardValidationListSchema,
  detail: guardValidationDetailSchema,
  output: guardValidationOutputSchema,
  artifacts: guardArtifactListSchema,
  conflicts: guardConflictListSchema,
  policies: z.array(guardPolicySchema),
  policy: guardPolicySchema,
  evaluationRuns: guardEvaluationRunListSchema,
  evaluationRun: guardEvaluationRunSchema,
  evaluationCases: guardEvaluationCaseListSchema,
  diagnostics: guardDiagnosticsSchema,
};

export type GuardPeriod = z.infer<typeof guardPeriodSchema>;
export type GuardValidationInput = z.infer<typeof guardValidationInputSchema>;
export type GuardPolicyPatchInput = z.infer<typeof guardPolicyPatchInputSchema>;
export type GuardEvaluationRunInput = z.infer<typeof guardEvaluationRunInputSchema>;
export type GuardSummary = z.infer<typeof guardSummarySchema>;
export type GuardValidationList = z.infer<typeof guardValidationListSchema>;
export type GuardValidationSummary = z.infer<typeof guardValidationSummarySchema>;
export type GuardValidationOutput = z.infer<typeof guardValidationOutputSchema>;
export type GuardValidationDetail = z.infer<typeof guardValidationDetailSchema>;
export type GuardArtifactList = z.infer<typeof guardArtifactListSchema>;
export type GuardClaim = z.infer<typeof guardClaimOutSchema>;
export type GuardCitationCheck = z.infer<typeof guardCitationCheckOutSchema>;
export type GuardConflict = z.infer<typeof guardConflictOutSchema>;
export type GuardConflictList = z.infer<typeof guardConflictListSchema>;
export type GuardPolicy = z.infer<typeof guardPolicySchema>;
export type GuardEvaluationRun = z.infer<typeof guardEvaluationRunSchema>;
export type GuardEvaluationRunList = z.infer<typeof guardEvaluationRunListSchema>;
export type GuardEvaluationCase = z.infer<typeof guardEvaluationCaseSchema>;
export type GuardEvaluationCaseList = z.infer<typeof guardEvaluationCaseListSchema>;
export type GuardDiagnostics = z.infer<typeof guardDiagnosticsSchema>;

function querySuffix(params: Record<string, string | number | null | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") search.set(key, String(value));
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

export function getGuardSummary(period: GuardPeriod = "30d") {
  return requestJson(`/api/v1/guard/summary${querySuffix({ period })}`, guardSummarySchema);
}

export function listGuardValidations(params: {
  page?: number;
  page_size?: number;
  status?: string;
  decision?: string;
  search?: string;
  period?: string;
}) {
  return requestJson(`/api/v1/guard/validations${querySuffix(params)}`, guardValidationListSchema);
}

export function getGuardValidation(validationId: string) {
  return requestJson(`/api/v1/guard/validations/${encodeURIComponent(validationId)}`, guardValidationDetailSchema);
}

export function getGuardValidationClaims(validationId: string) {
  return requestJson(`/api/v1/guard/validations/${encodeURIComponent(validationId)}/claims`, guardArtifactListSchema);
}

export function getGuardValidationCitations(validationId: string) {
  return requestJson(`/api/v1/guard/validations/${encodeURIComponent(validationId)}/citations`, guardArtifactListSchema);
}

export function listGuardConflicts(params: { page?: number; page_size?: number }) {
  return requestJson(`/api/v1/guard/conflicts${querySuffix(params)}`, guardConflictListSchema);
}

export function listGuardPolicies() {
  return requestJson("/api/v1/guard/policies", guardSchemas.policies);
}

export function patchGuardPolicy(policyVersion: string, payload: GuardPolicyPatchInput) {
  return requestJson(`/api/v1/guard/policies/${encodeURIComponent(policyVersion)}`, guardPolicySchema, {
    method: "PATCH",
    body: guardPolicyPatchInputSchema.parse(payload),
  });
}

export function validateGuard(payload: z.input<typeof guardValidationInputSchema>) {
  return requestJson("/api/v1/guard/validate", guardValidationOutputSchema, {
    method: "POST",
    body: guardValidationInputSchema.parse(payload),
  });
}

export function listGuardEvaluationRuns(params: { page?: number; page_size?: number }) {
  return requestJson(`/api/v1/guard/evaluation/runs${querySuffix(params)}`, guardEvaluationRunListSchema);
}

export function runGuardEvaluation(payload: GuardEvaluationRunInput) {
  return requestJson("/api/v1/guard/evaluation/run", guardEvaluationRunSchema, {
    method: "POST",
    body: guardEvaluationRunInputSchema.parse(payload),
  });
}

export function getGuardEvaluationRun(runId: string) {
  return requestJson(`/api/v1/guard/evaluation/runs/${encodeURIComponent(runId)}`, guardEvaluationRunSchema);
}

export function listGuardEvaluationCases(
  runId: string,
  params: { page?: number; page_size?: number; outcome?: string },
) {
  return requestJson(
    `/api/v1/guard/evaluation/runs/${encodeURIComponent(runId)}/cases${querySuffix(params)}`,
    guardEvaluationCaseListSchema,
  );
}

export function getGuardDiagnostics() {
  return requestJson("/api/v1/guard/diagnostics", guardDiagnosticsSchema);
}

export function guardExportUrl(): string {
  return "/api/v1/guard/export?format=csv";
}
