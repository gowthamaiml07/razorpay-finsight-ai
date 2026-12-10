"use client";

import { Bot } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { TaxPanel } from "@/components/tax/tax-panel-primitives";
import type { TaxInsights } from "@/lib/api/tax";
import { formatBps } from "@/lib/format";

export function TaxAiPanel({ insights }: { insights?: TaxInsights }) {
  const suggestions = (insights?.items ?? []).slice(0, 5).map((item) => ({
    id: item.id,
    title: item.title,
    question: `Why did ${item.title.toLowerCase()} change, and which source records support it?`,
    evidence: `${item.evidence} · change ${formatBps(item.change_bps, { signed: true })}`,
  }));
  return (
    <TaxPanel
      title="FinSight tax assistant"
      description="Suggested questions are deterministic. Answers are unavailable until Gemini evidence-grounded generation is configured."
      testId="tax-ai-panel"
      icon={<Bot className="h-4 w-4 text-accent" />}
    >
      <div className="flex flex-wrap items-center gap-2">
        <Badge variant="ai">Development</Badge>
        <Badge variant="neutral">Gemini not configured</Badge>
      </div>
      {suggestions.length === 0 ? (
        <p className="py-3 text-center text-xs text-muted-foreground">No suggested questions for this cohort.</p>
      ) : (
        <div className="space-y-2">
          {suggestions.map((suggestion) => (
            <div key={suggestion.id} className="rounded-lg border border-border p-3">
              <p className="text-xs font-semibold text-foreground">{suggestion.title}</p>
              <p className="mt-1 text-xs text-muted-foreground">{suggestion.question}</p>
              <p className="mt-1 font-mono text-[10px] text-muted-foreground">{suggestion.evidence}</p>
              <button
                type="button"
                disabled
                className="mt-2 cursor-not-allowed text-[11px] font-medium text-muted-foreground"
                data-testid="tax-ai-suggestion"
              >
                Gemini not configured
              </button>
            </div>
          ))}
        </div>
      )}
      <p className="text-[11px] text-muted-foreground">
        Deterministic calculations and source evidence remain available in the workspace panels. No generated answer is shown.
      </p>
    </TaxPanel>
  );
}
