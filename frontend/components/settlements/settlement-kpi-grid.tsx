"use client";

import { Banknote, Clock3, Coins, ReceiptText, ShieldAlert } from "lucide-react";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { KpiCard } from "@/components/shared/kpi-card";
import { LoadingState } from "@/components/shared/loading-state";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import type { MetricComparison, SettlementSummary } from "@/lib/api/client";
import { formatBps, formatDateTimeIST, formatPaise } from "@/lib/format";

type SettlementKpiGridProps = {
  summary?: SettlementSummary;
  loading?: boolean;
  error?: Error | null;
  onRetry: () => void;
};

const KPI_DEFINITIONS: {
  key: string;
  label: string;
  accent: "emerald" | "amber" | "blue" | "red";
  icon: typeof Banknote;
}[] = [
  { key: "total_settled_amount", label: "Completed payouts", accent: "emerald", icon: Banknote },
  { key: "pending_settlement_amount", label: "Pending settlements", accent: "amber", icon: Clock3 },
  { key: "payout_discrepancy_amount", label: "Discrepancies", accent: "red", icon: ShieldAlert },
  { key: "next_settlement", label: "Next settlement", accent: "blue", icon: Clock3 },
];

function metricChange(metric: MetricComparison | undefined): number | null {
  if (!metric || metric.change_bps === 0 || metric.previous_value === metric.value) return null;
  return metric.change_bps / 100;
}

function metricCaption(metric: MetricComparison | undefined): string {
  if (!metric) return "Awaiting authoritative summary data";
  if (metric.key === "total_settled_amount" || metric.key === "payout_discrepancy_amount") {
    return `${metric.caption} · date-filtered`;
  }
  return `${metric.caption} · current outstanding`;
}

function describeError(error: Error | null | undefined): string {
  return error?.message ?? "The settlement summary could not be loaded.";
}

export function SettlementKpiGrid({ summary, loading = false, error = null, onRetry }: SettlementKpiGridProps) {
  if (!summary) {
    if (loading) return <LoadingState cards={4} />;
    if (error) {
      return (
        <ErrorState
          title="Settlement summary unavailable"
          message={describeError(error)}
          onRetry={onRetry}
        />
      );
    }
    return (
      <EmptyState
        title="No settlement summary"
        description="Adjust the date range or filters to load authoritative settlement metrics."
      />
    );
  }

  const metrics = summary.metrics;
  const secondaryMetrics: { label: string; value: string; title: string }[] = [
    {
      label: "Settlements in range",
      value: metrics.settlement_count.toLocaleString("en-IN"),
      title: `${metrics.completed_count} completed · ${metrics.pending_count} pending · ${metrics.processing_count} processing · ${metrics.failed_count} failed`,
    },
    { label: "Completion rate", value: formatBps(metrics.completion_rate_bps), title: formatBps(metrics.completion_rate_bps) },
    {
      label: "Processing payouts",
      value: formatPaise(metrics.outstanding_processing_paise, { compact: true }),
      title: formatPaise(metrics.outstanding_processing_paise),
    },
    {
      label: "Expected payout",
      value: formatPaise(metrics.expected_payout_paise, { compact: true }),
      title: formatPaise(metrics.expected_payout_paise),
    },
    {
      label: "Actual payout",
      value: formatPaise(metrics.actual_payout_paise, { compact: true }),
      title: formatPaise(metrics.actual_payout_paise),
    },
    {
      label: "Gross captured",
      value: formatPaise(metrics.gross_amount_paise, { compact: true }),
      title: formatPaise(metrics.gross_amount_paise),
    },
    {
      label: "Processing fees",
      value: formatPaise(metrics.processing_fees_paise, { compact: true }),
      title: formatPaise(metrics.processing_fees_paise),
    },
    {
      label: "Processing GST",
      value: formatPaise(metrics.processing_gst_paise, { compact: true }),
      title: formatPaise(metrics.processing_gst_paise),
    },
    {
      label: "Refund deductions",
      value: formatPaise(metrics.refund_deductions_paise, { compact: true }),
      title: formatPaise(metrics.refund_deductions_paise),
    },
    {
      label: "Signed adjustments",
      value: formatPaise(metrics.signed_adjustments_paise, { compact: true, signed: true }),
      title: formatPaise(metrics.signed_adjustments_paise, { signed: true }),
    },
    {
      label: "Net discrepancy",
      value: formatPaise(metrics.net_discrepancy_paise, { compact: true, signed: true }),
      title: formatPaise(metrics.net_discrepancy_paise, { signed: true }),
    },
    {
      label: "Failed payout exposure",
      value: formatPaise(metrics.outstanding_failed_paise, { compact: true }),
      title: formatPaise(metrics.outstanding_failed_paise),
    },
  ];

  return (
    <div className="min-w-0 space-y-4">
      {error ? (
        <ErrorState title="Summary refresh failed" message={describeError(error)} onRetry={onRetry} />
      ) : null}
      <section aria-label="Settlement key performance indicators" className="grid min-w-0 grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {KPI_DEFINITIONS.map((definition) => {
          const isNext = definition.key === "next_settlement";
          const metric = summary.kpis[definition.key];
          const change = metricChange(metric);
          const nextValue = metrics.next_settlement_at
            ? `${formatDateTimeIST(metrics.next_settlement_at)} IST`
            : "—";
          return (
            <KpiCard
              key={definition.key}
              label={definition.label}
              value={isNext ? nextValue : metric ? formatPaise(metric.value, { compact: true }) : "—"}
              valueTitle={isNext ? nextValue : metric ? formatPaise(metric.value) : undefined}
              changeValue={isNext ? null : change}
              caption={isNext ? "Future · all-time" : metricCaption(metric)}
              icon={definition.icon}
              accent={definition.accent}
              loading={loading}
            />
          );
        })}
      </section>

      <Card className="min-w-0 p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <ReceiptText className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
            <h2 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              Reconciliation metrics
            </h2>
          </div>
          <Badge variant="neutral">
            <Coins className="h-3 w-3" />
            Integer paise · Asia/Kolkata
          </Badge>
        </div>
        <dl className="grid min-w-0 grid-cols-2 gap-x-4 gap-y-3 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-6">
          {secondaryMetrics.map((item) => (
            <div key={item.label} className="min-w-0">
              <dt className="truncate text-[10px] font-medium uppercase tracking-wide text-muted-foreground" title={item.label}>
                {item.label}
              </dt>
              <dd className="financial-number mt-1 truncate text-sm font-semibold text-foreground" title={item.title}>
                {item.value}
              </dd>
            </div>
          ))}
        </dl>
      </Card>
    </div>
  );
}
