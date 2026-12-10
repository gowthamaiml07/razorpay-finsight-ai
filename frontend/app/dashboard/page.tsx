"use client";

import { Suspense, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowDownLeft,
  CircleDollarSign,
  ReceiptText,
  ShieldCheck,
  ShoppingBag,
  Wallet,
  type LucideIcon,
} from "lucide-react";
import { useFallbackPolling } from "@/components/events/event-stream-provider";
import { AssistantPanel } from "@/components/assistant/assistant-panel";
import { BackendConnectionCard } from "@/components/dashboard/backend-connection-card";
import { DashboardDateRangeControl, type DashboardDateRangeChange } from "@/components/dashboard/dashboard-date-range-control";
import { DeductionsCard } from "@/components/dashboard/deductions-card";
import { FinancialHealthCard } from "@/components/dashboard/financial-health-card";
import { InsightsCard } from "@/components/dashboard/insights-card";
import { LiveActivityFeed } from "@/components/dashboard/live-activity-feed";
import { PaymentMethodBreakdown } from "@/components/dashboard/payment-method-breakdown";
import { RecentTransactionsCard } from "@/components/dashboard/recent-transactions-card";
import { SettlementBreakdownChart } from "@/components/dashboard/settlement-breakdown-chart";
import { TrendChartCard } from "@/components/dashboard/trend-chart-card";
import { UpcomingSettlementsCard } from "@/components/dashboard/upcoming-settlements-card";
import { DemoNotice } from "@/components/shared/demo-notice";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { KpiCard } from "@/components/shared/kpi-card";
import { LoadingState } from "@/components/shared/loading-state";
import { PageHeader } from "@/components/shared/page-header";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  ApiError,
  type DashboardGranularity,
  type DashboardOverviewParams,
  type ListParams,
  type MetricComparison,
  type SimulationStateStatus,
} from "@/lib/api/client";
import { financialQueries, isSimulationActive, simulationQueries } from "@/lib/api/queries";
import {
  DASHBOARD_DEFAULT_GRANULARITY,
  DASHBOARD_DEFAULT_INSIGHT_CATEGORY,
  parseDashboardGranularity,
  parseInsightCategory,
  parseDashboardRange,
  parseDashboardSeries,
  type DashboardSeriesKey,
} from "@/lib/data/dashboard";
import { formatBps, formatDateTimeIST, formatPaise } from "@/lib/format";
import { cn } from "@/lib/utils";

const LATEST_TRANSACTION_PARAMS: ListParams = { pageSize: 1, sortBy: "created_at", sortOrder: "desc" };

const KPI_DEFINITIONS: {
  key: string;
  label: string;
  icon: LucideIcon;
  accent: "blue" | "indigo" | "emerald" | "amber" | "red" | "neutral";
}[] = [
  { key: "gross_sales", label: "Total sales", icon: CircleDollarSign, accent: "blue" },
  { key: "net_payout", label: "Net payout", icon: Wallet, accent: "emerald" },
  { key: "fees", label: "Processing fees", icon: ReceiptText, accent: "amber" },
  { key: "refunds", label: "Refunds", icon: ArrowDownLeft, accent: "red" },
  { key: "settlement_success_rate", label: "Settlement success rate", icon: ShieldCheck, accent: "indigo" },
  { key: "average_order_value", label: "Average order value", icon: ShoppingBag, accent: "neutral" },
];

function simulationLabel(status?: SimulationStateStatus): string {
  if (!status) return "Inactive";
  if (isSimulationActive(status)) return "Active";
  if (status === "paused") return "Paused";
  return "Inactive";
}

function describeError(error: Error | null): string {
  if (!error) return "Financial data could not be loaded.";
  if (error instanceof ApiError) return error.message;
  return error.message;
}

function metricDisplay(metric: MetricComparison | undefined): { value: string; valueTitle: string; changeValue: number | null } {
  if (!metric) return { value: "—", valueTitle: "—", changeValue: null };
  const changeValue = metric.change_bps / 100;
  if (metric.unit === "bps") {
    return { value: formatBps(metric.value), valueTitle: formatBps(metric.value), changeValue };
  }
  if (metric.unit === "count") {
    return { value: String(metric.value), valueTitle: String(metric.value), changeValue };
  }
  return {
    value: formatPaise(metric.value, { compact: true }),
    valueTitle: formatPaise(metric.value),
    changeValue,
  };
}

