import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  getGuardDiagnostics,
  getGuardEvaluationRun,
  getGuardSummary,
  getGuardValidation,
  getGuardValidationClaims,
  getGuardValidationCitations,
  listGuardConflicts,
  listGuardEvaluationCases,
  listGuardEvaluationRuns,
  listGuardPolicies,
  listGuardValidations,
  patchGuardPolicy,
  runGuardEvaluation,
  validateGuard,
  type GuardEvaluationRunInput,
  type GuardPeriod,
  type GuardPolicyPatchInput,
  type GuardValidationInput,
} from "@/lib/api/guard";

export const guardKeys = {
  all: ["hallucination-guard"] as const,
  summary: (period: GuardPeriod) => [...guardKeys.all, "summary", period] as const,
  validations: (params: Record<string, unknown>) => [...guardKeys.all, "validations", params] as const,
  validation: (validationId: string) => [...guardKeys.all, "validation", validationId] as const,
  claims: (validationId: string) => [...guardKeys.all, "claims", validationId] as const,
  citations: (validationId: string) => [...guardKeys.all, "citations", validationId] as const,
  conflicts: (params: Record<string, unknown>) => [...guardKeys.all, "conflicts", params] as const,
  policies: () => [...guardKeys.all, "policies"] as const,
  evaluationRuns: (params: Record<string, unknown>) => [...guardKeys.all, "evaluation", "runs", params] as const,
  evaluationRun: (runId: string) => [...guardKeys.all, "evaluation", "run", runId] as const,
  evaluationCases: (runId: string, params: Record<string, unknown>) =>
    [...guardKeys.all, "evaluation", "cases", runId, params] as const,
  diagnostics: () => [...guardKeys.all, "diagnostics"] as const,
};

export const guardInvalidationKeys = {
  all: guardKeys.all,
  overview: [...guardKeys.all, "summary"],
  validations: [...guardKeys.all, "validations"],
  artifacts: [...guardKeys.all, "claims"],
  conflicts: [...guardKeys.all, "conflicts"],
  policies: [...guardKeys.all, "policies"],
  evaluation: [...guardKeys.all, "evaluation"],
  diagnostics: [...guardKeys.all, "diagnostics"],
};

function describe(error: unknown): string {
  return error instanceof Error ? error.message : "The guard request failed.";
}

function useInvalidateGuard() {
  const queryClient = useQueryClient();
  return async () => {
    await queryClient.invalidateQueries({ queryKey: guardKeys.all });
  };
}

export function useGuardSummary(period: GuardPeriod, enabled = true) {
  return useQuery({
    queryKey: guardKeys.summary(period),
    queryFn: () => getGuardSummary(period),
    enabled,
    staleTime: 10_000,
  });
}

export function useGuardValidations(
  params: {
    page: number;
    page_size: number;
    status?: string;
    decision?: string;
    search?: string;
    period?: string;
  },
  enabled = true,
) {
  return useQuery({
    queryKey: guardKeys.validations(params),
    queryFn: () => listGuardValidations(params),
    enabled,
    staleTime: 10_000,
  });
}

export function useGuardValidation(validationId: string, enabled = true) {
  return useQuery({
    queryKey: guardKeys.validation(validationId),
    queryFn: () => getGuardValidation(validationId),
    enabled: enabled && Boolean(validationId),
    staleTime: 10_000,
  });
}

export function useGuardValidationClaims(validationId: string, enabled = true) {
  return useQuery({
    queryKey: guardKeys.claims(validationId),
    queryFn: () => getGuardValidationClaims(validationId),
    enabled: enabled && Boolean(validationId),
    staleTime: 10_000,
  });
}

export function useGuardValidationCitations(validationId: string, enabled = true) {
  return useQuery({
    queryKey: guardKeys.citations(validationId),
    queryFn: () => getGuardValidationCitations(validationId),
    enabled: enabled && Boolean(validationId),
    staleTime: 10_000,
  });
}

export function useGuardConflicts(params: { page: number; page_size: number }, enabled = true) {
  return useQuery({
    queryKey: guardKeys.conflicts(params),
    queryFn: () => listGuardConflicts(params),
    enabled,
    staleTime: 10_000,
  });
}

export function useGuardPolicies(enabled = true) {
  return useQuery({ queryKey: guardKeys.policies(), queryFn: listGuardPolicies, enabled, staleTime: 30_000 });
}

export function useGuardEvaluationRuns(params: { page: number; page_size: number }, enabled = true) {
  return useQuery({
    queryKey: guardKeys.evaluationRuns(params),
    queryFn: () => listGuardEvaluationRuns(params),
    enabled,
    staleTime: 10_000,
  });
}

export function useGuardEvaluationRun(runId: string, enabled = true) {
  return useQuery({
    queryKey: guardKeys.evaluationRun(runId),
    queryFn: () => getGuardEvaluationRun(runId),
    enabled: enabled && Boolean(runId),
    staleTime: 10_000,
  });
}

export function useGuardEvaluationCases(
  runId: string,
  params: { page: number; page_size: number; outcome?: string },
  enabled = true,
) {
  return useQuery({
    queryKey: guardKeys.evaluationCases(runId, params),
    queryFn: () => listGuardEvaluationCases(runId, params),
    enabled: enabled && Boolean(runId),
    staleTime: 10_000,
  });
}

export function useGuardDiagnostics(enabled = true) {
  return useQuery({
    queryKey: guardKeys.diagnostics(),
    queryFn: getGuardDiagnostics,
    enabled,
    staleTime: 15_000,
  });
}

export function useGuardValidate() {
  const invalidate = useInvalidateGuard();
  return useMutation({
    mutationFn: (payload: GuardValidationInput) => validateGuard(payload),
    onSuccess: async (result) => {
      await invalidate();
      toast.success("Controlled response validated", {
        description: `${result.validation_id.slice(0, 10)} · ${result.final_decision.replaceAll("_", " ").toLowerCase()}`,
      });
    },
    onError: (error: unknown) => toast.error("Guard validation failed", { description: describe(error) }),
  });
}

export function useGuardPolicyUpdate() {
  const invalidate = useInvalidateGuard();
  return useMutation({
    mutationFn: ({
      policyVersion,
      payload,
    }: {
      policyVersion: string;
      payload: GuardPolicyPatchInput;
    }) => patchGuardPolicy(policyVersion, payload),
    onSuccess: async (result) => {
      await invalidate();
      toast.success("Guard policy updated", { description: `${result.policy_version} is now active.` });
    },
    onError: (error: unknown) => toast.error("Guard policy update failed", { description: describe(error) }),
  });
}

export function useGuardEvaluationRunMutation() {
  const invalidate = useInvalidateGuard();
  return useMutation({
    mutationFn: (payload: GuardEvaluationRunInput) => runGuardEvaluation(payload),
    onSuccess: async (result) => {
      await invalidate();
      toast.success("Guard evaluation completed", {
        description: `${result.case_count} cases · ${result.provider_mode} provider`,
      });
    },
    onError: (error: unknown) => toast.error("Guard evaluation failed", { description: describe(error) }),
  });
}
