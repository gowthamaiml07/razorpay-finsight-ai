"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { ArrowUpRight, FlaskConical, GitBranch, Info, Radio, Sparkles } from "lucide-react";
import { FinancialAmount } from "@/components/shared/financial-amount";
import { StatusBadge } from "@/components/shared/status-badge";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DataTable } from "@/components/shared/data-table";
import type { LiveActivityItem, StreamConnectionState } from "@/lib/events/event-types";
import type {
  ReconciliationCalculation,
  ReconciliationRelationships,
} from "@/lib/api/reconciliation";
import { RECONCILIATION_SYNTHETIC_NOTICE } from "@/lib/api/reconciliation";
import { formatDateTimeIST, formatPaise, formatRelativeTime } from "@/lib/format";
import { cn } from "@/lib/utils";

export function ReconciliationNotice({ className }: { className?: string }) {
  return (
    <div
      className={cn(
        "flex items-start gap-2 rounded-card border border-indigo-200 bg-ai-soft/60 px-3 py-2 text-xs leading-relaxed text-accent",
        className,
      )}
      data-testid="reconciliation-notice"
      role="note"
    >
      <FlaskConical className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <p>{RECONCILIATION_SYNTHETIC_NOTICE}</p>
    </div>
  );
}

export function humanize(value: string): string {
  return value
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (character) => character.toUpperCase())
    .replace(/\bGst\b/g, "GST")
    .replace(/\bIst\b/g, "IST")
    .replace(/\bBps\b/g, "bps");
}

