"use client";

import { BadgeIndianRupee, CalendarClock, CircleDollarSign, FileCheck2, ReceiptText } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { KpiCard } from "@/components/shared/kpi-card";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { InvoiceMetric, InvoiceSummary } from "@/lib/api/invoices";
import { formatBps, formatCompactINR } from "@/lib/format";

const CARD_CONFIG: Record<string, { label: string; icon: LucideIcon; accent: "blue" | "indigo" | "emerald" | "amber" | "red" }> = {
  total_invoices: { label: "Total invoices", icon: ReceiptText, accent: "blue" },
  billed_paise: { label: "Billed value", icon: BadgeIndianRupee, accent: "indigo" },
  collected_paise: { label: "Collected", icon: CircleDollarSign, accent: "emerald" },
  outstanding_paise: { label: "Outstanding", icon: CalendarClock, accent: "amber" },
  overdue_paise: { label: "Overdue", icon: FileCheck2, accent: "red" },
};

function metricValue(metric: InvoiceMetric): string {
  if (metric.unit === "paise") return formatCompactINR(metric.value);
  if (metric.unit === "bps") return formatBps(metric.value);
  return metric.value.toLocaleString("en-IN");
}

export function InvoiceSummaryCards({ summary, loading }: { summary?: InvoiceSummary; loading?: boolean }) {
  const kpis = Object.values(summary?.kpis ?? {});
  return (
    <section className="space-y-4" data-testid="invoice-summary" aria-label="Invoice summary">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {kpis.length === 0
          ? Array.from({ length: 4 }).map((_, index) => (
              <KpiCard
                key={index}
                label={["Total invoices", "Billed value", "Collected", "Outstanding"][index]}
                value=""
                caption="Loading authoritative data"
                icon={ReceiptText}
                loading
              />
            ))
          : kpis.map((metric) => {
              const config = CARD_CONFIG[metric.key] ?? {
                label: metric.label,
                icon: ReceiptText,
                accent: "neutral" as const,
              };
              return (
                <KpiCard
                  key={metric.key}
                  label={config.label}
                  value={metricValue(metric)}
                  valueTitle={`${metric.label}: ${metric.value}`}
                  changeValue={metric.change_bps / 100}
                  caption={metric.caption}
                  icon={config.icon}
                  accent={config.accent}
                  loading={loading}
                />
              );
            })}
      </div>
      <Card>
        <CardHeader className="pb-3">
          <CardTitle>Collection quality</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-2">
          {Object.values(summary?.metrics ?? {}).map((metric) => (
            <div
              key={metric.key}
              className="flex min-w-[180px] flex-1 flex-col gap-1 rounded-control border border-border bg-secondary/40 p-3"
            >
              <span className="text-[11px] font-medium uppercase tracking-wide text-muted-foreground">{metric.label}</span>
              <span className="financial-number text-sm font-semibold text-foreground">{metricValue(metric)}</span>
              <span className="text-[11px] text-muted-foreground">{metric.caption}</span>
            </div>
          ))}
        </CardContent>
      </Card>
    </section>
  );
}
