import Link from "next/link";
import { ExternalLink, ShieldCheck } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { GUARD_SYNTHETIC_NOTICE } from "@/lib/api/guard";
import { formatBps, formatDateTimeIST } from "@/lib/format";
import {
  GUARD_NOT_EVALUATED_TEXT,
  guardDecisionVariant,
  guardHumanize,
  parseGuardTrustMetadata,
} from "@/lib/guard/trust-panel";

type AssistantTrustPanelProps = {
  validation: unknown;
  dataCutoff?: string | null;
};

export function AssistantTrustPanel({ validation, dataCutoff }: AssistantTrustPanelProps) {
  const metadata = parseGuardTrustMetadata(validation);

  if (!metadata) {
    return (
      <div
        data-testid="phase22-assistant-trust-panel"
        className="mt-3 rounded-lg border border-border bg-muted/40 p-3 text-[11px] leading-relaxed text-muted-foreground"
      >
        <p className="font-semibold text-foreground">Hallucination guard</p>
        <p className="mt-1">{GUARD_NOT_EVALUATED_TEXT}</p>
      </div>
    );
  }

  const currentPolicy = metadata.evaluated_by_current_policy;

  return (
    <div
      data-testid="phase22-assistant-trust-panel"
      className="mt-3 rounded-lg border border-indigo-200 bg-ai-soft/40 p-3"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="flex items-center gap-1.5 text-[11px] font-semibold text-foreground">
          <ShieldCheck className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
          Hallucination guard
        </p>
        <Badge variant={currentPolicy ? guardDecisionVariant(metadata.final_decision) : "warning"}>
          {guardHumanize(metadata.final_decision)}
        </Badge>
      </div>
      {!currentPolicy ? (
        <p className="mt-2 text-[10px] leading-relaxed text-warning">
          This response was evaluated under an earlier guard policy. Review before relying on it.
        </p>
      ) : null}
      <div className="mt-2 grid grid-cols-2 gap-2 text-[10px] tabular-nums text-muted-foreground sm:grid-cols-4">
        <span>Evidence {formatBps(metadata.evidence_coverage_bps)}</span>
        <span>Amounts {metadata.amounts_checked}</span>
        <span>Citations {metadata.citations_checked}</span>
        <span>Removed {metadata.unsupported_claims_removed}</span>
      </div>
      {metadata.has_critical_failure ? (
        <p className="mt-2 text-[10px] font-medium text-destructive">A critical integrity failure was detected.</p>
      ) : null}
      {metadata.limitations.length > 0 ? (
        <ul className="mt-2 space-y-1 text-[10px] leading-relaxed text-muted-foreground">
          {metadata.limitations.map((item) => (
            <li key={item}>- {item}</li>
          ))}
        </ul>
      ) : null}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-indigo-200 pt-2">
        <span className="text-[10px] text-muted-foreground">
          {dataCutoff ? `Cutoff ${formatDateTimeIST(dataCutoff)}` : "Review-only guard result"}
        </span>
        <Link
          href={`/guard/${encodeURIComponent(metadata.validation_id)}?view=validations`}
          className="inline-flex items-center gap-1 text-[10px] font-medium text-primary hover:underline"
        >
          Open validation <ExternalLink className="h-3 w-3" aria-hidden="true" />
        </Link>
      </div>
      <p className="mt-2 text-[10px] leading-relaxed text-muted-foreground">{GUARD_SYNTHETIC_NOTICE}</p>
    </div>
  );
}
