"use client";

import { AlertTriangle, ClipboardCheck, Lightbulb } from "lucide-react";
import { FinancialAmount } from "@/components/shared/financial-amount";
import {
  DataPoint,
  MetricStrip,
  TaxEmptyRow,
  TaxPanel,
  TaxRecordRow,
  TaxSourceLink,
  TaxStatusBadge,
  formatLabel,
} from "@/components/tax/tax-panel-primitives";
import type { TaxDataQuality, TaxInsights, TaxReconciliationV2 } from "@/lib/api/tax";
import { formatBps } from "@/lib/format";

const RECONCILIATION_LABELS: Record<string, string> = {
  matched: "Matched",
  difference_detected: "Difference detected",
  missing_evidence: "Missing evidence",
  not_applicable: "Not applicable",
  requires_review: "Requires review",
};

export function TaxReconciliationV2Panel({ data }: { data?: TaxReconciliationV2 }) {
  const items = data?.items ?? [];
  return (
    <TaxPanel
      title="Reconciliation checks"
      description="Deterministic checks across declared tax, settlement evidence, adjustments and source records."
      testId="tax-reconciliation-panel"
      icon={<ClipboardCheck className="h-4 w-4 text-success" />}
    >
      <div className="flex flex-wrap gap-2" data-testid="tax-reconciliation-status-legend">
        {Object.entries(RECONCILIATION_LABELS).map(([key, label]) => (
          <span key={key} className="rounded-full border border-border bg-muted/40 px-2 py-1 text-[11px] text-muted-foreground">
            {label}
          </span>
        ))}
      </div>
      <MetricStrip
        metrics={data?.metrics}
        rows={[
          { label: "Checks", key: "check_count", kind: "count" },
          { label: "Matched", key: "matched_count", kind: "count" },
          { label: "Differences", key: "difference_count", kind: "count" },
          { label: "Missing evidence", key: "missing_evidence_count", kind: "count" },
          { label: "Requires review", key: "requires_review_count", kind: "count" },
          { label: "Absolute difference", key: "absolute_difference_paise" },
        ]}
      />
      {items.length === 0 ? (
        <TaxEmptyRow label="No reconciliation checks in this cohort." />
      ) : (
        <div className="space-y-2" data-testid="tax-all-anomalies">
          {items.map((item) => (
            <TaxRecordRow
              key={item.check}
              title={formatLabel(item.check)}
              subtitle={item.evidence}
              badge={<TaxStatusBadge status={item.status} />}
              sourcePath={item.source_path}
            >
              <DataPoint label="Recorded"><FinancialAmount value={item.recorded_paise} /></DataPoint>
              <DataPoint label="Expected"><FinancialAmount value={item.expected_paise} /></DataPoint>
              <DataPoint label="Difference"><FinancialAmount value={item.difference_paise} signed /></DataPoint>
              <DataPoint label="Records">{item.record_count}</DataPoint>
            </TaxRecordRow>
          ))}
        </div>
      )}
      {data?.note ? <p className="text-[11px] text-muted-foreground">{data.note}</p> : null}
    </TaxPanel>
  );
}

export function TaxDataQualityPanel({ data }: { data?: TaxDataQuality }) {
  const items = data?.items ?? [];
  return (
    <TaxPanel
      title="Data quality"
      description="Source completeness and readiness checks for accountant review."
      testId="tax-data-quality-panel"
      icon={<AlertTriangle className="h-4 w-4 text-warning" />}
    >
      <MetricStrip
        metrics={data?.metrics}
        rows={[
          { label: "Readiness", key: "readiness_bps", kind: "bps" },
          { label: "Checks", key: "check_count", kind: "count" },
          { label: "Satisfied", key: "satisfied_checks", kind: "count" },
          { label: "Review required", key: "checks_requiring_review", kind: "count" },
          { label: "Missing evidence", key: "missing_evidence_checks", kind: "count" },
        ]}
      />
      {items.length === 0 ? (
        <TaxEmptyRow label="No data quality checks in this cohort." />
      ) : (
        <div className="space-y-2">
          {items.map((item) => (
            <TaxRecordRow
              key={item.check}
              title={formatLabel(item.check)}
              subtitle={item.detail}
              badge={<TaxStatusBadge status={item.status} />}
              sourcePath={item.source_path}
            >
              <DataPoint label="Category">{formatLabel(item.category)}</DataPoint>
              <DataPoint label="Observed">{item.observed_count}</DataPoint>
              <DataPoint label="Expected">{item.expected_count}</DataPoint>
            </TaxRecordRow>
          ))}
        </div>
      )}
      {data?.note ? <p className="text-[11px] text-muted-foreground">{data.note}</p> : null}
    </TaxPanel>
  );
}

export function TaxInsightsPanel({ data }: { data?: TaxInsights }) {
  const items = data?.items ?? [];
  return (
    <TaxPanel
      title="Financial insights"
      description="Deterministic rule-based observations with evidence and previous-period comparison."
      testId="tax-insights-panel"
      icon={<Lightbulb className="h-4 w-4 text-accent" />}
    >
      {items.length === 0 ? (
        <TaxEmptyRow label="No deterministic tax insights in this cohort." />
      ) : (
        <div className="space-y-2" data-testid="tax-all-insights">
          {items.map((item) => (
            <TaxRecordRow
              key={item.id}
              title={item.title}
              subtitle={item.description}
              badge={<span className="text-[11px] font-medium text-muted-foreground">{formatLabel(item.severity)}</span>}
            >
              <DataPoint label="Recorded"><FinancialAmount value={item.recorded_paise} /></DataPoint>
              <DataPoint label="Previous"><FinancialAmount value={item.previous_paise} /></DataPoint>
              <DataPoint label="Change">{formatBps(item.change_bps, { signed: true })}</DataPoint>
              <DataPoint label="Count">{item.count}</DataPoint>
            </TaxRecordRow>
          ))}
        </div>
      )}
      <div className="space-y-1">
        {(items ?? []).slice(0, 5).map((item) => (
          <div key={`evidence-${item.id}`} className="flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
            <span className="font-medium text-foreground">{item.rule}</span>
            <span>{item.evidence}</span>
            <TaxSourceLink href={item.source_path} label={item.navigation || item.action} />
          </div>
        ))}
      </div>
      {data?.note ? <p className="text-[11px] text-muted-foreground">{data.note}</p> : null}
    </TaxPanel>
  );
}
