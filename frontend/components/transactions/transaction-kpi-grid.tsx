"use client";

import { Activity, CircleAlert, Clock3, ReceiptText, Wallet } from "lucide-react";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { KpiCard } from "@/components/shared/kpi-card";
import { LoadingState } from "@/components/shared/loading-state";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import type { MetricComparison, TransactionSummary } from "@/lib/api/client";
import { formatBps, formatDateTimeIST, formatPaise } from "@/lib/format";

type TransactionKpiGridProps = {
  summary?: TransactionSummary;
  loading?: boolean;
  error?: Error | null;
  onRetry: () => void;
};

const KPI_DEFINITIONS: {
  key: string;
  label: string;
  accent: "blue" | "emerald" | "red" | "amber";
  icon: typeof Activity;
}[] = [
  { key: "total_transactions", label: "Total transactions", accent: "blue", icon: ReceiptText },
  { key: "successful_payments", label: "Successful payments", accent: "emerald", icon: Activity },
  { key: "failed_payments", label: "Failed payments", accent: "red", icon: CircleAlert },
  { key: "pending_payments", label: "Pending payments", accent: "amber", icon: Clock3 },
];

function metricValue(metric: MetricComparison | undefined): string {
  if (!metric) return "—";
  if (metric.unit === "paise") return formatPaise(metric.value, { compact: true });
  if (metric.unit === "bps") return formatBps(metric.value);
  return metric.value.toLocaleString("en-IN");
}

function metricTitle(metric: MetricComparison | undefined): string {
  if (!metric) return "Awaiting authoritative summary data";
  if (metric.unit === "paise") return formatPaise(metric.value);
  if (metric.unit === "bps") return formatBps(metric.value);
  return `${metric.value.toLocaleString("en-IN")} · previous ${metric.previous_value.toLocaleString("en-IN")}`;
}

function metricChange(metric: MetricComparison | undefined): number | null {
  if (!metric || metric.change_bps === 0 || metric.previous_value === metric.value) return null;
  return metric.change_bps / 100;
}

const SECONDARY_METRIC_KEYS: { key: string; label: string }[] = [
  { key: "gross_captured_paise", label: "Gross captured" },
  { key: "captured_count", label: "Captured count" },
  { key: "success_rate_bps", label: "Success rate" },
  { key: "failure_rate_bps", label: "Failure rate" },
  { key: "average_captured_paise", label: "Average captured" },
  { key: "refunded_count", label: "Refunded count" },
  { key: "processed_refund_paise", label: "Processed refunds" },
  { key: "processing_fees_paise", label: "Processing fees" },
  { key: "processing_gst_paise", label: "Processing GST" },
  { key: "expected_net_contribution_paise", label: "Expected net contribution" },
  { key: "unsettled_payment_paise", label: "Unsettled payments" },
];

export function TransactionKpiGrid({ summary, loading = false, error = null, onRetry }: TransactionKpiGridProps) {
  if (!summary) {
    if (loading) return <LoadingState cards={4} />;
    if (error) {
      return <ErrorState title="Transaction summary unavailable" message={error.message} onRetry={onRetry} />;
    }
    return (
      <EmptyState
        title="No transaction summary"
        description="Adjust the date range or filters to load authoritative transaction metrics."
      />
    );
  }

  const metrics = summary.metrics;
  const secondaryMetrics = SECONDARY_METRIC_KEYS.map((definition) => ({
    label: definition.label,
    value: metricValue(metrics[definition.key]),
    title: metricTitle(metrics[definition.key]),
  }));

  return (
    <div className="min-w-0 space-y-4">
      {error ? <ErrorState title="Summary refresh failed" message={error.message} onRetry={onRetry} /> : null}
      <section
        aria-label="Transaction key performance indicators"
        data-testid="transaction-kpis"
        className="grid min-w-0 grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4"
      >
        {KPI_DEFINITIONS.map((definition) => {
          const metric = summary.kpis[definition.key];
          return (
            <KpiCard
              key={definition.key}
              label={definition.label}
              value={metricValue(metric)}
              valueTitle={metricTitle(metric)}
              changeValue={metricChange(metric)}
              caption={metric?.caption ?? "Date-filtered · previous period comparison"}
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
            <Wallet className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
            <h2 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              Payment metrics
            </h2>
          </div>
          <Badge variant="neutral">Integer paise · Asia/Kolkata</Badge>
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
        <div className="mt-4 grid min-w-0 grid-cols-1 gap-3 border-t border-border pt-4 sm:grid-cols-3">
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Expected net contribution</p>
            <p className="financial-number mt-1 text-sm font-semibold text-foreground" title={metricTitle(metrics.expected_net_contribution_paise)}>
              {metricValue(metrics.expected_net_contribution_paise)}
            </p>
          </div>
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Unsettled payment value</p>
            <p className="financial-number mt-1 text-sm font-semibold text-foreground" title={metricTitle(metrics.unsettled_payment_paise)}>
              {metricValue(metrics.unsettled_payment_paise)}
            </p>
          </div>
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Comparable range</p>
            <p className="mt-1 text-sm text-foreground">
              {formatDateTimeIST(summary.selected_range.start)} to {formatDateTimeIST(summary.selected_range.end)} IST
            </p>
          </div>
        </div>
      </Card>
    </div>
  );
}
