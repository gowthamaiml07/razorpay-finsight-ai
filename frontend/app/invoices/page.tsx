"use client";

import { Suspense, useCallback, useMemo } from "react";
import { useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { RefreshCw, Wifi, WifiOff } from "lucide-react";
import { useConnectionStatus, useFallbackPolling } from "@/components/events/event-stream-provider";
import { InvoiceAnalytics } from "@/components/invoices/invoice-analytics";
import { InvoiceExplorer } from "@/components/invoices/invoice-explorer";
import { InvoiceSummaryCards } from "@/components/invoices/invoice-summary-cards";
import { DemoNotice } from "@/components/shared/demo-notice";
import { ErrorState } from "@/components/shared/error-state";
import { LoadingState } from "@/components/shared/loading-state";
import { PageHeader } from "@/components/shared/page-header";
import { Button } from "@/components/ui/button";
import { invoiceQueries } from "@/lib/api/queries";
import {
  invoiceApiParams,
  invoiceBucketFilter,
  invoiceSearchParams,
  parseInvoiceUrlState,
  validateInvoiceFilters,
  type InvoiceUrlState,
} from "@/lib/data/invoices";
import { useActiveMerchant } from "@/components/auth/auth-provider";
import { useBackendStatus } from "@/lib/hooks/use-backend-status";
import { formatDateTimeIST } from "@/lib/format";
import { cn } from "@/lib/utils";

function InvoicesFallback() {
  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Billing"
        title="Invoices"
        description="Loading authoritative invoice intelligence from PostgreSQL."
        badge={<DemoNotice />}
      />
      <LoadingState cards={4} />
    </div>
  );
}

function InvoicesWorkspace() {
  const activeMerchant = useActiveMerchant();
  const searchParams = useSearchParams();
  const searchKey = searchParams.toString();
  const state = useMemo(() => parseInvoiceUrlState(new URLSearchParams(searchKey)), [searchKey]);
  const validationError = validateInvoiceFilters(state);
  const ready = validationError === null;
  const apiParams = useMemo(() => invoiceApiParams(state), [state]);
  const fallbackPolling = useFallbackPolling();
  const stream = useConnectionStatus();
  const backend = useBackendStatus();
  const refetchInterval = fallbackPolling ? 15_000 : false;

  const summaryQuery = useQuery({ ...invoiceQueries.summary(apiParams), enabled: ready, refetchInterval });
  const trendsQuery = useQuery({ ...invoiceQueries.trends(apiParams), enabled: ready, refetchInterval });
  const agingQuery = useQuery({ ...invoiceQueries.aging(apiParams), enabled: ready, refetchInterval });
  const customersQuery = useQuery({ ...invoiceQueries.customers(apiParams), enabled: ready, refetchInterval });
  const explorerQuery = useQuery({ ...invoiceQueries.explorer(apiParams), enabled: ready, refetchInterval });

  const refetchSummary = summaryQuery.refetch;
  const refetchTrends = trendsQuery.refetch;
  const refetchAging = agingQuery.refetch;
  const refetchCustomers = customersQuery.refetch;
  const refetchExplorer = explorerQuery.refetch;

  const writeState = useCallback((next: InvoiceUrlState) => {
    const query = invoiceSearchParams(next).toString();
    const url = query ? `${window.location.pathname}?${query}` : window.location.pathname;
    window.history.replaceState(null, "", url);
  }, []);

  const patchState = useCallback(
    (patch: Partial<InvoiceUrlState>) => {
      const current = parseInvoiceUrlState(new URLSearchParams(window.location.search));
      writeState({ ...current, ...patch });
    },
    [writeState],
  );

  const refetchAll = useCallback(() => {
    void Promise.all([refetchSummary(), refetchTrends(), refetchAging(), refetchCustomers(), refetchExplorer()]);
  }, [refetchSummary, refetchTrends, refetchAging, refetchCustomers, refetchExplorer]);

  const anyError =
    summaryQuery.error ?? trendsQuery.error ?? agingQuery.error ?? customersQuery.error ?? explorerQuery.error;
  const loading =
    summaryQuery.isLoading || trendsQuery.isLoading || agingQuery.isLoading || customersQuery.isLoading || explorerQuery.isLoading;
  const streamConnected = stream.state === "CONNECTED";
  const backendOnline = !backend.isError && backend.health?.status === "ok";

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Billing"
        title="Invoices"
        description={`Authoritative invoice intelligence for ${activeMerchant.name}. Filters and range are persisted in the URL.`}
        badge={<DemoNotice />}
        actions={
          <>
            <span
              className={cn(
                "inline-flex items-center gap-1.5 rounded-control border px-2.5 py-1.5 text-xs font-medium",
                streamConnected ? "border-success/20 bg-success/10 text-success" : "border-warning/20 bg-warning/10 text-warning",
              )}
              title={stream.lastError ?? "Live event stream state"}
            >
              {streamConnected ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
              {streamConnected ? "Live" : fallbackPolling ? "Polling" : stream.state.toLowerCase()}
            </span>
            <Button variant="secondary" size="sm" onClick={refetchAll} disabled={loading}>
              <RefreshCw className={cn("h-3.5 w-3.5", loading && "animate-spin")} />
              Refresh
            </Button>
          </>
        }
      />

      {!backendOnline ? (
        <ErrorState title="Backend unavailable" message="Invoice data requires the FastAPI service on port 8010." onRetry={refetchAll} />
      ) : null}

      {summaryQuery.error ? (
        <ErrorState title="Invoice summary unavailable" message={summaryQuery.error.message} onRetry={() => void summaryQuery.refetch()} />
      ) : (
        <InvoiceSummaryCards summary={summaryQuery.data} loading={summaryQuery.isLoading || summaryQuery.isFetching} />
      )}

      <InvoiceAnalytics
        trend={trendsQuery.data}
        aging={agingQuery.data}
        customers={customersQuery.data}
        loading={loading}
        error={anyError ?? null}
        onRetry={refetchAll}
        granularity={state.granularity}
        onGranularityChange={(granularity) => patchState({ granularity, page: 1 })}
        onBucketClick={(start) => {
          const bucket = invoiceBucketFilter(start, state.granularity);
          if (bucket) patchState(bucket);
        }}
      />

      <InvoiceExplorer
        state={state}
        page={explorerQuery.data}
        loading={explorerQuery.isLoading || explorerQuery.isFetching}
        error={explorerQuery.error ?? null}
        validationError={validationError}
        onPatch={patchState}
        onRetry={() => void explorerQuery.refetch()}
      />

      <p className="text-xs text-muted-foreground">
        {summaryQuery.data?.selected_range.label} · {summaryQuery.data?.selected_range.date_basis} · updated{" "}
        {formatDateTimeIST(summaryQuery.data?.generated_at)} · merchant context server-controlled
      </p>
    </div>
  );
}

export default function InvoicesPage() {
  return (
    <Suspense fallback={<InvoicesFallback />}>
      <InvoicesWorkspace />
    </Suspense>
  );
}
