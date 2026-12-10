"use client";

import { useCallback } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, RefreshCw } from "lucide-react";
import { useFallbackPolling } from "@/components/events/event-stream-provider";
import { DemoNotice } from "@/components/shared/demo-notice";
import { ErrorState } from "@/components/shared/error-state";
import { LoadingState } from "@/components/shared/loading-state";
import { PageHeader } from "@/components/shared/page-header";
import { StatusBadge } from "@/components/shared/status-badge";
import { TaxDetailSections } from "@/components/tax/tax-detail-sections";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api/client";
import { taxQueries } from "@/lib/api/queries";
import { TAX_SYNTHETIC_NOTICE } from "@/lib/api/tax";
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

export default function TaxRecordDetailPage() {
  const activeMerchant = useActiveMerchant();
  const params = useParams<{ recordId: string }>();
  const recordId = decodeParam(params?.recordId);
  const fallbackPolling = useFallbackPolling();
  const refetchInterval = fallbackPolling ? 15_000 : false;
  const enabled = Boolean(recordId);

  const detailQuery = useQuery({ ...taxQueries.detail(recordId), enabled, refetchInterval });
  const linkedSourceQuery = useQuery({ ...taxQueries.linkedSource(recordId), enabled, refetchInterval });
  const timelineQuery = useQuery({ ...taxQueries.timeline(recordId), enabled, refetchInterval });
  const evidenceQuery = useQuery({ ...taxQueries.evidence(recordId), enabled, refetchInterval });
  const adjustmentsQuery = useQuery({ ...taxQueries.adjustments(recordId), enabled, refetchInterval });
  const subviewError = [
    linkedSourceQuery,
    timelineQuery,
    evidenceQuery,
    adjustmentsQuery,
  ].find((query) => query.isError)?.error;

  const refetchAll = useCallback(() => {
    void Promise.all([
      detailQuery.refetch(),
      linkedSourceQuery.refetch(),
      timelineQuery.refetch(),
      evidenceQuery.refetch(),
      adjustmentsQuery.refetch(),
    ]);
  }, [detailQuery, linkedSourceQuery, timelineQuery, evidenceQuery, adjustmentsQuery]);

  const header = (
    <>
      <PageHeader
        eyebrow="Tax & compliance"
        title={detailQuery.data?.reference_id ?? "Tax record detail"}
        description={`Authoritative GST record and linked evidence for ${activeMerchant.name}. Timestamps display in Asia/Kolkata.`}
        badge={
          <>
            <DemoNotice />
            {detailQuery.data ? <StatusBadge status={detailQuery.data.reconciliation_status} /> : null}
          </>
        }
        actions={
          <>
            <Link href="/tax">
              <Button variant="secondary" size="sm">
                <ArrowLeft className="h-3.5 w-3.5" />
                All tax records
              </Button>
            </Link>
            <Button variant="secondary" size="sm" onClick={refetchAll} disabled={detailQuery.isFetching} data-testid="tax-detail-refresh">
              <RefreshCw className={detailQuery.isFetching ? "h-3.5 w-3.5 animate-spin" : "h-3.5 w-3.5"} />
              Refresh
            </Button>
          </>
        }
      />
      <p className="notice-rail px-3 py-2" data-testid="tax-detail-notice">
        {TAX_SYNTHETIC_NOTICE}
      </p>
    </>
  );

  if (!recordId) {
    return (
      <div className="space-y-6">
        {header}
        <ErrorState title="Tax record not identified" message="Open this page from the tax explorer to provide a valid record identifier." />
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
          title={notFound ? "Tax record not found" : "Tax record detail unavailable"}
          message={
            notFound
              ? "This tax record does not exist in the merchant-scoped dataset."
              : error instanceof Error
                ? error.message
                : "The tax record detail request failed."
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
          title="Tax evidence unavailable"
          message={subviewError instanceof Error ? subviewError.message : "A tax evidence request failed."}
          onRetry={() => void refetchAll()}
        />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {header}
      <p className="text-xs text-muted-foreground" data-testid="tax-detail-id">
        Tax record ID: <span className="font-mono">{formatReference(detailQuery.data.id)}</span> · source{" "}
        {detailQuery.data.reference_type} · {detailQuery.data.tax_period}
      </p>
      <TaxDetailSections
        detail={detailQuery.data}
        linkedSource={linkedSourceQuery.data}
        timeline={timelineQuery.data}
        evidence={evidenceQuery.data}
        adjustments={adjustmentsQuery.data}
      />
      <p className="text-xs text-muted-foreground">
        Detail refreshed {formatDateTimeIST(detailQuery.data.data_freshness_at)} · all amounts in integer paise · display timezone
        Asia/Kolkata
      </p>
    </div>
  );
}
