"use client";

import { useCallback } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Pencil, RefreshCw } from "lucide-react";
import { useFallbackPolling } from "@/components/events/event-stream-provider";
import { InvoiceDetailPanel } from "@/components/invoices/invoice-detail-panel";
import { DemoNotice } from "@/components/shared/demo-notice";
import { ErrorState } from "@/components/shared/error-state";
import { LoadingState } from "@/components/shared/loading-state";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api/client";
import { invoiceQueries } from "@/lib/api/queries";
import { useActiveMerchant } from "@/components/auth/auth-provider";
import { formatDateTimeIST } from "@/lib/format";

function decodeParam(value: string | string[] | undefined): string {
  const raw = Array.isArray(value) ? value[0] : value ?? "";
  try {
    return decodeURIComponent(raw);
  } catch {
    return raw;
  }
}

export default function InvoiceDetailPage() {
  const activeMerchant = useActiveMerchant();
  const params = useParams<{ invoiceId: string }>();
  const invoiceId = decodeParam(params?.invoiceId);
  const fallbackPolling = useFallbackPolling();
  const refetchInterval = fallbackPolling ? 15_000 : false;
  const enabled = Boolean(invoiceId);

  const detailQuery = useQuery({ ...invoiceQueries.detail(invoiceId), enabled, refetchInterval });
  const lineItemsQuery = useQuery({ ...invoiceQueries.lineItems(invoiceId), enabled, refetchInterval });
  const paymentsQuery = useQuery({ ...invoiceQueries.payments(invoiceId), enabled, refetchInterval });
  const timelineQuery = useQuery({ ...invoiceQueries.timeline(invoiceId), enabled, refetchInterval });
  const evidenceQuery = useQuery({ ...invoiceQueries.evidence(invoiceId), enabled, refetchInterval });
  const remindersQuery = useQuery({ ...invoiceQueries.reminders(invoiceId), enabled, refetchInterval });
  const refetchDetail = detailQuery.refetch;
  const refetchLineItems = lineItemsQuery.refetch;
  const refetchPayments = paymentsQuery.refetch;
  const refetchTimeline = timelineQuery.refetch;
  const refetchEvidence = evidenceQuery.refetch;
  const refetchReminders = remindersQuery.refetch;

  const refetchAll = useCallback(() => {
    void Promise.all([
      refetchDetail(),
      refetchLineItems(),
      refetchPayments(),
      refetchTimeline(),
      refetchEvidence(),
      refetchReminders(),
    ]);
  }, [refetchDetail, refetchLineItems, refetchPayments, refetchTimeline, refetchEvidence, refetchReminders]);

  const header = (
    <PageHeader
      eyebrow="Billing"
      title={detailQuery.data?.invoice_number ?? "Invoice detail"}
      description={`Authoritative billing record for ${activeMerchant.name}. Evidence and allocations are derived from PostgreSQL.`}
      badge={<DemoNotice />}
      actions={
        <>
          <Link href="/invoices">
            <Button variant="secondary" size="sm">
              <ArrowLeft className="h-3.5 w-3.5" />
              All invoices
            </Button>
          </Link>
          {detailQuery.data?.invoice_status === "draft" ? (
            <Link href={`/invoices/${encodeURIComponent(invoiceId)}/edit`}>
              <Button variant="outline" size="sm">
                <Pencil className="h-3.5 w-3.5" />
                Edit draft
              </Button>
            </Link>
          ) : null}
          <Button variant="secondary" size="sm" onClick={refetchAll} disabled={detailQuery.isFetching}>
            <RefreshCw className={detailQuery.isFetching ? "h-3.5 w-3.5 animate-spin" : "h-3.5 w-3.5"} />
            Refresh
          </Button>
        </>
      }
    />
  );

  if (!invoiceId) {
    return (
      <div className="space-y-6">
        {header}
        <ErrorState
          title="Invoice not identified"
          message="Open this page from the invoice explorer to provide a valid invoice identifier."
        />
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
          title={notFound ? "Invoice not found" : "Invoice detail unavailable"}
          message={
            notFound
              ? "This invoice does not exist in the merchant-scoped dataset."
              : error instanceof Error
                ? error.message
                : "The invoice detail request failed."
          }
          onRetry={() => void detailQuery.refetch()}
        />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {header}
      <InvoiceDetailPanel
        invoiceId={invoiceId}
        detail={detailQuery.data}
        lineItems={lineItemsQuery.data}
        payments={paymentsQuery.data}
        timeline={timelineQuery.data}
        evidence={evidenceQuery.data}
        reminders={remindersQuery.data?.items}
        detailError={detailQuery.error ?? undefined}
        onRefresh={refetchAll}
      />
      <p className="text-xs text-muted-foreground">
        Detail refreshed {formatDateTimeIST(detailQuery.data.data_freshness_at)} · all amounts in integer paise · display
        timezone Asia/Kolkata
      </p>
    </div>
  );
}
