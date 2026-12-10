"use client";

import { Bot, Database, ShieldCheck } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { ReportPanel } from "@/components/reports/report-primitives";

export function ReportAiPanel({
  questions,
  evidenceCount,
  testId = "report-ai-panel",
}: {
  questions: string[];
  evidenceCount?: number;
  testId?: string;
}) {
  const suggestions = questions.slice(0, 5);
  return (
    <ReportPanel
      title="FinSight report assistant"
      description="Suggested questions are derived from deterministic rules. Generated answers are unavailable until Gemini evidence-grounded generation is configured."
      testId={testId}
      actions={
        <>
          <Badge variant="ai">Development</Badge>
          <Badge variant="neutral">Gemini not configured</Badge>
        </>
      }
    >
      <div className="flex items-center gap-2 rounded-lg border border-border bg-muted/40 p-3 text-xs text-muted-foreground">
        <Database className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>
          <span className="font-medium text-foreground">Evidence state:</span> deterministic PostgreSQL records only
          {typeof evidenceCount === "number" ? ` · ${evidenceCount} linked records` : ""}
        </span>
      </div>
      <div className="mt-3 space-y-2">
        {suggestions.length ? (
          suggestions.map((question) => (
            <div key={question} className="rounded-lg border border-border p-3">
              <p className="flex items-start gap-2 text-xs text-foreground">
                <Bot className="mt-0.5 h-3.5 w-3.5 shrink-0 text-accent" aria-hidden="true" />
                {question}
              </p>
              <button type="button" disabled className="mt-2 cursor-not-allowed text-[11px] text-muted-foreground">
                Gemini not configured
              </button>
            </div>
          ))
        ) : (
          <p className="py-3 text-center text-xs text-muted-foreground">No suggested questions for this cohort.</p>
        )}
      </div>
      <p className="mt-3 flex items-start gap-2 text-[11px] text-muted-foreground">
        <ShieldCheck className="mt-0.5 h-3 w-3 shrink-0" aria-hidden="true" />
        No generated answer or simulated verification status is shown. Source evidence remains available in the report detail view.
      </p>
    </ReportPanel>
  );
}
