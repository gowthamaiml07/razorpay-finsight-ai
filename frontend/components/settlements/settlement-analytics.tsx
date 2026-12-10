"use client";

import type { ReactNode } from "react";
import {
  Area,
  Bar,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { LoadingState } from "@/components/shared/loading-state";
import { Skeleton } from "@/components/ui/skeleton";
import type {
  SettlementBreakdownBucket,
  SettlementDiscrepancyValue,
  SettlementGranularity,
  SettlementReconciliationValue,
  SettlementStatusValue,
  SettlementSummary,
  SettlementTrend,
} from "@/lib/api/client";
import { CHART_COLORS } from "@/lib/chart-theme";
import {
  SETTLEMENT_DISCREPANCY_OPTIONS,
  SETTLEMENT_GRANULARITY_OPTIONS,
  settlementBucketFilter,
  settlementToggleFilter,
  type SettlementUrlState,
} from "@/lib/data/settlements";
import { formatBps, formatPaise } from "@/lib/format";
import { cn } from "@/lib/utils";

type SettlementAnalyticsProps = {
  trend?: SettlementTrend;
  summary?: SettlementSummary;
  loading?: boolean;
  error?: Error | null;
  onRetry: () => void;
  granularity: SettlementGranularity;
  status: SettlementStatusValue;
  reconciliation: SettlementReconciliationValue;
  discrepancy: SettlementDiscrepancyValue;
  onGranularityChange: (value: SettlementGranularity) => void;
  onFilterChange: (patch: Partial<SettlementUrlState>) => void;
};

type TooltipItem = {
  dataKey?: string | number;
  name?: string;
  value?: number;
  color?: string;
};

type ChartClickState = {
  activePayload?: { payload?: { start?: string } }[];
};

const AXIS_TICK = { fill: CHART_COLORS.axis, fontSize: 10 } as const;

function ChartCard({
  title,
  description,
  badge,
  children,
  legend,
}: {
  title: string;
  description: string;
  badge?: string;
  children: ReactNode;
  legend?: ReactNode;
}) {
  return (
    <Card className="min-w-0">
      <CardHeader className="gap-2">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="min-w-0">
            <CardTitle>{title}</CardTitle>
            <CardDescription className="mt-1">{description}</CardDescription>
          </div>
          {badge ? <Badge variant="neutral">{badge}</Badge> : null}
        </div>
        {legend ? <div className="min-w-0">{legend}</div> : null}
      </CardHeader>
      <CardContent className="min-w-0">{children}</CardContent>
    </Card>
  );
}

function ChartTooltip({
  active,
  payload,
  label,
  moneyKeys = [],
  countKeys = [],
  suffixKeys = [],
}: {
  active?: boolean;
  payload?: TooltipItem[];
  label?: string;
  moneyKeys?: string[];
  countKeys?: string[];
  suffixKeys?: string[];
}) {
  if (!active || !payload?.length) return null;
  return (
    <div className="max-w-[260px] rounded-lg border border-border bg-card p-3 text-xs shadow-popover">
      <p className="mb-2 font-semibold text-foreground">{label || "Settlement bucket"}</p>
      <div className="space-y-1.5">
        {payload.map((item, index) => {
          const key = String(item.dataKey ?? item.name ?? "");
          const value = item.value ?? 0;
          const rendered = moneyKeys.includes(key)
            ? formatPaise(value)
            : suffixKeys.includes(key)
              ? `${value.toLocaleString("en-IN")} min`
              : value.toLocaleString("en-IN");
          const unit = countKeys.includes(key) ? " (count)" : "";
          return (
            <div key={`${key}-${index}`} className="flex items-center justify-between gap-5">
              <span className="flex min-w-0 items-center gap-1.5 text-muted-foreground">
                <span className="h-1.5 w-1.5 shrink-0 rounded-full" style={{ backgroundColor: item.color }} />
                <span className="truncate">{item.name ?? key}{unit}</span>
              </span>
              <span className="financial-number shrink-0 font-medium text-foreground">{rendered}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function FilterLegend({
  label,
  options,
  value,
  onSelect,
}: {
  label: string;
  options: { value: string; label: string }[];
  value: string;
  onSelect: (value: string) => void;
}) {
  return (
    <div className="flex flex-wrap items-center gap-1" role="group" aria-label={label}>
      <span className="mr-1 text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">{label}</span>
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          aria-pressed={value === option.value}
          onClick={() => onSelect(option.value)}
          className={cn(
            "rounded-control border px-2 py-1 text-[11px] font-medium transition-colors",
            value === option.value
              ? "border-primary/25 bg-primary-soft text-primary"
              : "border-border bg-card text-muted-foreground hover:bg-muted/50",
          )}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}

function BucketLegend({
  buckets,
  activeValue,
  onSelect,
  ariaLabel = "Filter table by chart category",
}: {
  buckets: SettlementBreakdownBucket[];
  activeValue: string;
  onSelect: (value: string) => void;
  ariaLabel?: string;
}) {
  return (
    <div className="flex flex-wrap gap-1" role="group" aria-label={ariaLabel}>
      {buckets.map((bucket) => (
        <button
          key={bucket.key}
          type="button"
          aria-pressed={activeValue === bucket.key}
          onClick={() => onSelect(settlementToggleFilter(activeValue, bucket.key))}
          className={cn(
            "rounded-control border px-2 py-1 text-[10px] font-medium transition-colors",
            activeValue === bucket.key
              ? "border-primary/25 bg-primary-soft text-primary"
              : "border-border bg-card text-muted-foreground hover:bg-muted/50",
          )}
          title={`${bucket.label} · ${bucket.count.toLocaleString("en-IN")} settlements · ${formatPaise(bucket.amount_paise)}`}
        >
          {bucket.label} · {bucket.count.toLocaleString("en-IN")}
        </button>
      ))}
    </div>
  );
}

function ChartEmpty({ message }: { message: string }) {
  return <EmptyState title="No chart data" description={message} />;
}

export function SettlementAnalytics({
  trend,
  summary,
  loading = false,
  error = null,
  onRetry,
  granularity,
  status,
  reconciliation,
  discrepancy,
  onGranularityChange,
  onFilterChange,
}: SettlementAnalyticsProps) {
  if (!trend) {
    if (loading) return <LoadingState cards={4} />;
    if (error) {
      return <ErrorState title="Settlement trends unavailable" message={error.message} onRetry={onRetry} />;
    }
    return <ChartEmpty message="Adjust the date range or filters to load settlement analytics." />;
  }

  const filterByBucketStart = (start: string) => {
    const patch = settlementBucketFilter(start, granularity);
    if (patch) onFilterChange(patch);
  };

  const handleBucketClick = (state: unknown) => {
    const start = (state as ChartClickState).activePayload?.[0]?.payload?.start;
    if (start) filterByBucketStart(start);
  };

  const points = trend.points.map((point) => ({
    label: point.label,
    start: point.start,
    expected_payout_paise: point.expected_payout_paise,
    actual_payout_paise: point.actual_payout_paise,
    settlement_count: point.settlement_count,
    completed_count: point.completed_count,
    discrepancy_count: point.discrepancy_count,
    absolute_discrepancy_paise: point.absolute_discrepancy_paise,
    average_completion_proxy_minutes: point.average_completion_proxy_minutes,
  }));
  const dateBuckets = points.map((point) => ({
    key: point.start,
    label: point.label,
    count: point.settlement_count,
    amount_paise: point.expected_payout_paise,
    percentage_bps: 0,
  }));
  const feeRows = [
    { label: "Processing fees", value: trend.fee_tax_totals.processing_fees_paise },
    { label: "Processing GST", value: trend.fee_tax_totals.processing_gst_paise },
    { label: "Refund deductions", value: trend.fee_tax_totals.refund_deductions_paise },
    { label: "Signed adjustments", value: trend.fee_tax_totals.signed_adjustments_paise },
    { label: "Absolute discrepancy", value: trend.fee_tax_totals.absolute_discrepancy_paise },
  ];

  return (
    <div className="min-w-0 space-y-4">
      {error ? <ErrorState title="Trend refresh failed" message={error.message} onRetry={onRetry} /> : null}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
          <Badge variant="neutral">{trend.selected_range.label}</Badge>
          <span>Asia/Kolkata boundaries · UTC storage</span>
          {summary ? (
            <span>
              {summary.metrics.completed_count.toLocaleString("en-IN")} completed of{" "}
              {summary.metrics.settlement_count.toLocaleString("en-IN")} settlements
            </span>
          ) : null}
        </div>
        <FilterLegend
          label="Buckets"
          options={SETTLEMENT_GRANULARITY_OPTIONS}
          value={granularity}
          onSelect={(value) => onGranularityChange(value as SettlementGranularity)}
        />
      </div>

      <div className="grid min-w-0 grid-cols-1 gap-4 2xl:grid-cols-2">
        <ChartCard
          title="Expected vs actual payout"
          description="Payout amounts in ₹ by settlement bucket; values come from the trends API."
          badge="Amount · ₹"
          legend={
            <div className="min-w-0 space-y-2">
              <div className="flex flex-wrap gap-3 text-[10px] text-muted-foreground">
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: CHART_COLORS.primary }} />
                  Expected payout
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: CHART_COLORS.success }} />
                  Actual payout
                </span>
              </div>
              <BucketLegend
                buckets={dateBuckets}
                activeValue=""
                ariaLabel="Filter by date bucket"
                onSelect={filterByBucketStart}
              />
            </div>
          }
        >
          {points.length === 0 ? (
            <ChartEmpty message="No payout buckets in this range." />
          ) : (
            <div className="h-[220px] w-full min-w-0 cursor-pointer" aria-label="Expected versus actual payout chart; click a point to filter by date">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={points} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} onClick={handleBucketClick}>
                  <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="label" tick={AXIS_TICK} tickLine={false} axisLine={false} minTickGap={20} dy={8} />
                  <YAxis
                    tick={AXIS_TICK}
                    tickLine={false}
                    axisLine={false}
                    width={64}
                    tickFormatter={(value: number) => formatPaise(value, { compact: true })}
                  />
                  <Tooltip content={<ChartTooltip moneyKeys={["expected_payout_paise", "actual_payout_paise"]} />} />
                  <Area
                    type="monotone"
                    dataKey="expected_payout_paise"
                    name="Expected payout"
                    stroke={CHART_COLORS.primary}
                    strokeWidth={2}
                    fill="transparent"
                    dot={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="actual_payout_paise"
                    name="Actual payout"
                    stroke={CHART_COLORS.success}
                    strokeWidth={2}
                    dot={false}
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          )}
        </ChartCard>

        <ChartCard
          title="Settlement status distribution"
          description="Settlement count by status; click a category to filter the table."
          badge="Count · settlements"
          legend={<BucketLegend buckets={trend.status_distribution} activeValue={status} onSelect={(value) => onFilterChange({ status: value as SettlementStatusValue, page: 1 })} />}
        >
          {trend.status_distribution.length === 0 ? (
            <ChartEmpty message="No settlement statuses in this range." />
          ) : (
            <div className="h-[220px] w-full min-w-0" aria-label="Settlement status distribution chart">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={trend.status_distribution} layout="vertical" margin={{ top: 4, right: 16, left: 8, bottom: 4 }}>
                  <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" horizontal={false} />
                  <XAxis type="number" tick={AXIS_TICK} tickLine={false} axisLine={false} allowDecimals={false} />
                  <YAxis type="category" dataKey="label" tick={AXIS_TICK} tickLine={false} axisLine={false} width={96} />
                  <Tooltip content={<ChartTooltip countKeys={["count"]} moneyKeys={["amount_paise"]} />} />
                  <Bar
                    dataKey="count"
                    name="Settlements"
                    fill={CHART_COLORS.primary}
                    radius={[0, 4, 4, 0]}
                    cursor="pointer"
                    onClick={(entry: unknown) => {
                      const key = (entry as { payload?: { key?: string } })?.payload?.key;
                      if (key) onFilterChange({ status: settlementToggleFilter(status, key) as SettlementStatusValue, page: 1 });
                    }}
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          )}
        </ChartCard>

        <ChartCard
          title="Settlement volume"
          description="Completed and total settlement counts by bucket; count-based, not monetary."
          badge="Count · settlements"
        >
          {points.length === 0 ? (
            <ChartEmpty message="No settlement volume in this range." />
          ) : (
            <div className="h-[220px] w-full min-w-0 cursor-pointer" aria-label="Settlement volume chart; click a point to filter by date">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={points} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} onClick={handleBucketClick}>
                  <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="label" tick={AXIS_TICK} tickLine={false} axisLine={false} minTickGap={20} dy={8} />
                  <YAxis tick={AXIS_TICK} tickLine={false} axisLine={false} width={36} allowDecimals={false} />
                  <Tooltip content={<ChartTooltip countKeys={["settlement_count", "completed_count"]} />} />
                  <Bar dataKey="settlement_count" name="Settlements" fill={CHART_COLORS.neutral} radius={[4, 4, 0, 0]} />
                  <Line type="monotone" dataKey="completed_count" name="Completed" stroke={CHART_COLORS.success} strokeWidth={2} dot={false} />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          )}
        </ChartCard>

        <ChartCard
          title="Discrepancy trend"
          description="Absolute payout discrepancy in ₹ and discrepancy count by bucket."
          badge="Amount + count"
          legend={
            <FilterLegend
              label="Discrepancy filter"
              options={SETTLEMENT_DISCREPANCY_OPTIONS}
              value={discrepancy}
              onSelect={(value) => onFilterChange({ discrepancy: value as SettlementDiscrepancyValue, page: 1 })}
            />
          }
        >
          {points.length === 0 ? (
            <ChartEmpty message="No discrepancy buckets in this range." />
          ) : (
            <div className="h-[220px] w-full min-w-0 cursor-pointer" aria-label="Discrepancy trend chart; click a point to filter by date">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={points} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} onClick={handleBucketClick}>
                  <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="label" tick={AXIS_TICK} tickLine={false} axisLine={false} minTickGap={20} dy={8} />
                  <YAxis
                    yAxisId="money"
                    tick={AXIS_TICK}
                    tickLine={false}
                    axisLine={false}
                    width={64}
                    tickFormatter={(value: number) => formatPaise(value, { compact: true })}
                  />
                  <YAxis yAxisId="count" orientation="right" tick={AXIS_TICK} tickLine={false} axisLine={false} width={32} allowDecimals={false} />
                  <Tooltip content={<ChartTooltip moneyKeys={["absolute_discrepancy_paise"]} countKeys={["discrepancy_count"]} />} />
                  <Bar
                    yAxisId="money"
                    dataKey="absolute_discrepancy_paise"
                    name="Absolute discrepancy"
                    fill={CHART_COLORS.warning}
                    radius={[4, 4, 0, 0]}
                  />
                  <Line
                    yAxisId="count"
                    type="monotone"
                    dataKey="discrepancy_count"
                    name="Discrepant settlements"
                    stroke={CHART_COLORS.primary}
                    strokeWidth={2}
                    dot={false}
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          )}
        </ChartCard>

        <ChartCard
          title="Fees, taxes and adjustments"
          description="Authoritative fee and tax totals for the selected range, in ₹."
          badge="Amount · ₹"
        >
          <div className="h-[220px] w-full min-w-0" aria-label="Fees and taxes chart">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={feeRows} layout="vertical" margin={{ top: 4, right: 16, left: 8, bottom: 4 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" horizontal={false} />
                <XAxis type="number" tick={AXIS_TICK} tickLine={false} axisLine={false} tickFormatter={(value: number) => formatPaise(value, { compact: true })} />
                <YAxis type="category" dataKey="label" tick={AXIS_TICK} tickLine={false} axisLine={false} width={112} />
                <Tooltip content={<ChartTooltip moneyKeys={["value"]} />} />
                <Bar dataKey="value" name="Amount" fill={CHART_COLORS.primary} radius={[0, 4, 4, 0]} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
          <details className="mt-2 text-[11px] text-muted-foreground">
            <summary className="cursor-pointer font-medium text-foreground">View exact amounts</summary>
            <table className="mt-2 w-full border-collapse text-left">
              <thead>
                <tr className="border-b border-border">
                  <th scope="col" className="py-1.5 font-medium">Component</th>
                  <th scope="col" className="py-1.5 text-right font-medium">Amount</th>
                </tr>
              </thead>
              <tbody>
                {feeRows.map((row) => (
                  <tr key={row.label} className="border-b border-border/60">
                    <td className="py-1.5">{row.label}</td>
                    <td className="financial-number py-1.5 text-right text-foreground">{formatPaise(row.value)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </details>
        </ChartCard>

        <ChartCard
          title="Completion proxy duration"
          description="Average recorded completion interval in minutes; future settlements are excluded."
          badge="Minutes"
        >
          {points.length === 0 ? (
            <ChartEmpty message="No completion proxy durations in this range." />
          ) : (
            <div className="h-[220px] w-full min-w-0 cursor-pointer" aria-label="Completion proxy duration chart; click a point to filter by date">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={points} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} onClick={handleBucketClick}>
                  <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="label" tick={AXIS_TICK} tickLine={false} axisLine={false} minTickGap={20} dy={8} />
                  <YAxis tick={AXIS_TICK} tickLine={false} axisLine={false} width={44} />
                  <Tooltip content={<ChartTooltip suffixKeys={["average_completion_proxy_minutes"]} />} />
                  <Line
                    type="monotone"
                    dataKey="average_completion_proxy_minutes"
                    name="Average completion"
                    stroke={CHART_COLORS.neutral}
                    strokeWidth={2}
                    dot={false}
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          )}
        </ChartCard>
      </div>

      <ChartCard
        title="Reconciliation distribution"
        description="Settlement count by reconciliation outcome; click a category to filter the table."
        badge="Count · settlements"
        legend={
          <BucketLegend
            buckets={trend.reconciliation_distribution}
            activeValue={reconciliation}
            onSelect={(value) => onFilterChange({ reconciliation: value as SettlementReconciliationValue, page: 1 })}
          />
        }
      >
        {trend.reconciliation_distribution.length === 0 ? (
          <ChartEmpty message="No reconciliation outcomes in this range." />
        ) : (
          <div className="h-[220px] w-full min-w-0" aria-label="Reconciliation distribution chart">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={trend.reconciliation_distribution} layout="vertical" margin={{ top: 4, right: 16, left: 8, bottom: 4 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" horizontal={false} />
                <XAxis type="number" tick={AXIS_TICK} tickLine={false} axisLine={false} allowDecimals={false} />
                <YAxis type="category" dataKey="label" tick={AXIS_TICK} tickLine={false} axisLine={false} width={132} />
                <Tooltip content={<ChartTooltip countKeys={["count"]} moneyKeys={["amount_paise"]} />} />
                <Bar
                  dataKey="count"
                  name="Settlements"
                  fill={CHART_COLORS.success}
                  radius={[0, 4, 4, 0]}
                  cursor="pointer"
                  onClick={(entry: unknown) => {
                    const key = (entry as { payload?: { key?: string } })?.payload?.key;
                    if (key) onFilterChange({ reconciliation: settlementToggleFilter(reconciliation, key) as SettlementReconciliationValue, page: 1 });
                  }}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        )}
      </ChartCard>

      {loading && trend ? <Skeleton className="h-1 w-full" /> : null}
      {summary ? (
        <p className="text-[11px] text-muted-foreground">
          Absolute discrepancy reconciles to {formatPaise(summary.metrics.absolute_discrepancy_paise)} across the selected range.
        </p>
      ) : null}
      <span className="sr-only">Completion rate {formatBps(summary?.metrics.completion_rate_bps ?? 0)}</span>
    </div>
  );
}
