import { z } from "zod";
import { GUARD_SYNTHETIC_NOTICE } from "@/lib/api/guard";

export const GUARD_NOT_EVALUATED_TEXT = "Not evaluated by current guard policy";

export const guardTrustMetadataSchema = z
  .object({
    validation_id: z.string().min(1),
    final_decision: z.string().min(1),
    evidence_coverage_bps: z.number().int().min(0).max(10000),
    amounts_checked: z.number().int().min(0),
    citations_checked: z.number().int().min(0),
    unsupported_claims_removed: z.number().int().min(0),
    limitations: z.array(z.string()),
    has_critical_failure: z.boolean(),
    evaluated_by_current_policy: z.boolean(),
  })
  .passthrough();

export type GuardTrustMetadata = z.infer<typeof guardTrustMetadataSchema>;

export function parseGuardTrustMetadata(value: unknown): GuardTrustMetadata | null {
  if (!value || typeof value !== "object") return null;
  const nested = (value as { guard?: unknown }).guard;
  const candidate = nested ?? value;
  const parsed = guardTrustMetadataSchema.safeParse(candidate);
  return parsed.success ? parsed.data : null;
}

export function guardDecisionVariant(decision: string): "success" | "warning" | "danger" | "primary" {
  if (decision === "ALLOW_SUPPORTED") return "success";
  if (decision === "ALLOW_WITH_LIMITATIONS" || decision === "REQUIRE_CLARIFICATION" || decision === "REQUIRE_CONFLICT_DISCLOSURE") {
    return "warning";
  }
  if (decision.startsWith("BLOCK") || decision === "ABSTAIN") return "danger";
  return "primary";
}

export function guardHumanize(value: string): string {
  return value
    .replaceAll("_", " ")
    .toLowerCase()
    .replace(/\b\w/g, (character) => character.toUpperCase());
}

export const GUARD_TRUST_NOTICE = GUARD_SYNTHETIC_NOTICE;
