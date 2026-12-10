"use client";

import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { RefreshCw, Wifi, WifiOff } from "lucide-react";
import { useConnectionStatus, useFallbackPolling } from "@/components/events/event-stream-provider";
import { TransactionAnalytics } from "@/components/transactions/transaction-analytics";
import { TransactionDateRangeControl, type TransactionDateRangeChange } from "@/components/transactions/transaction-date-range-control";
import { TransactionExplorerTable } from "@/components/transactions/transaction-explorer-table";
import {
  TransactionExportButton,
  TransactionFilterBar,
  transactionFilterDefaults,
} from "@/components/transactions/transaction-filter-bar";
import { TransactionKpiGrid } from "@/components/transactions/transaction-kpi-grid";
import { TransactionLiveFeed } from "@/components/transactions/transaction-live-feed";
import { TransactionQuickViewDrawer } from "@/components/transactions/transaction-quick-view-drawer";
import { DemoNotice } from "@/components/shared/demo-notice";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { LoadingState } from "@/components/shared/loading-state";
import { PageHeader } from "@/components/shared/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { downloadCsvBlob, transactionExportPath } from "@/lib/api/client";
import { isSimulationActive, transactionQueries } from "@/lib/api/queries";
import {
  TRANSACTION_DEFAULT_PAGE,
  parseTransactionUrlState,
  transactionApiParams,
  transactionDefaultView,
  transactionSearchParams,
  validateTransactionFilters,
  type TransactionUrlState,
} from "@/lib/data/transactions";
import { eventStreamManager } from "@/lib/events/event-manager";
import { getEventFamily } from "@/lib/events/event-handlers";
import { useActiveMerchant } from "@/components/auth/auth-provider";
import { formatDateTimeIST } from "@/lib/format";
import { useBackendStatus } from "@/lib/hooks/use-backend-status";
import { cn } from "@/lib/utils";

function TransactionFallback() {
  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Payments"
        title="Transactions"
        description="Loading authoritative transaction intelligence from PostgreSQL."
        badge={<DemoNotice />}
      />
      <LoadingState cards={4} />
    </div>
  );
}

