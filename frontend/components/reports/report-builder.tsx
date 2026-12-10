"use client";

import { useMemo, type ReactNode } from "react";
import type { ColumnDef } from "@tanstack/react-table";
import {
  Banknote,
  CalendarDays,
  CheckCircle2,
  Download,
  FileBarChart,
  Info,
  Layers3,
  Play,
  Save,
  Wallet,
} from "lucide-react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { DataTable } from "@/components/shared/data-table";
import { ErrorState } from "@/components/shared/error-state";
import { KpiCard } from "@/components/shared/kpi-card";
import { ReportAiPanel } from "@/components/reports/report-ai-panel";
import { ReportNotice, ReportPanel, formatReportValue } from "@/components/reports/report-primitives";
import type { ReportFormat, ReportPreview, ReportTemplate } from "@/lib/api/reports";
import {
  REPORT_FORMATS,
  REPORT_PAGE_SIZES,
  REPORT_RANGES,
  type ReportUrlState,
} from "@/lib/data/reports";
import { formatBps, formatPaise } from "@/lib/format";

const SUMMARY_LABELS: Record<string, string> = {
  gross_captured_amount_paise: "Gross captured",
  processed_refund_amount_paise: "Processed refunds",
  net_captured_amount_paise: "Net captured",
  expected_payout_paise: "Expected payout",
  actual_payout_paise: "Actual payout",
  processing_fee_paise: "Processing fees",
  recorded_invoice_gst_paise: "Recorded GST",
  outstanding_invoice_receivables_paise: "Outstanding receivables",
  settlement_discrepancy_exposure_paise: "Discrepancy exposure",
  row_record_count: "Report rows",
};

const PREFERRED_SUMMARY_KEYS = [
  "gross_captured_amount_paise",
  "net_captured_amount_paise",
  "expected_payout_paise",
  "outstanding_invoice_receivables_paise",
  "processed_refund_amount_paise",
  "processing_fee_paise",
  "recorded_invoice_gst_paise",
  "row_record_count",
];

const FILTER_LABELS: Record<string, string> = {
  payment_method: "Payment method",
  transaction_status: "Transaction status",
  settlement_status: "Settlement status",
  refund_status: "Refund status",
  invoice_status: "Invoice status",
  customer_reference: "Customer reference",
  min_amount_paise: "Minimum amount (rupees)",
  max_amount_paise: "Maximum amount (rupees)",
  tax_category: "Tax category",
  reconciliation_status: "Reconciliation status",
};

const FILTER_STATE_KEY: Record<string, keyof ReportUrlState> = {
  payment_method: "paymentMethod",
  transaction_status: "transactionStatus",
  settlement_status: "settlementStatus",
  refund_status: "refundStatus",
  invoice_status: "invoiceStatus",
  customer_reference: "customerReference",
  min_amount_paise: "minAmount",
  max_amount_paise: "maxAmount",
  tax_category: "taxCategory",
  reconciliation_status: "reconciliationStatus",
};

const FILTER_PLACEHOLDERS: Record<string, string> = {
  payment_method: "e.g. upi",
  transaction_status: "e.g. captured",
  settlement_status: "e.g. completed",
  refund_status: "e.g. processed",
  invoice_status: "e.g. paid",
  customer_reference: "Customer reference",
  min_amount_paise: "0",
  max_amount_paise: "0",
  tax_category: "e.g. gst",
  reconciliation_status: "e.g. matched",
};

function Field({ label, htmlFor, children }: { label: string; htmlFor: string; children: ReactNode }) {
  return (
    <div className="min-w-0 space-y-1.5">
      <label htmlFor={htmlFor} className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
        {label}
      </label>
      {children}
    </div>
  );
}

