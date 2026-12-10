"use client";

import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Download, Plus, RefreshCw, Wifi, WifiOff } from "lucide-react";
import Link from "next/link";
import { useConnectionStatus, useFallbackPolling } from "@/components/events/event-stream-provider";
import { RefundAnalytics } from "@/components/refunds/refund-analytics";
import { RefundExplorer } from "@/components/refunds/refund-explorer-table";
import { RefundFilterBar } from "@/components/refunds/refund-filter-bar";
import { RefundKpiGrid } from "@/components/refunds/refund-kpi-grid";
import { DemoNotice } from "@/components/shared/demo-notice";
import { ErrorState } from "@/components/shared/error-state";
import { LoadingState } from "@/components/shared/loading-state";
import { PageHeader } from "@/components/shared/page-header";
import { Button, buttonVariants } from "@/components/ui/button";
import { refundExportUrl, type RefundGranularity } from "@/lib/api/refunds";
import { refundQueries } from "@/lib/api/queries";
import { eventStreamManager } from "@/lib/events/event-manager";
import {
  DEFAULT_REFUND_STATE,
  parseRefundState,
  refundStateToApiParams,
  serializeRefundState,
  validateRefundState,
  type RefundState,
} from "@/lib/data/refunds";
import { useActiveMerchant } from "@/components/auth/auth-provider";
import { formatDateTimeIST } from "@/lib/format";
import { useBackendStatus } from "@/lib/hooks/use-backend-status";
import { cn } from "@/lib/utils";

function RefundsFallback() {
  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Money movement"
        title="Refunds"
        description="Loading authoritative refund intelligence from PostgreSQL."
        badge={<DemoNotice />}
      />
      <LoadingState cards={4} />
    </div>
  );
}

function bucketToCustomRange(start: string, granularity: RefundGranularity): Partial<RefundState> {
  const startDate = new Date(start);
  const endDate = new Date(startDate);
  if (granularity === "day") endDate.setUTCDate(endDate.getUTCDate() + 1);
  else if (granularity === "week") endDate.setUTCDate(endDate.getUTCDate() + 7);
  else endDate.setUTCMonth(endDate.getUTCMonth() + 1);
  const isoDate = (value: Date) => value.toISOString().slice(0, 10);
  return { range: "custom", startDate: isoDate(startDate), endDate: isoDate(endDate), page: 1 };
}

