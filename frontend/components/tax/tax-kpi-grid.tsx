"use client";

import { BadgeCheck, Landmark, ReceiptText, Scale } from "lucide-react";
import { KpiCard } from "@/components/shared/kpi-card";
import type { TaxSummary } from "@/lib/api/tax";
import type { TaxComplianceData } from "@/components/tax/tax-panel-primitives";
import { metricNumber } from "@/components/tax/tax-panel-primitives";
import { formatBps, formatPaise, formatSignedPaise } from "@/lib/format";

function kpi(summary: TaxSummary | undefined, key: string): number {
  return summary?.kpis[key] ?? summary?.metrics[key] ?? 0;
}

export function TaxKpiGrid({
  summary,
  invoiceGst,
  processingFees,
  dataQuality,
  loading = false,
}: {
  summary?: TaxSummary;
  invoiceGst?: TaxComplianceData<Record<string, unknown>>;
  processingFees?: TaxComplianceData<Record<string, unknown>>;
  dataQuality?: TaxComplianceData<Record<string, unknown>>;
  loading?: boolean;
}) {
  const matched = kpi(summary, "matched_record_count");
  const variance = kpi(summary, "variance_record_count");
  const missing = kpi(summary, "missing_source_record_count");
  const readiness = metricNumber(dataQuality?.metrics, "readiness_bps");
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4" data-testid="tax-kpi-grid">
      <KpiCard
        label="Declared tax"
        value={formatPaise(kpi(summary, "total_tax_paise"))}
        valueTitle={formatPaise(kpi(summary, "total_tax_paise"), { showPaise: true })}
        caption={`${kpi(summary, "period_count")} tax periods in cohort`}
        icon={Landmark}
        accent="blue"
        loading={loading}
      />
      <KpiCard
        label="Taxable value"
        value={formatPaise(kpi(summary, "taxable_amount_paise"))}
        caption={`${kpi(summary, "record_count").toLocaleString("en-IN")} persisted records`}
        icon={ReceiptText}
        accent="indigo"
        loading={loading}
      />
      <KpiCard
        label="Signed adjustments"
        value={formatSignedPaise(kpi(summary, "signed_adjustment_paise"))}
        caption={`Adjusted tax ${formatPaise(kpi(summary, "adjusted_tax_paise"))}`}
        icon={Scale}
        accent="amber"
        loading={loading}
      />
      <KpiCard
        label="Reconciliation"
        value={`${matched.toLocaleString("en-IN")} matched`}
        caption={`${variance} variance · ${missing} missing source`}
        icon={BadgeCheck}
        accent="emerald"
        loading={loading}
      />
      <KpiCard
        label="Recorded invoice GST"
        value={formatPaise(metricNumber(invoiceGst?.metrics, "recorded_gst_paise"))}
        caption={`${metricNumber(invoiceGst?.metrics, "record_count_with_tax").toLocaleString("en-IN")} invoices with tax`}
        icon={ReceiptText}
        accent="blue"
        loading={loading}
      />
      <KpiCard
        label="Recorded taxable invoice value"
        value={formatPaise(metricNumber(invoiceGst?.metrics, "taxable_value_paise"))}
        caption={`${metricNumber(invoiceGst?.metrics, "eligible_invoice_count").toLocaleString("en-IN")} eligible invoices`}
        icon={Landmark}
        accent="indigo"
        loading={loading}
      />
      <KpiCard
        label="Processing fee GST"
        value={formatPaise(metricNumber(processingFees?.metrics, "gst_paise"))}
        caption={`Total fees ${formatPaise(metricNumber(processingFees?.metrics, "fee_paise"))}`}
        icon={Scale}
        accent="amber"
        loading={loading}
      />
      <KpiCard
        label="Accountant readiness"
        value={formatBps(readiness)}
        caption={`${metricNumber(dataQuality?.metrics, "checks_requiring_review")} checks require review`}
        icon={BadgeCheck}
        accent="emerald"
        loading={loading}
      />
    </div>
  );
}
