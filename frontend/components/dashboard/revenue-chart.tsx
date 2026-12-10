"use client";

import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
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
      <div className="space-y-1.5">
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
    </div>
  );
}

export function RevenueChart({ data }: { data: MonthlyPoint[] }) {
  const chartData = data.map((point) => ({
    label: point.label,
    salesPaise: point.sales_paise,
    refundsPaise: point.refunds_paise,
  }));

  return (
    <div className="h-[260px] w-full" aria-label="Monthly sales and refunds chart">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={chartData} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
          <defs>
            <linearGradient id="salesFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={CHART_COLORS.primary} stopOpacity={0.18} />
              <stop offset="100%" stopColor={CHART_COLORS.primary} stopOpacity={0} />
            </linearGradient>
          </defs>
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
          <Legend
            iconType="circle"
            iconSize={7}
            wrapperStyle={{ fontSize: 11, color: CHART_COLORS.axis, paddingTop: 8 }}
          />
          <Area
            type="monotone"
            dataKey="salesPaise"
            name="Gross sales"
            stroke={CHART_COLORS.primary}
            strokeWidth={2}
            fill="url(#salesFill)"
          />
          <Area
            type="monotone"
            dataKey="refundsPaise"
            name="Refunds"
            stroke={CHART_COLORS.warning}
            strokeWidth={2}
            fill="transparent"
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
