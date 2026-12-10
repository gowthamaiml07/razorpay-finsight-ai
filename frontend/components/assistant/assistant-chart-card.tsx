"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Card } from "@/components/ui/card";
import type { AssistantChart } from "@/lib/api/assistant";

function numericValue(item: Record<string, unknown>, fallback: number): number {
  for (const key of ["value_paise", "amount_paise", "value", "count", "total"]) {
    const raw = item[key];
    if (typeof raw === "number" && Number.isFinite(raw)) return raw;
    if (typeof raw === "string" && raw.trim() !== "") {
      const parsed = Number(raw.replace(/,/g, ""));
      if (Number.isFinite(parsed)) return parsed;
    }
  }
  return fallback;
}

export function AssistantChartCard({ chart }: { chart: AssistantChart }) {
  const data = chart.labels.map((label, index) => {
    const item = chart.series[index] ?? {};
    return { label, value: numericValue(item, index + 1) };
  });

  return (
    <Card className="p-4">
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="text-sm font-semibold text-foreground">{chart.title}</p>
          <p className="mt-0.5 text-[11px] text-muted-foreground">Deterministic chart data · {chart.kind.replaceAll("_", " ")}</p>
        </div>
        <span className="tabular-nums text-[10px] text-muted-foreground">{chart.labels.length} points</span>
      </div>
      {chart.series.length === 0 ? (
        <p className="mt-4 rounded-lg border border-dashed border-border p-4 text-center text-[11px] text-muted-foreground">
          No deterministic chart series were produced for this question.
        </p>
      ) : (
        <div className="mt-4 h-52 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} margin={{ top: 8, right: 8, bottom: 4, left: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
              <XAxis dataKey="label" tick={{ fontSize: 10, fill: "var(--muted-foreground)" }} interval="preserveStartEnd" />
              <YAxis tick={{ fontSize: 10, fill: "var(--muted-foreground)" }} width={48} />
              <RechartsTooltip
                contentStyle={{
                  borderRadius: 10,
                  border: "1px solid var(--border)",
                  background: "var(--card)",
                  color: "var(--foreground)",
                  fontSize: 11,
                }}
              />
              <Bar dataKey="value" fill="var(--primary)" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
      {chart.table_headers.length > 0 && chart.table_rows.length > 0 ? (
        <div className="thin-scrollbar mt-4 max-h-40 overflow-auto rounded-lg border border-border">
          <table className="w-full text-left text-[10px]">
            <thead className="bg-muted/50 text-muted-foreground">
              <tr>
                {chart.table_headers.map((header) => (
                  <th key={header} className="whitespace-nowrap px-2 py-1.5 font-semibold">
                    {header}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {chart.table_rows.map((row, rowIndex) => (
                <tr key={`${rowIndex}-${row[0] ?? ""}`} className="border-t border-border">
                  {row.map((cell, cellIndex) => (
                    <td key={`${rowIndex}-${cellIndex}`} className="whitespace-nowrap px-2 py-1.5 tabular-nums text-foreground">
                      {cell}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
      {chart.limitations.length > 0 ? (
        <div className="mt-3 space-y-1 rounded-lg bg-muted/40 p-2">
          {chart.limitations.map((item) => (
            <p key={item} className="text-[10px] leading-relaxed text-muted-foreground">
              {item}
            </p>
          ))}
        </div>
      ) : null}
    </Card>
  );
}
