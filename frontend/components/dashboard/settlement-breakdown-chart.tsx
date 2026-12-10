"use client";

import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import type { SettlementBreakdownItem } from "@/lib/api/client";
import { CHART_COLORS } from "@/lib/chart-theme";
import { formatBps, formatPaise } from "@/lib/format";

export function SettlementBreakdownChart({ data }: { data: SettlementBreakdownItem[] }) {
  if (data.length === 0) {
    return <p className="py-6 text-center text-xs text-muted-foreground">No settlements scheduled in this range.</p>;
  }

  const totalPaise = data.reduce((total, item) => total + BigInt(item.expected_payout_paise), 0n);

  return (
    <div className="flex min-w-0 flex-col items-center gap-5 sm:flex-row">
      <div className="relative h-[190px] w-[190px] shrink-0" aria-label="Settlement status distribution">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={data}
              dataKey="expected_payout_paise"
              nameKey="label"
              innerRadius={58}
              outerRadius={82}
              paddingAngle={2}
              stroke="none"
            >
              {data.map((item) => (
                <Cell key={item.label} fill={item.color} />
              ))}
            </Pie>
            <Tooltip
              formatter={(value: number, name: string) => [formatPaise(value), name]}
              contentStyle={{ borderRadius: 10, border: `1px solid ${CHART_COLORS.grid}`, fontSize: 11 }}
            />
          </PieChart>
        </ResponsiveContainer>
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-[10px] font-medium uppercase tracking-wide text-muted-foreground">Expected payout</span>
          <span className="financial-number text-base font-semibold text-foreground">
            {formatPaise(totalPaise, { compact: true })}
          </span>
        </div>
      </div>
      <ul className="w-full min-w-0 space-y-3">
        {data.map((item) => (
          <li key={item.label} className="min-w-0 space-y-0.5">
            <div className="flex items-center justify-between gap-3 text-xs">
              <span className="flex min-w-0 items-center gap-2">
                <span className="h-2 w-2 shrink-0 rounded-full" style={{ backgroundColor: item.color }} />
                <span className="truncate font-medium text-foreground">{item.label}</span>
              </span>
              <span className="financial-number shrink-0 font-medium text-foreground">
                {formatPaise(item.expected_payout_paise, { compact: true })}
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-x-2 pl-4 text-[10px] text-muted-foreground">
              <span>{item.status}</span>
              <span aria-hidden="true">·</span>
              <span>{item.settlement_count} settlements</span>
              <span aria-hidden="true">·</span>
              <span className="financial-number">actual {formatPaise(item.actual_payout_paise, { compact: true })}</span>
              <span aria-hidden="true">·</span>
              <span className="financial-number">{formatBps(item.percentage_bps)}</span>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
