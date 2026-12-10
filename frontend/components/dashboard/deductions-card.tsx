import Link from "next/link";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { DashboardDeductions } from "@/lib/api/client";
import { formatPaise, formatSignedPaise } from "@/lib/format";
import { cn } from "@/lib/utils";

type WaterfallStep = {
  label: string;
  amount: bigint;
  balance: bigint;
  tone: "base" | "negative" | "positive" | "total";
};

export function DeductionsCard({ deductions }: { deductions: DashboardDeductions }) {
  const gross = BigInt(deductions.gross_sales_paise);
  const steps: WaterfallStep[] = [];
  let running = gross;

  steps.push({ label: "Gross sales", amount: gross, balance: running, tone: "base" });

  const subtract = (label: string, value: number) => {
    const amount = -BigInt(value);
    running += amount;
    steps.push({ label, amount, balance: running, tone: "negative" });
  };

  subtract("Refunds", deductions.refunds_paise);
  subtract("Processing fees", deductions.fees_paise);
  subtract("Processing GST", deductions.processing_gst_paise);

  const adjustments = BigInt(deductions.adjustments_paise);
  running += adjustments;
  steps.push({ label: "Adjustments", amount: adjustments, balance: running, tone: adjustments < 0n ? "negative" : "positive" });

  const expected = BigInt(deductions.expected_payout_paise);
  const actual = BigInt(deductions.actual_payout_paise);
  const variance = BigInt(deductions.variance_paise);
  steps.push({ label: "Expected payout", amount: expected, balance: expected, tone: "total" });
  steps.push({ label: "Actual payout", amount: actual, balance: actual, tone: "total" });
  steps.push({ label: "Variance", amount: variance, balance: variance, tone: variance === 0n ? "total" : variance > 0n ? "positive" : "negative" });

  const barTone: Record<WaterfallStep["tone"], string> = {
    base: "bg-primary",
    negative: "bg-warning",
    positive: "bg-success",
    total: "bg-foreground/70",
  };

  return (
    <Card className="min-w-0">
      <CardHeader>
        <CardTitle>Deduction waterfall</CardTitle>
        <CardDescription className="mt-1">
          Deterministic integer-paise sequence. Expected and actual payouts use the reconciled database values.
        </CardDescription>
      </CardHeader>
      <CardContent className="min-w-0">
        <ol className="space-y-2">
          {steps.map((step) => {
            const width =
              gross > 0n ? Math.min(100, Math.max(0, Number((step.amount < 0n ? -step.amount : step.amount) * 10_000n) / Number(gross) / 100)) : 0;
            return (
              <li key={step.label} className="min-w-0 rounded-lg border border-border bg-muted/20 p-3">
                <div className="flex min-w-0 items-start justify-between gap-3">
                  {step.label === "Refunds" ? (
                    <Link href="/refunds" className="min-w-0 truncate text-xs font-medium text-primary hover:underline" data-testid="dashboard-refunds-link">
                      {step.label}
                    </Link>
                  ) : (
                    <p className="min-w-0 truncate text-xs font-medium text-foreground">{step.label}</p>
                  )}
                  <span
                    className={cn(
                      "financial-number shrink-0 text-xs font-semibold",
                      step.tone === "negative" ? "text-destructive" : step.tone === "positive" ? "text-success" : "text-foreground",
                    )}
                    title={formatPaise(step.amount)}
                  >
                    {formatSignedPaise(step.amount)}
                  </span>
                </div>
                <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-muted">
                  <div className={cn("h-full rounded-full", barTone[step.tone])} style={{ width: `${width}%` }} />
                </div>
                <p className="financial-number mt-1 text-[10px] text-muted-foreground">
                  Balance {formatPaise(step.balance)}
                </p>
              </li>
            );
          })}
        </ol>
      </CardContent>
    </Card>
  );
}
