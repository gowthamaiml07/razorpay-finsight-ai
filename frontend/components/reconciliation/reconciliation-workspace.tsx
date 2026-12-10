"use client";

import Link from "next/link";
import { useCallback, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowDownRight, CalendarDays, Download, Gauge, GitCompare, Play, RefreshCw } from "lucide-react";
import { toast } from "sonner";
import { useActiveMerchant, useAuth } from "@/components/auth/auth-provider";
import {
  useConnectionStatus,
  useFallbackPolling,
  useLiveActivity,
} from "@/components/events/event-stream-provider";
import {
  ExpectedVsActualChart,
  MatchRateBadge,
  MatchRateChart,
  PayoutWaterfall,
} from "@/components/reconciliation/reconciliation-charts";
import { DiscrepancyFilters, DiscrepancyTable } from "@/components/reconciliation/reconciliation-discrepancies";
import { PayoutExplanation } from "@/components/reconciliation/reconciliation-payout-explanation";
import {
  EvaluationTime,
  humanize,
  ReconciliationAiPanel,
  ReconciliationDifference,
  ReconciliationLiveUpdate,
  ReconciliationNotice,
  SourceRecordsTable,
  FinancialEvidenceGraph,
  CalculationTrace,
} from "@/components/reconciliation/reconciliation-shared";
import { ErrorState } from "@/components/shared/error-state";
import { KpiCard } from "@/components/shared/kpi-card";
import { LoadingState } from "@/components/shared/loading-state";
import { EmptyState } from "@/components/shared/empty-state";
import { StatusBadge } from "@/components/shared/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { NativeSelect } from "@/components/ui/native-select";
import {
  reconciliationQueries,
  reviewReconciliationWithInvalidation,
  runReconciliationWithInvalidation,
} from "@/lib/api/queries";
import {
  reconciliationExportUrl,
  reconciliationQuerySuffix,
  type ReconciliationExecution,
} from "@/lib/api/reconciliation";
import { ApiError } from "@/lib/api/client";
import { PageHeader } from "@/components/shared/page-header";
import {
  RECONCILIATION_RANGES,
  RECONCILIATION_VIEWS,
  reconciliationParamsFromState,
  reconciliationRunRequestFromState,
  type ReconciliationUrlState,
  type ReconciliationView,
} from "@/lib/data/reconciliation";
import { formatBps, formatDateTimeIST, formatPaise } from "@/lib/format";
import { cn } from "@/lib/utils";

const VIEW_LABELS: Record<ReconciliationView, string> = {
  overview: "Overview",
  settlements: "Settlements",
  transactions: "Transactions",
  refunds: "Refunds",
  invoices: "Invoices",
  fees: "Fees",
  tax: "Tax",
  discrepancies: "Discrepancies",
  "payout-analysis": "Payout analysis",
  evidence: "Evidence",
  history: "History",
};

function errorMessage(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback;
}

function isForbidden(error: unknown): boolean {
  return error instanceof ApiError && error.status === 403;
}

function executionStatus(execution: ReconciliationExecution): string {
  return execution.execution_status ?? execution.status ?? "unknown";
}

function ExecutionHistory({
  executions,
  selectedId,
  onSelect,
  isLoading,
}: {
  executions: ReconciliationExecution[];
  selectedId: string;
  onSelect: (executionId: string) => void;
  isLoading: boolean;
}) {
  return (
    <Card data-testid="reconciliation-history">
      <CardHeader>
        <CardTitle>Reconciliation history</CardTitle>
        <CardDescription>Versioned executions recorded after authoritative reconciliation runs.</CardDescription>
      </CardHeader>
      {executions.length === 0 && !isLoading ? (
        <div data-testid="reconciliation-empty-state">
          <EmptyState title="No executions yet" description="Run reconciliation to create the first deterministic execution record." />
        </div>
      ) : (
        <div className="divide-y divide-border">
          {executions.map((execution) => (
            <button
              key={execution.id}
              type="button"
              onClick={() => onSelect(execution.id)}
              className={cn(
                "flex w-full flex-wrap items-center justify-between gap-2 px-5 py-3 text-left transition-colors hover:bg-muted/40",
                selectedId === execution.id && "bg-primary-soft/50",
              )}
            >
              <div className="min-w-0">
                <p className="font-mono text-xs font-medium text-foreground">
                  {execution.execution_reference ?? execution.id}
                </p>
                <p className="text-[11px] text-muted-foreground">
                  {humanize(execution.trigger_type ?? "manual")} · {execution.range_key ?? "all records"}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge status={executionStatus(execution)} />
                <span className="text-[11px] text-muted-foreground">
                  {formatDateTimeIST(execution.completed_at ?? execution.started_at ?? execution.created_at)}
                </span>
              </div>
            </button>
          ))}
        </div>
      )}
    </Card>
  );
}

