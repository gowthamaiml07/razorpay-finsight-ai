"use client";

import { Layers3, Percent } from "lucide-react";
import { FinancialAmount } from "@/components/shared/financial-amount";
import {
  DataPoint,
  MetricStrip,
  TaxEmptyRow,
  TaxPanel,
  TaxRecordRow,
} from "@/components/tax/tax-panel-primitives";
import type { TaxGstComponents, TaxGstRates } from "@/lib/api/tax";
import { formatBps } from "@/lib/format";

export function TaxGstComponentsPanel({ data }: { data?: TaxGstComponents }) {
  const items = data?.items ?? [];
  return (
    <TaxPanel
      title="GST components"
      description="CGST, SGST and IGST split only where source records expose a component breakdown."
      testId="tax-gst-components-panel"
      icon={<Layers3 className="h-4 w-4 text-primary" />}
    >
      <MetricStrip
        metrics={data?.metrics}
        rows={[
          { label: "Taxable amount", key: "taxable_amount_paise" },
          { label: "CGST", key: "cgst_paise" },
          { label: "SGST", key: "sgst_paise" },
          { label: "IGST", key: "igst_paise" },
          { label: "Generic GST", key: "generic_tax_paise" },
          { label: "Records without split", key: "records_without_components", kind: "count" },
        ]}
      />
      <p className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-warning" data-testid="tax-component-unavailable">
        Component split is unavailable when a source record stores only a generic tax amount. Generic GST is reported separately and is never assigned to CGST, SGST or IGST.
      </p>
      {items.length === 0 ? (
        <TaxEmptyRow label="No GST component records in this cohort." />
      ) : (
        <div className="space-y-2">
          {items.map((item, index) => (
            <TaxRecordRow
              key={`${item.reference_type}-${item.source_type}-${index}`}
              title={item.reference_type.replaceAll("_", " ")}
              subtitle={item.source_type.replaceAll("_", " ")}
              badge={<FinancialAmount value={item.total_tax_paise} />}
            >
              <DataPoint label="Taxable"><FinancialAmount value={item.taxable_amount_paise} /></DataPoint>
              <DataPoint label="CGST"><FinancialAmount value={item.cgst_paise} /></DataPoint>
              <DataPoint label="SGST"><FinancialAmount value={item.sgst_paise} /></DataPoint>
              <DataPoint label="IGST"><FinancialAmount value={item.igst_paise} /></DataPoint>
              <DataPoint label="Records">{item.record_count}</DataPoint>
            </TaxRecordRow>
          ))}
        </div>
      )}
      {data?.note ? <p className="text-[11px] text-muted-foreground">{data.note}</p> : null}
    </TaxPanel>
  );
}

export function TaxGstRatesPanel({ data }: { data?: TaxGstRates }) {
  const items = data?.items ?? [];
  return (
    <TaxPanel
      title="GST rates"
      description="Recorded-rate buckets, including zero-rated and unavailable-rate records."
      testId="tax-gst-rates-panel"
      icon={<Percent className="h-4 w-4 text-primary" />}
    >
      <MetricStrip
        metrics={data?.metrics}
        rows={[
          { label: "Taxable amount", key: "taxable_amount_paise" },
          { label: "Tax amount", key: "tax_amount_paise" },
          { label: "Records with rate", key: "records_with_rate", kind: "count" },
          { label: "Distinct rates", key: "distinct_rates", kind: "count" },
        ]}
      />
      <p className="rounded-lg border border-border bg-muted/20 p-3 text-xs text-muted-foreground" data-testid="tax-no-place-of-supply">
        No place-of-supply inference is made. Rates reflect only values persisted on source records.
      </p>
      {items.length === 0 ? (
        <TaxEmptyRow label="No GST rate records in this cohort." />
      ) : (
        <div className="space-y-2">
          {items.map((item) => (
            <TaxRecordRow
              key={`${item.rate_bps ?? "missing"}-${item.label}`}
              title={item.label}
              subtitle={`${item.record_count} records · ${formatBps(item.share_bps)} of records`}
              badge={<FinancialAmount value={item.tax_amount_paise} />}
              sourcePath={item.source_path}
            >
              <DataPoint label="Taxable"><FinancialAmount value={item.taxable_amount_paise} /></DataPoint>
              <DataPoint label="Rate">
                {item.rate_bps === null ? "not recorded" : formatBps(item.rate_bps)}
              </DataPoint>
            </TaxRecordRow>
          ))}
        </div>
      )}
      {data?.note ? <p className="text-[11px] text-muted-foreground">{data.note}</p> : null}
    </TaxPanel>
  );
}
