"use client";

import { Area, AreaChart, Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ErrorState } from "@/components/shared/error-state";
import { FinancialAmount } from "@/components/shared/financial-amount";
import { Skeleton } from "@/components/ui/skeleton";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { NativeSelect } from "@/components/ui/native-select";
import type {
  RefundAging,
  RefundFailures,
  RefundGranularity,
  RefundReasons,
  RefundTrend,
} from "@/lib/api/refunds";
import { REFUND_GRANULARITIES } from "@/lib/api/refunds";
import { CHART_COLORS } from "@/lib/chart-theme";
import { formatBps, formatPaise } from "@/lib/format";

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
const REFUND_COLORS = CHART_COLORS;

function ChartTooltip({ active, payload, label }: { active?: boolean; payload?: TooltipItem[]; label?: string }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="max-w-[280px] rounded-lg border border-border bg-card p-3 text-xs shadow-popover">
      <p className="mb-2 font-semibold text-foreground">{label || "Refund bucket"}</p>
      {payload.map((item, index) => (
        <div key={`${String(item.dataKey)}-${index}`} className="flex items-center justify-between gap-4 py-0.5">
          <span className="flex min-w-0 items-center gap-1.5 text-muted-foreground">
            <span className="h-1.5 w-1.5 shrink-0 rounded-full" style={{ backgroundColor: item.color }} />
            <span className="truncate">{item.name ?? String(item.dataKey)}</span>
          </span>
          <span className="financial-number shrink-0 font-medium text-foreground">
            {String(item.dataKey).includes("paise") ? (
              <FinancialAmount value={item.value ?? 0} compact />
            ) : String(item.dataKey).includes("bps") ? (
              formatBps(item.value ?? 0)
            ) : (
              (item.value ?? 0).toLocaleString("en-IN")
            )}
          </span>
        </div>
      ))}
    </div>
  );
}

function ChartSkeleton({ label }: { label: string }) {
  return (
    <div className="space-y-3 p-4" role="status" aria-label={`Loading ${label}`}>
      <Skeleton className="h-4 w-40" />
      <Skeleton className="h-44 w-full" />
    </div>
  );
}