function ExecutionDetail({ execution }: { execution: ReconciliationExecution | null }) {
  return (
    <Card data-testid="reconciliation-execution">
      <CardHeader>
        <CardTitle>Latest execution</CardTitle>
        <CardDescription>
          {execution ? `Run ${execution.id} · ${execution.calculation_version ?? "phase17-reconciliation-v1"}` : "No execution selected."}
        </CardDescription>
      </CardHeader>
      <CardContent>
        {!execution ? (
          <p className="text-sm text-muted-foreground">Run reconciliation to inspect a deterministic execution summary.</p>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <div className="rounded-card border border-border p-3">
              <p className="text-[10px] uppercase tracking-wide text-muted-foreground">Status</p>
              <StatusBadge status={executionStatus(execution)} />
            </div>
            <div className="rounded-card border border-border p-3">
              <p className="text-[10px] uppercase tracking-wide text-muted-foreground">Records evaluated</p>
              <p className="financial-number mt-1 text-sm font-medium">{execution.records_evaluated ?? execution.items_evaluated ?? 0}</p>
            </div>
            <div className="rounded-card border border-border p-3">
              <p className="text-[10px] uppercase tracking-wide text-muted-foreground">Discrepancies found</p>
              <p className="financial-number mt-1 text-sm font-medium">{execution.discrepancies_found ?? 0}</p>
            </div>
            <div className="rounded-card border border-border p-3">
              <p className="text-[10px] uppercase tracking-wide text-muted-foreground">Started</p>
              <p className="mt-1 text-xs">{formatDateTimeIST(execution.started_at ?? execution.created_at)}</p>
            </div>
            {execution.error_message ? (
              <p className="text-xs text-destructive sm:col-span-2 xl:col-span-4">{execution.error_message}</p>
            ) : null}
          </div>
        )}
      </CardContent>
    </Card>
  );
}

