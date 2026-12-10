"use client";

import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { MonthlyPoint } from "@/lib/api/client";
import { CHART_COLORS } from "@/lib/chart-theme";
import { formatPaise } from "@/lib/format";

type TooltipItem = { name?: string; value?: number; color?: string };

function ChartTooltip({ active, payload, label }: { active?: boolean; payload?: TooltipItem[]; label?: string }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-lg border border-border bg-card p-3 text-xs shadow-popover">
      <p className="mb-2 font-semibold text-foreground">{label}</p>
      {payload.map((item) => (
        <div key={item.name} className="flex items-center justify-between gap-6">
          <span className="flex items-center gap-1.5 text-muted-foreground">
            <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: item.color }} />
            {item.name}
          </span>
          <span className="financial-number font-medium text-foreground">{formatPaise(item.value ?? 0)}</span>
        </div>
      ))}
    </div>
  );
}

export function PayoutChart({ data }: { data: MonthlyPoint[] }) {
  const chartData = data.map((point) => ({
    label: point.label,
    expectedPayoutPaise: point.expected_payout_paise,
    actualPayoutPaise: point.actual_payout_paise,
  }));

  return (
    <div className="h-[260px] w-full" aria-label="Expected and actual payout trend chart">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={chartData} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
          <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="label" tickLine={false} axisLine={false} tick={{ fill: CHART_COLORS.axis, fontSize: 11 }} dy={8} />
          <YAxis
            tickLine={false}
            axisLine={false}
            tick={{ fill: CHART_COLORS.axis, fontSize: 11 }}
            tickFormatter={(value: number) => formatPaise(value, { compact: true })}
            width={64}
          />
          <Tooltip content={<ChartTooltip />} cursor={{ stroke: CHART_COLORS.cursor, strokeDasharray: "4 4" }} />
          <Line
            type="monotone"
            dataKey="expectedPayoutPaise"
            name="Expected payout"
            stroke={CHART_COLORS.neutral}
            strokeWidth={2}
            strokeDasharray="5 4"
            dot={false}
          />
          <Line
            type="monotone"
            dataKey="actualPayoutPaise"
            name="Actual payout"
            stroke={CHART_COLORS.success}
            strokeWidth={2}
            dot={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
