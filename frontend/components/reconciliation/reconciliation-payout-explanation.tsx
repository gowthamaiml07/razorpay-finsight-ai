"use client";

import Link from "next/link";
import { ArrowRight, Scale } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { FinancialAmount } from "@/components/shared/financial-amount";
import type { ReconciliationPayoutExplanation } from "@/lib/api/reconciliation";
import { formatBps, formatDateTimeIST, formatPaise } from "@/lib/format";
import { humanize } from "@/components/reconciliation/reconciliation-shared";

export function PayoutExplanation({ explanation }: { explanation: ReconciliationPayoutExplanation | null | undefined }) {
  if (!explanation) {
    return (
      <Card data-testid="payout-explanation">
        <CardHeader>
          <CardTitle>Payout change explanation</CardTitle>
          <CardDescription>Deterministic comparison with the prior period.</CardDescription>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-muted-foreground">Payout explanation is unavailable for this range.</p>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card data-testid="payout-explanation">
      <CardHeader className="flex flex-row items-start justify-between gap-3">
        <div>
          <CardTitle>Payout change explanation</CardTitle>
          <CardDescription>{explanation.comparison_disclosure}</CardDescription>
        </div>
        <Badge variant="ai">{explanation.explanation_id}</Badge>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-3">
          <div className="rounded-card border border-border p-3">
            <p className="text-[11px] uppercase tracking-wide text-muted-foreground">Current payout</p>
            <FinancialAmount value={explanation.current_actual_payout_paise} className="mt-1 text-lg font-semibold" />
            <p className="mt-1 text-[10px] text-muted-foreground">{explanation.current_period.label ?? explanation.current_period.key}</p>
          </div>
          <div className="rounded-card border border-border p-3">
            <p className="text-[11px] uppercase tracking-wide text-muted-foreground">Change</p>
            <p className="financial-number mt-1 text-lg font-semibold text-foreground">
              {formatPaise(explanation.absolute_change_paise, { compact: true, signed: true })}
            </p>
            <p className="mt-1 text-[10px] text-muted-foreground">{formatBps(explanation.change_bps)} change</p>
          </div>
          <div className="rounded-card border border-border p-3">
            <p className="text-[11px] uppercase tracking-wide text-muted-foreground">Previous payout</p>
            <FinancialAmount value={explanation.previous_actual_payout_paise} className="mt-1 text-lg font-semibold" />
            <p className="mt-1 text-[10px] text-muted-foreground">
              {explanation.previous_period ? explanation.previous_period.label ?? explanation.previous_period.key : "No comparison period"}
            </p>
          </div>
        </div>

        <div className="space-y-2">
          {explanation.contributions.map((contribution) => (
            <div key={contribution.key} className="rounded-card border border-border p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Scale className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
                  <span className="text-sm font-medium">{contribution.label}</span>
                  <Badge variant="neutral">{humanize(contribution.key)}</Badge>
                </div>
                <FinancialAmount value={contribution.amount_paise} compact signed className="font-medium" />
              </div>
              <p className="mt-1 text-xs leading-relaxed text-muted-foreground">{contribution.note}</p>
              {contribution.references.length > 0 ? (
                <div className="mt-2 flex flex-wrap gap-2">
                  {contribution.references.map((reference) => (
                    <Link
                      key={reference}
                      href={reference.startsWith("/") ? reference : `/reconciliation?entity_id=${encodeURIComponent(reference)}`}
                      className="inline-flex items-center gap-1 rounded-full border border-border bg-muted/40 px-2 py-0.5 font-mono text-[10px] text-muted-foreground hover:text-primary"
                    >
                      {reference}
                      <ArrowRight className="h-3 w-3" aria-hidden="true" />
                    </Link>
                  ))}
                </div>
              ) : null}
            </div>
          ))}
        </div>

        <div className="grid gap-2 sm:grid-cols-2">
          <div className="rounded-card border border-primary/20 bg-primary-soft/40 p-3">
            <p className="text-[11px] uppercase tracking-wide text-muted-foreground">Explained total</p>
            <FinancialAmount value={explanation.explained_total_paise} compact signed className="mt-1 font-medium" />
          </div>
          <div className="rounded-card border border-border p-3">
            <p className="text-[11px] uppercase tracking-wide text-muted-foreground">Residual</p>
            <FinancialAmount value={explanation.residual_paise} compact signed className="mt-1 font-medium" />
          </div>
        </div>

        <div className="space-y-1">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Evidence limitations</p>
          {explanation.evidence_limitations.map((limitation) => (
            <p key={limitation} className="text-xs leading-relaxed text-muted-foreground">• {limitation}</p>
          ))}
        </div>
        <p className="text-[10px] text-muted-foreground">
          Current period {formatDateTimeIST(explanation.current_period.start)} → {formatDateTimeIST(explanation.current_period.end)}
        </p>
      </CardContent>
    </Card>
  );
}
