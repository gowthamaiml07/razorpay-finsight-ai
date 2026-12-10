"use client";

import { useMemo } from "react";
import type { ColumnDef } from "@tanstack/react-table";
import { Download, FileCheck2, Link2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { DataTable } from "@/components/shared/data-table";
import { ReportAiPanel } from "@/components/reports/report-ai-panel";
import {
  ReportKeyValue,
  ReportNotice,
  ReportPanel,
  ReportStatusBadge,
  formatReportValue,
} from "@/components/reports/report-primitives";
import {
  reportDownloadUrl,
  type GeneratedReport,
  type ReportAssistantContext,
  type ReportAuditEvent,
  type ReportEvidenceItem,
  type ReportPage,
} from "@/lib/api/reports";
import { formatDateTimeIST } from "@/lib/format";

function asRecord(value: unknown): Record<string, unknown> {
  return value && typeof value === "object" && !Array.isArray(value) ? (value as Record<string, unknown>) : {};
}

function asArray(value: unknown): Record<string, unknown>[] {
  return Array.isArray(value) ? value.filter((item): item is Record<string, unknown> => Boolean(item) && typeof item === "object") : [];
}

export function ReportDetailSections({
  detail,
  snapshot,
  records,
  evidence,
  audit,
  assistant,
  recordSearch,
  onRecordSearchChange,
  onRecordPageChange,
}: {
  detail: GeneratedReport;
  snapshot: Record<string, unknown> | undefined;
  records: ReportPage<Record<string, unknown>> | undefined;
  evidence: ReportEvidenceItem[];
  audit: ReportAuditEvent[];
  assistant: ReportAssistantContext | undefined;
  recordSearch: string;
  onRecordSearchChange: (value: string) => void;
  onRecordPageChange: (page: number) => void;
}) {
  const snapshotColumns = useMemo(() => {
    const columns = asArray(snapshot?.columns);
    if (columns.length) {
      return columns
        .map((column) => ({ key: String(column.key ?? ""), label: String(column.label ?? column.key ?? "") }))
        .filter((column) => column.key.length > 0);
    }
    const first = records?.items[0];
    return first
      ? Object.keys(first)
          .filter((key) => !key.startsWith("_"))
          .slice(0, 12)
          .map((key) => ({ key, label: key.replace(/_/g, " ") }))
      : [];
  }, [records?.items, snapshot?.columns]);

  const recordColumns = useMemo<ColumnDef<Record<string, unknown>>[]>(
    () =>
      snapshotColumns.map((column) => ({
        id: column.key,
        header: column.label,
        cell: ({ row }) => formatReportValue(column.key, row.original[column.key]),
      })),
    [snapshotColumns],
  );

  const evidenceColumns = useMemo<ColumnDef<ReportEvidenceItem>[]>(
    () => [
      {
        id: "source_type",
        header: "Source",
        cell: ({ row }) => <Badge variant="neutral">{row.original.source_type}</Badge>,
      },
      {
        id: "source_id",
        header: "Source ID",
        cell: ({ row }) => <span className="font-mono text-[11px]">{row.original.source_id}</span>,
      },
      {
        id: "recorded_value",
        header: "Recorded value",
        cell: ({ row }) =>
          row.original.recorded_value_paise === null ? "—" : formatReportValue("recorded_value_paise", row.original.recorded_value_paise),
      },
      {
        id: "calculation_definition",
        header: "Definition",
        cell: ({ row }) => <span className="text-xs text-muted-foreground">{row.original.calculation_definition}</span>,
      },
      {
        id: "date_cohort",
        header: "Cohort",
        cell: ({ row }) => <span className="text-xs">{row.original.date_cohort}</span>,
      },
      {
        id: "recorded_at",
        header: "Recorded",
        cell: ({ row }) => <span className="text-xs">{formatDateTimeIST(row.original.recorded_at)}</span>,
      },
    ],
    [],
  );

  const totals = Object.entries(asRecord(detail.totals))
    .filter(([, value]) => typeof value === "number" || typeof value === "string")
    .slice(0, 12);
  const snapshotSummary = asRecord(snapshot?.summary);
  const snapshotComparison = asRecord(snapshot?.comparison);
  const comparisonMetrics = asArray(snapshotComparison.metrics);
  const snapshotInsights = asArray(snapshot?.insights);
  const period = asRecord(snapshot?.period);

  return (
    <div className="space-y-4">
      <ReportNotice />

      <ReportPanel
        title="Report record"
        description="Authoritative generated report metadata and reproducible export fingerprint."
        testId="report-detail-record"
        actions={
          <>
            <ReportStatusBadge status={detail.report_status} />
            {detail.has_download ? (
              <a href={reportDownloadUrl(detail.id)} aria-label={`Download ${detail.name}`}>
                <Button size="sm" data-testid="report-detail-download">
                  <Download className="h-3.5 w-3.5" />
                  Download {detail.export_format.toUpperCase()}
                </Button>
              </a>
            ) : null}
          </>
        }
      >
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 xl:grid-cols-6">
          <ReportKeyValue label="Template" value={detail.template_id} mono />
          <ReportKeyValue label="Period" value={detail.period_label} />
          <ReportKeyValue label="Date basis" value={detail.date_basis} mono />
          <ReportKeyValue label="Currency" value={detail.currency} />
          <ReportKeyValue label="Calculation version" value={detail.calculation_version} mono />
          <ReportKeyValue label="Records" value={detail.record_count.toLocaleString("en-IN")} />
          <ReportKeyValue label="Generated at" value={formatDateTimeIST(detail.generated_at)} />
          <ReportKeyValue label="Source cutoff" value={formatDateTimeIST(detail.source_cutoff)} />
          <ReportKeyValue label="File size" value={detail.file_size === null ? "—" : `${(detail.file_size / 1024).toFixed(1)} KB`} />
          <ReportKeyValue label="Checksum" value={detail.checksum ?? "—"} mono />
          <ReportKeyValue label="Idempotency key" value={detail.idempotency_key} mono />
          <ReportKeyValue label="Retry of" value={detail.retry_of ?? "—"} mono />
        </div>
        {detail.error_message ? (
          <div className="mt-4 rounded-lg border border-destructive/20 bg-destructive/5 p-3 text-xs text-destructive">
            {detail.error_message}
          </div>
        ) : null}
      </ReportPanel>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <ReportPanel title="Export totals" description="Integer paise totals recorded at generation time." testId="report-detail-totals" className="xl:col-span-2">
          {totals.length ? (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
              {totals.map(([key, value]) => (
                <div key={key} className="rounded-lg border border-border p-3">
                  <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">{key.replace(/_/g, " ")}</p>
                  <p className="financial-number mt-1 text-sm font-medium text-foreground">
                    {formatReportValue(key, value)}
                  </p>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-muted-foreground">No totals recorded for this report.</p>
          )}
        </ReportPanel>
        <ReportPanel title="Snapshot period" testId="report-detail-period">
          <div className="space-y-2 text-xs">
            <ReportKeyValue label="Key" value={String(period.key ?? "—")} mono />
            <ReportKeyValue label="Label" value={String(period.label ?? detail.period_label)} />
            <ReportKeyValue label="Start" value={formatDateTimeIST(String(period.start ?? ""))} />
            <ReportKeyValue label="End" value={formatDateTimeIST(String(period.end ?? ""))} />
            <ReportKeyValue label="Timezone" value={String(period.timezone ?? "Asia/Kolkata")} />
            <ReportKeyValue label="Interval" value={String(period.interval ?? "[start, end)")} mono />
          </div>
        </ReportPanel>
      </div>

      <ReportPanel
        title="Report records"
        description="Frozen export rows retained in the generated report snapshot."
        testId="report-detail-records"
        actions={
          <input
            type="search"
            value={recordSearch}
            onChange={(event) => onRecordSearchChange(event.target.value)}
            placeholder="Search snapshot rows"
            aria-label="Search report records"
            data-testid="report-detail-record-search"
            className="h-9 w-full rounded-lg border border-border bg-card px-3 text-sm outline-none focus:border-primary focus:ring-2 focus:ring-primary/10 sm:w-64"
          />
        }
        bodyClassName="p-0"
      >
        <DataTable
          columns={recordColumns}
          data={records?.items ?? []}
          page={records?.page ?? 1}
          pageSize={records?.page_size ?? 25}
          total={records?.total}
          onPageChange={onRecordPageChange}
          emptyMessage="No records retained in this snapshot."
          maxHeight="460px"
        />
      </ReportPanel>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <ReportPanel
          title="Evidence records"
          description="Source links captured into the report snapshot."
          testId="report-detail-evidence"
          className="xl:col-span-2"
          bodyClassName="p-0"
        >
          <DataTable
            columns={evidenceColumns}
            data={evidence}
            getRowId={(row) => row.id}
            emptyMessage="No evidence links recorded."
            maxHeight="360px"
          />
        </ReportPanel>
        <ReportPanel title="Generation audit trail" description="Lifecycle transitions in creation order." testId="report-detail-audit">
          {audit.length ? (
            <ol className="space-y-3">
              {audit.map((event, index) => (
                <li key={`${event.created_at}-${index}`} className="flex gap-3">
                  <span className="mt-1 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-primary-soft text-primary">
                    <FileCheck2 className="h-3 w-3" aria-hidden="true" />
                  </span>
                  <div className="min-w-0">
                    <p className="text-xs font-medium text-foreground">{event.message}</p>
                    <p className="mt-0.5 font-mono text-[10px] text-muted-foreground">
                      {event.event_type} · {formatDateTimeIST(event.created_at)}
                    </p>
                  </div>
                </li>
              ))}
            </ol>
          ) : (
            <p className="text-xs text-muted-foreground">No lifecycle events recorded.</p>
          )}
        </ReportPanel>
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <ReportPanel
          title="Calculation definitions"
          description="Rules embedded in this generated report."
          testId="report-detail-definitions"
          className="xl:col-span-2"
        >
          <ul className="space-y-2">
            {(Array.isArray(snapshot?.calculation_definitions) ? snapshot.calculation_definitions : []).map((definition) => (
              <li key={String(definition)} className="text-xs text-muted-foreground">
                {String(definition)}
              </li>
            ))}
            {!snapshot?.calculation_definitions || (snapshot.calculation_definitions as unknown[]).length === 0 ? (
              <li className="text-xs text-muted-foreground">No definitions retained.</li>
            ) : null}
          </ul>
        </ReportPanel>
        <ReportAiPanel
          questions={assistant?.suggested_questions ?? snapshotInsights.map((item) => String(item.title ?? "")).filter(Boolean)}
          evidenceCount={evidence.length}
          testId="report-detail-ai-panel"
        />
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <ReportPanel title="Prior-period comparison" testId="report-detail-comparison">
          {comparisonMetrics.length ? (
            <div className="space-y-2">
              {comparisonMetrics.slice(0, 8).map((metric, index) => (
                <div key={`${metric.metric ?? "metric"}-${index}`} className="flex items-center justify-between gap-3 text-xs">
                  <span className="text-muted-foreground">{String(metric.metric ?? "Metric").replace(/_/g, " ")}</span>
                  <span className="financial-number font-medium">{formatReportValue("value", metric.absolute_change)}</span>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-muted-foreground">Comparison was not included in this report.</p>
          )}
        </ReportPanel>
        <ReportPanel title="Frozen report configuration" testId="report-detail-config">
          <pre className="thin-scrollbar max-h-80 overflow-auto whitespace-pre-wrap rounded-lg bg-muted/40 p-3 font-mono text-[10px] leading-relaxed text-muted-foreground">
            {JSON.stringify(detail.config, null, 2)}
          </pre>
          <p className="mt-2 flex items-center gap-1.5 text-[11px] text-muted-foreground">
            <Link2 className="h-3 w-3" aria-hidden="true" />
            Relative periods are resolved at generation time and retained in the snapshot.
          </p>
        </ReportPanel>
      </div>

      {snapshotSummary && Object.keys(snapshotSummary).length ? (
        <ReportPanel title="Snapshot summary" testId="report-detail-summary">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6">
            {Object.entries(snapshotSummary)
              .filter(([, value]) => typeof value === "number" || typeof value === "string")
              .slice(0, 18)
              .map(([key, value]) => (
                <div key={key} className="min-w-0 rounded-lg border border-border p-3">
                  <p className="truncate text-[10px] font-semibold uppercase tracking-wide text-muted-foreground" title={key}>
                    {key.replace(/_/g, " ")}
                  </p>
                  <p className="financial-number mt-1 text-xs font-medium">{formatReportValue(key, value)}</p>
                </div>
              ))}
          </div>
        </ReportPanel>
      ) : null}
    </div>
  );
}
