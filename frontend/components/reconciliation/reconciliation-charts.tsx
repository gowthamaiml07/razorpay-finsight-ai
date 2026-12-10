"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import type { ReconciliationSummary, ReconciliationTrends } from "@/lib/api/reconciliation";
import { CHART_COLORS } from "@/lib/chart-theme";
import { formatBps, formatPaise } from "@/lib/format";

const AXIS_STYLE = { fontSize: 10, fill: CHART_COLORS.axis };

function rupees(value: number): number {
  return Math.trunc(value / 100);
}

function moneyTick(value: number): string {
  return `₹${new Intl.NumberFormat("en-IN", { notation: "compact", maximumFractionDigits: 1 }).format(value)}`;
}

export function ExpectedVsActualChart({ trends }: { trends: ReconciliationTrends | null | undefined }) {
  const points = (trends?.points ?? []).map((point) => ({
    label: point.label,
    expected: rupees(point.expected_payout_paise),
    actual: rupees(point.actual_payout_paise),
  }));
  return (
    <Card data-testid="expected-vs-actual-payout">
      <CardHeader className="flex flex-row items-start justify-between gap-3">
        <div>
          <CardTitle>Expected vs actual payout</CardTitle>
          <CardDescription>Authoritative payouts by period, in rupees. Source amounts remain integer paise.</CardDescription>
        </div>
        <Badge variant="neutral">{trends?.granularity ?? "period"}</Badge>
      </CardHeader>
      <CardContent>
        {points.length === 0 ? (
          <div className="flex h-56 items-center justify-center text-sm text-muted-foreground">No trend points in this range.</div>
        ) : (
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={points} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke={CHART_COLORS.grid} />
                <XAxis dataKey="label" tick={AXIS_STYLE} tickLine={false} axisLine={false} interval="preserveStartEnd" />
                <YAxis tick={AXIS_STYLE} tickFormatter={moneyTick} tickLine={false} axisLine={false} width={58} />
                <Tooltip formatter={(value) => moneyTick(Number(value))} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="expected" name="Expected" fill={CHART_COLORS.accent} radius={[4, 4, 0, 0]} />
                <Bar dataKey="actual" name="Actual" fill={CHART_COLORS.primary} radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

export function MatchRateChart({ trends }: { trends: ReconciliationTrends | null | undefined }) {
  const points = (trends?.points ?? []).map((point) => ({
    label: point.label,
    matchRate: point.match_rate_bps === null ? null : Number(point.match_rate_bps) / 100,
    shortfallCount: point.shortfall_count,
    excessCount: point.excess_count,
  }));
  return (
    <Card data-testid="reconciliation-match-rate-chart">
      <CardHeader>
        <CardTitle>Match rate</CardTitle>
        <CardDescription>Deterministic match rate and exception counts across the selected range.</CardDescription>
      </CardHeader>
      <CardContent>
        {points.length === 0 ? (
          <div className="flex h-56 items-center justify-center text-sm text-muted-foreground">No match-rate history in this range.</div>
        ) : (
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={points} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke={CHART_COLORS.grid} />
                <XAxis dataKey="label" tick={AXIS_STYLE} tickLine={false} axisLine={false} interval="preserveStartEnd" />
                <YAxis tick={AXIS_STYLE} tickFormatter={(value: number) => `${value}%`} domain={[0, 100]} tickLine={false} axisLine={false} width={44} />
                <Tooltip formatter={(value, name) => (name === "Match rate" ? `${Number(value).toFixed(2)}%` : Number(value))} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Line type="monotone" dataKey="matchRate" name="Match rate" stroke={CHART_COLORS.success} strokeWidth={2} dot={{ r: 2 }} connectNulls />
                <Line type="monotone" dataKey="shortfallCount" name="Shortfalls" stroke={CHART_COLORS.destructive} strokeWidth={1.5} dot={false} />
                <Line type="monotone" dataKey="excessCount" name="Excess payouts" stroke={CHART_COLORS.warning} strokeWidth={1.5} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

type WaterfallEntry = {
  label: string;
  base: number;
  positive: number;
  negative: number;
  amountPaise: number;
  kind: "component" | "total";
};

export function PayoutWaterfall({ summary }: { summary: ReconciliationSummary | null | undefined }) {
  const waterfall = summary?.waterfall;
  const entries: WaterfallEntry[] = [];
  if (waterfall) {
    let running = waterfall.gross_allocated_paise;
    entries.push({
      label: "Gross allocated",
      base: 0,
      positive: rupees(waterfall.gross_allocated_paise),
      negative: 0,
      amountPaise: waterfall.gross_allocated_paise,
      kind: "total",
    });
    const deductions = [
      { label: "Refunds", amount: waterfall.refund_deduction_paise },
      { label: "Processing fees", amount: waterfall.processing_fee_paise },
      { label: "GST deduction", amount: waterfall.gst_deduction_paise },
    ];
    for (const deduction of deductions) {
      running -= deduction.amount;
      entries.push({
        label: deduction.label,
        base: rupees(running),
        positive: 0,
        negative: rupees(deduction.amount),
        amountPaise: -deduction.amount,
        kind: "component",
      });
    }
    running += waterfall.signed_adjustment_paise;
    entries.push({
      label: "Signed adjustments",
      base: waterfall.signed_adjustment_paise >= 0 ? rupees(running - waterfall.signed_adjustment_paise) : rupees(running),
      positive: waterfall.signed_adjustment_paise > 0 ? rupees(waterfall.signed_adjustment_paise) : 0,
      negative: waterfall.signed_adjustment_paise < 0 ? rupees(-waterfall.signed_adjustment_paise) : 0,
      amountPaise: waterfall.signed_adjustment_paise,
      kind: "component",
    });
    entries.push({
      label: "Expected payout",
      base: 0,
      positive: rupees(waterfall.expected_payout_paise),
      negative: 0,
      amountPaise: waterfall.expected_payout_paise,
      kind: "total",
    });
    entries.push({
      label: "Actual payout",
      base: 0,
      positive: rupees(waterfall.actual_payout_paise),
      negative: 0,
      amountPaise: waterfall.actual_payout_paise,
      kind: "total",
    });
  }
  return (
    <Card data-testid="payout-waterfall">
      <CardHeader className="flex flex-row items-start justify-between gap-3">
        <div>
          <CardTitle>Payout waterfall</CardTitle>
          <CardDescription>Gross allocations through deductions and adjustments to expected and actual payout.</CardDescription>
        </div>
        {summary ? (
          <Badge variant={summary.waterfall.reconciliation_difference_paise === 0 ? "success" : "warning"}>
            {formatPaise(summary.waterfall.reconciliation_difference_paise, { compact: true, signed: true })}
          </Badge>
        ) : null}
      </CardHeader>
      <CardContent>
        {entries.length === 0 ? (
          <div className="flex h-56 items-center justify-center text-sm text-muted-foreground">Payout waterfall is unavailable.</div>
        ) : (
          <>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={entries} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke={CHART_COLORS.grid} />
                  <XAxis dataKey="label" tick={AXIS_STYLE} tickLine={false} axisLine={false} interval={0} angle={-18} textAnchor="end" height={58} />
                  <YAxis tick={AXIS_STYLE} tickFormatter={moneyTick} tickLine={false} axisLine={false} width={58} />
                  <Tooltip
                    formatter={(_value, _name, context) => formatPaise(entries[Number(context.payload?.index ?? 0)]?.amountPaise ?? 0, { compact: true, signed: true })}
                  />
                  <Bar dataKey="base" stackId="waterfall" fill="transparent" isAnimationActive={false} />
                  <Bar dataKey="positive" name="Increase" stackId="waterfall" fill={CHART_COLORS.primary} radius={[4, 4, 0, 0]} />
                  <Bar dataKey="negative" name="Deduction" stackId="waterfall" fill={CHART_COLORS.destructive} radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
              {entries.slice(0, 4).map((entry) => (
                <div key={entry.label} className="rounded-card border border-border px-2 py-1.5">
                  <p className="truncate text-[10px] uppercase tracking-wide text-muted-foreground">{entry.label}</p>
                  <p className="financial-number text-xs font-medium">{formatPaise(entry.amountPaise, { compact: true, signed: true })}</p>
                </div>
              ))}
            </div>
          </>
        )}
      </CardContent>
    </Card>
  );
}

export function MatchRateBadge({ bps }: { bps: number | null }) {
  return <Badge variant={bps === null ? "neutral" : bps >= 9500 ? "success" : bps >= 8000 ? "warning" : "danger"}>{bps === null ? "No data" : formatBps(bps)}</Badge>;
}
