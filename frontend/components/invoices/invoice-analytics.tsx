"use client";

import { Area, AreaChart, Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { FinancialAmount } from "@/components/shared/financial-amount";
import { Skeleton } from "@/components/ui/skeleton";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { NativeSelect } from "@/components/ui/native-select";
import type { InvoiceAging, InvoiceCustomers, InvoiceGranularity, InvoiceTrend } from "@/lib/api/invoices";
import { INVOICE_GRANULARITY_OPTIONS } from "@/lib/data/invoices";
import { CHART_COLORS } from "@/lib/chart-theme";
import { formatBps } from "@/lib/format";
import { cn } from "@/lib/utils";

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

function TrendTooltip({
  active,
  payload,
  label,
}: {
  active?: boolean;
  payload?: TooltipItem[];
  label?: string;
}) {
  if (!active || !payload?.length) return null;
  return (
    <div className="max-w-[280px] rounded-lg border border-border bg-card p-3 text-xs shadow-popover">
      <p className="mb-2 font-semibold text-foreground">{label || "Invoice bucket"}</p>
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

export function InvoiceAnalytics({
  trend,
  aging,
  customers,
  loading = false,
  error = null,
  onRetry,
  granularity,
  onGranularityChange,
  onBucketClick,
}: {
  trend?: InvoiceTrend;
  aging?: InvoiceAging;
  customers?: InvoiceCustomers;
  loading?: boolean;
  error?: Error | null;
  onRetry: () => void;
  granularity: InvoiceGranularity;
  onGranularityChange: (value: InvoiceGranularity) => void;
  onBucketClick: (start: string) => void;
}) {
  if (error) {
    return <ErrorState title="Invoice analytics unavailable" message={error.message} onRetry={onRetry} />;
  }

  const points = trend?.points ?? [];
  const buckets = aging?.buckets ?? [];
  const customerRows = customers?.items ?? [];
  const maxAging = Math.max(1, ...buckets.map((bucket) => bucket.amount_paise));

  return (
    <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
      <Card className="min-w-0 xl:col-span-2" data-testid="invoice-trends">
        <CardHeader className="gap-3">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0">
              <CardTitle>Billing and collection trend</CardTitle>
              <CardDescription className="mt-1">
                Authoritative invoice activity · click a bucket to drill into the explorer
              </CardDescription>
            </div>
            <NativeSelect
              aria-label="Invoice trend granularity"
              value={granularity}
              onChange={(event) => onGranularityChange(event.target.value as InvoiceGranularity)}
            >
              {INVOICE_GRANULARITY_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </NativeSelect>
          </div>
          <div className="flex flex-wrap items-center gap-3 text-[11px] text-muted-foreground">
            <span className="flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-sm" style={{ backgroundColor: CHART_COLORS.primary }} /> Billed
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-sm" style={{ backgroundColor: CHART_COLORS.success }} /> Collected
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-sm" style={{ backgroundColor: CHART_COLORS.warning }} /> Outstanding
            </span>
          </div>
        </CardHeader>
        <CardContent className="min-w-0">
          {loading ? (
            <Skeleton className="h-[260px] w-full" />
          ) : points.length === 0 ? (
            <EmptyState title="No trend data" description="Try a wider date range for this invoice view." />
          ) : (
            <div className="h-[280px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart
                  data={points}
                  margin={{ top: 8, right: 8, left: 0, bottom: 0 }}
                  onClick={(state) => {
                    const click = state as ChartClickState;
                    const start = click.activePayload?.[0]?.payload?.start;
                    if (start) onBucketClick(start);
                  }}
                >
                  <defs>
                    <linearGradient id="invoiceBilled" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor={CHART_COLORS.primary} stopOpacity={0.28} />
                      <stop offset="100%" stopColor={CHART_COLORS.primary} stopOpacity={0.02} />
                    </linearGradient>
                    <linearGradient id="invoiceCollected" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor={CHART_COLORS.success} stopOpacity={0.24} />
                      <stop offset="100%" stopColor={CHART_COLORS.success} stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="label" tick={AXIS_TICK} axisLine={false} tickLine={false} interval="preserveStartEnd" />
                  <YAxis
                    tick={AXIS_TICK}
                    axisLine={false}
                    tickLine={false}
                    width={58}
                    tickFormatter={(value: number) => `₹${Math.round(value / 100_000)}L`}
                  />
                  <Tooltip content={<TrendTooltip />} />
                  <Area
                    type="monotone"
                    dataKey="billed_paise"
                    name="Billed"
                    stroke={CHART_COLORS.primary}
                    strokeWidth={2}
                    fill="url(#invoiceBilled)"
                  />
                  <Area
                    type="monotone"
                    dataKey="collected_paise"
                    name="Collected"
                    stroke={CHART_COLORS.success}
                    strokeWidth={2}
                    fill="url(#invoiceCollected)"
                  />
                  <Area
                    type="monotone"
                    dataKey="outstanding_paise"
                    name="Outstanding"
                    stroke={CHART_COLORS.warning}
                    strokeWidth={1.5}
                    strokeDasharray="4 3"
                    fill="transparent"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </CardContent>
      </Card>

      <Card className="min-w-0" data-testid="invoice-aging">
        <CardHeader>
          <CardTitle>Receivables aging</CardTitle>
          <CardDescription className="mt-1">
            {aging ? <FinancialAmount value={aging.total_outstanding_paise} /> : "Outstanding by due-date bucket"}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {loading ? (
            <Skeleton className="h-[220px] w-full" />
          ) : buckets.length === 0 ? (
            <EmptyState title="No aging data" description="No unpaid invoices in the selected range." />
          ) : (
            <>
              <div className="h-[150px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={buckets} margin={{ top: 4, right: 4, left: 0, bottom: 0 }}>
                    <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="label" tick={AXIS_TICK} axisLine={false} tickLine={false} />
                    <YAxis hide />
                    <Tooltip content={<TrendTooltip />} />
                    <Bar dataKey="amount_paise" name="Outstanding" fill={CHART_COLORS.warning} radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
              {buckets.map((bucket) => (
                <div key={bucket.key} className="space-y-1.5">
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <span className="truncate text-muted-foreground">{bucket.label}</span>
                    <span className="flex shrink-0 items-center gap-2">
                      <FinancialAmount value={bucket.amount_paise} compact className="font-semibold text-foreground" />
                      <span className="financial-number text-muted-foreground">{formatBps(bucket.percentage_bps)}</span>
                    </span>
                  </div>
                  <div className="h-1.5 overflow-hidden rounded-full bg-muted">
                    <div
                      className={cn("h-full rounded-full bg-warning")}
                      style={{ width: `${Math.max(2, (bucket.amount_paise / maxAging) * 100)}%` }}
                    />
                  </div>
                </div>
              ))}
            </>
          )}
        </CardContent>
      </Card>

      <Card className="min-w-0 xl:col-span-3" data-testid="invoice-customers">
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle>Customer exposure</CardTitle>
              <CardDescription className="mt-1">Ranked by outstanding value in the selected range.</CardDescription>
            </div>
            <Badge variant="neutral">{customerRows.length} customers</Badge>
          </div>
        </CardHeader>
        <CardContent className="min-w-0">
          {loading ? (
            <Skeleton className="h-[180px] w-full" />
          ) : customerRows.length === 0 ? (
            <EmptyState title="No customer data" description="Adjust filters or select a wider range." />
          ) : (
            <div className="thin-scrollbar overflow-x-auto">
              <table className="w-full min-w-[640px] border-collapse text-left text-sm">
                <thead>
                  <tr className="border-b border-border text-[11px] uppercase tracking-wide text-muted-foreground">
                    <th className="px-2 py-2 font-semibold">Customer</th>
                    <th className="px-2 py-2 text-right font-semibold">Invoices</th>
                    <th className="px-2 py-2 text-right font-semibold">Billed</th>
                    <th className="px-2 py-2 text-right font-semibold">Collected</th>
                    <th className="px-2 py-2 text-right font-semibold">Outstanding</th>
                  </tr>
                </thead>
                <tbody>
                  {customerRows.slice(0, 12).map((customer) => (
                    <tr key={customer.customer_reference} className="border-b border-border/70 last:border-0">
                      <td className="max-w-[220px] truncate px-2 py-2 font-medium">{customer.customer_reference}</td>
                      <td className="px-2 py-2 text-right text-muted-foreground">{customer.invoice_count}</td>
                      <td className="px-2 py-2 text-right">
                        <FinancialAmount value={customer.billed_paise} />
                      </td>
                      <td className="px-2 py-2 text-right">
                        <FinancialAmount value={customer.collected_paise} />
                      </td>
                      <td className="px-2 py-2 text-right">
                        <FinancialAmount
                          value={customer.outstanding_paise}
                          className={customer.outstanding_paise > 0 ? "font-semibold text-warning" : undefined}
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