function summaryEntries(preview: ReportPreview): { key: string; value: number }[] {
  const entries = PREFERRED_SUMMARY_KEYS.map((key) => ({ key, value: preview.summary[key] }))
    .filter((item): item is { key: string; value: number } => typeof item.value === "number" && Number.isFinite(item.value))
    .slice(0, 4);
  if (entries.length > 0) return entries;
  return Object.entries(preview.summary)
    .filter(([, value]) => typeof value === "number" && Number.isFinite(value))
    .slice(0, 4)
    .map(([key, value]) => ({ key, value: value as number }));
}

function chartSeries(charts: Record<string, unknown>[], chartIndex: number): { label: string; value: number }[] {
  const chart = charts[chartIndex];
  if (!chart) return [];
  const series = Array.isArray(chart.series) ? chart.series : [];
  return series.map((point) => ({
    label: String(point.label ?? ""),
    value: typeof point.value === "number" ? point.value : 0,
  }));
}

function trendSeries(charts: Record<string, unknown>[]): Record<string, string | number>[] {
  const chart = charts[0];
  if (!chart || !Array.isArray(chart.series)) return [];
  return chart.series.map((point) => {
    const row: Record<string, string | number> = { label: String(point.label ?? "") };
    for (const [key, value] of Object.entries(point)) {
      if (key === "label" || typeof value !== "number") continue;
      row[key] = value;
    }
    return row;
  });
}

function ChartTooltip({ active, payload, label }: { active?: boolean; payload?: { dataKey?: string | number; value?: number; color?: string }[]; label?: string }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="max-w-xs rounded-lg border border-border bg-card p-3 text-xs shadow-popover">
      <p className="mb-2 font-semibold text-foreground">{label}</p>
      {payload.map((item) => (
        <div key={String(item.dataKey)} className="flex items-center justify-between gap-4">
          <span className="flex items-center gap-1.5 text-muted-foreground">
            <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: item.color }} />
            {String(item.dataKey)}
          </span>
          <span className="financial-number font-medium">{formatPaise(item.value ?? 0, { compact: true })}</span>
        </div>
      ))}
    </div>
  );
}

