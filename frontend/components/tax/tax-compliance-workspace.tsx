"use client";

import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Download, RefreshCw, Wifi, WifiOff } from "lucide-react";
import { useConnectionStatus, useFallbackPolling } from "@/components/events/event-stream-provider";
import { DemoNotice } from "@/components/shared/demo-notice";
import { ErrorState } from "@/components/shared/error-state";
import { LoadingState } from "@/components/shared/loading-state";
import { PageHeader } from "@/components/shared/page-header";
import { TaxAiPanel } from "@/components/tax/tax-ai-panel";
import {
  TaxCreditAdjustmentsPanel,
  TaxRefundAdjustmentsPanel,
  TaxSettlementDeductionsPanel,
} from "@/components/tax/tax-adjustment-panels";
import { TaxAnalytics } from "@/components/tax/tax-analytics";
import { TaxCompliancePanels } from "@/components/tax/tax-compliance-panels";
import { TaxEvidencePanel } from "@/components/tax/tax-evidence-panel";
import { TaxExplorer } from "@/components/tax/tax-explorer-table";
import { TaxFilterBar } from "@/components/tax/tax-filter-bar";
import { TaxGstComponentsPanel, TaxGstRatesPanel } from "@/components/tax/tax-gst-breakdown-panels";
import { TaxInvoiceGstPanel } from "@/components/tax/tax-invoice-gst-panel";
import { TaxKpiGrid } from "@/components/tax/tax-kpi-grid";
import { TaxProcessingFeesPanel } from "@/components/tax/tax-processing-fees-panel";
import { TaxReportsPanel } from "@/components/tax/tax-reports-panel";
import {
  TaxDataQualityPanel,
  TaxInsightsPanel,
  TaxReconciliationV2Panel,
} from "@/components/tax/tax-reconciliation-v2-panel";
import { TaxReviewWorkspace } from "@/components/tax/tax-review-workspace";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { taxExportUrl, TAX_COMPLIANCE_VIEWS, type TaxComplianceView } from "@/lib/api/tax";
import { taxQueries } from "@/lib/api/queries";
import {
  DEFAULT_TAX_STATE,
  parseTaxUrlState,
  resolveDefaultFinancialYear,
  serializeTaxState,
  taxApiParams,
  taxBucketFilter,
  taxComplianceApiParams,
  taxComplianceParamsWithDefaultFiscal,
  validateTaxFilters,
  type TaxUrlState,
} from "@/lib/data/tax";
import { useActiveMerchant } from "@/components/auth/auth-provider";
import { eventStreamManager } from "@/lib/events/event-manager";
import { formatDateTimeIST } from "@/lib/format";
import { useBackendStatus } from "@/lib/hooks/use-backend-status";
import { cn } from "@/lib/utils";

const VIEW_LABELS: Record<TaxComplianceView, string> = {
  overview: "Overview",
  "processing-fees": "Processing fees",
  "invoice-gst": "Invoice GST",
  adjustments: "Adjustments",
  reconciliation: "Reconciliation",
  compliance: "Compliance",
  reports: "Reports",
  evidence: "Evidence",
};

function TaxFallback() {
  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Tax & compliance"
        title="Tax & Compliance Intelligence"
        description="Loading authoritative tax intelligence from PostgreSQL."
        badge={<DemoNotice />}
      />
      <LoadingState cards={4} />
    </div>
  );
}

