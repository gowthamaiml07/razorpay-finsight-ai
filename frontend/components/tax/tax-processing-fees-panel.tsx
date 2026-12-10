"use client";

import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ReceiptText } from "lucide-react";
import { FinancialAmount } from "@/components/shared/financial-amount";
import {
  DataPoint,
  MetricStrip,
  TaxEmptyRow,
  TaxPanel,
  TaxRecordRow,
} from "@/components/tax/tax-panel-primitives";
import type { TaxProcessingFees } from "@/lib/api/tax";
import { CHART_COLORS } from "@/lib/chart-theme";
import { formatBps, formatPaise } from "@/lib/format";

type TooltipItem = { name?: string; value?: number; color?: string };

function FeeTooltip({ active, payload, label }: { active?: boolean; payload?: TooltipItem[]; label?: string }) {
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

export function TaxProcessingFeesPanel({ data }: { data?: TaxProcessingFees }) {
  const items = data?.items ?? [];
  const chartData = items.slice(0, 12).map((item) => ({
    label: item.label,
    feePaise: item.fee_paise,
    gstPaise: item.gst_paise,
  }));
  return (
    <TaxPanel
      title="Processing fee tax"
      description="Gateway fees, recorded GST and effective rates derived from persisted fee records."
      testId="tax-processing-fees-panel"
      icon={<ReceiptText className="h-4 w-4 text-primary" />}
    >
      <MetricStrip
        metrics={data?.metrics}
        rows={[
          { label: "Fee amount", key: "fee_paise" },
          { label: "GST on fees", key: "gst_paise" },
          { label: "Combined amount", key: "combined_paise" },
          { label: "Records with GST", key: "records_with_gst", kind: "count" },
          { label: "Average fee", key: "average_fee_paise" },
          { label: "Effective fee rate", key: "effective_fee_rate_bps", kind: "bps" },
          { label: "Effective tax rate", key: "effective_tax_rate_bps", kind: "bps" },
          { label: "Fee records", key: "record_count", kind: "count" },
        ]}
      />
      {items.length === 0 ? (
        <TaxEmptyRow label="No processing fee records in this cohort." />
      ) : (
        <>
          <div className="h-[240px] w-full" aria-label="Processing fees and GST chart">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                <CartesianGrid stroke={CHART_COLORS.grid} strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="label" tickLine={false} axisLine={false} tick={{ fill: CHART_COLORS.axis, fontSize: 10 }} dy={8} />
                <YAxis
                  tickLine={false}
                  axisLine={false}
                  tick={{ fill: CHART_COLORS.axis, fontSize: 10 }}
                  tickFormatter={(value: number) => formatPaise(value, { compact: true })}
                  width={64}
                />
                <Tooltip content={<FeeTooltip />} cursor={{ fill: CHART_COLORS.cursor }} />
                <Bar dataKey="feePaise" name="Fee" fill={CHART_COLORS.primary} radius={[3, 3, 0, 0]} />
                <Bar dataKey="gstPaise" name="GST" fill={CHART_COLORS.warning} radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="space-y-2">
            {items.map((item) => (
              <TaxRecordRow
                key={`${item.dimension}-${item.key}`}
                title={item.label}
                subtitle={item.dimension.replaceAll("_", " ")}
                badge={<FinancialAmount value={item.combined_paise} />}
                sourcePath={item.source_path}
              >
                <DataPoint label="Fee"><FinancialAmount value={item.fee_paise} /></DataPoint>
                <DataPoint label="GST"><FinancialAmount value={item.gst_paise} /></DataPoint>
                <DataPoint label="Average fee"><FinancialAmount value={item.average_fee_paise} /></DataPoint>
                <DataPoint label="Fee rate">{formatBps(item.effective_fee_rate_bps)}</DataPoint>
                <DataPoint label="Tax rate">{formatBps(item.effective_tax_rate_bps)}</DataPoint>
                <DataPoint label="Records with GST">{item.records_with_gst}</DataPoint>
              </TaxRecordRow>
            ))}
          </div>
        </>
      )}
      {data?.note ? <p className="text-[11px] text-muted-foreground">{data.note}</p> : null}
    </TaxPanel>
  );
}