export function RefundAnalytics({
  trend,
  reasons,
  failures,
  aging,
  loading = false,
  error = null,
  onRetry,
  granularity,
  onGranularityChange,
  onTrendClick,
  onReasonClick,
  onFailureClick,
  onAgingClick,
  rateBasis,
}: {
  trend?: RefundTrend;
  reasons?: RefundReasons;
  failures?: RefundFailures;
  aging?: RefundAging;
  loading?: boolean;
  error?: Error | null;
  onRetry: () => void;
  granularity: RefundGranularity;
  onGranularityChange: (value: RefundGranularity) => void;
  onTrendClick: (start: string) => void;
  onReasonClick: (reason: string) => void;
  onFailureClick: (status: "failed") => void;
  onAgingClick: (key: string) => void;
  rateBasis: "amount" | "count";
}) {
  if (error) {
    return <ErrorState title="Refund analytics unavailable" message={error.message} onRetry={onRetry} />;
  }

  const trendPoints = trend?.points ?? [];
  const reasonItems = reasons?.items ?? [];
  const failureItems = failures?.items ?? [];
  const agingBuckets = aging?.buckets ?? [];
  const maxAmount = Math.max(1, ...reasonItems.map((item) => item.processed_amount_paise));
  const maxAging = Math.max(1, ...agingBuckets.map((item) => item.amount_paise));

  return (
    <div className="grid grid-cols-1 gap-4 xl:grid-cols-3" data-testid="refund-analytics">
      <Card className="min-w-0 xl:col-span-2" data-testid="refund-trends">
        <CardHeader className="gap-3">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0">
              <CardTitle>Refund trend and rate</CardTitle>
              <CardDescription className="mt-1">
                Authoritative refund activity · click a bucket to drill into the explorer
              </CardDescription>
            </div>
            <NativeSelect
              aria-label="Refund trend granularity"
              data-testid="refund-granularity"
              value={granularity}
              onChange={(event) => onGranularityChange(event.target.value as RefundGranularity)}
            >
              {REFUND_GRANULARITIES.map((value) => (
                <option key={value} value={value}>
                  {value}
                </option>
              ))}
            </NativeSelect>
          </div>
          <div className="flex flex-wrap items-center gap-3 text-[11px] text-muted-foreground">
            <span className="flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-sm" style={{ backgroundColor: REFUND_COLORS.destructive }} /> Refund amount
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-sm" style={{ backgroundColor: CHART_COLORS.primary }} /> {rateBasis === "count" ? "Refund count" : "Refund rate"}
            </span>
          </div>
        </CardHeader>
        <CardContent className="pl-1 pr-3">
          {loading ? (
            <ChartSkeleton label="refund trend" />
          ) : trendPoints.length === 0 ? (
            <p className="px-4 py-10 text-center text-sm text-muted-foreground">No refund activity in this range.</p>
          ) : (
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart
                  data={trendPoints}
                  margin={{ top: 8, right: 8, bottom: 0, left: 8 }}
                  onClick={(state) => {
                    const click = state as ChartClickState;
                    const start = click.activePayload?.[0]?.payload?.start;
                    if (start) onTrendClick(start);
                  }}
                >
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke={CHART_COLORS.grid} />
                  <XAxis dataKey="label" tick={AXIS_TICK} tickLine={false} axisLine={false} interval="preserveStartEnd" />
                  <YAxis yAxisId="amount" tick={AXIS_TICK} tickLine={false} axisLine={false} width={56} />
                  <YAxis
                    yAxisId="rate"
                    orientation="right"
                    tick={AXIS_TICK}
                    tickLine={false}
                    axisLine={false}
                    width={48}
                  />
                  <Tooltip content={<ChartTooltip />} />
                  <Area
                    yAxisId="amount"
                    type="monotone"
                    dataKey="processed_refund_amount_paise"
                    name="Refund amount"
                    stroke={REFUND_COLORS.destructive}
                    fill={REFUND_COLORS.destructive}
                    fillOpacity={0.12}
                    strokeWidth={2}
                  />
                  <Area
                    yAxisId="rate"
                    type="monotone"
                    dataKey={rateBasis === "count" ? "request_count" : "refund_rate_bps"}
                    name={rateBasis === "count" ? "Refund count" : "Refund rate"}
                    stroke={CHART_COLORS.primary}
                    fill={CHART_COLORS.primary}
                    fillOpacity={0.08}
                    strokeWidth={2}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </CardContent>
      </Card>

      <Card className="min-w-0" data-testid="refund-reasons">
        <CardHeader>
          <CardTitle>Refund reasons</CardTitle>
          <CardDescription className="mt-1">Click a reason to apply it as an explorer filter.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {loading ? <ChartSkeleton label="refund reasons" /> : null}
          {!loading && reasonItems.length === 0 ? (
            <p className="py-8 text-center text-sm text-muted-foreground">No reasons recorded.</p>
          ) : null}
          {!loading
            ? reasonItems.slice(0, 6).map((item) => (
                <button
                  key={item.key}
                  type="button"
                  className="block w-full rounded-lg text-left transition-colors hover:bg-muted/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/40"
                  onClick={() => onReasonClick(item.key)}
                  data-testid={`refund-reason-${item.key}`}
                >
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <span className="min-w-0 truncate font-medium text-foreground">{item.label}</span>
                    <span className="financial-number shrink-0 text-muted-foreground">
                      <FinancialAmount value={item.processed_amount_paise} compact />
                    </span>
                  </div>
                  <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-muted">
                    <div
                      className="h-full rounded-full bg-primary"
                      style={{ width: `${Math.max(4, (item.processed_amount_paise / maxAmount) * 100)}%` }}
                    />
                  </div>
                  <p className="mt-1 text-[11px] text-muted-foreground">
                    {item.count.toLocaleString("en-IN")} refunds · {formatBps(item.share_bps)} share
                  </p>
                </button>
              ))
            : null}
        </CardContent>
      </Card>

      <Card className="min-w-0" data-testid="refund-failures">
        <CardHeader>
          <CardTitle>Failure and aging analysis</CardTitle>
          <CardDescription className="mt-1">Failed requests and unresolved pending reservations.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {loading ? <ChartSkeleton label="refund failures" /> : null}
          {!loading && failureItems.length === 0 && agingBuckets.length === 0 ? (
            <p className="py-8 text-center text-sm text-muted-foreground">No failures or pending refunds in this range.</p>
          ) : null}
          {!loading && failureItems.length > 0 ? (
            <div className="h-36 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={failureItems.slice(0, 6)} margin={{ top: 4, right: 4, bottom: 0, left: 4 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke={CHART_COLORS.grid} />
                  <XAxis dataKey="label" tick={AXIS_TICK} tickLine={false} axisLine={false} />
                  <YAxis tick={AXIS_TICK} tickLine={false} axisLine={false} width={48} />
                  <Tooltip content={<ChartTooltip />} />
                  <Legend wrapperStyle={{ fontSize: 10 }} />
                  <Bar
                    dataKey="amount_paise"
                    name="Failed amount"
                    fill={REFUND_COLORS.destructive}
                    radius={[4, 4, 0, 0]}
                    cursor="pointer"
                    onClick={() => onFailureClick("failed")}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : null}
          {!loading
            ? agingBuckets.map((bucket) => (
                <button
                  key={bucket.key}
                  type="button"
                  className="block w-full rounded-lg text-left transition-colors hover:bg-muted/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/40"
                  onClick={() => onAgingClick(bucket.key)}
                  data-testid={`refund-aging-${bucket.key}`}
                >
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <span className="font-medium text-foreground">{bucket.label}</span>
                    <Badge variant="neutral">{bucket.count.toLocaleString("en-IN")}</Badge>
                  </div>
                  <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-muted">
                    <div
                      className="h-full rounded-full bg-warning"
                      style={{ width: `${Math.max(4, (bucket.amount_paise / maxAging) * 100)}%` }}
                    />
                  </div>
                  <p className="financial-number mt-1 text-[11px] text-muted-foreground">
                    {formatPaise(bucket.amount_paise)} in reservations
                  </p>
                </button>
              ))
            : null}
        </CardContent>
      </Card>
    </div>
  );
}
