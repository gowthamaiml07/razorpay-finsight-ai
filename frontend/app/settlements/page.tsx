"use client";

import { Suspense, useCallback, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { RefreshCw, Wifi, WifiOff } from "lucide-react";
import { useFallbackPolling, useConnectionStatus } from "@/components/events/event-stream-provider";
import { SettlementAnalytics } from "@/components/settlements/settlement-analytics";
import { SettlementDateRangeControl, type SettlementDateRangeChange } from "@/components/settlements/settlement-date-range-control";
import { SettlementExportButton, SettlementFilterBar } from "@/components/settlements/settlement-filter-bar";
import { SettlementExplorerTable } from "@/components/settlements/settlement-explorer-table";
import { SettlementKpiGrid } from "@/components/settlements/settlement-kpi-grid";
import { DemoNotice } from "@/components/shared/demo-notice";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { LoadingState } from "@/components/shared/loading-state";
import { PageHeader } from "@/components/shared/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { settlementQueries, isSimulationActive } from "@/lib/api/queries";
import { downloadCsvBlob, settlementExportPath } from "@/lib/api/client";
import {
  SETTLEMENT_DEFAULT_PAGE,
  parseSettlementUrlState,
  settlementApiParams,
  settlementSearchParams,
  validateSettlementFilters,
  type SettlementUrlState,
} from "@/lib/data/settlements";
import { useActiveMerchant } from "@/components/auth/auth-provider";
import { formatDateTimeIST } from "@/lib/format";
import { useBackendStatus } from "@/lib/hooks/use-backend-status";
import { cn } from "@/lib/utils";

function SettlementFallback() {
  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Settlement explorer"
        title="Settlement Explorer"
        description="Loading authoritative settlement analytics from PostgreSQL."
        badge={<DemoNotice />}
      />
      <LoadingState cards={4} />
    </div>
  );
}

