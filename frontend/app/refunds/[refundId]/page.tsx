"use client";

import { useCallback } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, RefreshCw } from "lucide-react";
import { useFallbackPolling } from "@/components/events/event-stream-provider";
import { RefundDetailSections } from "@/components/refunds/refund-detail-sections";
import { DemoNotice } from "@/components/shared/demo-notice";
import { ErrorState } from "@/components/shared/error-state";
import { LoadingState } from "@/components/shared/loading-state";
import { PageHeader } from "@/components/shared/page-header";
import { StatusBadge } from "@/components/shared/status-badge";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api/client";
import { refundQueries } from "@/lib/api/queries";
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

export default function RefundDetailPage() {
  const activeMerchant = useActiveMerchant();
  const params = useParams<{ refundId: string }>();
  const refundId = decodeParam(params?.refundId);
  const fallbackPolling = useFallbackPolling();
  const refetchInterval = fallbackPolling ? 15_000 : false;
  const enabled = Boolean(refundId);

  const detailQuery = useQuery({ ...refundQueries.detail(refundId), enabled, refetchInterval });
  const timelineQuery = useQuery({ ...refundQueries.timeline(refundId), enabled, refetchInterval });
  const impactQuery = useQuery({ ...refundQueries.financialImpact(refundId), enabled, refetchInterval });
  const settlementsQuery = useQuery({ ...refundQueries.settlements(refundId), enabled, refetchInterval });
  const invoiceQuery = useQuery({ ...refundQueries.invoice(refundId), enabled, refetchInterval });
  const evidenceQuery = useQuery({ ...refundQueries.evidence(refundId), enabled, refetchInterval });
  const subviewError = [
    timelineQuery,
    impactQuery,
    settlementsQuery,
    invoiceQuery,
    evidenceQuery,
  ].find((query) => query.isError)?.error;

  const refetchAll = useCallback(() => {
    void Promise.all([
      detailQuery.refetch(),
      timelineQuery.refetch(),
      impactQuery.refetch(),
      settlementsQuery.refetch(),
      invoiceQuery.refetch(),
      evidenceQuery.refetch(),
    ]);
  }, [detailQuery, timelineQuery, impactQuery, settlementsQuery, invoiceQuery, evidenceQuery]);

  const header = (
    <PageHeader
      eyebrow="Money movement"
      title={detailQuery.data?.refund_reference ?? "Refund detail"}
      description={`Authoritative refund record and impact analysis for ${activeMerchant.name}. Timestamps display in Asia/Kolkata.`}
      badge={
        <>
          <DemoNotice />
          {detailQuery.data ? <StatusBadge status={detailQuery.data.refund_status} /> : null}
        </>
      }
      actions={
        <>
          <Link href="/refunds">
            <Button variant="secondary" size="sm">
              <ArrowLeft className="h-3.5 w-3.5" />
              All refunds
            </Button>
          </Link>
          <Button variant="secondary" size="sm" onClick={refetchAll} disabled={detailQuery.isFetching} data-testid="refund-detail-refresh">
            <RefreshCw className={detailQuery.isFetching ? "h-3.5 w-3.5 animate-spin" : "h-3.5 w-3.5"} />
            Refresh
          </Button>
        </>
      }
    />
  );

  if (!refundId) {
    return (
      <div className="space-y-6">
        {header}
        <ErrorState title="Refund not identified" message="Open this page from the refund explorer to provide a valid refund identifier." />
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
          title={notFound ? "Refund not found" : "Refund detail unavailable"}
          message={
            notFound
              ? "This refund does not exist in the merchant-scoped dataset."
              : error instanceof Error
                ? error.message
                : "The refund detail request failed."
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
          title="Refund impact analysis unavailable"
          message={subviewError instanceof Error ? subviewError.message : "A refund impact request failed."}
          onRetry={() => void refetchAll()}
        />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {header}
      <p className="text-xs text-muted-foreground" data-testid="refund-detail-id">
        Refund ID: <span className="font-mono">{formatReference(detailQuery.data.id)}</span> · payment{" "}
        {formatReference(detailQuery.data.payment_id)}
      </p>
      <RefundDetailSections
        detail={detailQuery.data}
        timeline={timelineQuery.data}
        impact={impactQuery.data}
        settlements={settlementsQuery.data}
        invoice={invoiceQuery.data}
        evidence={evidenceQuery.data}
      />
      <p className="text-xs text-muted-foreground">
        Detail refreshed {formatDateTimeIST(detailQuery.data.data_freshness_at)} · all amounts in integer paise · display
        timezone Asia/Kolkata
      </p>
    </div>
  );
}
