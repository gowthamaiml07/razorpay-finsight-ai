"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { AlertTriangle, CheckCircle2, ClipboardCheck, FileWarning } from "lucide-react";
import { FinancialAmount } from "@/components/shared/financial-amount";
import { StatusBadge } from "@/components/shared/status-badge";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { TaxAnomalies, TaxFilingChecklist, TaxReconciliation } from "@/lib/api/tax";

function Panel({
  title,
  description,
  testId,
  icon,
  children,
}: {
  title: string;
  description: string;
  testId: string;
  icon: ReactNode;
  children: ReactNode;
}) {
  return (
    <Card className="min-w-0" data-testid={testId}>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          {icon}
          {title}
        </CardTitle>
        <CardDescription className="mt-1">{description}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">{children}</CardContent>
    </Card>
  );
}

export function TaxCompliancePanels({
  reconciliation,
  checklist,
  anomalies,
}: {
  reconciliation?: TaxReconciliation;
  checklist?: TaxFilingChecklist;
  anomalies?: TaxAnomalies;
}) {
  return (
    <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
      <Panel
        title="Reconciliation"
        description="Declared GST compared with transaction, settlement and signed-adjustment evidence."
        testId="tax-reconciliation"
        icon={<CheckCircle2 className="h-4 w-4 text-success" />}
      >
        <div className="flex items-center justify-between gap-2 rounded-lg bg-muted/40 p-3">
          <span className="text-xs text-muted-foreground">Overall status</span>
          <span data-testid="tax-status">
            <StatusBadge status={reconciliation?.overall_status ?? "no_records"} />
          </span>
        </div>
        {(reconciliation?.rows ?? []).length === 0 ? (
          <p className="py-6 text-center text-sm text-muted-foreground">No reconciliation rows in this cohort.</p>
        ) : (
          reconciliation?.rows.map((row) => (
            <div key={row.reference_type} className="rounded-lg border border-border p-3 text-xs" data-testid="tax-reconciliation-row">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-foreground">{row.reference_type.replaceAll("_", " ")}</span>
                <StatusBadge status={row.status} />
              </div>
              <div className="mt-2 grid grid-cols-1 gap-1.5 text-muted-foreground sm:grid-cols-2">
                <span>Declared: <FinancialAmount value={row.declared_tax_paise} /></span>
                <span>Expected: <FinancialAmount value={row.expected_tax_paise} /></span>
                <span>Transaction GST: <FinancialAmount value={row.transaction_gst_paise} /></span>
                <span>Settlement GST: <FinancialAmount value={row.settlement_gst_paise} /></span>
                <span>Signed adjustment: <FinancialAmount value={row.signed_adjustment_paise} signed /></span>
                <span>Difference: <FinancialAmount value={row.difference_paise} signed /></span>
              </div>
              <p className="mt-2 text-[11px] text-muted-foreground">{row.note}</p>
            </div>
          ))
        )}
        {reconciliation?.note ? <p className="text-[11px] text-muted-foreground">{reconciliation.note}</p> : null}
      </Panel>

      <Panel
        title="Filing checklist"
        description="Deterministic readiness checks from persisted records and linked evidence."
        testId="tax-filing-checklist"
        icon={<ClipboardCheck className="h-4 w-4 text-primary" />}
      >
        <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
          <Badge variant="success">{checklist?.ready_count ?? 0} ready</Badge>
          <Badge variant="warning">{checklist?.review_count ?? 0} review</Badge>
          <span>{checklist?.period ?? "All periods"}</span>
        </div>
        {(checklist?.items ?? []).length === 0 ? (
          <p className="py-6 text-center text-sm text-muted-foreground">No filing checks recorded.</p>
        ) : (
          checklist?.items.map((item) => (
            <div key={item.key} className="rounded-lg border border-border p-3" data-testid="tax-checklist-item">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-sm font-semibold text-foreground">{item.label}</span>
                <StatusBadge status={item.status} />
              </div>
              <p className="mt-1 text-xs text-muted-foreground">{item.detail}</p>
              <p className="mt-1 break-words font-mono text-[10px] text-muted-foreground">{item.evidence}</p>
            </div>
          ))
        )}
        {checklist?.note ? <p className="text-[11px] text-muted-foreground">{checklist.note}</p> : null}
      </Panel>

      <Panel
        title="Tax anomalies"
        description="Deterministic variance checks against source benchmarks and adjustments."
        testId="tax-anomalies"
        icon={<FileWarning className="h-4 w-4 text-warning" />}
      >
        <div className="text-xs text-muted-foreground">{anomalies?.total ?? 0} detected</div>
        {(anomalies?.items ?? []).length === 0 ? (
          <p className="py-6 text-center text-sm text-muted-foreground">No tax anomalies detected in this cohort.</p>
        ) : (
          anomalies?.items.map((item) => (
            <div key={item.id} className="rounded-lg border border-border p-3 text-xs" data-testid="tax-anomaly-row">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="flex items-center gap-1.5 font-semibold text-foreground">
                  <AlertTriangle className="h-3.5 w-3.5 text-warning" />
                  {item.anomaly_type.replaceAll("_", " ")}
                </span>
                <Badge variant={item.severity === "critical" || item.severity === "high" ? "danger" : "neutral"}>
                  {item.severity}
                </Badge>
              </div>
              <p className="mt-1 text-muted-foreground">{item.message}</p>
              <div className="mt-2 grid grid-cols-1 gap-1.5 text-muted-foreground sm:grid-cols-2">
                <span>Observed: <FinancialAmount value={item.observed_paise} /></span>
                <span>Expected: <FinancialAmount value={item.expected_paise} /></span>
                <span>Difference: <FinancialAmount value={item.difference_paise} signed /></span>
                <span>Period: {item.tax_period}</span>
              </div>
              <p className="mt-2 text-[11px] text-muted-foreground">
                {item.reference_type} · {item.reference_id} · {item.source}
              </p>
              {item.record_id ? (
                <Link
                  className="mt-2 inline-block text-xs font-medium text-primary hover:underline"
                  href={`/tax/${encodeURIComponent(item.record_id)}`}
                  data-testid="tax-detail-link"
                >
                  Open tax record
                </Link>
              ) : null}
            </div>
          ))
        )}
        {anomalies?.note ? <p className="text-[11px] text-muted-foreground">{anomalies.note}</p> : null}
      </Panel>
    </div>
  );
}