function TransactionsWorkspace() {
  const activeMerchant = useActiveMerchant();
  const searchParams = useSearchParams();
  const searchKey = searchParams.toString();
  const state = useMemo(() => parseTransactionUrlState(new URLSearchParams(searchKey)), [searchKey]);
  const validationError = validateTransactionFilters(state);
  const ready = validationError === null;
  const apiParams = useMemo(() => transactionApiParams(state), [state]);
  const defaultView = transactionDefaultView(state);

  const fallbackPolling = useFallbackPolling();
  const stream = useConnectionStatus();
  const backend = useBackendStatus();
  const refetchInterval = fallbackPolling ? 15_000 : false;

  const summaryQuery = useQuery({ ...transactionQueries.summary(apiParams), enabled: ready, refetchInterval });
  const trendsQuery = useQuery({ ...transactionQueries.trends(apiParams), enabled: ready, refetchInterval });
  const paymentMethodsQuery = useQuery({ ...transactionQueries.paymentMethods(apiParams), enabled: ready, refetchInterval });
  const failuresQuery = useQuery({ ...transactionQueries.failures(apiParams), enabled: ready, refetchInterval });
  const explorerQuery = useQuery({ ...transactionQueries.explorer(apiParams), enabled: ready, refetchInterval });

  const [newTransactionsAvailable, setNewTransactionsAvailable] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);

  const writeState = useCallback((next: TransactionUrlState) => {
    const query = transactionSearchParams(next).toString();
    const url = query ? `${window.location.pathname}?${query}` : window.location.pathname;
    window.history.replaceState(null, "", url);
  }, []);

  const patchState = useCallback(
    (patch: Partial<TransactionUrlState>) => {
      const current = parseTransactionUrlState(new URLSearchParams(window.location.search));
      writeState({ ...current, ...patch });
    },
    [writeState],
  );

  const refetchSummary = summaryQuery.refetch;
  const refetchTrends = trendsQuery.refetch;
  const refetchPaymentMethods = paymentMethodsQuery.refetch;
  const refetchFailures = failuresQuery.refetch;
  const refetchExplorer = explorerQuery.refetch;

  const refreshAll = useCallback(() => {
    setExportError(null);
    void Promise.all([
      refetchSummary(),
      refetchTrends(),
      refetchPaymentMethods(),
      refetchFailures(),
      refetchExplorer(),
    ]);
  }, [refetchExplorer, refetchFailures, refetchPaymentMethods, refetchSummary, refetchTrends]);

  const currentView = useRef({ defaultView, refreshAll });
  const seenEventIds = useRef(new Set<string>());

  useEffect(() => {
    currentView.current = { defaultView, refreshAll };
  }, [defaultView, refreshAll]);

  useEffect(
    () =>
      eventStreamManager.subscribeEvents((event, meta) => {
        if (event.type !== "financial" || meta.isReplay) return;
        const family = getEventFamily(event.event_type);
        if (family !== "payment" && family !== "refund") return;
        const id = `${event.event_id}:${event.publication_sequence}`;
        if (seenEventIds.current.size === 0) {
          seenEventIds.current.add(id);
          return;
        }
        if (seenEventIds.current.has(id)) return;
        seenEventIds.current.add(id);
        if (currentView.current.defaultView) {
          setNewTransactionsAvailable(false);
          currentView.current.refreshAll();
        } else {
          setNewTransactionsAvailable(true);
        }
      }),
    [],
  );

  const showNewTransactions = () => {
    setNewTransactionsAvailable(false);
    refreshAll();
  };

  const clearFilters = () => {
    writeState({ ...state, ...transactionFilterDefaults(), page: TRANSACTION_DEFAULT_PAGE });
  };

  const handleDateRangeChange = (next: TransactionDateRangeChange) => {
    patchState({
      range: next.range,
      startDate: next.startDate ?? "",
      endDate: next.endDate ?? "",
      page: TRANSACTION_DEFAULT_PAGE,
    });
  };

  const exportCsv = async () => {
    if (!ready) return;
    setExportError(null);
    setExporting(true);
    try {
      await downloadCsvBlob(transactionExportPath(apiParams), "transaction-intelligence.csv");
    } catch (error) {
      setExportError(error instanceof Error ? error.message : "CSV export failed.");
    } finally {
      setExporting(false);
    }
  };

  const refreshing =
    summaryQuery.isFetching || trendsQuery.isFetching || paymentMethodsQuery.isFetching || failuresQuery.isFetching || explorerQuery.isFetching;
  const simulationActive = isSimulationActive(backend.simulation?.status);
  const streamConnected = stream.state === "CONNECTED";
  const quickViewId = state.paymentId.trim();
  const quickViewRow = quickViewId ? explorerQuery.data?.items.find((item) => item.payment_id === quickViewId) : undefined;
  const explorerError = explorerQuery.error as Error | null;
  const summaryError = summaryQuery.error as Error | null;
  const analyticsError = (trendsQuery.error ?? paymentMethodsQuery.error ?? failuresQuery.error) as Error | null;

  return (
    <div className="min-w-0 space-y-6">
      <PageHeader
        eyebrow="Payments"
        title="Transactions"
        description={`Inspect captured, pending and failed payments with fee, refund, settlement and evidence context for ${activeMerchant.name} (${activeMerchant.accountLabel}). All amounts are authoritative integer paise from PostgreSQL.`}
        badge={
          <>
            <DemoNotice />
            <Badge variant="ai">Synthetic data</Badge>
          </>
        }
        actions={
          <>
            <Badge variant={streamConnected ? "success" : "warning"} title={stream.lastError ?? undefined}>
              {streamConnected ? <Wifi className="h-3 w-3" /> : <WifiOff className="h-3 w-3" />}
              Stream {stream.state.toLowerCase()}
            </Badge>
            <Badge variant={simulationActive ? "success" : "neutral"}>
              <span className={cn("h-1.5 w-1.5 rounded-full bg-current", simulationActive && "animate-pulse")} />
              Simulation {simulationActive ? "active" : "inactive"}
            </Badge>
            <Badge variant={backend.isError ? "danger" : "neutral"}>
              Backend {backend.isError ? "offline" : backend.isLoading ? "connecting" : "connected"}
            </Badge>
            <Badge variant="neutral">Updated {summaryQuery.data?.generated_at ? formatDateTimeIST(summaryQuery.data.generated_at) : "—"} IST</Badge>
            <TransactionDateRangeControl
              key={`${state.range}:${state.startDate}:${state.endDate}:${state.dateBasis}`}
              range={state.range}
              startDate={state.startDate}
              endDate={state.endDate}
              dateBasis={state.dateBasis}
              onRangeChange={handleDateRangeChange}
              onDateBasisChange={(dateBasis) => patchState({ dateBasis, page: TRANSACTION_DEFAULT_PAGE })}
            />
            <Button type="button" size="sm" variant="secondary" onClick={refreshAll} disabled={refreshing || !ready}>
              <RefreshCw className={cn("h-3.5 w-3.5", refreshing && "animate-spin")} />
              Refresh
            </Button>
            <TransactionExportButton
              onClick={() => void exportCsv()}
              loading={exporting}
              disabled={!ready || exporting}
              error={exportError}
            />
          </>
        }
      />

      {!ready ? (
        <ErrorState
          title="Invalid transaction filters"
          message={validationError ?? "The selected filters cannot be sent to the transaction API."}
          onRetry={clearFilters}
        />
      ) : null}

      {newTransactionsAvailable ? (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-primary/20 bg-primary-soft px-4 py-2.5">
          <span className="text-xs font-medium text-primary">
            New transactions available. Current filters and page are preserved.
          </span>
          <Button type="button" size="sm" variant="outline" onClick={showNewTransactions}>
            Show new
          </Button>
        </div>
      ) : null}

      <Card className="min-w-0">
        <TransactionFilterBar
          state={state}
          busy={!ready || refreshing}
          validationError={validationError}
          onChange={patchState}
          onApply={() => patchState({ page: TRANSACTION_DEFAULT_PAGE })}
          onClear={clearFilters}
        />
      </Card>

      <TransactionKpiGrid
        summary={summaryQuery.data}
        loading={summaryQuery.isLoading}
        error={summaryError}
        onRetry={() => void summaryQuery.refetch()}
      />

      <TransactionAnalytics
        trend={trendsQuery.data}
        paymentMethods={paymentMethodsQuery.data}
        failures={failuresQuery.data}
        loading={trendsQuery.isLoading || paymentMethodsQuery.isLoading || failuresQuery.isLoading}
        error={analyticsError}
        onRetry={() => void Promise.all([trendsQuery.refetch(), paymentMethodsQuery.refetch(), failuresQuery.refetch()])}
        granularity={state.granularity}
        status={state.status}
        paymentMethod={state.paymentMethod}
        failureCategory={state.failureCategory}
        onGranularityChange={(granularity) => patchState({ granularity })}
        onFilterChange={(patch) => patchState(patch)}
      />

      <div className="grid min-w-0 grid-cols-1 gap-6 2xl:grid-cols-[minmax(0,1fr)_380px]">
        <Card className="min-w-0 overflow-hidden">
          {!ready ? (
            <EmptyState title="Filters need attention" description="Correct the highlighted filter values to load transaction rows." />
          ) : (
            <TransactionExplorerTable
              rows={explorerQuery.data?.items ?? []}
              loading={explorerQuery.isLoading}
              error={explorerError}
              onRetry={() => void explorerQuery.refetch()}
              page={state.page}
              pageSize={state.pageSize}
              total={explorerQuery.data?.total}
              totalPages={explorerQuery.data?.total_pages}
              sortBy={state.sortBy}
              sortOrder={state.sortOrder}
              onPageChange={(page) => patchState({ page })}
              onSortChange={(sortBy, sortOrder) => patchState({ sortBy, sortOrder, page: TRANSACTION_DEFAULT_PAGE })}
              onQuickView={(row) => patchState({ paymentId: row.payment_id })}
            />
          )}
        </Card>
        <Card className="min-w-0 p-4">
          <TransactionLiveFeed />
        </Card>
      </div>

      {quickViewId ? (
        <TransactionQuickViewDrawer
          paymentId={quickViewId}
          row={quickViewRow}
          onClose={() => patchState({ paymentId: "" })}
        />
      ) : null}
    </div>
  );
}

export default function TransactionsPage() {
  return (
    <Suspense fallback={<TransactionFallback />}>
      <TransactionsWorkspace />
    </Suspense>
  );
}