export function ReportBuilder({
  templates,
  state,
  preview,
  previewLoading,
  previewError,
  generating,
  savingConfiguration,
  onStateChange,
  onSelectTemplate,
  onPreview,
  onGenerate,
  onSaveConfiguration,
  onPreviewPageChange,
}: {
  templates: ReportTemplate[];
  state: ReportUrlState;
  preview: ReportPreview | null;
  previewLoading: boolean;
  previewError: unknown;
  generating: boolean;
  savingConfiguration: boolean;
  onStateChange: (patch: Partial<ReportUrlState>) => void;
  onSelectTemplate: (template: ReportTemplate) => void;
  onPreview: () => void;
  onGenerate: () => void;
  onSaveConfiguration: () => void;
  onPreviewPageChange: (page: number) => void;
}) {
  const template = useMemo(
    () => templates.find((item) => item.id === state.templateId) ?? templates[0],
    [templates, state.templateId],
  );
  const categories = useMemo(
    () => Array.from(new Set(templates.map((item) => item.category))).sort(),
    [templates],
  );
  const tableColumns = useMemo<ColumnDef<Record<string, unknown>>[]>(() => {
    if (!preview) return [];
    return preview.columns.map((column) => ({
      id: column.key,
      header: column.label,
      cell: ({ row }) => formatReportValue(column.key, row.original[column.key]),
    }));
  }, [preview]);

  const filterKeys = template?.supported_filters ?? [];
  const formatOptions = template?.export_formats ?? REPORT_FORMATS;
  const trend = trendSeries(preview?.charts ?? []);
  const distribution = chartSeries(preview?.charts ?? [], 1);

  return (
    <div className="space-y-4">
      <ReportPanel
        title="Report template catalog"
        description={`${templates.length} deterministic templates backed by authoritative PostgreSQL records.`}
        testId="report-template-catalog"
      >
        <div className="space-y-4">
          {categories.map((category) => (
            <div key={category}>
              <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">{category}</p>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
                {templates
                  .filter((item) => item.category === category)
                  .map((item) => {
                    const active = item.id === template?.id;
                    return (
                      <button
                        key={item.id}
                        type="button"
                        onClick={() => onSelectTemplate(item)}
                        aria-pressed={active}
                        data-testid="report-template-card"
                        className={`rounded-card border p-3 text-left transition-colors ${
                          active ? "border-primary/40 bg-primary-soft/60" : "border-border bg-card hover:bg-muted/40"
                        }`}
                      >
                        <span className="flex items-center gap-2">
                          <FileBarChart className="h-4 w-4 text-primary" aria-hidden="true" />
                          <span className="text-sm font-semibold text-foreground">{item.name}</span>
                        </span>
                        <span className="mt-1.5 block text-xs leading-relaxed text-muted-foreground">{item.description}</span>
                        <span className="mt-2 flex flex-wrap gap-1" data-testid="report-template-formats">
                          {item.export_formats.map((format) => (
                            <Badge key={format} variant="neutral">
                              {format.toUpperCase()}
                            </Badge>
                          ))}
                          <Badge variant="neutral">calc {item.calculation_version}</Badge>
                        </span>
                      </button>
                    );
                  })}
              </div>
            </div>
          ))}
        </div>
      </ReportPanel>

      <ReportPanel
        title="Report builder"
        description={`${template?.name ?? "Select a template"} · ${template?.data_source ?? ""}`}
        testId="report-builder"
        actions={
          <>
            <Button variant="secondary" size="sm" onClick={onSaveConfiguration} disabled={!template || savingConfiguration} data-testid="report-save-configuration">
              <Save className="h-3.5 w-3.5" />
              Save configuration
            </Button>
            <Button variant="secondary" size="sm" onClick={onPreview} disabled={!template || previewLoading} data-testid="report-preview">
              <Play className="h-3.5 w-3.5" />
              Preview
            </Button>
            <Button size="sm" onClick={onGenerate} disabled={!template || generating} data-testid="report-generate">
              <Download className="h-3.5 w-3.5" />
              Generate export
            </Button>
          </>
        }
      >
        <ReportNotice notice={template?.synthetic_data_notice} />
        <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <Field label="Report name" htmlFor="report-name">
            <Input
              id="report-name"
              value={state.name}
              placeholder={template?.name ?? "Report name"}
              onChange={(event) => onStateChange({ name: event.target.value })}
              data-testid="report-name-input"
            />
          </Field>
          <Field label="Period preset" htmlFor="report-range">
            <NativeSelect
              id="report-range"
              value={state.range}
              onChange={(event) => onStateChange({ range: event.target.value, page: 1 })}
              data-testid="report-range-select"
            >
              {REPORT_RANGES.map((range) => (
                <option key={range} value={range}>
                  {range}
                </option>
              ))}
            </NativeSelect>
          </Field>
          <Field label="Financial year" htmlFor="report-fy">
            <Input
              id="report-fy"
              value={state.financialYear}
              placeholder="FY2025-26"
              maxLength={9}
              onChange={(event) => onStateChange({ financialYear: event.target.value.toUpperCase(), page: 1 })}
              data-testid="report-fy-input"
            />
          </Field>
          <Field label="Financial quarter" htmlFor="report-quarter">
            <NativeSelect
              id="report-quarter"
              value={state.quarter}
              onChange={(event) => onStateChange({ quarter: event.target.value as ReportUrlState["quarter"], page: 1 })}
              data-testid="report-quarter-select"
            >
              <option value="">Full financial year</option>
              <option value="Q1">Q1</option>
              <option value="Q2">Q2</option>
              <option value="Q3">Q3</option>
              <option value="Q4">Q4</option>
            </NativeSelect>
          </Field>
          {state.range === "custom" ? (
            <>
              <Field label="Start date" htmlFor="report-start-date">
                <Input
                  id="report-start-date"
                  type="date"
                  value={state.startDate}
                  onChange={(event) => onStateChange({ startDate: event.target.value, page: 1 })}
                  data-testid="report-start-date"
                />
              </Field>
              <Field label="End date" htmlFor="report-end-date">
                <Input
                  id="report-end-date"
                  type="date"
                  value={state.endDate}
                  onChange={(event) => onStateChange({ endDate: event.target.value, page: 1 })}
                  data-testid="report-end-date"
                />
              </Field>
            </>
          ) : null}
          <Field label="Date basis" htmlFor="report-date-basis">
            <NativeSelect
              id="report-date-basis"
              value={template?.date_bases.includes(state.dateBasis) ? state.dateBasis : template?.date_bases[0] ?? ""}
              onChange={(event) => onStateChange({ dateBasis: event.target.value, page: 1 })}
              data-testid="report-date-basis-select"
            >
              {(template?.date_bases ?? []).map((basis) => (
                <option key={basis} value={basis}>
                  {basis}
                </option>
              ))}
            </NativeSelect>
          </Field>
          <Field label="Grouping" htmlFor="report-grouping">
            <NativeSelect
              id="report-grouping"
              value={template?.supported_groupings.includes(state.grouping) ? state.grouping : "none"}
              onChange={(event) => onStateChange({ grouping: event.target.value, page: 1 })}
              data-testid="report-grouping-select"
            >
              {(template?.supported_groupings ?? ["none"]).map((grouping) => (
                <option key={grouping} value={grouping}>
                  {grouping}
                </option>
              ))}
            </NativeSelect>
          </Field>
          <Field label="Export format" htmlFor="report-format">
            <NativeSelect
              id="report-format"
              value={formatOptions.includes(state.format) ? state.format : formatOptions[0] ?? "csv"}
              onChange={(event) => onStateChange({ format: event.target.value as ReportFormat, page: 1 })}
              data-testid="report-format-select"
            >
              {formatOptions.map((format) => (
                <option key={format} value={format}>
                  {format.toUpperCase()}
                </option>
              ))}
            </NativeSelect>
          </Field>
          <Field label="Rows per page" htmlFor="report-page-size">
            <NativeSelect
              id="report-page-size"
              value={state.pageSize}
              onChange={(event) => onStateChange({ pageSize: Number(event.target.value), page: 1 })}
              data-testid="report-page-size-select"
            >
              {REPORT_PAGE_SIZES.map((size) => (
                <option key={size} value={size}>
                  {size}
                </option>
              ))}
            </NativeSelect>
          </Field>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {filterKeys.map((key) => {
            const stateKey = FILTER_STATE_KEY[key];
            const value = stateKey ? String(state[stateKey] ?? "") : "";
            return (
              <Field key={key} label={FILTER_LABELS[key] ?? key} htmlFor={`report-filter-${key}`}>
                <Input
                  id={`report-filter-${key}`}
                  value={value}
                  placeholder={FILTER_PLACEHOLDERS[key] ?? key}
                  onChange={(event) => onStateChange({ [stateKey]: event.target.value, page: 1 } as Partial<ReportUrlState>)}
                  data-testid={`report-filter-${key}`}
                />
              </Field>
            );
          })}
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-4">
          <label htmlFor="report-comparison" className="flex items-center gap-2 text-xs text-foreground">
            <input
              id="report-comparison"
              type="checkbox"
              checked={state.comparison}
              onChange={(event) => onStateChange({ comparison: event.target.checked })}
              data-testid="report-comparison-toggle"
              className="h-4 w-4 rounded border-border text-primary focus:ring-primary/20"
            />
            Include prior-period comparison
          </label>
          {template && template.available_columns.length > 0 ? (
            <span className="text-[11px] text-muted-foreground">
              {state.columns.length ? `${state.columns.length} of ${template.available_columns.length} columns selected` : "All available columns"}
            </span>
          ) : null}
        </div>

        {template && template.available_columns.length > 0 ? (
          <details className="mt-3 rounded-lg border border-border p-3">
            <summary className="cursor-pointer text-xs font-medium text-foreground">Choose report columns</summary>
            <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2 xl:grid-cols-3">
              {template.available_columns.map((column) => (
                <label key={column.key} className="flex items-center gap-2 text-xs text-muted-foreground">
                  <input
                    type="checkbox"
                    checked={state.columns.includes(column.key)}
                    onChange={(event) =>
                      onStateChange({
                        columns: event.target.checked
                          ? [...state.columns, column.key]
                          : state.columns.filter((key) => key !== column.key),
                      })
                    }
                    data-testid={`report-column-${column.key}`}
                    className="h-3.5 w-3.5 rounded border-border text-primary focus:ring-primary/20"
                  />
                  {column.label}
                </label>
              ))}
            </div>
          </details>
        ) : null}
      </ReportPanel>

      <ReportPanel
        title="Live preview"
        description={preview ? `${preview.title} · ${preview.period.label} · ${preview.date_basis}` : "Generate a preview to see authoritative figures."}
        testId="report-live-preview"
        actions={
          preview ? (
            <Badge variant="neutral">
              {preview.total_records.toLocaleString("en-IN")} records · {preview.page_size} rows
            </Badge>
          ) : null
        }
      >
        {previewLoading ? (
          <div className="py-8 text-center text-sm text-muted-foreground">Loading authoritative preview…</div>
        ) : previewError ? (
          <ErrorState
            title="Report preview unavailable"
            message={previewError instanceof Error ? previewError.message : "The preview request failed."}
            onRetry={onPreview}
            testId="report-preview-error"
          />
        ) : !preview ? (
          <div className="py-8 text-center text-sm text-muted-foreground">Select a template and choose Preview.</div>
        ) : (
          <div className="space-y-5">
            <ReportNotice notice={preview.synthetic_data_notice} />
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
              {summaryEntries(preview).map((entry, index) => (
                <KpiCard
                  key={entry.key}
                  label={SUMMARY_LABELS[entry.key] ?? entry.key.replace(/_/g, " ")}
                  value={entry.key.endsWith("_bps") ? formatBps(entry.value) : entry.key.endsWith("_paise") ? formatPaise(entry.value, { compact: true }) : entry.value.toLocaleString("en-IN")}
                  icon={[Wallet, Banknote, Layers3, CalendarDays][index % 4]}
                  caption={entry.key.endsWith("_paise") ? "Integer paise, displayed in INR" : "Authoritative cohort"}
                  accent={["blue", "emerald", "indigo", "amber"][index % 4] as "blue" | "emerald" | "indigo" | "amber"}
                />
              ))}
            </div>

            <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
              <Card className="min-w-0 p-4">
                <div className="mb-3 flex items-center justify-between gap-3">
                  <p className="text-sm font-semibold text-foreground">Financial trend</p>
                  <Badge variant="neutral">{trend.length} buckets</Badge>
                </div>
                <div className="h-64 min-w-0">
                  {trend.length ? (
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={trend} margin={{ left: 8, right: 8, top: 4, bottom: 4 }}>
                        <CartesianGrid strokeDasharray="3 3" vertical={false} />
                        <XAxis dataKey="label" tick={{ fontSize: 10 }} />
                        <YAxis tick={{ fontSize: 10 }} width={64} tickFormatter={(value: number) => formatPaise(value, { compact: true })} />
                        <Tooltip content={<ChartTooltip />} />
                        {Object.keys(trend[0])
                          .filter((key) => key !== "label")
                          .map((key) => (
                            <Line key={key} type="monotone" dataKey={key} dot={false} strokeWidth={2} />
                          ))}
                      </LineChart>
                    </ResponsiveContainer>
                  ) : (
                    <p className="py-16 text-center text-xs text-muted-foreground">No trend buckets for this cohort.</p>
                  )}
                </div>
              </Card>
              <Card className="min-w-0 p-4">
                <div className="mb-3 flex items-center justify-between gap-3">
                  <p className="text-sm font-semibold text-foreground">Recorded value distribution</p>
                  <Badge variant="neutral">{distribution.length} groups</Badge>
                </div>
                <div className="h-64 min-w-0">
                  {distribution.length ? (
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={distribution} margin={{ left: 8, right: 8, top: 4, bottom: 4 }}>
                        <CartesianGrid strokeDasharray="3 3" vertical={false} />
                        <XAxis dataKey="label" tick={{ fontSize: 10 }} />
                        <YAxis tick={{ fontSize: 10 }} width={64} />
                        <Tooltip content={<ChartTooltip />} />
                        <Bar dataKey="value" fill="var(--primary)" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  ) : (
                    <p className="py-16 text-center text-xs text-muted-foreground">No distribution groups for this cohort.</p>
                  )}
                </div>
              </Card>
            </div>

            <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
              <ReportPanel
                title="Deterministic insights"
                description="Rule-based observations with evidence references."
                testId="report-insights"
                className="xl:col-span-2"
              >
                {preview.insights.length ? (
                  <div className="space-y-2">
                    {preview.insights.slice(0, 6).map((insight, index) => (
                      <div key={`${insight.metric ?? "insight"}-${index}`} className="rounded-lg border border-border p-3">
                        <p className="text-xs font-semibold text-foreground">{String(insight.title ?? "Insight")}</p>
                        <p className="mt-1 text-xs text-muted-foreground">{String(insight.description ?? "")}</p>
                        <p className="mt-1 font-mono text-[10px] text-muted-foreground">{String(insight.evidence_reference ?? "")}</p>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-muted-foreground">No deterministic insight rules triggered for this cohort.</p>
                )}
              </ReportPanel>
              <ReportAiPanel
                questions={preview.insights.map((insight) => String(insight.title ?? "")).filter(Boolean)}
                evidenceCount={preview.evidence_coverage.linked_records}
              />
            </div>

            <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
              <ReportPanel title="Calculation definitions" testId="report-calculation-definitions" className="xl:col-span-2">
                <ul className="space-y-2">
                  {preview.calculation_definitions.map((definition) => (
                    <li key={definition} className="flex gap-2 text-xs text-muted-foreground">
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-success" aria-hidden="true" />
                      {definition}
                    </li>
                  ))}
                </ul>
              </ReportPanel>
              <ReportPanel title="Evidence coverage" testId="report-evidence-coverage">
                <div className="space-y-2 text-xs">
                  <p className="flex items-center justify-between gap-3">
                    <span className="text-muted-foreground">Linked source records</span>
                    <span className="financial-number font-medium">{preview.evidence_coverage.linked_records ?? 0}</span>
                  </p>
                  <p className="flex items-center justify-between gap-3">
                    <span className="text-muted-foreground">Source records</span>
                    <span className="financial-number font-medium">{preview.evidence_coverage.source_records ?? 0}</span>
                  </p>
                  <p className="flex items-center justify-between gap-3">
                    <span className="text-muted-foreground">Missing information</span>
                    <span className="financial-number font-medium">{preview.evidence_coverage.missing_information ?? 0}</span>
                  </p>
                  <p className="pt-2 text-[11px] text-muted-foreground">
                    <Info className="mr-1 inline h-3 w-3" aria-hidden="true" />
                    Evidence is recorded from PostgreSQL. Generated answers are not available.
                  </p>
                </div>
              </ReportPanel>
            </div>

            <ReportPanel
              title="Preview records"
              description="Rows are derived from the same authoritative snapshot used for export."
              testId="report-preview-records"
            >
              <DataTable
                columns={tableColumns}
                data={preview.rows}
                page={preview.page}
                pageSize={preview.page_size}
                total={preview.total_records}
                onPageChange={onPreviewPageChange}
                emptyMessage="No records in this report cohort."
                maxHeight="420px"
              />
            </ReportPanel>
          </div>
        )}
      </ReportPanel>
    </div>
  );
}
