export type KnowledgeBadgeVariant = "neutral" | "primary" | "success" | "warning" | "danger" | "ai";

export function asRecord(value: unknown): Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : {};
}

export function asArray(value: unknown): unknown[] {
  return Array.isArray(value) ? value : [];
}

export function textValue(value: unknown): string {
  if (typeof value === "string") return value;
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  return "—";
}

export function percent(value: number): string {
  return `${(value * 100).toFixed(1)}%`;
}

export function statusVariant(value: string | null | undefined): KnowledgeBadgeVariant {
  const normalized = (value ?? "").toLowerCase();
  if (["completed", "verified", "supported", "success", "connected", "active"].includes(normalized)) return "success";
  if (["failed", "danger", "error", "unverified", "conflicting_evidence", "provider_unavailable"].includes(normalized)) return "danger";
  if (["queued", "running", "pending", "partially_supported", "stale"].includes(normalized)) return "warning";
  if (["insufficient_evidence", "clarification_required", "validation_failed", "cancelled", "excluded"].includes(normalized)) return "neutral";
  return "ai";
}