function SettlementExplorerWorkspace() {
  const activeMerchant = useActiveMerchant();
  const searchParams = useSearchParams();
  const searchKey = searchParams.toString();
  const state = useMemo(() => parseSettlementUrlState(new URLSearchParams(searchKey)), [searchKey]);
  const validationError = validateSettlementFilters(state);
  const ready = validationError === null;
  const apiParams = useMemo(() => settlementApiParams(state), [state]);

  const fallbackPolling = useFallbackPolling();
  const stream = useConnectionStatus();
  const backend = useBackendStatus();
  const refetchInterval = fallbackPolling ? 15_000 : false;

  const summaryQuery = useQuery({ ...settlementQueries.summary(apiParams), enabled: ready, refetchInterval });
  const trendsQuery = useQuery({ ...settlementQueries.trends(apiParams), enabled: ready, refetchInterval });
  const explorerQuery = useQuery({ ...settlementQueries.explorer(apiParams), enabled: ready, refetchInterval });

  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);

  const writeState = useCallback((next: SettlementUrlState) => {
    const query = settlementSearchParams(next).toString();
    const url = query ? `${window.location.pathname}?${query}` : window.location.pathname;
    window.history.replaceState(null, "", url);
  }, []);

  const patchState = useCallback(
    (patch: Partial<SettlementUrlState>) => {
      const current = parseSettlementUrlState(new URLSearchParams(window.location.search));
      writeState({ ...current, ...patch });
    },
    [writeState],
  );

  const handleDateRangeChange = (next: SettlementDateRangeChange) => {
    patchState({
      range: next.range,
      startDate: next.startDate ?? "",
      endDate: next.endDate ?? "",
      page: SETTLEMENT_DEFAULT_PAGE,
    });
  };

  const refreshAll = () => {
    setExportError(null);
    void Promise.all([summaryQuery.refetch(), trendsQuery.refetch(), explorerQuery.refetch()]);
  };

  const exportCsv = async () => {
    if (!ready) return;
    setExportError(null);
    setExporting(true);
    try {
      await downloadCsvBlob(settlementExportPath(apiParams), "settlement-explorer.csv");
    } catch (error) {
      setExportError(error instanceof Error ? error.message : "CSV export failed.");
    } finally {
      setExporting(false);
    }
  };

  const clearFilters = () => {
    writeState({
      ...state,
      status: "all",
      search: "",
      minAmount: "",
      maxAmount: "",
      reconciliation: "all",
      discrepancy: "all",
      scheduled: "all",
      page: SETTLEMENT_DEFAULT_PAGE,
    });
  };

  const refreshing = summaryQuery.isFetching || trendsQuery.isFetching || explorerQuery.isFetching;
  const simulationActive = isSimulationActive(backend.simulation?.status);
  const streamConnected = stream.state === "CONNECTED";
  const freshness = summaryQuery.data?.generated_at;
  const explorerError = explorerQuery.error as Error | null;

  return (
    <div className="min-w-0 space-y-6">
      <PageHeader
        eyebrow="Reconciliation intelligence"
        title="Settlement Explorer"
        description={`Trace payouts, deductions and discrepancies from authoritative PostgreSQL records for ${activeMerchant.name} (${activeMerchant.accountLabel}). All figures are simulated merchant data.`}
        badge={
          <>
            <DemoNotice />
            <Badge variant="ai">Synthetic data</Badge>
          </>
        }
        actions={
          <>
            <Badge variant={streamConnected ? "success" : "warning"}>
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
            <Badge variant="neutral">Updated {freshness ? formatDateTimeIST(freshness) : "—"} IST</Badge>
            <SettlementDateRangeControl
              key={`${state.range}:${state.startDate}:${state.endDate}:${state.dateBasis}`}
              range={state.range}
              startDate={state.startDate}
              endDate={state.endDate}
              dateBasis={state.dateBasis}
              onRangeChange={handleDateRangeChange}
              onDateBasisChange={(dateBasis) => patchState({ dateBasis, page: SETTLEMENT_DEFAULT_PAGE })}
            />
            <Button type="button" size="sm" variant="secondary" onClick={refreshAll} disabled={refreshing || !ready}>
              <RefreshCw className={cn("h-3.5 w-3.5", refreshing && "animate-spin")} />
              Refresh
            </Button>
            <SettlementExportButton
              onClick={() => void exportCsv()}
              loading={exporting}
              disabled={!ready || exporting}
              error={exportError}
              label="Export CSV"
            />
          </>
        }
      />

      {!ready ? (
        <ErrorState
          title="Invalid settlement filters"
          message={validationError ?? "The selected filters cannot be sent to the settlement API."}
          onRetry={clearFilters}
        />
      ) : null}

      <Card className="min-w-0">
        <SettlementFilterBar
          state={state}
          busy={!ready || refreshing}
          validationError={validationError}
          onChange={patchState}
          onApply={() => patchState({ page: SETTLEMENT_DEFAULT_PAGE })}
          onClear={clearFilters}
        />
      </Card>

      <SettlementKpiGrid
        summary={summaryQuery.data}
        loading={summaryQuery.isLoading}
        error={summaryQuery.error as Error | null}
        onRetry={() => void summaryQuery.refetch()}
      />

      <SettlementAnalytics
        trend={trendsQuery.data}
        summary={summaryQuery.data}
        loading={trendsQuery.isLoading}
        error={trendsQuery.error as Error | null}
        onRetry={() => void trendsQuery.refetch()}
        granularity={state.granularity}
        status={state.status}
        reconciliation={state.reconciliation}
        discrepancy={state.discrepancy}
        onGranularityChange={(granularity) => patchState({ granularity })}
        onFilterChange={(patch) => patchState(patch)}
      />

      <Card className="min-w-0 overflow-hidden">
        {!ready ? (
          <EmptyState
            title="Filters need attention"
            description="Correct the highlighted filter values to load settlement rows."
          />
        ) : (
          <SettlementExplorerTable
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
            onSortChange={(sortBy, sortOrder) => patchState({ sortBy, sortOrder, page: SETTLEMENT_DEFAULT_PAGE })}
          />
        )}
      </Card>
    </div>
  );
}

export default function SettlementsPage() {
  return (
    <Suspense fallback={<SettlementFallback />}>
      <SettlementExplorerWorkspace />
    </Suspense>
  );
}
