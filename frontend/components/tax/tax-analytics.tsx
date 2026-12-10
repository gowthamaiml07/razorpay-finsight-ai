"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ErrorState } from "@/components/shared/error-state";
import { FinancialAmount } from "@/components/shared/financial-amount";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { NativeSelect } from "@/components/ui/native-select";
import { Skeleton } from "@/components/ui/skeleton";
import {
  TAX_GRANULARITIES,
  type TaxBreakdown,
  type TaxGranularity,
  type TaxPeriods,
  type TaxReferenceType,
  type TaxTrend,
} from "@/lib/api/tax";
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

function ChartTooltip({ active, payload, label }: { active?: boolean; payload?: TooltipItem[]; label?: string }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="max-w-[280px] rounded-lg border border-border bg-card p-3 text-xs shadow-popover">
      <p className="mb-2 font-semibold text-foreground">{label || "Tax bucket"}</p>
      {payload.map((item, index) => (
        <div key={`${String(item.dataKey)}-${index}`} className="flex items-center justify-between gap-4 py-0.5">
          <span className="flex min-w-0 items-center gap-1.5 text-muted-foreground">
            <span className="h-1.5 w-1.5 shrink-0 rounded-full" style={{ backgroundColor: item.color }} />
            <span className="truncate">{item.name ?? String(item.dataKey)}</span>
          </span>
          <span className="financial-number shrink-0 font-medium text-foreground">
            <FinancialAmount value={item.value ?? 0} compact />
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

export function TaxAnalytics({
  trend,
  breakdown,
  periods,
  loading = false,
  error = null,
  onRetry,
  granularity,
  onGranularityChange,
  onTrendClick,
  onReferenceTypeClick,
}: {
  trend?: TaxTrend;
  breakdown?: TaxBreakdown;
  periods?: TaxPeriods;
  loading?: boolean;
  error?: Error | null;
  onRetry: () => void;
  granularity: TaxGranularity;
  onGranularityChange: (value: TaxGranularity) => void;
  onTrendClick: (start: string) => void;
  onReferenceTypeClick: (value: TaxReferenceType) => void;
}) {
  if (error) return <ErrorState title="Tax analytics unavailable" message={error.message} onRetry={onRetry} />;

  const points = trend?.points ?? [];
  const byReference = breakdown?.by_reference_type ?? [];
  const byPeriod = breakdown?.by_tax_period ?? [];
  const periodItems = periods?.items ?? [];
  const maxTax = Math.max(1, ...byReference.map((item) => item.total_tax_paise));

  return (
    <div className="grid grid-cols-1 gap-4 xl:grid-cols-3" data-testid="tax-analytics">
      <Card className="min-w-0 xl:col-span-2" data-testid="tax-trends">
        <CardHeader className="gap-3">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0">
              <CardTitle>Tax trend</CardTitle>
              <CardDescription className="mt-1">
                Declared, signed-adjusted tax by bucket · click a bucket to drill into the explorer
              </CardDescription>
            </div>
            <NativeSelect
              aria-label="Tax trend granularity"
              data-testid="tax-granularity"
              value={granularity}
              onChange={(event) => onGranularityChange(event.target.value as TaxGranularity)}
            >
              {TAX_GRANULARITIES.map((value) => (
                <option key={value} value={value}>
                  {value}
                </option>
              ))}
            </NativeSelect>
          </div>
          <div className="flex flex-wrap items-center gap-3 text-[11px] text-muted-foreground">
            <span className="flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-sm" style={{ backgroundColor: CHART_COLORS.primary }} /> Declared tax
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-sm" style={{ backgroundColor: CHART_COLORS.success }} /> Adjusted tax
            </span>
          </div>
        </CardHeader>
        <CardContent className="pl-1 pr-3">
          {loading ? (
            <ChartSkeleton label="tax trend" />
          ) : points.length === 0 ? (
            <p className="px-4 py-10 text-center text-sm text-muted-foreground">No tax records in this cohort.</p>
          ) : (
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={points}
                  margin={{ top: 8, right: 8, bottom: 0, left: 8 }}
                  onClick={(state) => {
                    const click = state as ChartClickState;
                    const start = click.activePayload?.[0]?.payload?.start;
                    if (start) onTrendClick(start);
                  }}
                >
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke={CHART_COLORS.grid} />
                  <XAxis dataKey="label" tick={AXIS_TICK} tickLine={false} axisLine={false} interval="preserveStartEnd" />
                  <YAxis tick={AXIS_TICK} tickLine={false} axisLine={false} width={56} />
                  <Tooltip content={<ChartTooltip />} />
                  <Legend wrapperStyle={{ fontSize: 10 }} />
                  <Bar dataKey="total_tax_paise" name="Declared tax" fill={CHART_COLORS.primary} radius={[4, 4, 0, 0]} cursor="pointer" />
                  <Bar dataKey="adjusted_tax_paise" name="Adjusted tax" fill={CHART_COLORS.success} radius={[4, 4, 0, 0]} cursor="pointer" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </CardContent>
      </Card>

      <Card className="min-w-0" data-testid="tax-breakdown">
        <CardHeader>
          <CardTitle>Tax breakup</CardTitle>
          <CardDescription className="mt-1">CGST, SGST and IGST by linked source · click to filter.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {loading ? <ChartSkeleton label="tax breakup" /> : null}
          {!loading && byReference.length === 0 ? (
            <p className="py-8 text-center text-sm text-muted-foreground">No tax breakup recorded.</p>
          ) : null}
          {!loading
            ? byReference.map((item) => (
                <button
                  key={item.reference_type}
                  type="button"
                  className="block w-full rounded-lg text-left transition-colors hover:bg-muted/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/40"
                  data-testid={`tax-source-${item.reference_type}`}
                  onClick={() => onReferenceTypeClick(item.reference_type)}
                >
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <span className="min-w-0 truncate font-medium text-foreground">
                      {item.reference_type.replaceAll("_", " ")}
                    </span>
                    <span className="financial-number shrink-0 text-muted-foreground">
                      <FinancialAmount value={item.total_tax_paise} compact />
                    </span>
                  </div>
                  <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-muted">
                    <div
                      className="h-full rounded-full bg-primary"
                      style={{ width: `${Math.max(4, (item.total_tax_paise / maxTax) * 100)}%` }}
                    />
                  </div>
                  <p className="mt-1 text-[11px] text-muted-foreground">
                    {formatPaise(item.cgst_paise)} CGST · {formatPaise(item.sgst_paise)} SGST · {formatPaise(item.igst_paise)} IGST
                  </p>
                  <p className="mt-0.5 text-[11px] text-muted-foreground">
                    {item.record_count.toLocaleString("en-IN")} records · {formatBps(item.share_bps)} share · signed{" "}
                    {formatPaise(item.signed_adjustment_paise)}
                  </p>
                </button>
              ))
            : null}
          {!loading && byPeriod.length > 0 ? (
            <div className="border-t border-border pt-3">
              <p className="mb-2 text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">By tax period</p>
              <div className="space-y-1">
                {byPeriod.map((item) => (
                  <div key={item.tax_period} className="flex items-center justify-between gap-2 text-xs" data-testid="tax-period-breakdown">
                    <span className="font-medium text-foreground">{item.tax_period}</span>
                    <span className="flex items-center gap-2">
                      <span className="financial-number text-muted-foreground">
                        <FinancialAmount value={item.adjusted_tax_paise} compact />
                      </span>
                      <Badge variant="neutral">{item.record_count}</Badge>
                    </span>
                  </div>
                ))}
              </div>
            </div>
          ) : null}
          {!loading && periodItems.length > 0 ? (
            <div className="border-t border-border pt-3">
              <p className="mb-2 text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Recorded periods</p>
              <div className="flex flex-wrap gap-1.5">
                {periodItems.map((item) => (
                  <Badge key={item.tax_period} variant="neutral" data-testid="tax-period-item">
                    {item.tax_period} · {item.record_count}
                  </Badge>
                ))}
              </div>
            </div>
          ) : null}
        </CardContent>
      </Card>
    </div>
  );
}
