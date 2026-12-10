"use client";

import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { FileText } from "lucide-react";
import { FinancialAmount } from "@/components/shared/financial-amount";
import {
  DataPoint,
  MetricStrip,
  TaxEmptyRow,
  TaxPanel,
  TaxRecordRow,
  TaxSourceLink,
} from "@/components/tax/tax-panel-primitives";
import type { TaxInvoiceGst } from "@/lib/api/tax";
import { CHART_COLORS } from "@/lib/chart-theme";
import { formatBps, formatPaise, formatDateIST } from "@/lib/format";

type Group = { key: string; label: string; taxablePaise: number; taxPaise: number; count: number };

function groupBy(items: TaxInvoiceGst["items"], pick: (item: TaxInvoiceGst["items"][number]) => string): Group[] {
  const groups = new Map<string, Group>();
  for (const item of items) {
    const key = pick(item) || "unavailable";
    const group = groups.get(key) ?? { key, label: key, taxablePaise: 0, taxPaise: 0, count: 0 };
    group.taxablePaise += item.taxable_value_paise;
    group.taxPaise += item.tax_amount_paise;
    group.count += 1;
    groups.set(key, group);
  }
  return Array.from(groups.values()).sort((left, right) => right.taxPaise - left.taxPaise);
}

type TooltipItem = { name?: string; value?: number; color?: string };

function GstTooltip({ active, payload, label }: { active?: boolean; payload?: TooltipItem[]; label?: string }) {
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

export function TaxInvoiceGstPanel({ data }: { data?: TaxInvoiceGst }) {
  const items = data?.items ?? [];
  const rateGroups = groupBy(items, (item) =>
    item.recorded_rate_bps === null ? "rate not recorded" : formatBps(item.recorded_rate_bps),
  );
  const chartData = rateGroups.slice(0, 8).map((group) => ({
    label: group.label,
    taxablePaise: group.taxablePaise,
    taxPaise: group.taxPaise,
  }));
  const customerGroups = groupBy(items, (item) => item.customer_reference ?? "customer unavailable");
  const statusGroups = groupBy(items, (item) => item.invoice_status);
  const periodGroups = groupBy(items, (item) =>
    item.issued_at ? item.issued_at.slice(0, 7) : "issue date unavailable",
  );
  return (
    <TaxPanel
      title="Invoice GST"
      description="Taxable invoices, recorded GST and component availability with direct invoice evidence links."
      testId="tax-invoice-gst-panel"
      icon={<FileText className="h-4 w-4 text-primary" />}
    >
      <MetricStrip
        metrics={data?.metrics}
        rows={[
          { label: "Taxable value", key: "taxable_value_paise" },
          { label: "Recorded GST", key: "recorded_gst_paise" },
          { label: "Eligible invoices", key: "eligible_invoice_count", kind: "count" },
          { label: "Invoices with tax", key: "record_count_with_tax", kind: "count" },
          { label: "Invoices with rate", key: "record_count_with_rate", kind: "count" },
          { label: "Invoices with components", key: "record_count_with_components", kind: "count" },
          { label: "Unique rates", key: "distinct_recorded_rates", kind: "count" },
        ]}
      />
      {items.length === 0 ? (
        <TaxEmptyRow label="No invoices with taxable value in this cohort." />
      ) : (
        <>
          <div className="h-[240px] w-full" aria-label="Invoice GST by recorded rate chart">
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
                <Tooltip content={<GstTooltip />} cursor={{ fill: CHART_COLORS.cursor }} />
                <Bar dataKey="taxablePaise" name="Taxable value" fill={CHART_COLORS.primary} radius={[3, 3, 0, 0]} />
                <Bar dataKey="taxPaise" name="Recorded GST" fill={CHART_COLORS.success} radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="grid grid-cols-1 gap-2 lg:grid-cols-3">
            {[
              { title: "By rate", groups: rateGroups },
              { title: "By customer", groups: customerGroups },
              { title: "By status", groups: statusGroups },
              { title: "By issue period", groups: periodGroups },
            ].map((section) => (
              <div key={section.title} className="rounded-lg border border-border p-3">
                <p className="mb-2 text-xs font-semibold text-foreground">{section.title}</p>
                <div className="space-y-1.5">
                  {section.groups.slice(0, 6).map((group) => (
                    <div key={group.key} className="flex items-center justify-between gap-2 text-[11px]">
                      <span className="min-w-0 truncate text-muted-foreground" title={group.label}>{group.label}</span>
                      <span className="flex shrink-0 items-center gap-2">
                        <span className="text-muted-foreground">{group.count}</span>
                        <span className="financial-number font-medium text-foreground"><FinancialAmount value={group.taxPaise} compact /></span>
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
          <div className="space-y-2">
            {items.map((item) => (
              <TaxRecordRow
                key={item.invoice_id}
                title={item.invoice_number}
                subtitle={`${item.customer_reference ?? "customer unavailable"} · ${formatDateIST(item.issued_at)}`}
                badge={<FinancialAmount value={item.tax_amount_paise} />}
                sourcePath={item.source_path}
              >
                <DataPoint label="Taxable"><FinancialAmount value={item.taxable_value_paise} /></DataPoint>
                <DataPoint label="Rate">
                  {item.recorded_rate_bps === null ? "not recorded" : formatBps(item.recorded_rate_bps)}
                </DataPoint>
                <DataPoint label="Status">{item.invoice_status.replaceAll("_", " ")}</DataPoint>
                <DataPoint label="Components">{item.component_breakdown_available ? "available" : "not recorded"}</DataPoint>
              </TaxRecordRow>
            ))}
          </div>
          <div className="rounded-lg border border-border p-3 text-xs text-muted-foreground">
            <span className="font-medium text-foreground">Source links: </span>
            <TaxSourceLink href={items[0]?.source_path ?? ""} label={items[0]?.invoice_number ?? "invoice"} />
          </div>
        </>
      )}
      {data?.note ? <p className="text-[11px] text-muted-foreground">{data.note}</p> : null}
    </TaxPanel>
  );
}
