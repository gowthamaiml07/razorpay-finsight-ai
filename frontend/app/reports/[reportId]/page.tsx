"use client";

import { useCallback, useMemo, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, RefreshCw } from "lucide-react";
import { useFallbackPolling } from "@/components/events/event-stream-provider";
import { ReportDetailSections } from "@/components/reports/report-detail-sections";
import { DemoNotice } from "@/components/shared/demo-notice";
import { ErrorState } from "@/components/shared/error-state";
import { LoadingState } from "@/components/shared/loading-state";
import { PageHeader } from "@/components/shared/page-header";
import { ReportStatusBadge } from "@/components/reports/report-primitives";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api/client";
import { reportQueries } from "@/lib/api/queries";
import { useActiveMerchant } from "@/components/auth/auth-provider";
import { formatDateTimeIST, formatReference } from "@/lib/format";

function decodeParam(value: string | string[] | undefined): string {
  const raw = Array.isArray(value) ? value[0] : value ?? "";
  try {
    return decodeURIComponent(raw);
  } catch {
    return raw;
  }
}

export default function ReportDetailPage() {
  const activeMerchant = useActiveMerchant();
  const params = useParams<{ reportId: string }>();
  const reportId = decodeParam(params?.reportId);
  const fallbackPolling = useFallbackPolling();
  const [recordSearch, setRecordSearch] = useState("");
  const [recordPage, setRecordPage] = useState(1);
  const enabled = Boolean(reportId);

  const detailQuery = useQuery({ ...reportQueries.detail(reportId), enabled });
  const status = detailQuery.data?.report_status;
  const lifecycleInterval = status === "queued" || status === "processing" ? 1_500 : false;
  const refetchInterval = fallbackPolling ? 15_000 : lifecycleInterval;

  const snapshotQuery = useQuery({
    ...reportQueries.snapshot(reportId),
    enabled: enabled && status === "completed",
    refetchInterval,
  });
  const recordsQuery = useQuery({
    ...reportQueries.records(reportId, { page: recordPage, pageSize: 25, search: recordSearch }),
    enabled: enabled && status === "completed",
  });
  const evidenceQuery = useQuery({
    ...reportQueries.evidence(reportId),
    enabled: enabled && status === "completed",
  });
  const auditQuery = useQuery({ ...reportQueries.audit(reportId), enabled });
  const assistantQuery = useQuery({
    ...reportQueries.assistantContext(reportId),
    enabled: enabled && status === "completed",
  });
  const subviewError = [snapshotQuery, recordsQuery, evidenceQuery, auditQuery, assistantQuery].find(
    (query) => query.isError,
  )?.error;

  const refetchAll = useCallback(() => {
    void Promise.all([
      detailQuery.refetch(),
      snapshotQuery.refetch(),
      recordsQuery.refetch(),
      evidenceQuery.refetch(),
      auditQuery.refetch(),
      assistantQuery.refetch(),
    ]);
  }, [detailQuery, snapshotQuery, recordsQuery, evidenceQuery, auditQuery, assistantQuery]);

  const recordParams = useMemo(
    () => ({ page: recordPage, pageSize: 25, search: recordSearch }),
    [recordPage, recordSearch],
  );

  const header = (
    <PageHeader
      eyebrow="Financial intelligence"
      title={detailQuery.data?.name ?? "Report detail"}
      description={`Authoritative generated report and evidence snapshot for ${activeMerchant.name}. Timestamps display in Asia/Kolkata.`}
      badge={
        <>
          <DemoNotice />
          {detailQuery.data ? <ReportStatusBadge status={detailQuery.data.report_status} /> : null}
        </>
      }
      actions={
        <>
          <Link href="/reports?view=history">
            <Button variant="secondary" size="sm">
              <ArrowLeft className="h-3.5 w-3.5" />
              Report history
            </Button>
          </Link>
          <Button variant="secondary" size="sm" onClick={refetchAll} disabled={detailQuery.isFetching} data-testid="report-detail-refresh">
            <RefreshCw className={detailQuery.isFetching ? "h-3.5 w-3.5 animate-spin" : "h-3.5 w-3.5"} />
            Refresh
          </Button>
        </>
      }
    />
  );

  if (!reportId) {
    return (
      <div className="space-y-6">
        {header}
        <ErrorState title="Report not identified" message="Open this page from the report history to provide a valid report identifier." />
      </div>
    );
  }

  if (detailQuery.isLoading) {
    return (
      <div className="space-y-6">
        {header}
        <LoadingState cards={3} />
      </div>
    );
  }

  if (detailQuery.isError || !detailQuery.data) {
    const error = detailQuery.error;
    const notFound = error instanceof ApiError && error.status === 404;
    return (
      <div className="space-y-6">
        {header}
        <ErrorState
          title={notFound ? "Report not found" : "Report detail unavailable"}
          message={
            notFound
              ? "This generated report does not exist in the merchant-scoped dataset."
              : error instanceof Error
                ? error.message
                : "The report detail request failed."
          }
          onRetry={() => void detailQuery.refetch()}
        />
      </div>
    );
  }

  if (subviewError) {
    return (
      <div className="space-y-6">
        {header}
        <ErrorState
          title="Report evidence unavailable"
          message={subviewError instanceof Error ? subviewError.message : "A report evidence request failed."}
          onRetry={refetchAll}
        />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {header}
      <p className="text-xs text-muted-foreground" data-testid="report-detail-id">
        Report ID: <span className="font-mono">{formatReference(detailQuery.data.id)}</span> · template{" "}
        {formatReference(detailQuery.data.template_id)} · period {detailQuery.data.period_label}
      </p>
      {status === "queued" || status === "processing" ? (
        <div className="rounded-card border border-primary/25 bg-primary-soft/50 p-4 text-sm text-primary" role="status" data-testid="report-detail-processing">
          Generation is in progress. This page refreshes automatically from the authoritative report lifecycle.
        </div>
      ) : null}
      <ReportDetailSections
        detail={detailQuery.data}
        snapshot={snapshotQuery.data}
        records={recordsQuery.data}
        evidence={evidenceQuery.data ?? []}
        audit={auditQuery.data ?? []}
        assistant={assistantQuery.data}
        recordSearch={recordSearch}
        onRecordSearchChange={(value) => {
          setRecordSearch(value);
          setRecordPage(1);
        }}
        onRecordPageChange={setRecordPage}
      />
      <p className="text-xs text-muted-foreground">
        Detail refreshed {formatDateTimeIST(detailQuery.data.updated_at)} · {recordParams.pageSize} rows per page · all amounts in integer
        paise · display timezone Asia/Kolkata
      </p>
    </div>
  );
}
