import type { ReactNode } from "react";
import { Info } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { GUARD_SYNTHETIC_NOTICE } from "@/lib/api/guard";
import { guardDecisionVariant, guardHumanize } from "@/lib/guard/trust-panel";
import { cn } from "@/lib/utils";

type NoticeVariant = "compact" | "full";

export function GuardNotice({
  testId = "guard-synthetic-notice",
  variant = "compact",
}: {
  testId?: string;
  variant?: NoticeVariant;
}) {
  return (
    <div
      role="note"
      data-testid={testId}
      className={cn(
        "flex items-start gap-2 rounded-lg border border-indigo-200 bg-ai-soft/60 text-foreground",
        variant === "compact" ? "p-3 text-[11px] leading-relaxed" : "p-4 text-xs leading-relaxed",
      )}
    >
      <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-ai" aria-hidden="true" />
      <span>{GUARD_SYNTHETIC_NOTICE}</span>
    </div>
  );
}

export function GuardDecisionBadge({ decision }: { decision: string }) {
  return <Badge variant={guardDecisionVariant(decision)}>{guardHumanize(decision)}</Badge>;
}

export function GuardStatusBadge({ status }: { status: string }) {
  const normalized = status.toLowerCase();
  const variant =
    normalized === "supported" || normalized === "valid"
      ? "success"
      : normalized.includes("unsupported") ||
          normalized.includes("contradicted") ||
          normalized.includes("invalid") ||
          normalized.includes("blocked") ||
          normalized.includes("failed") ||
          normalized.includes("unauthorized")
        ? "danger"
        : normalized.includes("partial") ||
            normalized.includes("insufficient") ||
            normalized.includes("stale") ||
            normalized.includes("clarification") ||
            normalized.includes("conflict") ||
            normalized.includes("warning")
          ? "warning"
          : "neutral";
  return <Badge variant={variant}>{guardHumanize(status)}</Badge>;
}

export function GuardMetricCard({
  label,
  value,
  description,
  testId,
}: {
  label: string;
  value: string;
  description: string;
  testId?: string;
}) {
  return (
    <Card className="min-w-0 p-4" data-testid={testId}>
      <p className="truncate text-[11px] font-medium uppercase tracking-wide text-muted-foreground">{label}</p>
      <p className="mt-2 truncate text-xl font-semibold tabular-nums text-foreground">{value}</p>
      <p className="mt-1 text-[11px] leading-relaxed text-muted-foreground">{description}</p>
    </Card>
  );
}

export function GuardDetailRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-4 border-b border-border/70 py-2 last:border-0 last:pb-0">
      <span className="text-[11px] text-muted-foreground">{label}</span>
      <span className="min-w-0 text-right text-[11px] font-medium text-foreground">{children}</span>
    </div>
  );
}

export function humanizeGuardValue(value: string): string {
  return guardHumanize(value);
}