function RefundsWorkspace() {
  const activeMerchant = useActiveMerchant();
  const searchParams = useSearchParams();
  const searchKey = searchParams.toString();
  const state = useMemo(() => parseRefundState(new URLSearchParams(searchKey)), [searchKey]);
  const validationError = validateRefundState(state);
  const ready = validationError === null;
  const apiParams = useMemo(() => refundStateToApiParams(state), [state]);
  const fallbackPolling = useFallbackPolling();
  const stream = useConnectionStatus();
  const backend = useBackendStatus();
  const refetchInterval = fallbackPolling ? 15_000 : false;
  const [lastRefundEvent, setLastRefundEvent] = useState<string | null>(null);

  const summaryQuery = useQuery({ ...refundQueries.summary(apiParams), enabled: ready, refetchInterval });
  const trendsQuery = useQuery({ ...refundQueries.trends(apiParams), enabled: ready, refetchInterval });
  const reasonsQuery = useQuery({ ...refundQueries.reasons(apiParams), enabled: ready, refetchInterval });
  const failuresQuery = useQuery({ ...refundQueries.failures(apiParams), enabled: ready, refetchInterval });
  const agingQuery = useQuery({ ...refundQueries.aging(apiParams), enabled: ready, refetchInterval });
  const explorerQuery = useQuery({ ...refundQueries.explorer(apiParams), enabled: ready, refetchInterval });

  useEffect(() => {
    return eventStreamManager.subscribeEvents((event) => {
      if (event.type === "financial" && event.event_type.startsWith("refund.")) setLastRefundEvent(event.event_type);
    });
  }, []);

  const writeState = useCallback((next: RefundState) => {
    const query = serializeRefundState(next).toString();
    const url = query ? `${window.location.pathname}?${query}` : window.location.pathname;
    window.history.replaceState(null, "", url);
  }, []);

  const patchState = useCallback(
    (patch: Partial<RefundState>) => {
      const current = parseRefundState(new URLSearchParams(window.location.search));
      writeState({ ...current, ...patch });
    },
    [writeState],
  );

  const refetchAll = useCallback(() => {
    void Promise.all([
      summaryQuery.refetch(),
      trendsQuery.refetch(),
      reasonsQuery.refetch(),
      failuresQuery.refetch(),
      agingQuery.refetch(),
      explorerQuery.refetch(),
    ]);
  }, [summaryQuery, trendsQuery, reasonsQuery, failuresQuery, agingQuery, explorerQuery]);

  const anyError =
    summaryQuery.error ??
    trendsQuery.error ??
    reasonsQuery.error ??
    failuresQuery.error ??
    agingQuery.error ??
    explorerQuery.error;
  const loading =
    summaryQuery.isLoading ||
    trendsQuery.isLoading ||
    reasonsQuery.isLoading ||
    failuresQuery.isLoading ||
    agingQuery.isLoading ||
    explorerQuery.isLoading;
  const streamConnected = stream.state === "CONNECTED";
  const backendOnline = !backend.isError && backend.health?.status === "ok";

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Money movement"
        title="Refunds"
        description={`Authoritative refund management and financial impact for ${activeMerchant.name}. Filters, sorting and pagination are persisted in the URL.`}
        badge={<DemoNotice />}
        actions={
          <>
            {lastRefundEvent ? (
              <span
                className="inline-flex items-center gap-1.5 rounded-control border border-primary/20 bg-primary-soft text-xs font-medium text-primary"
                data-testid="refund-new-data-indicator"
                title="Event received on the single shared stream; authoritative queries were invalidated."
              >
                <Wifi className="h-3.5 w-3.5" />
                New refund activity
              </span>
            ) : null}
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
            <Button variant="secondary" size="sm" onClick={refetchAll} disabled={loading} data-testid="refund-refresh">
              <RefreshCw className={cn("h-3.5 w-3.5", loading && "animate-spin")} />
              Refresh
            </Button>
            <a
              className={buttonVariants({ variant: "secondary", size: "sm" })}
              href={refundExportUrl(apiParams)}
              data-testid="refund-export"
            >
              <Download className="h-3.5 w-3.5" />
              Export CSV
            </a>
            <Link className={buttonVariants({ size: "sm" })} href="/refunds/new" data-testid="refund-initiate">
              <Plus className="h-3.5 w-3.5" />
              Initiate refund
            </Link>
          </>
        }
      />

      {!backendOnline ? (
        <ErrorState
          title="Backend unavailable"
          message="Refund data requires the FastAPI service on port 8010."
          onRetry={refetchAll}
        />
      ) : null}

      <RefundFilterBar state={state} onPatch={patchState} onReset={() => writeState({ ...DEFAULT_REFUND_STATE })} />

      <RefundKpiGrid summary={summaryQuery.data} loading={summaryQuery.isLoading || summaryQuery.isFetching} />

      <RefundAnalytics
        trend={trendsQuery.data}
        reasons={reasonsQuery.data}
        failures={failuresQuery.data}
        aging={agingQuery.data}
        loading={loading}
        error={anyError ?? null}
        onRetry={refetchAll}
        granularity={state.granularity}
        rateBasis={state.rateBasis}
        onGranularityChange={(granularity) => patchState({ granularity, page: 1 })}
        onTrendClick={(start) => patchState(bucketToCustomRange(start, state.granularity))}
        onReasonClick={(reason) => patchState({ reason, page: 1 })}
        onFailureClick={(status) => patchState({ status, page: 1 })}
        onAgingClick={() => patchState({ status: "pending", sortBy: "initiated_at", sortOrder: "asc", page: 1 })}
      />

      <RefundExplorer
        state={state}
        page={explorerQuery.data}
        loading={explorerQuery.isLoading || explorerQuery.isFetching}
        error={explorerQuery.error ?? null}
        validationError={validationError}
        onPatch={patchState}
        onRetry={() => void explorerQuery.refetch()}
      />

      <p className="text-xs text-muted-foreground" data-testid="refund-freshness">
        {summaryQuery.data?.cohort.label} · {summaryQuery.data?.date_basis} · {summaryQuery.data?.rate_basis} · updated{" "}
        {formatDateTimeIST(summaryQuery.data?.generated_at)} · merchant context server-controlled
      </p>
    </div>
  );
}

export default function RefundsPage() {
  return (
    <Suspense fallback={<RefundsFallback />}>
      <RefundsWorkspace />
    </Suspense>
  );
}