export function TaxComplianceWorkspace() {
  const activeMerchant = useActiveMerchant();
  const searchParams = useSearchParams();
  const pathname = usePathname();
  const searchKey = searchParams.toString();
  const routeView = useMemo<TaxComplianceView>(() => {
    const match = TAX_COMPLIANCE_VIEWS.find((view) => pathname === `/tax/${view}`);
    return match ?? "overview";
  }, [pathname]);
  const state = useMemo<TaxUrlState>(
    () => ({ ...parseTaxUrlState(new URLSearchParams(searchKey)), view: routeView }),
    [searchKey, routeView],
  );
  const validationError = validateTaxFilters(state);
  const ready = validationError === null;
  const apiParams = useMemo(() => taxApiParams(state), [state]);
  const fallbackPolling = useFallbackPolling();
  const stream = useConnectionStatus();
  const backend = useBackendStatus();
  const refetchInterval = fallbackPolling ? 15_000 : false;
  const [lastTaxEvent, setLastTaxEvent] = useState<string | null>(null);

  const financialYearsQuery = useQuery({ ...taxQueries.financialYears({}), retry: 1 });
  const defaultFinancialYear = useMemo(() => {
    if (state.financialYear || state.period || state.range !== DEFAULT_TAX_STATE.range) return "";
    return resolveDefaultFinancialYear(financialYearsQuery.data);
  }, [state.financialYear, state.period, state.range, financialYearsQuery.data]);
  const complianceParams = useMemo(
    () => taxComplianceParamsWithDefaultFiscal(taxComplianceApiParams(state), defaultFinancialYear),
    [state, defaultFinancialYear],
  );
  const queryEnabled = (views: TaxComplianceView[]) => ready && views.includes(state.view);

  const summaryQuery = useQuery({ ...taxQueries.summary(apiParams), enabled: queryEnabled(["overview"]), refetchInterval });
  const trendsQuery = useQuery({ ...taxQueries.trends(apiParams), enabled: queryEnabled(["overview"]), refetchInterval });
  const breakdownQuery = useQuery({ ...taxQueries.breakdown(apiParams), enabled: queryEnabled(["overview"]), refetchInterval });
  const periodsQuery = useQuery({ ...taxQueries.periods(apiParams), enabled: queryEnabled(["overview"]), refetchInterval });
  const anomaliesQuery = useQuery({ ...taxQueries.anomalies(apiParams), enabled: queryEnabled(["overview"]), refetchInterval });
  const reconciliationQuery = useQuery({ ...taxQueries.reconciliation(apiParams), enabled: queryEnabled(["overview"]), refetchInterval });
  const checklistQuery = useQuery({ ...taxQueries.filingChecklist(apiParams), enabled: queryEnabled(["overview"]), refetchInterval });
  const explorerQuery = useQuery({ ...taxQueries.explorer(apiParams), enabled: queryEnabled(["overview"]), refetchInterval });
  const processingFeesQuery = useQuery({ ...taxQueries.processingFees(complianceParams), enabled: queryEnabled(["overview", "processing-fees", "reports"]), refetchInterval });
  const invoiceGstQuery = useQuery({ ...taxQueries.invoiceGst(complianceParams), enabled: queryEnabled(["overview", "invoice-gst", "reports"]), refetchInterval });
  const gstComponentsQuery = useQuery({ ...taxQueries.gstComponents(complianceParams), enabled: queryEnabled(["invoice-gst"]), refetchInterval });
  const gstRatesQuery = useQuery({ ...taxQueries.gstRates(complianceParams), enabled: queryEnabled(["processing-fees", "invoice-gst"]), refetchInterval });
  const settlementDeductionsQuery = useQuery({ ...taxQueries.settlementDeductions(complianceParams), enabled: queryEnabled(["adjustments"]), refetchInterval });
  const refundAdjustmentsQuery = useQuery({ ...taxQueries.refundAdjustments(complianceParams), enabled: queryEnabled(["adjustments"]), refetchInterval });
  const creditAdjustmentsQuery = useQuery({ ...taxQueries.creditAdjustments(complianceParams), enabled: queryEnabled(["adjustments"]), refetchInterval });
  const reconciliationV2Query = useQuery({ ...taxQueries.reconciliationV2(complianceParams), enabled: queryEnabled(["reconciliation"]), refetchInterval });
  const dataQualityQuery = useQuery({ ...taxQueries.dataQuality(complianceParams), enabled: queryEnabled(["overview", "reconciliation", "compliance"]), refetchInterval });
  const insightsQuery = useQuery({ ...taxQueries.insights(complianceParams), enabled: queryEnabled(["overview", "reconciliation", "compliance", "reports", "evidence"]), refetchInterval });
  const evidenceFeedQuery = useQuery({ ...taxQueries.evidenceFeed(complianceParams), enabled: queryEnabled(["evidence"]), refetchInterval });
  const reviewNoteQuery = useQuery({
    ...taxQueries.reviewNote(complianceParams.financialYear ?? "", state.period),
    enabled: queryEnabled(["compliance"]) && Boolean(complianceParams.financialYear),
    refetchInterval,
  });
  const reviewRemindersQuery = useQuery({
    ...taxQueries.reviewReminders(complianceParams.financialYear ?? ""),
    enabled: queryEnabled(["compliance"]),
    refetchInterval,
  });

  useEffect(() => {
    return eventStreamManager.subscribeEvents((event) => {
      if (event.type !== "financial") return;
      const type = event.event_type;
      if (
        type.startsWith("payment.") ||
        type.startsWith("refund.") ||
        type.startsWith("settlement.") ||
        type.startsWith("invoice.") ||
        type.startsWith("adjustment.") ||
        type.startsWith("anomaly.") ||
        type.startsWith("alert.")
      ) {
        setLastTaxEvent(type);
      }
    });
  }, []);

  const writeState = useCallback((next: TaxUrlState) => {
    const query = serializeTaxState(next).toString();
    const url = query ? `${window.location.pathname}?${query}` : window.location.pathname;
    window.history.replaceState(null, "", url);
  }, []);

  const patchState = useCallback(
    (patch: Partial<TaxUrlState>) => {
      const current: TaxUrlState = {
        ...parseTaxUrlState(new URLSearchParams(window.location.search)),
        view: routeView,
      };
      writeState({ ...current, ...patch });
    },
    [routeView, writeState],
  );

  const allQueries = [
    summaryQuery,
    trendsQuery,
    breakdownQuery,
    periodsQuery,
    anomaliesQuery,
    reconciliationQuery,
    checklistQuery,
    explorerQuery,
    financialYearsQuery,
    processingFeesQuery,
    invoiceGstQuery,
    gstComponentsQuery,
    gstRatesQuery,
    settlementDeductionsQuery,
    refundAdjustmentsQuery,
    creditAdjustmentsQuery,
    reconciliationV2Query,
    dataQualityQuery,
    insightsQuery,
    evidenceFeedQuery,
    reviewNoteQuery,
    reviewRemindersQuery,
  ];

  const visibleQueries = [
    financialYearsQuery,
    insightsQuery,
    ...(state.view === "overview"
      ? [
          summaryQuery,
          trendsQuery,
          breakdownQuery,
          periodsQuery,
          anomaliesQuery,
          reconciliationQuery,
          checklistQuery,
          explorerQuery,
          processingFeesQuery,
          invoiceGstQuery,
          dataQualityQuery,
        ]
      : []),
    ...(state.view === "processing-fees" ? [processingFeesQuery, gstRatesQuery] : []),
    ...(state.view === "invoice-gst" ? [invoiceGstQuery, gstComponentsQuery, gstRatesQuery] : []),
    ...(state.view === "adjustments" ? [settlementDeductionsQuery, refundAdjustmentsQuery, creditAdjustmentsQuery] : []),
    ...(state.view === "reconciliation" ? [reconciliationV2Query, dataQualityQuery] : []),
    ...(state.view === "compliance" ? [reviewNoteQuery, reviewRemindersQuery, dataQualityQuery] : []),
    ...(state.view === "reports" ? [processingFeesQuery, invoiceGstQuery] : []),
    ...(state.view === "evidence" ? [evidenceFeedQuery] : []),
  ];

  const refetchAll = () => {
    void Promise.all(allQueries.map((query) => query.refetch()));
  };

  const queryError = allQueries.find((query) => query.isError)?.error ?? null;
  const loading = visibleQueries.some((query) => query.isLoading);
  const streamConnected = stream.state === "CONNECTED";
  const backendOnline = !backend.isError && backend.health?.status === "ok";
  const activeEnvelope =
    state.view === "processing-fees"
      ? processingFeesQuery.data
      : state.view === "invoice-gst"
        ? invoiceGstQuery.data
        : state.view === "adjustments"
          ? settlementDeductionsQuery.data
          : state.view === "reconciliation"
            ? reconciliationV2Query.data
            : state.view === "compliance"
              ? dataQualityQuery.data
              : state.view === "reports"
                ? invoiceGstQuery.data
                : state.view === "evidence"
                  ? evidenceFeedQuery.data
                  : explorerQuery.data;
  const empty =
    !loading &&
    ready &&
    Boolean(activeEnvelope) &&
    Array.isArray((activeEnvelope as { items?: unknown[] } | undefined)?.items) &&
    (activeEnvelope as { items: unknown[] }).items.length === 0;
  const cohort = processingFeesQuery.data?.cohort ?? financialYearsQuery.data?.cohort;
  const viewTabs = (
    <nav className="flex flex-wrap gap-2" aria-label="Tax workspace views" data-testid="tax-view-tabs">
      {TAX_COMPLIANCE_VIEWS.map((view) => {
        const href = `/tax/${view}${searchKey ? `?${searchKey}` : ""}`;
        return (
          <Link
            key={view}
            href={href}
            data-testid={`tax-view-${view}`}
            aria-current={state.view === view ? "page" : undefined}
            className={cn(
              "rounded-control border px-3 py-1.5 text-xs font-medium transition-colors",
              state.view === view
                ? "border-primary/30 bg-primary-soft text-primary"
                : "border-border bg-card text-muted-foreground hover:text-foreground",
            )}
          >
            {VIEW_LABELS[view]}
          </Link>
        );
      })}
    </nav>
  );

  return (
    <div className="space-y-6" data-testid="tax-page">
      <PageHeader
        eyebrow="Tax & compliance"
        title="Tax & Compliance Intelligence"
        description={`Authoritative GST intelligence and filing evidence for ${activeMerchant.name}. Filters, sorting and pagination are persisted in the URL.`}
        badge={<DemoNotice />}
        actions={
          <>
            {lastTaxEvent ? (
              <span
                className="inline-flex items-center gap-1.5 rounded-control border border-primary/20 bg-primary-soft text-xs font-medium text-primary"
                data-testid="tax-new-activity"
                title="Event received on the single shared stream; authoritative tax queries were invalidated."
              >
                <Wifi className="h-3.5 w-3.5" />
                New financial activity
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
            <Button variant="secondary" size="sm" onClick={refetchAll} disabled={allQueries.some((query) => query.isFetching)} data-testid="tax-refresh">
              <RefreshCw className={cn("h-3.5 w-3.5", allQueries.some((query) => query.isFetching) && "animate-spin")} />
              Refresh
            </Button>
            <a
              className={buttonVariants({ variant: "secondary", size: "sm" })}
              href={taxExportUrl(apiParams)}
              data-testid="tax-export"
            >
              <Download className="h-3.5 w-3.5" />
              Export CSV
            </a>
          </>
        }
      />

      {viewTabs}

      {!backendOnline ? (
        <ErrorState
          title="Backend unavailable"
          message="Tax intelligence requires the FastAPI service on port 8010."
          onRetry={refetchAll}
        />
      ) : null}

      <TaxFilterBar
        state={state}
        onPatch={patchState}
        onReset={() => writeState({ ...DEFAULT_TAX_STATE, view: state.view })}
        financialYears={financialYearsQuery.data}
      />

      {validationError ? (
        <ErrorState title="Invalid tax filters" message={validationError} onRetry={() => writeState({ ...DEFAULT_TAX_STATE, view: state.view })} />
      ) : null}

      {queryError ? (
        <ErrorState title="Tax data unavailable" message={(queryError as Error).message} onRetry={refetchAll} testId="tax-error" />
      ) : null}

      {loading ? (
        <div data-testid="tax-skeleton">
          <LoadingState cards={6} />
        </div>
      ) : (
        <>
          <div
            className="flex flex-wrap items-center gap-x-4 gap-y-1 rounded-lg border border-border bg-muted/20 px-4 py-3 text-xs text-muted-foreground"
            data-testid="tax-cohort-note"
          >
            <span className="font-medium text-foreground">{cohort?.label ?? "Synthetic tax cohort"}</span>
            <span>Financial year: {complianceParams.financialYear ?? "all"}</span>
            <span>Quarter: {complianceParams.quarter ?? "all"}</span>
            <span>Start inclusive: {cohort?.start ?? "—"}</span>
            <span>End exclusive: {cohort?.end ?? "—"}</span>
            <span>Date basis: {state.dateBasis.replaceAll("_", " ")}</span>
            <span>Asia/Kolkata</span>
            <span>Generated {formatDateTimeIST(cohort ? processingFeesQuery.data?.generated_at : undefined)}</span>
          </div>

          {empty ? (
            <Card data-testid="tax-empty">
              <CardContent className="py-10 text-center text-sm text-muted-foreground">
                No authoritative tax records matched the selected cohort and filters.
              </CardContent>
            </Card>
          ) : null}

          {state.view === "overview" ? (
            <>
              <TaxKpiGrid
                summary={summaryQuery.data}
                invoiceGst={invoiceGstQuery.data}
                processingFees={processingFeesQuery.data}
                dataQuality={dataQualityQuery.data}
                loading={summaryQuery.isLoading}
              />
              <TaxAnalytics
                trend={trendsQuery.data}
                breakdown={breakdownQuery.data}
                periods={periodsQuery.data}
                loading={loading}
                error={queryError}
                onRetry={refetchAll}
                granularity={state.granularity}
                onGranularityChange={(granularity) => patchState({ granularity, page: 1 })}
                onTrendClick={(start) => patchState(taxBucketFilter(start, state.granularity, state))}
                onReferenceTypeClick={(referenceType) => patchState({ referenceType, page: 1 })}
              />
              <TaxCompliancePanels
                reconciliation={reconciliationQuery.data}
                checklist={checklistQuery.data}
                anomalies={anomaliesQuery.data}
              />
              <TaxExplorer
                state={state}
                page={explorerQuery.data}
                loading={explorerQuery.isLoading}
                error={explorerQuery.error ?? null}
                validationError={validationError}
                onPatch={patchState}
                onRetry={() => void explorerQuery.refetch()}
              />
              <TaxInsightsPanel data={insightsQuery.data} />
            </>
          ) : null}

          {state.view === "processing-fees" ? (
            <>
              <TaxProcessingFeesPanel data={processingFeesQuery.data} />
              <TaxGstRatesPanel data={gstRatesQuery.data} />
            </>
          ) : null}

          {state.view === "invoice-gst" ? (
            <>
              <TaxInvoiceGstPanel data={invoiceGstQuery.data} />
              <TaxGstComponentsPanel data={gstComponentsQuery.data} />
              <TaxGstRatesPanel data={gstRatesQuery.data} />
            </>
          ) : null}

          {state.view === "adjustments" ? (
            <>
              <TaxSettlementDeductionsPanel data={settlementDeductionsQuery.data} />
              <TaxRefundAdjustmentsPanel data={refundAdjustmentsQuery.data} />
              <TaxCreditAdjustmentsPanel data={creditAdjustmentsQuery.data} />
            </>
          ) : null}

          {state.view === "reconciliation" ? (
            <>
              <TaxReconciliationV2Panel data={reconciliationV2Query.data} />
              <TaxDataQualityPanel data={dataQualityQuery.data} />
              <TaxInsightsPanel data={insightsQuery.data} />
            </>
          ) : null}

          {state.view === "compliance" ? (
            <>
              <TaxReviewWorkspace
                key={complianceParams.financialYear ?? ""}
                financialYear={complianceParams.financialYear ?? ""}
                note={reviewNoteQuery.data}
                reminders={reviewRemindersQuery.data}
              />
              <TaxDataQualityPanel data={dataQualityQuery.data} />
              <TaxInsightsPanel data={insightsQuery.data} />
            </>
          ) : null}

          {state.view === "reports" ? (
            <TaxReportsPanel params={complianceParams} generatedAt={processingFeesQuery.data?.generated_at} />
          ) : null}

          {state.view === "evidence" ? <TaxEvidencePanel data={evidenceFeedQuery.data} /> : null}

          <TaxAiPanel insights={insightsQuery.data} />

          <p className="text-xs text-muted-foreground" data-testid="tax-freshness">
            {summaryQuery.data?.cohort.label ?? cohort?.label ?? "Synthetic tax cohort"} · {state.dateBasis} · {state.period || "all periods"} · updated{" "}
            {formatDateTimeIST(summaryQuery.data?.generated_at ?? processingFeesQuery.data?.generated_at)} · merchant context server-controlled
          </p>
        </>
      )}
    </div>
  );
}

export default function TaxPage() {
  return (
    <Suspense fallback={<TaxFallback />}>
      <TaxComplianceWorkspace />
    </Suspense>
  );
}
