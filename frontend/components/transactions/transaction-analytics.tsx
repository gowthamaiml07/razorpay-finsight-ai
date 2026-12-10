"use client";

import { useState, type ReactNode } from "react";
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
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { FinancialAmount } from "@/components/shared/financial-amount";
import { LoadingState } from "@/components/shared/loading-state";
import { StatusBadge } from "@/components/shared/status-badge";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import type {
  TransactionFailureBucket,
  TransactionFailures,
  TransactionGranularity,
  TransactionPaymentMethods,
  TransactionTrend,
} from "@/lib/api/client";
import { CHART_COLORS } from "@/lib/chart-theme";
import {
  TRANSACTION_GRANULARITY_OPTIONS,
  transactionBucketFilter,
  transactionToggleFilter,
  type TransactionUrlState,
} from "@/lib/data/transactions";
import { formatBps, formatDateTimeIST, formatPaise } from "@/lib/format";
import { cn } from "@/lib/utils";

type TransactionAnalyticsProps = {
  trend?: TransactionTrend;
  paymentMethods?: TransactionPaymentMethods;
  failures?: TransactionFailures;
  loading?: boolean;
  error?: Error | null;
  onRetry: () => void;
  granularity: TransactionGranularity;
  status: string;
  paymentMethod: string;
  failureCategory: string;
  onGranularityChange: (value: TransactionGranularity) => void;
  onFilterChange: (patch: Partial<TransactionUrlState>) => void;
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
  legend,
  children,
}: {
  title: string;
  description: string;
  badge?: string;
  legend?: ReactNode;
  children: ReactNode;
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
  bpsKeys = [],
}: {
  active?: boolean;
  payload?: TooltipItem[];
  label?: string;
  moneyKeys?: string[];
  countKeys?: string[];
  bpsKeys?: string[];
}) {
  if (!active || !payload?.length) return null;
  return (
    <div className="max-w-[280px] rounded-lg border border-border bg-card p-3 text-xs shadow-popover">
      <p className="mb-2 font-semibold text-foreground">{label || "Transaction bucket"}</p>
      <div className="space-y-1.5">
        {payload.map((item, index) => {
          const key = String(item.dataKey ?? item.name ?? "");
          const value = item.value ?? 0;
          const rendered = moneyKeys.includes(key)
            ? formatPaise(value)
            : bpsKeys.includes(key)
              ? formatBps(value)
              : value.toLocaleString("en-IN");
          return (
            <div key={`${key}-${index}`} className="flex items-center justify-between gap-5">
              <span className="flex min-w-0 items-center gap-1.5 text-muted-foreground">
                <span className="h-1.5 w-1.5 shrink-0 rounded-full" style={{ backgroundColor: item.color }} />
                <span className="truncate">{item.name ?? key}</span>
              </span>
              <span className="financial-number shrink-0 font-medium text-foreground">
                {countKeys.includes(key) ? `${rendered} txns` : rendered}
              </span>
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

function ChartEmpty({ message }: { message: string }) {
  return <EmptyState title="No chart data" description={message} />;
}

function bucketCount(bucket: TransactionFailureBucket): number {
  return bucket.count ?? bucket.failed_count ?? bucket.failure_count ?? bucket.transaction_count ?? 0;
}

function PaymentMethodBreakdown({
  data,
  activeMethod,
  onSelect,
}: {
  data: TransactionPaymentMethods;
  activeMethod: string;
  onSelect: (value: string) => void;
}) {
  const [metric, setMetric] = useState<"count" | "amount">("amount");
  const rows = [...data.items].sort((a, b) =>
    metric === "amount"
      ? b.captured_amount_paise - a.captured_amount_paise
      : b.transaction_count - a.transaction_count,
  );
  const max = Math.max(
    1,
    ...rows.map((item) => (metric === "amount" ? item.captured_amount_paise : item.transaction_count)),
  );
  return (
    <Card className="min-w-0" data-testid="payment-method-breakdown">
      <CardHeader className="gap-2">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="min-w-0">
            <CardTitle>Payment method breakdown</CardTitle>
            <CardDescription className="mt-1">
              Authoritative method mix; select a method to filter the explorer.
            </CardDescription>
          </div>
          <div className="flex items-center gap-1" role="group" aria-label="Payment method chart metric">
            <button
              type="button"
              aria-pressed={metric === "amount"}
              onClick={() => setMetric("amount")}
              className={cn(
                "rounded-control border px-2 py-1 text-[11px] font-medium",
                metric === "amount" ? "border-primary/25 bg-primary-soft text-primary" : "border-border text-muted-foreground",
              )}
            >
              Amount
            </button>
            <button
              type="button"
              aria-pressed={metric === "count"}
              onClick={() => setMetric("count")}
              className={cn(
                "rounded-control border px-2 py-1 text-[11px] font-medium",
                metric === "count" ? "border-primary/25 bg-primary-soft text-primary" : "border-border text-muted-foreground",
              )}
            >
              Count
            </button>
          </div>
        </div>
      </CardHeader>
      <CardContent className="min-w-0">
        {rows.length === 0 ? (
          <ChartEmpty message="No payment-method rows in this range." />
        ) : (
          <ul className="min-w-0 space-y-3">
            {rows.map((item) => {
              const value = metric === "amount" ? item.captured_amount_paise : item.transaction_count;
              const width = Math.max(2, Math.round((value / max) * 100));
              return (
                <li key={item.key} className="min-w-0">
                  <button
                    type="button"
                    aria-pressed={activeMethod === item.label || activeMethod === item.key}
                    onClick={() =>
                      onSelect(transactionToggleFilter(activeMethod, activeMethod === item.key ? item.label : item.key))
                    }
                    className="w-full min-w-0 rounded-md text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/30"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                      <span className={cn("font-medium", activeMethod === item.label ? "text-primary" : "text-foreground")}>
                        {item.label}
                      </span>
                      <span className="financial-number text-muted-foreground">
                        {metric === "amount" ? formatPaise(value, { compact: true }) : `${value.toLocaleString("en-IN")} txns`}
                        <span className="ml-2">{formatBps(item.percentage_bps)}</span>
                      </span>
                    </div>
                    <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-muted">
                      <div
                        className="h-full rounded-full bg-primary"
                        style={{ width: `${width}%` }}
                        aria-hidden="true"
                      />
                    </div>
                    <div className="mt-1 flex flex-wrap gap-x-3 text-[10px] text-muted-foreground">
                      <span>{item.successful_count.toLocaleString("en-IN")} successful</span>
                      <span>{item.failed_count.toLocaleString("en-IN")} failed</span>
                      <span>{formatBps(item.success_rate_bps)} success</span>
                      <span>Avg {formatPaise(item.average_captured_paise, { compact: true })}</span>
                      <span>Fees {formatPaise(item.processing_fees_paise, { compact: true })}</span>
                      <span>GST {formatPaise(item.processing_gst_paise, { compact: true })}</span>
                    </div>
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}

function FailureIntelligence({
  data,
  activeCategory,
  onSelect,
}: {
  data: TransactionFailures;
  activeCategory: string;
  onSelect: (value: string) => void;
}) {
  const rows = [
    ...data.categories.map((item) => ({ ...item, source: "category" as const })),
    ...data.by_payment_method.map((item) => ({ ...item, source: "method" as const })),
  ];
  return (
    <Card className="min-w-0" data-testid="payment-failure-analytics">
      <CardHeader className="gap-2">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="min-w-0">
            <CardTitle>Failure intelligence</CardTitle>
            <CardDescription className="mt-1">{data.note}</CardDescription>
          </div>
          <div className="flex flex-wrap gap-2">
            <Badge variant="danger">{data.total_failed_count.toLocaleString("en-IN")} failed</Badge>
            <Badge variant="warning">{formatBps(data.failure_rate_bps)} failure rate</Badge>
          </div>
        </div>
      </CardHeader>
      <CardContent className="min-w-0 space-y-4">
        {rows.length === 0 ? (
          <ChartEmpty message="No failures were recorded in this range." />
        ) : (
          <div className="thin-scrollbar overflow-x-auto">
            <table className="w-full min-w-[520px] border-collapse text-left text-xs">
              <thead className="bg-muted/40">
                <tr>
                  <th scope="col" className="px-3 py-2 text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Category</th>
                  <th scope="col" className="px-3 py-2 text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Scope</th>
                  <th scope="col" className="px-3 py-2 text-right text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Failures</th>
                  <th scope="col" className="px-3 py-2 text-right text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Share</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((item, index) => (
                  <tr
                    key={`${item.source}-${item.key}-${index}`}
                    className="cursor-pointer border-b border-border/60 last:border-0 hover:bg-muted/30"
                    onClick={() => {
                      if (item.source === "category") onSelect(transactionToggleFilter(activeCategory, item.key));
                    }}
                  >
                    <td className="px-3 py-2 font-medium text-foreground">{item.label}</td>
                    <td className="px-3 py-2"><Badge variant="neutral">{item.source === "category" ? "Failure reason" : "Payment method"}</Badge></td>
                    <td className="financial-number px-3 py-2 text-right">{bucketCount(item).toLocaleString("en-IN")}</td>
                    <td className="financial-number px-3 py-2 text-right text-muted-foreground">
                      {item.percentage_bps === undefined ? "—" : formatBps(item.percentage_bps)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {data.recent_failed.length > 0 ? (
          <div className="min-w-0">
            <p className="mb-2 text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Recent failed payments</p>
            <ul className="divide-y divide-border rounded-lg border border-border">
              {data.recent_failed.map((item, index) => (
                <li key={item.id ?? item.payment_id ?? index} className="flex min-w-0 flex-wrap items-center gap-2 px-3 py-2">
                  <span className="financial-number min-w-0 flex-1 truncate text-xs text-foreground">
                    {item.payment_id ?? item.id ?? "—"}
                  </span>
                  <Badge variant="neutral">{item.payment_method ?? "—"}</Badge>
                  <span className="financial-number text-xs"><FinancialAmount value={item.amount_paise ?? null} /></span>
                  <StatusBadge status={item.payment_status ?? "failed"} />
                  <span className="min-w-0 flex-1 truncate text-[10px] text-muted-foreground">
                    {item.failure_category ?? item.failure_reason ?? "—"}
                  </span>
                  <span className="text-[10px] text-muted-foreground">{formatDateTimeIST(item.created_at ?? null)}</span>
                </li>
              ))}
            </ul>
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}

export function TransactionAnalytics({
  trend,
  paymentMethods,
  failures,
  loading = false,
  error = null,
  onRetry,
  granularity,
  status,
  paymentMethod,
  failureCategory,
  onGranularityChange,
  onFilterChange,
}: TransactionAnalyticsProps) {
  if (!trend && !paymentMethods && !failures) {
    if (loading) return <LoadingState cards={4} />;
    if (error) return <ErrorState title="Transaction analytics unavailable" message={error.message} onRetry={onRetry} />;
    return <ChartEmpty message="Adjust the date range or filters to load transaction analytics." />;
  }

  const points = (trend?.points ?? []).map((point) => ({
    ...point,
  }));
  const bucketClick = (state: unknown) => {
    const start = (state as ChartClickState).activePayload?.[0]?.payload?.start;
    if (!start) return;
    const patch = transactionBucketFilter(start, granularity);
    if (patch) onFilterChange(patch);
  };

  return (
    <div data-testid="transaction-analytics" className="min-w-0 space-y-4">
      {error ? <ErrorState title="Analytics refresh failed" message={error.message} onRetry={onRetry} /> : null}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
          <Badge variant="neutral">{trend?.selected_range?.label ?? "Selected range"}</Badge>
          <span>IST boundaries · UTC storage · authoritative paise totals</span>
        </div>
        <FilterLegend
          label="Buckets"
          options={TRANSACTION_GRANULARITY_OPTIONS}
          value={granularity}
          onSelect={(value) => onGranularityChange(value as TransactionGranularity)}
        />
      </div>

      <div className="grid min-w-0 grid-cols-1 gap-4 2xl:grid-cols-2">
        <ChartCard
          title="Transaction volume by status"
          description="Captured, failed and total payment count by bucket; click a bucket to filter."
          badge="Count · transactions"
        >
          {points.length === 0 ? (
            <ChartEmpty message="No transaction volume in this range." />
          ) : (
            <div className="h-[220px] w-full min-w-0 cursor-pointer" aria-label="Transaction volume by status chart">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={points} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} onClick={bucketClick}>
                  <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="label" tick={AXIS_TICK} tickLine={false} axisLine={false} minTickGap={20} dy={8} />
                  <YAxis tick={AXIS_TICK} tickLine={false} axisLine={false} width={40} allowDecimals={false} />
                  <Tooltip content={<ChartTooltip countKeys={["transaction_count", "successful_count", "failed_count"]} />} />
                  <Bar dataKey="transaction_count" name="Total" fill={CHART_COLORS.neutral} radius={[4, 4, 0, 0]} />
                  <Bar dataKey="successful_count" name="Successful" fill={CHART_COLORS.success} radius={[4, 4, 0, 0]} />
                  <Bar dataKey="failed_count" name="Failed" fill={CHART_COLORS.warning} radius={[4, 4, 0, 0]} />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          )}
          <div className="mt-2 flex flex-wrap gap-1" role="group" aria-label="Filter by transaction status">
            {[
              { value: "all", label: "All" },
              { value: "Captured", label: "Captured" },
              { value: "Failed", label: "Failed" },
              { value: "Created", label: "Pending" },
            ].map((option) => (
              <button
                key={option.value}
                type="button"
                aria-pressed={status === option.value}
                onClick={() => onFilterChange({ status: option.value, page: 1 })}
                className={cn(
                  "rounded-control border px-2 py-1 text-[10px] font-medium",
                  status === option.value ? "border-primary/25 bg-primary-soft text-primary" : "border-border text-muted-foreground",
                )}
              >
                {option.label}
              </button>
            ))}
          </div>
        </ChartCard>

        <ChartCard
          title="Captured amount"
          description="Captured value and refund deductions in ₹ by bucket."
          badge="Amount · ₹"
        >
          {points.length === 0 ? (
            <ChartEmpty message="No captured amounts in this range." />
          ) : (
            <div className="h-[220px] w-full min-w-0 cursor-pointer" aria-label="Captured amount chart">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={points} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} onClick={bucketClick}>
                  <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="label" tick={AXIS_TICK} tickLine={false} axisLine={false} minTickGap={20} dy={8} />
                  <YAxis
                    tick={AXIS_TICK}
                    tickLine={false}
                    axisLine={false}
                    width={64}
                    tickFormatter={(value: number) => formatPaise(value, { compact: true })}
                  />
                  <Tooltip content={<ChartTooltip moneyKeys={["captured_amount_paise", "refund_amount_paise"]} />} />
                  <Area
                    type="monotone"
                    dataKey="captured_amount_paise"
                    name="Captured"
                    stroke={CHART_COLORS.primary}
                    strokeWidth={2}
                    fill="transparent"
                    dot={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="refund_amount_paise"
                    name="Refunds"
                    stroke={CHART_COLORS.warning}
                    strokeWidth={2}
                    dot={false}
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          )}
        </ChartCard>

        <ChartCard
          title="Success and failure rate"
          description="Basis-point rates by bucket from authoritative counts."
          badge="Rate · bps"
        >
          {points.length === 0 ? (
            <ChartEmpty message="No rate buckets in this range." />
          ) : (
            <div className="h-[220px] w-full min-w-0 cursor-pointer" aria-label="Success and failure rate chart">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={points} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} onClick={bucketClick}>
                  <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="label" tick={AXIS_TICK} tickLine={false} axisLine={false} minTickGap={20} dy={8} />
                  <YAxis tick={AXIS_TICK} tickLine={false} axisLine={false} width={48} tickFormatter={(value: number) => formatBps(value, { digits: 0 })} />
                  <Tooltip content={<ChartTooltip bpsKeys={["success_rate_bps", "failure_rate_bps"]} />} />
                  <Line type="monotone" dataKey="success_rate_bps" name="Success rate" stroke={CHART_COLORS.success} strokeWidth={2} dot={false} />
                  <Line type="monotone" dataKey="failure_rate_bps" name="Failure rate" stroke={CHART_COLORS.warning} strokeWidth={2} dot={false} />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          )}
        </ChartCard>

        <ChartCard
          title="Average transaction value"
          description="Average captured amount and processing deductions by bucket."
          badge="Amount · ₹"
        >
          {points.length === 0 ? (
            <ChartEmpty message="No average-value buckets in this range." />
          ) : (
            <div className="h-[220px] w-full min-w-0 cursor-pointer" aria-label="Average transaction value chart">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={points} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} onClick={bucketClick}>
                  <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="label" tick={AXIS_TICK} tickLine={false} axisLine={false} minTickGap={20} dy={8} />
                  <YAxis
                    tick={AXIS_TICK}
                    tickLine={false}
                    axisLine={false}
                    width={64}
                    tickFormatter={(value: number) => formatPaise(value, { compact: true })}
                  />
                  <Tooltip
                    content={
                      <ChartTooltip
                        moneyKeys={["average_captured_paise", "processing_fees_paise", "processing_gst_paise"]}
                      />
                    }
                  />
                  <Line type="monotone" dataKey="average_captured_paise" name="Average captured" stroke={CHART_COLORS.primary} strokeWidth={2} dot={false} />
                  <Bar dataKey="processing_fees_paise" name="Processing fees" fill={CHART_COLORS.neutral} radius={[4, 4, 0, 0]} />
                  <Bar dataKey="processing_gst_paise" name="Processing GST" fill={CHART_COLORS.warning} radius={[4, 4, 0, 0]} />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          )}
        </ChartCard>
      </div>

      <div className="grid min-w-0 grid-cols-1 gap-4 2xl:grid-cols-2">
        {paymentMethods ? (
          <PaymentMethodBreakdown
            data={paymentMethods}
            activeMethod={paymentMethod}
            onSelect={(value) => onFilterChange({ paymentMethod: value, page: 1 })}
          />
        ) : (
          <Card className="min-w-0"><CardContent className="p-4"><Skeleton className="h-48 w-full" /></CardContent></Card>
        )}
        {failures ? (
          <FailureIntelligence
            data={failures}
            activeCategory={failureCategory}
            onSelect={(value) => onFilterChange({ failureCategory: value, page: 1 })}
          />
        ) : (
          <Card className="min-w-0"><CardContent className="p-4"><Skeleton className="h-48 w-full" /></CardContent></Card>
        )}
      </div>
    </div>
  );
}