export function ReconciliationWorkspace({
  state,
  onStateChange,
}: {
  state: ReconciliationUrlState;
  onStateChange: (patch: Partial<ReconciliationUrlState>) => void;
}) {
  const queryClient = useQueryClient();
  const activeMerchant = useActiveMerchant();
  const { can } = useAuth();
  const fallbackPolling = useFallbackPolling();
  const connection = useConnectionStatus();
  const liveActivity = useLiveActivity();
  const [latestExecution, setLatestExecution] = useState<ReconciliationExecution | null>(null);
  const [selectedExecutionId, setSelectedExecutionId] = useState("");
  const refetchInterval = fallbackPolling ? 15_000 : false;
  const params = useMemo(() => reconciliationParamsFromState(state), [state]);

  const summaryQuery = useQuery({ ...reconciliationQueries.summary(params), refetchInterval });
  const showTrends = state.view === "overview" || state.view === "payout-analysis";
  const trendsQuery = useQuery({ ...reconciliationQueries.trends(params), enabled: showTrends, refetchInterval });
  const explanationQuery = useQuery({ ...reconciliationQueries.payoutAnalysis(params), enabled: showTrends, refetchInterval });
  const showDiscrepancies = state.view === "overview" || state.view === "discrepancies" || state.view === "evidence";
  const discrepanciesQuery = useQuery({
    ...reconciliationQueries.discrepancies(params),
    enabled: showDiscrepancies,
    refetchInterval,
  });
  const executionsQuery = useQuery({
    ...reconciliationQueries.executions(params),
    enabled: state.view === "history",
    refetchInterval,
  });

  const settlementsQuery = useQuery({ ...reconciliationQueries.settlements(params), enabled: state.view === "settlements", refetchInterval });
  const transactionsQuery = useQuery({ ...reconciliationQueries.transactions(params), enabled: state.view === "transactions", refetchInterval });
  const refundsQuery = useQuery({ ...reconciliationQueries.refunds(params), enabled: state.view === "refunds", refetchInterval });
  const invoicesQuery = useQuery({ ...reconciliationQueries.invoices(params), enabled: state.view === "invoices", refetchInterval });
  const feesQuery = useQuery({ ...reconciliationQueries.fees(params), enabled: state.view === "fees", refetchInterval });
  const taxQuery = useQuery({ ...reconciliationQueries.tax(params), enabled: state.view === "tax", refetchInterval });

  const discrepancyItems = discrepanciesQuery.data?.items ?? [];
  const selectedResultId = state.resultId || discrepancyItems[0]?.id || "";
  const evidenceEnabled = state.view === "evidence" && selectedResultId.length > 0;
  const resultQuery = useQuery({ ...reconciliationQueries.detail(selectedResultId), enabled: evidenceEnabled });
  const evidenceQuery = useQuery({ ...reconciliationQueries.evidence(selectedResultId), enabled: evidenceEnabled });
  const relationshipsQuery = useQuery({ ...reconciliationQueries.relationships(selectedResultId), enabled: evidenceEnabled });
  const calculationQuery = useQuery({ ...reconciliationQueries.calculation(selectedResultId), enabled: evidenceEnabled });
  const assistantQuery = useQuery({ ...reconciliationQueries.assistantContext(selectedResultId), enabled: evidenceEnabled });

  const activeSourceQuery = useMemo(() => {
    switch (state.view) {
      case "settlements": return settlementsQuery;
      case "transactions": return transactionsQuery;
      case "refunds": return refundsQuery;
      case "invoices": return invoicesQuery;
      case "fees": return feesQuery;
      case "tax": return taxQuery;
      default: return null;
    }
  }, [state.view, settlementsQuery, transactionsQuery, refundsQuery, invoicesQuery, feesQuery, taxQuery]);

  const activeError =
    state.view === "overview"
      ? summaryQuery.error
      : state.view === "history"
        ? executionsQuery.error
        : state.view === "evidence"
          ? resultQuery.error ?? evidenceQuery.error ?? relationshipsQuery.error
          : activeSourceQuery?.error;

  const refetchAll = useCallback(() => {
    void Promise.all([
      summaryQuery.refetch(),
      trendsQuery.refetch(),
      explanationQuery.refetch(),
      discrepanciesQuery.refetch(),
      executionsQuery.refetch(),
      settlementsQuery.refetch(),
      transactionsQuery.refetch(),
      refundsQuery.refetch(),
      invoicesQuery.refetch(),
      feesQuery.refetch(),
      taxQuery.refetch(),
    ]);
  }, [
    summaryQuery,
    trendsQuery,
    explanationQuery,
    discrepanciesQuery,
    executionsQuery,
    settlementsQuery,
    transactionsQuery,
    refundsQuery,
    invoicesQuery,
    feesQuery,
    taxQuery,
  ]);

  const runMutation = useMutation({
    mutationFn: () => runReconciliationWithInvalidation(queryClient, reconciliationRunRequestFromState(state)),
    onSuccess: (execution) => {
      setLatestExecution(execution);
      setSelectedExecutionId(execution.id);
      toast.success("Reconciliation executed", {
        description: `${execution.execution_reference ?? execution.id} · ${executionStatus(execution)}`,
      });
      onStateChange({ view: "history" });
      void executionsQuery.refetch();
    },
    onError: (error) => toast.error(errorMessage(error, "Unable to run reconciliation.")),
  });

  const reviewMutation = useMutation({
    mutationFn: ({ resultId, status, note }: { resultId: string; status: string; note: string }) =>
      reviewReconciliationWithInvalidation(queryClient, resultId, { review_status: status, note: note || null }),
    onSuccess: () => {
      toast.success("Reconciliation review recorded");
      void resultQuery.refetch();
    },
    onError: (error) => toast.error(errorMessage(error, "Unable to record the review.")),
  });

  const canExecute = can("reconciliation:execute");
  const canExport = can("reconciliation:export");
  const canReview = can("reconciliation:review");
  const summary = summaryQuery.data;
  const trends = trendsQuery.data;
  const explanation = explanationQuery.data;
  const selectedExecution =
    (latestExecution && (!selectedExecutionId || latestExecution.id === selectedExecutionId) ? latestExecution : null) ??
    (executionsQuery.data?.items.find((execution) => execution.id === selectedExecutionId) ?? executionsQuery.data?.items[0] ?? null);
  const workspaceFindings = useMemo(() => {
    if (!summary) return [];
    return [
      { label: "Expected payout", value: formatPaise(summary.kpis.expected_payout_paise, { compact: true }), evidence_ids: ["summary.expected_payout_paise"] },
      { label: "Unreconciled difference", value: formatPaise(summary.kpis.unreconciled_difference_paise, { compact: true, signed: true }), evidence_ids: ["summary.unreconciled_difference_paise"] },
      {
        label: "Match rate",
        value: summary.kpis.match_rate_bps === null ? "—" : formatBps(summary.kpis.match_rate_bps),
        evidence_ids: ["summary.match_rate_bps"],
      },
      { label: "Requires review", value: summary.kpis.requires_review_records.toLocaleString("en-IN"), evidence_ids: ["summary.requires_review_records"] },
    ];
  }, [summary]);
  const workspaceQuestions = useMemo(() => [
    "Why did actual payout differ from expected payout?",
    "Which discrepancies require accountant review?",
    "What financial evidence supports this payout waterfall?",
  ], []);
  const reconciliationActivity = useMemo(
    () => liveActivity.filter((item) => item.family === "reconciliation").slice(0, 3),
    [liveActivity],
  );
  const exportScope = state.view === "discrepancies" ? "discrepancies" : state.view === "evidence" ? "evidence" : "summary";
  const suffix = reconciliationQuerySuffix(params);

  return (
    <div className="space-y-6" data-testid="reconciliation-header">
      <PageHeader
        eyebrow="Financial intelligence"
        title="Reconciliation"
        description={`Reconstruct expected payouts from authoritative ${activeMerchant.name} records, compare them with actual settlements, and review deterministic discrepancies with evidence.`}
        badge={<Badge variant="primary"><GitCompare className="h-3 w-3" /> Phase 17</Badge>}
        actions={
          <>
            <div className="flex items-center gap-2">
              <CalendarDays className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
              <NativeSelect
                aria-label="Select reconciliation period"
                data-testid="reconciliation-period-select"
                value={state.range}
                onChange={(event) => onStateChange({ range: event.target.value, page: 1 })}
              >
                {RECONCILIATION_RANGES.map((range) => (
                  <option key={range} value={range}>{humanize(range)}</option>
                ))}
              </NativeSelect>
            </div>
            {canExport ? (
              <Button
                variant="secondary"
                size="sm"
                data-testid="reconciliation-export-button"
                onClick={() => {
                  const url = reconciliationExportUrl({ ...params, format: "csv", scope: exportScope });
                  window.location.assign(url);
                  toast.info("Reconciliation export requested", { description: `CSV · ${exportScope}${suffix ? ` · ${suffix.replace(/^\?/, "")}` : ""}` });
                }}
              >
                <Download className="h-3.5 w-3.5" />
                Export
              </Button>
            ) : null}
            {canExecute ? (
              <Button
                size="sm"
                data-testid="reconciliation-run-button"
                disabled={runMutation.isPending}
                onClick={() => runMutation.mutate()}
              >
                <Play className="h-3.5 w-3.5" />
                {runMutation.isPending ? "Running..." : "Run reconciliation"}
              </Button>
            ) : null}
            <Button
              variant="secondary"
              size="sm"
              data-testid="reconciliation-refresh-button"
              onClick={refetchAll}
              disabled={summaryQuery.isFetching}
            >
              <RefreshCw className={cn("h-3.5 w-3.5", summaryQuery.isFetching && "animate-spin")} />
              Refresh
            </Button>
          </>
        }
      />

      <ReconciliationNotice />

      {state.range === "custom" ? (
        <Card>
          <CardContent className="flex flex-wrap items-end gap-3 pt-5">
            <label className="space-y-1">
              <span className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Start date</span>
              <input
                type="date"
                aria-label="Reconciliation start date"
                className="h-9 rounded-lg border border-border bg-card px-3 text-sm"
                value={state.startDate}
                onChange={(event) => onStateChange({ startDate: event.target.value, page: 1 })}
              />
            </label>
            <label className="space-y-1">
              <span className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">End date</span>
              <input
                type="date"
                aria-label="Reconciliation end date"
                className="h-9 rounded-lg border border-border bg-card px-3 text-sm"
                value={state.endDate}
                onChange={(event) => onStateChange({ endDate: event.target.value, page: 1 })}
              />
            </label>
          </CardContent>
        </Card>
      ) : null}

      <ReconciliationLiveUpdate items={reconciliationActivity} connectionState={connection.state} />

      <div className="flex flex-wrap gap-2" role="tablist" aria-label="Reconciliation workspace views">
        {RECONCILIATION_VIEWS.map((view) => (
          <button
            key={view}
            id={`reconciliation-tab-${view}`}
            type="button"
            role="tab"
            aria-selected={state.view === view}
            aria-controls={`reconciliation-panel-${view}`}
            tabIndex={state.view === view ? 0 : -1}
            onClick={() => onStateChange({ view, page: 1 })}
            onKeyDown={(event) => {
              if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
              const index = RECONCILIATION_VIEWS.indexOf(view);
              const delta = event.key === "ArrowRight" ? 1 : RECONCILIATION_VIEWS.length - 1;
              const next = RECONCILIATION_VIEWS[(index + delta) % RECONCILIATION_VIEWS.length];
              onStateChange({ view: next, page: 1 });
              document.getElementById(`reconciliation-tab-${next}`)?.focus();
            }}
            data-testid={`reconciliation-view-${view}`}
            className={cn(
              "rounded-control border px-3 py-1.5 text-xs font-medium transition-colors",
              state.view === view
                ? "border-primary/25 bg-primary-soft text-primary"
                : "border-border bg-card text-muted-foreground hover:bg-muted/50",
            )}
          >
            {VIEW_LABELS[view]}
          </button>
        ))}
      </div>

      <div
        id={`reconciliation-panel-${state.view}`}
        role="tabpanel"
        aria-labelledby={`reconciliation-tab-${state.view}`}
        className="space-y-6"
      >
        {activeError ? (
        isForbidden(activeError) ? (
          <ErrorState
            title="Reconciliation access denied"
            message="Your merchant role cannot read this reconciliation surface."
            testId="reconciliation-access-denied"
          />
        ) : (
          <ErrorState
            title="Reconciliation data unavailable"
            message={errorMessage(activeError, "The authoritative reconciliation request failed.")}
            onRetry={refetchAll}
            testId="reconciliation-error-state"
          />
        )
      ) : null}

      {summaryQuery.isLoading ? <LoadingState cards={4} /> : null}

      {state.view === "overview" ? (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4" data-testid="reconciliation-kpi-grid">
            <div data-testid="reconciliation-kpi-expected-payout">
              <KpiCard
                label="Expected payout"
                value={summary ? formatPaise(summary.kpis.expected_payout_paise, { compact: true }) : "—"}
                caption={`${summary?.kpis.eligible_records ?? 0} eligible records`}
                icon={GitCompare}
                accent="blue"
                loading={summaryQuery.isLoading}
              />
            </div>
            <div data-testid="reconciliation-kpi-actual-payout">
              <KpiCard
                label="Actual payout"
                value={summary ? formatPaise(summary.kpis.actual_payout_paise, { compact: true }) : "—"}
                caption={`${summary?.kpis.pending_settlement_value_paise ? formatPaise(summary.kpis.pending_settlement_value_paise, { compact: true }) : "₹0"} pending settlement`}
                icon={Download}
                accent="indigo"
                loading={summaryQuery.isLoading}
              />
            </div>
            <div data-testid="reconciliation-kpi-unreconciled-difference">
              <KpiCard
                label="Unreconciled difference"
                value={summary ? formatPaise(summary.kpis.unreconciled_difference_paise, { compact: true, signed: true }) : "—"}
                caption={`${summary?.kpis.confirmed_settlement_shortfalls ?? 0} shortfalls · ${summary?.kpis.confirmed_excess_payouts ?? 0} excess`}
                icon={ArrowDownRight}
                accent={summary && summary.kpis.unreconciled_difference_paise < 0 ? "danger" : "amber"}
                loading={summaryQuery.isLoading}
              />
            </div>
            <div data-testid="reconciliation-kpi-match-rate">
              <KpiCard
                label="Match rate"
                value={summary && summary.kpis.match_rate_bps !== null ? formatBps(summary.kpis.match_rate_bps) : "—"}
                caption={`${summary?.kpis.matched_records ?? 0} matched · ${summary?.kpis.requires_review_records ?? 0} review`}
                icon={Gauge}
                accent="emerald"
                loading={summaryQuery.isLoading}
              />
            </div>
          </div>

          {summary ? (
            <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
              <Badge variant={summary.engine_status === "operational" ? "success" : "danger"}>
                Engine {summary.engine_status}
              </Badge>
              <MatchRateBadge bps={summary.kpis.match_rate_bps} />
              <span>Calculation {summary.calculation_version}</span>
              <span>Last success {formatDateTimeIST(summary.last_successful_reconciliation_at)}</span>
              <span>Exposure {formatPaise(summary.kpis.absolute_discrepancy_exposure_paise, { compact: true })}</span>
            </div>
          ) : null}

          <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
            <ExpectedVsActualChart trends={trends} />
            <MatchRateChart trends={trends} />
          </div>
          <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
            <PayoutWaterfall summary={summary} />
            <PayoutExplanation explanation={explanation} />
          </div>
          <DiscrepancyFilters state={state} onStateChange={onStateChange} />
          <DiscrepancyTable
            data={discrepanciesQuery.data}
            state={state}
            isLoading={discrepanciesQuery.isLoading}
            onStateChange={onStateChange}
            onRefresh={() => void discrepanciesQuery.refetch()}
          />
          <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
            <ReconciliationAiPanel findings={workspaceFindings} questions={workspaceQuestions} />
            <Card>
              <CardHeader>
                <CardTitle>Review queue</CardTitle>
                <CardDescription>Accountant review is recorded on the authoritative reconciliation result.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-2">
                <div className="flex items-center justify-between rounded-card border border-border px-3 py-2 text-sm">
                  <span className="text-muted-foreground">Requires review</span>
                  <span className="financial-number font-medium">{summary?.kpis.requires_review_records ?? 0}</span>
                </div>
                <div className="flex items-center justify-between rounded-card border border-border px-3 py-2 text-sm">
                  <span className="text-muted-foreground">Missing evidence</span>
                  <span className="financial-number font-medium">{summary?.kpis.missing_evidence_records ?? 0}</span>
                </div>
                <div className="flex items-center justify-between rounded-card border border-border px-3 py-2 text-sm">
                  <span className="text-muted-foreground">Unmatched records</span>
                  <span className="financial-number font-medium">{summary?.kpis.unmatched_records ?? 0}</span>
                </div>
                <Button variant="secondary" size="sm" onClick={() => onStateChange({ view: "discrepancies" })}>
                  Open discrepancy explorer
                </Button>
              </CardContent>
            </Card>
          </div>
        </>
      ) : null}

      {state.view === "discrepancies" ? (
        <>
          <DiscrepancyFilters state={state} onStateChange={onStateChange} />
          <DiscrepancyTable
            data={discrepanciesQuery.data}
            state={state}
            isLoading={discrepanciesQuery.isLoading}
            onStateChange={onStateChange}
            onRefresh={() => void discrepanciesQuery.refetch()}
          />
        </>
      ) : null}

      {state.view === "payout-analysis" ? (
        <>
          <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
            <PayoutWaterfall summary={summary} />
            <ExpectedVsActualChart trends={trends} />
          </div>
          <PayoutExplanation explanation={explanation} />
          <MatchRateChart trends={trends} />
          <ReconciliationAiPanel findings={workspaceFindings} questions={workspaceQuestions} />
        </>
      ) : null}

      {activeSourceQuery ? (
        <SourceRecordsTable
          title={VIEW_LABELS[state.view]}
          description={`Authoritative ${VIEW_LABELS[state.view].toLowerCase()} records used by the reconciliation engine.`}
          rows={activeSourceQuery.data?.items ?? []}
          total={activeSourceQuery.data?.total ?? 0}
          page={state.page}
          pageSize={state.pageSize}
          isLoading={activeSourceQuery.isLoading}
          onPageChange={(page) => onStateChange({ page })}
          search={state.search}
          onSearchChange={(search) => onStateChange({ search, page: 1 })}
          onRefresh={() => void activeSourceQuery.refetch()}
        />
      ) : null}

      {state.view === "history" ? (
        <>
          <ExecutionDetail execution={selectedExecution} />
          <ExecutionHistory
            executions={executionsQuery.data?.items ?? []}
            selectedId={selectedExecution?.id ?? ""}
            onSelect={setSelectedExecutionId}
            isLoading={executionsQuery.isLoading}
          />
        </>
      ) : null}

      {state.view === "evidence" ? (
        <>
          {discrepancyItems.length === 0 ? (
            <div data-testid="reconciliation-empty-state">
              <EmptyState title="No evidence results" description="Run reconciliation or widen filters to produce evidence-backed results." />
            </div>
          ) : (
            <>
              <Card>
                <CardHeader className="flex flex-row items-start justify-between gap-3">
                  <div>
                    <CardTitle>Select reconciliation result</CardTitle>
                    <CardDescription>Evidence is only shown for authoritative reconciliation results.</CardDescription>
                  </div>
                  <NativeSelect
                    aria-label="Select reconciliation result"
                    value={selectedResultId}
                    onChange={(event) => onStateChange({ resultId: event.target.value })}
                  >
                    {discrepancyItems.map((item) => (
                      <option key={item.id} value={item.id}>
                        {item.reconciliation_reference} · {humanize(item.discrepancy_category)}
                      </option>
                    ))}
                  </NativeSelect>
                </CardHeader>
                {resultQuery.data ? (
                  <CardContent className="flex flex-wrap items-center gap-2">
                    <StatusBadge status={resultQuery.data.reconciliation_status} />
                    <Badge variant="neutral">{humanize(resultQuery.data.discrepancy_category)}</Badge>
                    <ReconciliationDifference value={resultQuery.data.signed_difference_paise} />
                    <EvaluationTime value={resultQuery.data.evaluated_at} />
                    <Link
                      href={`/reconciliation/${encodeURIComponent(resultQuery.data.id)}`}
                      className="ml-auto text-xs font-medium text-primary hover:underline"
                    >
                      Open full detail →
                    </Link>
                  </CardContent>
                ) : null}
              </Card>
              <FinancialEvidenceGraph relationships={relationshipsQuery.data} />
              <CalculationTrace calculation={calculationQuery.data?.calculation} />
              <ReconciliationAiPanel
                findings={(assistantQuery.data?.deterministic_findings ?? []).map((finding) => ({
                  label: finding.label,
                  value: finding.value,
                  evidence_ids: finding.evidence_ids,
                }))}
                questions={assistantQuery.data?.suggested_questions ?? workspaceQuestions}
                evidenceState={assistantQuery.data?.evidence_state}
              />
              {canReview && resultQuery.data ? (
                <Card data-testid="reconciliation-review">
                  <CardHeader>
                    <CardTitle>Review decision</CardTitle>
                    <CardDescription>Review actions require the reconciliation:review permission.</CardDescription>
                  </CardHeader>
                  <CardContent className="flex flex-wrap items-end gap-3">
                    <NativeSelect
                      aria-label="Review status"
                      id="workspace-review-status"
                      defaultValue="in_review"
                    >
                      <option value="in_review">In review</option>
                      <option value="accepted">Accepted</option>
                      <option value="rejected">Rejected</option>
                      <option value="resolved">Resolved</option>
                    </NativeSelect>
                    <Button
                      size="sm"
                      disabled={reviewMutation.isPending}
                      onClick={() => {
                        const select = document.getElementById("workspace-review-status") as HTMLSelectElement | null;
                        reviewMutation.mutate({
                          resultId: resultQuery.data!.id,
                          status: select?.value ?? "in_review",
                          note: "Reviewed from reconciliation workspace.",
                        });
                      }}
                    >
                      Record review
                    </Button>
                  </CardContent>
                </Card>
              ) : null}
            </>
          )}
        </>
      ) : null}

      {state.view !== "history" && latestExecution ? <ExecutionDetail execution={latestExecution} /> : null}
      </div>

      <div className="flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
        <Badge variant="neutral">Asia/Kolkata display</Badge>
        <Badge variant="neutral">Integer paise storage</Badge>
        <Badge variant="ai">Committed-outbox SSE invalidation</Badge>
        <span>Result: {selectedResultId || "none"} · suffix: {suffix || "default range"}</span>
      </div>
    </div>
  );
}
