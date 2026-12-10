import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import type { AICalculationTrace } from "@/lib/api/ai";
import { formatPaise } from "@/lib/format";

export function FinancialBreakdown({ trace }: { trace?: AICalculationTrace }) {
  return (
    <Card className="border-indigo-200 bg-indigo-50/30 p-4">
      <div className="flex items-center justify-between gap-2">
        <p className="text-xs font-semibold text-foreground">Financial breakdown</p>
        <Badge variant={trace ? "success" : "neutral"}>{trace ? "PostgreSQL trace" : "Awaiting evidence"}</Badge>
      </div>
      {!trace ? (
        <p className="mt-3 text-[11px] leading-relaxed text-muted-foreground">
          Ask a financial question to load integer-paise calculation entries from authoritative PostgreSQL records.
        </p>
      ) : (
        <div className="mt-3 space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2 text-[10px] text-muted-foreground">
            <span className="tabular-nums">Calculation version {trace.calculation_version}</span>
            <span className="tabular-nums">Authority {trace.authority}</span>
          </div>
          {trace.entries.length === 0 ? (
            <p className="text-[11px] leading-relaxed text-muted-foreground">No calculation entries were needed for this response.</p>
          ) : (
            trace.entries.map((entry) => (
              <div key={`${entry.label}-${entry.calculation}`} className="space-y-1 border-b border-indigo-100 pb-2 last:border-0 last:pb-0">
                <div className="flex items-center justify-between gap-2 text-[11px]">
                  <span className="text-muted-foreground">{entry.label}</span>
                  <span className="financial-number font-medium text-foreground">{formatPaise(entry.value_paise, { signed: true })}</span>
                </div>
                <p className="text-[10px] leading-relaxed text-muted-foreground">{entry.calculation}</p>
                {entry.source_refs.length > 0 ? (
                  <p className="tabular-nums text-[10px] text-primary">{entry.source_refs.join(" · ")}</p>
                ) : null}
              </div>
            ))
          )}
          {trace.residual_paise !== null && trace.residual_paise !== undefined ? (
            <div className="flex items-center justify-between border-t border-indigo-200 pt-2 text-xs">
              <span className="font-semibold text-foreground">Residual</span>
              <span className="financial-number font-semibold text-foreground">{formatPaise(trace.residual_paise, { signed: true })}</span>
            </div>
          ) : null}
          {trace.limitations.length > 0 ? (
            <div className="space-y-1 rounded-md bg-muted/40 p-2">
              {trace.limitations.map((limitation) => (
                <p key={limitation} className="text-[10px] leading-relaxed text-muted-foreground">
                  {limitation}
                </p>
              ))}
            </div>
          ) : null}
        </div>
      )}
      <p className="mt-3 text-[10px] leading-relaxed text-muted-foreground">
        Calculated from integer paise in authoritative records. Gemini output is never used for this calculation.
      </p>
    </Card>
  );
}
