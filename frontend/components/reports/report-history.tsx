"use client";

import { useMemo } from "react";
import type { ColumnDef } from "@tanstack/react-table";
import Link from "next/link";
import { Download, Eye, RotateCcw, Trash2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { NativeSelect } from "@/components/ui/native-select";
import { DataTable } from "@/components/shared/data-table";
import { ErrorState } from "@/components/shared/error-state";
import { FilterBar } from "@/components/shared/filter-bar";
import { Skeleton } from "@/components/ui/skeleton";
import {
  ReportNotice,
  ReportPanel,
  ReportStatusBadge,
  formatReportValue,
} from "@/components/reports/report-primitives";
import { reportDownloadUrl, type GeneratedReport, type ReportPage, type ReportTemplate } from "@/lib/api/reports";
import type { ReportUrlState } from "@/lib/data/reports";
import { formatDateTimeIST } from "@/lib/format";

const SORT_OPTIONS = ["created_at", "generated_at", "name", "report_status", "record_count"];
const STATUS_OPTIONS = ["", "queued", "processing", "completed", "failed", "cancelled"];

export function ReportHistory({
  history,
  templates,
  state,
  isLoading,
  error,
  deletingId,
  retryingId,
  onStateChange,
  onRetry,
  onDelete,
  onRetryReport,
}: {
  history: ReportPage<GeneratedReport> | undefined;
  templates: ReportTemplate[];
  state: ReportUrlState;
  isLoading: boolean;
  error: unknown;
  deletingId: string | null;
  retryingId: string | null;
  onStateChange: (patch: Partial<ReportUrlState>) => void;
  onRetry: () => void;
  onDelete: (reportId: string) => void;
  onRetryReport: (reportId: string) => void;
}) {
  const columns = useMemo<ColumnDef<GeneratedReport>[]>(
    () => [
      {
        id: "name",
        header: "Report",
        cell: ({ row }) => (
          <div className="min-w-0">
            <Link
              href={`/reports/${encodeURIComponent(row.original.id)}`}
              className="font-medium text-foreground hover:text-primary hover:underline"
              data-testid="report-history-link"
            >
              {row.original.name}
            </Link>
            <p className="font-mono text-[10px] text-muted-foreground">{row.original.template_id}</p>
          </div>
        ),
      },
      {
        id: "period",
        header: "Period",
        cell: ({ row }) => (
          <div>
            <p className="text-xs">{row.original.period_label}</p>
            <p className="text-[10px] text-muted-foreground">{row.original.date_basis}</p>
          </div>
        ),
      },
      {
        id: "format",
        header: "Format",
        cell: ({ row }) => <Badge variant="neutral">{row.original.export_format.toUpperCase()}</Badge>,
      },
      {
        id: "status",
        header: "Status",
        cell: ({ row }) => <ReportStatusBadge status={row.original.report_status} />,
      },
      {
        id: "records",
        header: "Records",
        cell: ({ row }) => <span className="financial-number">{row.original.record_count.toLocaleString("en-IN")}</span>,
      },
      {
        id: "size",
        header: "Export size",
        cell: ({ row }) => (
          <span className="financial-number text-xs text-muted-foreground">
            {row.original.file_size === null ? "—" : `${(row.original.file_size / 1024).toFixed(1)} KB`}
          </span>
        ),
      },
      {
        id: "created_at",
        header: "Created",
        cell: ({ row }) => <span className="text-xs">{formatDateTimeIST(row.original.created_at)}</span>,
      },
      {
        id: "actions",
        header: "Actions",
        cell: ({ row }) => (
          <div className="flex items-center gap-1">
            <Link href={`/reports/${encodeURIComponent(row.original.id)}`} aria-label={`View ${row.original.name}`}>
              <Button variant="ghost" size="icon-sm" data-testid="report-history-view">
                <Eye className="h-3.5 w-3.5" />
              </Button>
            </Link>
            {row.original.has_download ? (
              <a href={reportDownloadUrl(row.original.id)} aria-label={`Download ${row.original.name}`}>
                <Button variant="ghost" size="icon-sm" data-testid="report-history-download">
                  <Download className="h-3.5 w-3.5" />
                </Button>
              </a>
            ) : null}
            {row.original.report_status === "failed" ? (
              <Button
                variant="ghost"
                size="icon-sm"
                disabled={retryingId === row.original.id}
                onClick={() => onRetryReport(row.original.id)}
                aria-label={`Retry ${row.original.name}`}
                data-testid="report-history-retry"
              >
                <RotateCcw className="h-3.5 w-3.5" />
              </Button>
            ) : null}
            <Button
              variant="ghost"
              size="icon-sm"
              disabled={deletingId === row.original.id}
              onClick={() => onDelete(row.original.id)}
              aria-label={`Delete ${row.original.name}`}
              data-testid="report-history-delete"
            >
              <Trash2 className="h-3.5 w-3.5 text-destructive" />
            </Button>
          </div>
        ),
      },
    ],
    [deletingId, retryingId, onDelete, onRetryReport],
  );

  return (
    <ReportPanel
      title="Generated report history"
      description="Authoritative generated exports, lifecycle status and download checksums."
      testId="report-history"
      actions={<Badge variant="neutral">{history?.total ?? 0} reports</Badge>}
      bodyClassName="p-0"
    >
      <ReportNotice className="m-4" />
      <FilterBar
        placeholder="Search report name or template"
        value={state.search}
        onChange={(value) => onStateChange({ search: value, page: 1 })}
        inputTestId="report-history-search"
      >
        <NativeSelect
          aria-label="Report status filter"
          value={state.status}
          onChange={(event) => onStateChange({ status: event.target.value, page: 1 })}
          data-testid="report-history-status-filter"
        >
          {STATUS_OPTIONS.map((status) => (
            <option key={status || "all"} value={status}>
              {status || "All statuses"}
            </option>
          ))}
        </NativeSelect>
        <NativeSelect
          aria-label="Report template filter"
          value={state.templateId}
          onChange={(event) => onStateChange({ templateId: event.target.value, page: 1 })}
          data-testid="report-history-template-filter"
        >
          <option value="">All templates</option>
          {templates.map((template) => (
            <option key={template.id} value={template.id}>
              {template.name}
            </option>
          ))}
        </NativeSelect>
        <NativeSelect
          aria-label="Report format filter"
          value={state.format}
          onChange={(event) => onStateChange({ format: event.target.value as ReportUrlState["format"], page: 1 })}
          data-testid="report-history-format-filter"
        >
          <option value="csv">CSV</option>
          <option value="xlsx">XLSX</option>
          <option value="pdf">PDF</option>
        </NativeSelect>
        <NativeSelect
          aria-label="Report sort field"
          value={state.sortBy}
          onChange={(event) => onStateChange({ sortBy: event.target.value, page: 1 })}
          data-testid="report-history-sort-field"
        >
          {SORT_OPTIONS.map((option) => (
            <option key={option} value={option}>
              {formatReportValue("", option)}
            </option>
          ))}
        </NativeSelect>
        <NativeSelect
          aria-label="Report sort direction"
          value={state.sortOrder}
          onChange={(event) => onStateChange({ sortOrder: event.target.value as "asc" | "desc", page: 1 })}
          data-testid="report-history-sort-order"
        >
          <option value="desc">Newest first</option>
          <option value="asc">Oldest first</option>
        </NativeSelect>
      </FilterBar>
      {isLoading ? (
        <div className="space-y-3 p-4" role="status" aria-label="Loading report history">
          {Array.from({ length: 5 }).map((_, index) => (
            <Skeleton key={index} className="h-10 w-full" />
          ))}
        </div>
      ) : error ? (
        <div className="p-4">
          <ErrorState
            title="Report history unavailable"
            message={error instanceof Error ? error.message : "The report history request failed."}
            onRetry={onRetry}
            testId="report-history-error"
          />
        </div>
      ) : (
        <DataTable
          columns={columns}
          data={history?.items ?? []}
          page={state.page}
          pageSize={state.pageSize}
          total={history?.total}
          onPageChange={(page) => onStateChange({ page })}
          emptyMessage="No generated reports match these filters."
        />
      )}
    </ReportPanel>
  );
}