function DashboardFallback() {
  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Financial overview"
        title="Dashboard"
        description="Loading PostgreSQL-backed merchant finance data."
        badge={<DemoNotice />}
      />
      <LoadingState cards={6} />
    </div>
  );
}

function DashboardWorkspace() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  const range = parseDashboardRange(searchParams.get("range"));
  const startDate = searchParams.get("start_date") ?? "";
  const endDate = searchParams.get("end_date") ?? "";
  const granularity = parseDashboardGranularity(searchParams.get("granularity"));
  const series = parseDashboardSeries(searchParams.get("series"));
  const insightCategory = parseInsightCategory(searchParams.get("insight_category"));

  const [assistantCollapsed, setAssistantCollapsed] = useState(false);

  const fallbackPolling = useFallbackPolling();
  const fallbackInterval = fallbackPolling ? 15_000 : false;

  const customDatesReady = range !== "custom" || Boolean(startDate && endDate);
  const overviewParams: DashboardOverviewParams = {
    range,
    granularity,
    limit: 8,
    ...(range === "custom" && startDate && endDate ? { startDate, endDate } : {}),
  };

  const overviewQuery = useQuery({
    ...financialQueries.dashboardOverview(overviewParams),
    enabled: customDatesReady,
    refetchInterval: customDatesReady ? fallbackInterval : false,
  });
  const simulationQuery = useQuery(simulationQueries.status());
  const simulationActive = isSimulationActive(simulationQuery.data?.status);
  const metricsQuery = useQuery({
    ...financialQueries.metrics("30d"),
    enabled: simulationActive,
    refetchInterval: fallbackInterval,
  });
  const latestTransactionsQuery = useQuery({
    ...financialQueries.transactions(LATEST_TRANSACTION_PARAMS),
    enabled: simulationActive,
    refetchInterval: fallbackInterval,
  });

  const overview = overviewQuery.data;
  const simulationVariant = simulationActive ? "success" : simulationQuery.data?.status === "paused" ? "warning" : "neutral";
  const liveError = metricsQuery.error ?? latestTransactionsQuery.error;
  const refetching = overviewQuery.isFetching && overviewQuery.isSuccess;
  const refreshError = overviewQuery.isError ? (overviewQuery.error as Error | null) : null;

  const updateUrl = (patch: Record<string, string | null>) => {
    const next = new URLSearchParams(searchParams.toString());
    for (const [key, value] of Object.entries(patch)) {
      if (value === null || value === "") next.delete(key);
      else next.set(key, value);
    }
    const query = next.toString();
    router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
  };

  const handleDateRangeChange = (next: DashboardDateRangeChange) => {
    updateUrl({
      range: next.range,
      start_date: next.startDate ?? null,
      end_date: next.endDate ?? null,
    });
  };

  const handleGranularityChange = (value: DashboardGranularity) => {
    updateUrl({ granularity: value === DASHBOARD_DEFAULT_GRANULARITY ? null : value });
  };

  const handleSeriesToggle = (value: DashboardSeriesKey) => {
    const next = series.includes(value) ? series.filter((item) => item !== value) : [...series, value];
    updateUrl({ series: next.length === 0 ? "none" : next.join(",") });
  };

  const handleInsightCategoryChange = (value: string) => {
    updateUrl({ insight_category: value === DASHBOARD_DEFAULT_INSIGHT_CATEGORY ? null : value });
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Financial overview"
        title="Dashboard"
        description="A deterministic merchant finance snapshot derived from seeded PostgreSQL records. All values are simulated, not live merchant data."
        badge={<DemoNotice />}
        actions={
          <>
            <Badge
              variant={simulationVariant}
              title={
                simulationQuery.data?.last_event_at
                  ? `Last simulated event ${formatDateTimeIST(simulationQuery.data.last_event_at, true)} IST`
                  : undefined
              }
            >
              <span className={cn("h-1.5 w-1.5 rounded-full bg-current", simulationActive && "animate-pulse")} />
              Simulation {simulationLabel(simulationQuery.data?.status)}
              {simulationQuery.data?.speed ? ` · ${simulationQuery.data.speed}x` : ""}
            </Badge>
            {simulationActive ? (
              <Badge
                variant={liveError ? "danger" : "ai"}
                title={liveError ? (liveError instanceof Error ? liveError.message : "Live refresh failed.") : undefined}
              >
                {liveError
                  ? "Live refresh unavailable"
                  : `${simulationQuery.data?.total_events_generated ?? 0} events · ${latestTransactionsQuery.data?.total ?? 0} txns`}
              </Badge>
            ) : null}
            <Badge variant="neutral">Updated {overview ? formatDateTimeIST(overview.generated_at) : "—"} IST</Badge>
            <DashboardDateRangeControl
              key={`${range}:${startDate}:${endDate}`}
              range={range}
              startDate={startDate}
              endDate={endDate}
              onChange={handleDateRangeChange}
            />
          </>
        }
      />

      <div
        className={cn(
          "grid min-w-0 gap-4",
          assistantCollapsed ? "xl:grid-cols-[minmax(0,1fr)_64px]" : "xl:grid-cols-[minmax(0,1fr)_360px]",
        )}
      >
        <div className="min-w-0 space-y-4">
          {refreshError && overview ? (
            <ErrorState
              title="Overview refresh failed"
              message={describeError(refreshError)}
              onRetry={() => void overviewQuery.refetch()}
            />
          ) : null}

          {!overview ? (
            !customDatesReady ? (
              <EmptyState
                title="Choose a custom range"
                description="Select a start and end date, then apply the range to load authoritative financial data."
              />
            ) : overviewQuery.isLoading ? (
              <LoadingState cards={6} />
            ) : (
              <ErrorState
                title="Financial data unavailable"
                message={describeError((overviewQuery.error as Error | null) ?? null)}
                onRetry={() => void overviewQuery.refetch()}
              />
            )
          ) : (
            <>
              <section aria-label="Key performance indicators" className="grid min-w-0 grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
                {KPI_DEFINITIONS.map((definition) => {
                  const metric = overview.kpis[definition.key];
                  const display = metricDisplay(metric);
                  return (
                    <KpiCard
                      key={definition.key}
                      label={definition.label}
                      value={display.value}
                      valueTitle={display.valueTitle}
                      changeValue={display.changeValue}
                      caption={metric?.caption ?? "Awaiting overview data"}
                      icon={definition.icon}
                      accent={definition.accent}
                      loading={refetching}
                    />
                  );
                })}
              </section>

              <TrendChartCard
                trend={overview.trend}
                selectedRange={overview.selected_range}
                granularity={granularity}
                series={series}
                loading={refetching}
                onGranularityChange={handleGranularityChange}
                onSeriesToggle={handleSeriesToggle}
              />

              <div className="grid min-w-0 grid-cols-1 gap-4 2xl:grid-cols-2">
                <Card className="min-w-0">
                  <CardHeader>
                    <CardTitle>Payment method distribution</CardTitle>
                    <CardDescription className="mt-1">Share of gross sales in the selected range</CardDescription>
                  </CardHeader>
                  <CardContent className="min-w-0">
                    <PaymentMethodBreakdown data={overview.payment_methods} />
                  </CardContent>
                </Card>
                <Card className="min-w-0">
                  <CardHeader>
                    <CardTitle>Settlement breakdown</CardTitle>
                    <CardDescription className="mt-1">Expected payout by settlement state</CardDescription>
                  </CardHeader>
                  <CardContent className="min-w-0">
                    <SettlementBreakdownChart data={overview.settlement_breakdown} />
                  </CardContent>
                </Card>
              </div>

              <div className="grid min-w-0 grid-cols-1 gap-4 2xl:grid-cols-2">
                <DeductionsCard deductions={overview.deductions} />
                <FinancialHealthCard checks={overview.health} />
              </div>

              <LiveActivityFeed />

              <div className="grid min-w-0 grid-cols-1 gap-4 2xl:grid-cols-[minmax(0,1.3fr)_minmax(320px,0.7fr)]">
                <RecentTransactionsCard transactions={overview.recent_transactions} loading={refetching} />
                <UpcomingSettlementsCard settlements={overview.upcoming_settlements} />
              </div>

              <div className="grid min-w-0 grid-cols-1 gap-4 2xl:grid-cols-2">
                <InsightsCard
                  insights={overview.insights}
                  category={insightCategory}
                  onCategoryChange={handleInsightCategoryChange}
                />
                <BackendConnectionCard />
              </div>
            </>
          )}
        </div>

        <div className="min-h-[640px] min-w-0 xl:sticky xl:top-0 xl:h-[calc(100dvh-120px)]">
          <AssistantPanel collapsed={assistantCollapsed} onToggle={() => setAssistantCollapsed((value) => !value)} />
        </div>
      </div>
    </div>
  );
}

export default function DashboardPage() {
  return (
    <Suspense fallback={<DashboardFallback />}>
      <DashboardWorkspace />
    </Suspense>
  );
}