export function safeSourcePath(path: string | null | undefined): string {
  if (!path) return "/reconciliation";
  const match = path.match(/^\/(settlements|transactions|refunds|invoices|tax|alerts|reports)\/([^/?#]+)/);
  return match ? `/${match[1]}/${match[2]}` : path;
}

export function classificationVariant(classification: string): "neutral" | "success" | "warning" | "danger" | "ai" | "primary" {
  if (classification === "recorded_financial_value") return "success";
  if (classification === "deterministically_calculated_value") return "primary";
  if (classification === "historical_comparison") return "ai";
  if (classification === "statistical_estimate") return "warning";
  if (classification === "missing_evidence") return "danger";
  return "neutral";
}

function finiteNumber(value: unknown): number | null {
  if (typeof value === "number" && Number.isFinite(value)) return value;
  if (typeof value === "string" && /^-?\d+$/.test(value.trim())) return Number(value);
  return null;
}

function cellValue(key: string, value: unknown): ReactNode {
  if (value === null || value === undefined || value === "") return <span className="text-muted-foreground">—</span>;
  if (key.includes("paise") || key.includes("amount")) {
    const amount = finiteNumber(value);
    if (amount !== null) return <FinancialAmount value={amount} compact />;
  }
  if (key.endsWith("_at") || key.includes("date") || key.includes("period")) {
    if (typeof value === "string") return <span className="text-xs text-muted-foreground">{formatDateTimeIST(value)}</span>;
  }
  if (typeof value === "object") return <span className="font-mono text-xs">{JSON.stringify(value)}</span>;
  return <span className="max-w-[260px] truncate font-mono text-xs" title={String(value)}>{String(value)}</span>;
}

function preferredColumns(rows: Array<Record<string, unknown>>): string[] {
  const keys = Object.keys(rows[0] ?? {});
  const preferred = [
    "reconciliation_reference",
    "reference",
    "entity_reference",
    "settlement_reference",
    "payment_reference",
    "refund_reference",
    "invoice_reference",
    "status",
    "reconciliation_status",
    "discrepancy_category",
    "expected_amount_paise",
    "actual_amount_paise",
    "signed_difference_paise",
    "amount_paise",
    "evaluated_at",
    "created_at",
  ];
  const ordered = preferred.filter((key) => keys.includes(key));
  return [...ordered, ...keys.filter((key) => !ordered.includes(key))].slice(0, 8);
}

export function SourceRecordsTable({
  title,
  description,
  rows,
  total,
  page,
  pageSize,
  isLoading,
  onPageChange,
  search,
  onSearchChange,
  onRefresh,
}: {
  title: string;
  description: string;
  rows: Array<Record<string, unknown>>;
  total: number;
  page: number;
  pageSize: number;
  isLoading: boolean;
  onPageChange: (page: number) => void;
  search: string;
  onSearchChange: (value: string) => void;
  onRefresh: () => void;
}) {
  const columns = preferredColumns(rows);
  return (
    <Card data-testid="reconciliation-source-table">
      <CardHeader className="flex flex-row items-start justify-between gap-3">
        <div>
          <CardTitle>{title}</CardTitle>
          <CardDescription>{description}</CardDescription>
        </div>
        <Badge variant="neutral">PostgreSQL records only</Badge>
      </CardHeader>
      <div className="flex flex-col gap-3 border-b border-border px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative w-full sm:max-w-xs">
          <input
            aria-label={`Search ${title}`}
            className="h-9 w-full rounded-lg border border-border bg-card pl-3 pr-3 text-sm outline-none focus:border-primary focus:ring-2 focus:ring-primary/10"
            placeholder="Search records"
            value={search}
            data-testid="reconciliation-source-search"
            onChange={(event) => onSearchChange(event.target.value)}
          />
        </div>
        <button
          type="button"
          className="h-9 rounded-lg border border-border bg-card px-3 text-xs font-medium text-muted-foreground hover:bg-muted"
          data-testid="reconciliation-source-refresh"
          onClick={onRefresh}
        >
          Refresh records
        </button>
      </div>
      <DataTable<Record<string, unknown>>
        columns={columns.map((key) => ({
          id: key,
          header: humanize(key),
          cell: ({ row }) => cellValue(key, row.original[key]),
        }))}
        data={rows}
        getRowId={(row, index) => String(row.id ?? row.reconciliation_reference ?? index)}
        emptyMessage={`No ${title.toLowerCase()} matched the current filters.`}
        isLoading={isLoading}
        page={page}
        pageSize={pageSize}
        total={total}
        onPageChange={onPageChange}
      />
    </Card>
  );
}

export function FinancialEvidenceGraph({ relationships }: { relationships: ReconciliationRelationships | null | undefined }) {
  return (
    <Card data-testid="financial-evidence-graph">
      <CardHeader>
        <CardTitle>Financial evidence graph</CardTitle>
        <CardDescription>Recorded PostgreSQL relationships and the deterministic amounts connecting them.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {!relationships || relationships.nodes.length === 0 ? (
          <div className="flex min-h-[180px] items-center justify-center rounded-card border border-dashed border-border text-sm text-muted-foreground">
            No linked financial evidence is available for this result.
          </div>
        ) : (
          <>
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
              {relationships.nodes.map((node) => (
                <Link
                  key={node.id}
                  href={safeSourcePath(node.source_path)}
                  className="group flex items-start justify-between gap-2 rounded-card border border-border bg-secondary/40 p-3 transition-colors hover:border-primary/30 hover:bg-primary-soft/40"
                >
                  <div className="min-w-0">
                    <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">{humanize(node.type)}</p>
                    <p className="truncate text-sm font-medium text-foreground">{node.label}</p>
                    <p className="truncate font-mono text-[11px] text-muted-foreground">{node.reference}</p>
                  </div>
                  <ArrowUpRight className="h-4 w-4 shrink-0 text-muted-foreground group-hover:text-primary" aria-hidden="true" />
                </Link>
              ))}
            </div>
            <div className="space-y-2">
              {relationships.edges.map((edge, index) => (
                <div key={`${edge.from_id}-${edge.to_id}-${index}`} className="flex flex-wrap items-center gap-2 rounded-card border border-border px-3 py-2 text-xs">
                  <GitBranch className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
                  <span className="font-mono text-muted-foreground">{edge.from_id}</span>
                  <span className="text-muted-foreground">→</span>
                  <span className="font-mono text-muted-foreground">{edge.to_id}</span>
                  <Badge variant="neutral">{humanize(edge.relationship)}</Badge>
                  {edge.amount_paise !== null ? <FinancialAmount value={edge.amount_paise} className="ml-auto" /> : null}
                </div>
              ))}
            </div>
          </>
        )}
      </CardContent>
    </Card>
  );
}

function formatTraceValue(value: unknown): string {
  if (typeof value === "string") return value;
  return JSON.stringify(value);
}

export function CalculationTrace({ calculation }: { calculation: ReconciliationCalculation["calculation"] | null | undefined }) {
  return (
    <Card data-testid="calculation-trace">
      <CardHeader className="flex flex-row items-start justify-between gap-3">
        <div>
          <CardTitle>Calculation trace</CardTitle>
          <CardDescription>
            {calculation ? `${calculation.calculation_name} · ${calculation.formula_version}` : "Integer-paise reconciliation arithmetic."}
          </CardDescription>
        </div>
        <Badge variant="neutral">No floating-point money</Badge>
      </CardHeader>
      <CardContent className="space-y-4">
        {!calculation ? (
          <p className="text-sm text-muted-foreground">Calculation evidence is unavailable for this result.</p>
        ) : (
          <>
            <div className="grid gap-3 sm:grid-cols-3">
              <div className="rounded-card border border-border p-3">
                <p className="text-[11px] uppercase tracking-wide text-muted-foreground">Final result</p>
                <FinancialAmount value={calculation.final_result_paise} className="mt-1 text-lg font-semibold" />
              </div>
              <div className="rounded-card border border-border p-3">
                <p className="text-[11px] uppercase tracking-wide text-muted-foreground">Missing inputs</p>
                <p className="mt-1 text-sm font-medium">{calculation.missing_inputs.length}</p>
              </div>
              <div className="rounded-card border border-border p-3">
                <p className="text-[11px] uppercase tracking-wide text-muted-foreground">Executed</p>
                <p className="mt-1 text-xs">{formatDateTimeIST(calculation.executed_at)}</p>
              </div>
            </div>
            <div className="space-y-2">
              {calculation.operations.map((operation, index) => (
                <div key={index} className="flex items-start gap-2 rounded-card border border-border px-3 py-2 text-xs">
                  <Badge variant="primary">Step {index + 1}</Badge>
                  <code className="min-w-0 break-all font-mono text-muted-foreground">{formatTraceValue(operation)}</code>
                </div>
              ))}
            </div>
            <div className="flex flex-wrap gap-2">
              {calculation.rounding_rules.map((rule) => (
                <Badge key={rule} variant="neutral">{rule}</Badge>
              ))}
            </div>
          </>
        )}
      </CardContent>
    </Card>
  );
}

export type ReconciliationFinding = {
  label: string;
  value: string;
  evidence_ids?: string[];
};

export function ReconciliationAiPanel({
  findings = [],
  questions = [],
  evidenceState = "deterministic PostgreSQL records only",
}: {
  findings?: ReconciliationFinding[];
  questions?: string[];
  evidenceState?: string;
}) {
  return (
    <Card data-testid="reconciliation-ai-panel" className="border-indigo-200/70">
      <CardHeader className="flex flex-row items-start justify-between gap-3">
        <div>
          <CardTitle className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-accent" aria-hidden="true" />
            Reconciliation assistant
          </CardTitle>
          <CardDescription>Development only · deterministic findings with evidence references.</CardDescription>
        </div>
        <Badge variant="ai">Gemini not configured</Badge>
      </CardHeader>
      <CardContent className="space-y-4">
        <p className="flex items-start gap-2 text-xs leading-relaxed text-muted-foreground">
          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          Generated explanations and verified answers are unavailable. Values below are deterministic calculations from {evidenceState}.
        </p>
        <div className="space-y-2">
          {findings.length === 0 ? (
            <p className="text-sm text-muted-foreground">No deterministic findings are available for this view.</p>
          ) : (
            findings.map((finding) => (
              <div key={finding.label} className="flex flex-col gap-1 rounded-card border border-border px-3 py-2 sm:flex-row sm:items-center sm:justify-between">
                <span className="text-xs text-muted-foreground">{finding.label}</span>
                <span className="financial-number text-sm font-medium text-foreground">{finding.value}</span>
                {finding.evidence_ids && finding.evidence_ids.length > 0 ? (
                  <span className="font-mono text-[10px] text-accent sm:ml-3">{finding.evidence_ids.join(" · ")}</span>
                ) : null}
              </div>
            ))
          )}
        </div>
        <div>
          <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Suggested questions</p>
          <div className="flex flex-wrap gap-2">
            {questions.length === 0 ? (
              <Badge variant="neutral">No suggested questions available</Badge>
            ) : (
              questions.map((question) => <Badge key={question} variant="primary">{question}</Badge>)
            )}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

export function ReconciliationLiveUpdate({
  items,
  connectionState,
}: {
  items: LiveActivityItem[];
  connectionState: StreamConnectionState;
}) {
  const latest = items[0];
  return (
    <div
      className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-card border border-border bg-card px-3 py-2 text-xs text-muted-foreground"
      data-testid="reconciliation-live-update"
      role="status"
      aria-live="polite"
    >
      <span className="inline-flex items-center gap-1.5 font-medium text-foreground">
        <Radio className={cn("h-3.5 w-3.5", connectionState === "CONNECTED" ? "text-success" : "text-warning")} aria-hidden="true" />
        Live reconciliation updates
      </span>
      <Badge variant={connectionState === "CONNECTED" ? "success" : "warning"}>{connectionState}</Badge>
      {latest ? (
        <>
          <span className="font-mono">{latest.eventType}</span>
          <StatusBadge status={latest.status || "processing"} />
          <span>{formatRelativeTime(latest.occurredAt)}</span>
          {latest.amountPaise !== null ? <FinancialAmount value={latest.amountPaise} compact signed /> : null}
        </>
      ) : (
        <span>No reconciliation events received yet. Authoritative queries refresh automatically when events arrive.</span>
      )}
    </div>
  );
}

export function SummaryStrip({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-card border border-border bg-secondary/40 px-3 py-2">
      <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">{label}</p>
      <p className="financial-number mt-0.5 text-sm font-medium text-foreground">{value}</p>
    </div>
  );
}

export function ReconciliationDifference({ value }: { value: number }) {
  const tone = value < 0 ? "text-destructive" : value > 0 ? "text-warning" : "text-success";
  return <FinancialAmount value={value} compact signed className={cn("font-medium", tone)} />;
}

export function EvaluationTime({ value }: { value: string }) {
  return <span className="text-xs text-muted-foreground">{formatDateTimeIST(value)}</span>;
}

export function SectionHeading({ title, description, children }: { title: string; description: string; children?: ReactNode }) {
  return (
    <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <h2 className="text-base font-semibold tracking-tight text-foreground">{title}</h2>
        <p className="text-xs text-muted-foreground">{description}</p>
      </div>
      {children}
    </div>
  );
}

export { formatPaise };
