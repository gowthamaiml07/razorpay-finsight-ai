"use client";

import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/shared/empty-state";
import type { DashboardRange, DashboardTrend, DashboardGranularity } from "@/lib/api/client";
import { CHART_COLORS } from "@/lib/chart-theme";
import {
  DASHBOARD_GRANULARITY_OPTIONS,
  DASHBOARD_SERIES_OPTIONS,
  type DashboardSeriesKey,
} from "@/lib/data/dashboard";
import { formatPaise } from "@/lib/format";
import { cn } from "@/lib/utils";

const SERIES_COLORS: Record<DashboardSeriesKey, string> = {
  sales: CHART_COLORS.primary,
  refunds: CHART_COLORS.warning,
  fees: CHART_COLORS.neutral,
  net_payout: CHART_COLORS.success,
};

const SERIES_LABELS: Record<DashboardSeriesKey, string> = {
  sales: "Sales",
  refunds: "Refunds",
  fees: "Fees",
  net_payout: "Net payout",
};

type TooltipItem = { dataKey?: string | number; value?: number; color?: string };

function TrendTooltip({ active, payload, label }: { active?: boolean; payload?: TooltipItem[]; label?: string }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-lg border border-border bg-card p-3 text-xs shadow-popover">
      <p className="mb-2 font-semibold text-foreground">{label} IST</p>
      <div className="space-y-1.5">
        {payload.map((item) => {
          const key = String(item.dataKey ?? "") as DashboardSeriesKey;
          return (
            <div key={key} className="flex items-center justify-between gap-6">
              <span className="flex items-center gap-1.5 text-muted-foreground">
                <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: item.color }} />
                {SERIES_LABELS[key] ?? key}
              </span>
              <span className="financial-number font-medium text-foreground">{formatPaise(item.value ?? 0)}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

type TrendChartCardProps = {
  trend: DashboardTrend;
  selectedRange: DashboardRange;
  granularity: DashboardGranularity;
  series: DashboardSeriesKey[];
  loading?: boolean;
  onGranularityChange: (value: DashboardGranularity) => void;
  onSeriesToggle: (value: DashboardSeriesKey) => void;
};

export function TrendChartCard({
  trend,
  selectedRange,
  granularity,
  series,
  loading = false,
  onGranularityChange,
  onSeriesToggle,
}: TrendChartCardProps) {
  const chartData = trend.points.map((point) => ({
    label: point.label,
    sales: point.sales_paise,
    refunds: point.refunds_paise,
    fees: point.fees_paise,
    net_payout: point.net_payout_paise,
  }));

  return (
    <Card className="min-w-0">
      <CardHeader className="gap-3">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <CardTitle>Financial trend</CardTitle>
            <CardDescription className="mt-1">
              {selectedRange.label} · {trend.granularity} buckets · Asia/Kolkata
            </CardDescription>
          </div>
          <Badge variant="neutral">Integer paise</Badge>
        </div>
        <div className="flex flex-wrap items-center gap-4">
          <div className="flex flex-wrap items-center gap-1" role="group" aria-label="Trend granularity">
            <span className="mr-1 text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Buckets</span>
            {DASHBOARD_GRANULARITY_OPTIONS.map((option) => (
              <button
                key={option.value}
                type="button"
                aria-pressed={granularity === option.value}
                onClick={() => onGranularityChange(option.value)}
                className={cn(
                  "rounded-control border px-2 py-1 text-[11px] font-medium transition-colors",
                  granularity === option.value
                    ? "border-primary/25 bg-primary-soft text-primary"
                    : "border-border bg-card text-muted-foreground hover:bg-muted/50",
                )}
              >
                {option.label}
              </button>
            ))}
          </div>
          <div className="flex flex-wrap items-center gap-1" role="group" aria-label="Trend series">
            <span className="mr-1 text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Series</span>
            {DASHBOARD_SERIES_OPTIONS.map((option) => {
              const active = series.includes(option.value);
              return (
                <button
                  key={option.value}
                  type="button"
                  aria-pressed={active}
                  onClick={() => onSeriesToggle(option.value)}
                  className={cn(
                    "inline-flex items-center gap-1.5 rounded-control border px-2 py-1 text-[11px] font-medium transition-colors",
                    active
                      ? "border-border bg-muted text-foreground"
                      : "border-transparent bg-transparent text-muted-foreground hover:bg-muted/40",
                  )}
                >
                  <span
                    className="h-1.5 w-1.5 rounded-full"
                    style={{ backgroundColor: active ? SERIES_COLORS[option.value] : CHART_COLORS.cursor }}
                  />
                  {option.label}
                </button>
              );
            })}
          </div>
        </div>
      </CardHeader>
      <CardContent className="min-w-0">
        {loading && chartData.length === 0 ? (
          <Skeleton className="h-[260px] w-full" />
        ) : chartData.length === 0 ? (
          <EmptyState
            title="No trend points"
            description="This range has no bucketed financial activity. Choose a wider range or a different granularity."
          />
        ) : (
          <div className="h-[260px] w-full min-w-0" aria-label="Financial trend chart">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={chartData} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis
                  dataKey="label"
                  tickLine={false}
                  axisLine={false}
                  tick={{ fill: CHART_COLORS.axis, fontSize: 10 }}
                  dy={8}
                  minTickGap={24}
                />
                <YAxis
                  tickLine={false}
                  axisLine={false}
                  tick={{ fill: CHART_COLORS.axis, fontSize: 10 }}
                  tickFormatter={(value: number) => formatPaise(value, { compact: true })}
                  width={64}
                />
                <Tooltip content={<TrendTooltip />} cursor={{ stroke: CHART_COLORS.cursor, strokeDasharray: "4 4" }} />
                {series.map((key) => (
                  <Area
                    key={key}
                    type="monotone"
                    dataKey={key}
                    name={SERIES_LABELS[key]}
                    stroke={SERIES_COLORS[key]}
                    strokeWidth={2}
                    fill="transparent"
                    dot={false}
                  />
                ))}
              </AreaChart>
            </ResponsiveContainer>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
