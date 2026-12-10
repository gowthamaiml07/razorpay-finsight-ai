"use client";

import { ArrowDownRight, Landmark, ReceiptText } from "lucide-react";
import { FinancialAmount } from "@/components/shared/financial-amount";
import {
  DataPoint,
  MetricStrip,
  TaxEmptyRow,
  TaxPanel,
  TaxRecordRow,
} from "@/components/tax/tax-panel-primitives";
import type { TaxCreditAdjustments, TaxRefundAdjustments, TaxSettlementDeductions } from "@/lib/api/tax";
import { formatDateIST, formatDateTimeIST } from "@/lib/format";

export function TaxSettlementDeductionsPanel({ data }: { data?: TaxSettlementDeductions }) {
  const items = data?.items ?? [];
  return (
    <TaxPanel
      title="Settlement deductions"
      description="Settlement-header GST is authoritative; item-level GST is evidence only and is never added to it."
      testId="tax-settlement-deductions-panel"
      icon={<Landmark className="h-4 w-4 text-primary" />}
    >
      <MetricStrip
        metrics={data?.metrics}
        rows={[
          { label: "Settlements", key: "settlement_count", kind: "count" },
          { label: "Gross amount", key: "gross_amount_paise" },
          { label: "Settlement GST", key: "authoritative_gst_paise" },
          { label: "Item GST evidence", key: "item_gst_evidence_paise" },
          { label: "Unallocated GST", key: "unallocated_gst_paise" },
          { label: "Fees", key: "fee_paise" },
          { label: "Refunds", key: "refund_paise" },
          { label: "Payout difference", key: "payout_difference_paise", kind: "signed-money" },
        ]}
      />
      {items.length === 0 ? (
        <TaxEmptyRow label="No settlement deductions in this cohort." />
      ) : (
        <div className="space-y-2">
          {items.map((item) => (
            <TaxRecordRow
              key={item.settlement_id}
              title={item.settlement_reference}
              subtitle={`${formatDateIST(item.settlement_date)} · ${item.status.replaceAll("_", " ")}`}
              badge={<FinancialAmount value={item.gst_paise} />}
              sourcePath={item.source_path}
            >
              <DataPoint label="Gross"><FinancialAmount value={item.gross_amount_paise} /></DataPoint>
              <DataPoint label="Fees"><FinancialAmount value={item.fee_paise} /></DataPoint>
              <DataPoint label="Item GST evidence"><FinancialAmount value={item.declared_item_gst_paise} /></DataPoint>
              <DataPoint label="Unallocated"><FinancialAmount value={item.unallocated_gst_paise} /></DataPoint>
              <DataPoint label="Refunds"><FinancialAmount value={item.refund_paise} /></DataPoint>
              <DataPoint label="Expected"><FinancialAmount value={item.expected_payout_paise} /></DataPoint>
              <DataPoint label="Actual"><FinancialAmount value={item.actual_payout_paise} /></DataPoint>
            </TaxRecordRow>
          ))}
        </div>
      )}
      {data?.note ? <p className="text-[11px] text-muted-foreground">{data.note}</p> : null}
    </TaxPanel>
  );
}

export function TaxRefundAdjustmentsPanel({ data }: { data?: TaxRefundAdjustments }) {
  const items = data?.items ?? [];
  return (
    <TaxPanel
      title="Refund adjustments"
      description="Signed fee, GST, sale and invoice reversals linked to processed refunds."
      testId="tax-refund-adjustments-panel"
      icon={<ArrowDownRight className="h-4 w-4 text-warning" />}
    >
      <MetricStrip
        metrics={data?.metrics}
        rows={[
          { label: "Refunds", key: "refund_count", kind: "count" },
          { label: "Refund amount", key: "refund_amount_paise" },
          { label: "Fee reversal", key: "fee_reversal_paise", kind: "signed-money" },
          { label: "GST reversal", key: "gst_reversal_paise", kind: "signed-money" },
          { label: "Sale reversal", key: "sale_reversal_paise", kind: "signed-money" },
          { label: "Invoice reversal", key: "invoice_reversal_paise", kind: "signed-money" },
          { label: "Signed total", key: "signed_adjustment_paise", kind: "signed-money" },
          { label: "Without adjustment", key: "refunds_without_adjustment", kind: "count" },
        ]}
      />
      {items.length === 0 ? (
        <TaxEmptyRow label="No refund adjustments in this cohort." />
      ) : (
        <div className="space-y-2">
          {items.map((item) => (
            <TaxRecordRow
              key={item.refund_id}
              title={item.refund_reference}
              subtitle={formatDateTimeIST(item.processed_at)}
              badge={<FinancialAmount value={item.signed_total_paise} signed />}
              sourcePath={item.source_path}
            >
              <DataPoint label="Refund"><FinancialAmount value={item.refund_amount_paise} /></DataPoint>
              <DataPoint label="Fee reversal"><FinancialAmount value={item.fee_reversal_paise} signed /></DataPoint>
              <DataPoint label="GST reversal"><FinancialAmount value={item.gst_reversal_paise} signed /></DataPoint>
              <DataPoint label="Sale reversal"><FinancialAmount value={item.sale_reversal_paise} signed /></DataPoint>
              <DataPoint label="Invoice reversal"><FinancialAmount value={item.invoice_reversal_paise} signed /></DataPoint>
              <DataPoint label="Adjustments">{item.adjustment_count}</DataPoint>
            </TaxRecordRow>
          ))}
        </div>
      )}
      {data?.note ? <p className="text-[11px] text-muted-foreground">{data.note}</p> : null}
    </TaxPanel>
  );
}

export function TaxCreditAdjustmentsPanel({ data }: { data?: TaxCreditAdjustments }) {
  const items = data?.items ?? [];
  return (
    <TaxPanel
      title="Credit adjustments"
      description="Read-only invoice credit notes and credits. No tax effect is inferred from these records."
      testId="tax-credit-adjustments-panel"
      icon={<ReceiptText className="h-4 w-4 text-primary" />}
    >
      <MetricStrip
        metrics={data?.metrics}
        rows={[
          { label: "Adjustment count", key: "adjustment_count", kind: "count" },
          { label: "Adjustment amount", key: "adjustment_amount_paise" },
          { label: "Tax effect inferred", key: "tax_effect_inferred", kind: "text" },
        ]}
      />
      {items.length === 0 ? (
        <TaxEmptyRow label="No credit adjustments in this cohort." />
      ) : (
        <div className="space-y-2">
          {items.map((item) => (
            <TaxRecordRow
              key={item.adjustment_id}
              title={item.invoice_number}
              subtitle={`${item.customer_reference ?? "customer unavailable"} · ${formatDateTimeIST(item.created_at)}`}
              badge={<FinancialAmount value={item.amount_paise} />}
              sourcePath={item.source_path}
            >
              <DataPoint label="Reason">{item.reason.replaceAll("_", " ")}</DataPoint>
              <DataPoint label="Tax effect">not inferred</DataPoint>
            </TaxRecordRow>
          ))}
        </div>
      )}
      {data?.note ? <p className="text-[11px] text-muted-foreground">{data.note}</p> : null}
    </TaxPanel>
  );
}
