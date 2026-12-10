"use client";

import { useCallback, useMemo } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, Play, RefreshCw, Settings2, ShieldAlert } from "lucide-react";
import Link from "next/link";
import { toast } from "sonner";
import { AlertNotice, humanize } from "@/components/alerts/alerts-primitives";
import { AlertsKpis, AlertStatusStrip } from "@/components/alerts/alerts-kpis";
import { AlertsAnalytics } from "@/components/alerts/alerts-analytics";
import { AlertExplorer } from "@/components/alerts/alerts-explorer";
import { AnomaliesWorkspace } from "@/components/alerts/anomalies-workspace";
import { RulesWorkspace } from "@/components/alerts/rules-workspace";
import { useFallbackPolling } from "@/components/events/event-stream-provider";
import { DemoNotice } from "@/components/shared/demo-notice";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { StatusBadge } from "@/components/shared/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { ApiError } from "@/lib/api/client";
import {
  alertApiParams,
  alertAmountBoundsValid,
  anomalyApiParams,
  hasAlertFilters,
  resetAlertFilterPatch,
  type AlertUrlState,
  type AlertView,
} from "@/lib/data/alerts";
import { useActiveMerchant } from "@/components/auth/auth-provider";
import { DATE_RANGE_OPTIONS } from "@/lib/data/merchant";
import { alertQueries, invalidateAlertData, runDetectionWithInvalidation } from "@/lib/api/queries";
import { formatDateTimeIST } from "@/lib/format";
import { cn } from "@/lib/utils";

const VIEWS: { value: AlertView; label: string }[] = [
  { value: "overview", label: "Overview" },
  { value: "active", label: "Active alerts" },
  { value: "anomalies", label: "Anomalies" },
  { value: "rules", label: "Rules" },
  { value: "history", label: "History" },
];

type AlertsWorkspaceProps = {
  state: AlertUrlState;
  onStateChange: (patch: Partial<AlertUrlState>) => void;
};

export function AlertsWorkspace({ state, onStateChange }: AlertsWorkspaceProps) {
  const activeMerchant = useActiveMerchant();
  const queryClient = useQueryClient();
  const fallbackPolling = useFallbackPolling();
  const refetchInterval = fallbackPolling ? 15_000 : false;
  const validAmounts = alertAmountBoundsValid(state);
  const activeParams = useMemo(() => alertApiParams(state), [state]);
  const anomalyParams = useMemo(() => anomalyApiParams(state), [state]);

  const summaryQuery = useQuery({ ...alertQueries.summary(), refetchInterval });
  const trendQuery = useQuery({ ...alertQueries.trends(state.granularity), refetchInterval });
  const categoriesQuery = useQuery(alertQueries.categories());
  const severitiesQuery = useQuery(alertQueries.severities());
  const rulesQuery = useQuery(alertQueries.rules());
  const alertsQuery = useQuery({
    ...alertQueries.list(activeParams),
    enabled: validAmounts && (state.view === "overview" || state.view === "active" || state.view === "history"),
    refetchInterval,
  });
  const anomaliesQuery = useQuery({
    ...alertQueries.anomalies(anomalyParams),
    enabled: validAmounts && (state.view === "overview" || state.view === "anomalies"),
    refetchInterval,
  });
  const anomalySummaryQuery = useQuery({ ...alertQueries.anomalySummary(), refetchInterval });
  const modelStatusQuery = useQuery(alertQueries.modelStatus());
  const modelMetricsQuery = useQuery(alertQueries.modelMetrics());

  const detect = useMutation({
    mutationFn: () => runDetectionWithInvalidation(queryClient, { trigger_type: "manual", include_ml: true, limit_records: 5000 }),
    onSuccess: (result) =>
      toast.success("Detection run completed", {
        description: `${result.alerts_created} alerts created · ${result.alerts_updated} updated · ${result.records_evaluated} records evaluated.`,
      }),
    onError: (error) =>
      toast.error("Detection run failed", { description: error instanceof ApiError ? error.message : "The detection API could not be reached." }),
  });

  const refreshAll = useCallback(() => {
    void invalidateAlertData(queryClient);
  }, [queryClient]);

  const update = (patch: Partial<AlertUrlState>) => onStateChange({ ...patch, page: patch.page ?? 1 });
  const selectView = (view: AlertView) => onStateChange({ view, page: 1 });
  const lastDetection = summaryQuery.data?.last_detection;
  const priorityAlerts = alertsQuery.data?.items.slice(0, 6) ?? [];
  const overviewError = [summaryQuery, alertsQuery, anomaliesQuery, anomalySummaryQuery, modelStatusQuery].find((query) => query.isError)?.error;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Financial intelligence"
        title="Alerts and Anomaly Intelligence"
        description="Review authoritative alert evidence, detection rules and anomaly scores generated from synthetic PostgreSQL financial records."
        badge={
          <>
            <DemoNotice />
            <Badge variant="ai">Phase 14</Badge>
          </>
        }
        actions={
          <>
            <Badge variant={modelStatusQuery.data?.trained ? "success" : "warning"}>
              <Activity className="h-3 w-3" />
              Detection engine {modelStatusQuery.data?.trained ? "ready" : "untrained"}
            </Badge>
            <NativeSelect
              aria-label="Select financial period"
              value={state.range}
              onChange={(event) => update({ range: event.target.value as AlertUrlState["range"] })}
            >
              {DATE_RANGE_OPTIONS.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
              <option value="custom">Custom range</option>
            </NativeSelect>
            {state.range === "custom" ? (
              <>
                <Input
                  aria-label="Custom start date"
                  type="date"
                  value={state.startDate}
                  onChange={(event) => update({ startDate: event.target.value })}
                  className="w-36"
                />
                <Input
                  aria-label="Custom end date"
                  type="date"
                  value={state.endDate}
                  onChange={(event) => update({ endDate: event.target.value })}
                  className="w-36"
                />
              </>
            ) : null}
            <Button variant="secondary" size="sm" onClick={refreshAll}>
              <RefreshCw className="h-3.5 w-3.5" />
              Refresh
            </Button>
            <Button variant="secondary" size="sm" onClick={() => selectView("rules")}>
              <Settings2 className="h-3.5 w-3.5" />
              Configure rules
            </Button>
            <Button size="sm" disabled={detect.isPending} onClick={() => detect.mutate()} data-testid="workspace-run-detection">
              <Play className="h-3.5 w-3.5" />
              {detect.isPending ? "Running…" : "Run detection"}
            </Button>
          </>
        }
      />

      <AlertNotice />

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap gap-1" role="group" aria-label="Alert workspace views">
          {VIEWS.map((view) => (
            <Button
              key={view.value}
              type="button"
              size="sm"
              variant={state.view === view.value ? "default" : "ghost"}
              aria-pressed={state.view === view.value}
              onClick={() => selectView(view.value)}
            >
              {view.label}
            </Button>
          ))}
        </div>
        <div className="flex items-center gap-2">
          {hasAlertFilters(state) ? (
            <Button variant="ghost" size="sm" onClick={() => onStateChange(resetAlertFilterPatch())}>Clear filters</Button>
          ) : null}
          <Badge variant="neutral">Merchant {activeMerchant.accountLabel}</Badge>
        </div>
      </div>

      {state.view === "overview" ? (
        <div className="space-y-4">
          {overviewError ? (
            <ErrorState
              title="Alert intelligence unavailable"
              message={overviewError instanceof ApiError ? overviewError.message : "An alert API could not be reached."}
              onRetry={refreshAll}
            />
          ) : null}
          <AlertsKpis
            summary={summaryQuery.data}
            anomalySummary={anomalySummaryQuery.data}
            loading={summaryQuery.isLoading || anomalySummaryQuery.isLoading}
          />
          <AlertStatusStrip summary={summaryQuery.data} lastDetection={lastDetection} />
          <AlertsAnalytics
            trend={trendQuery.data}
            categories={categoriesQuery.data ?? []}
            severities={severitiesQuery.data ?? []}
            summary={summaryQuery.data}
            modelMetrics={modelMetricsQuery.data}
            granularity={state.granularity}
            onGranularityChange={(granularity) => update({ granularity })}
            onFilter={(patch) => onStateChange(patch)}
            loading={trendQuery.isLoading}
          />
          <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
            <Card className="xl:col-span-2">
              <CardHeader className="flex-row items-start justify-between gap-3">
                <div>
                  <CardTitle>Alerts</CardTitle>
                  <CardDescription className="mt-1">Priority records from the authoritative alert explorer.</CardDescription>
                </div>
                <Button variant="secondary" size="sm" onClick={() => selectView("active")}>View all</Button>
              </CardHeader>
              <CardContent>
                {alertsQuery.isLoading ? (
                  <p className="py-8 text-center text-xs text-muted-foreground">Loading alerts…</p>
                ) : priorityAlerts.length ? (
                  <ul className="divide-y divide-border rounded-lg border border-border">
                    {priorityAlerts.map((alert) => (
                      <li key={alert.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2.5">
                        <div className="min-w-0 flex-1">
                          <Link href={`/alerts/${encodeURIComponent(alert.id)}`} className="block truncate text-xs font-semibold text-foreground hover:text-primary hover:underline">
                            {alert.title}
                          </Link>
                          <p className="truncate text-[11px] text-muted-foreground">{humanize(alert.category)} · {humanize(alert.detection_method)}</p>
                        </div>
                        <StatusBadge status={alert.severity} />
                        <StatusBadge status={alert.alert_status} />
                        <span className="text-[10px] text-muted-foreground">{formatDateTimeIST(alert.created_at)}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="py-8 text-center text-xs text-muted-foreground">No alerts in this range.</p>
                )}
              </CardContent>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>Detection engine</CardTitle>
                <CardDescription>Committed-outbox alert lifecycle and model metadata.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3 text-xs">
                <div className="flex items-center justify-between gap-3"><span className="text-muted-foreground">Rule version</span><span>{summaryQuery.data?.rule_version ?? "—"}</span></div>
                <div className="flex items-center justify-between gap-3"><span className="text-muted-foreground">Model version</span><span>{summaryQuery.data?.model_version ?? "—"}</span></div>
                <div className="flex items-center justify-between gap-3"><span className="text-muted-foreground">Trained</span><StatusBadge status={modelStatusQuery.data?.trained ? "ready" : "scheduled"} /></div>
                <div className="flex items-center justify-between gap-3"><span className="text-muted-foreground">Algorithm</span><span>{modelStatusQuery.data?.algorithm ?? "—"}</span></div>
                <div className="flex items-center justify-between gap-3"><span className="text-muted-foreground">Threshold</span><span className="financial-number">{modelMetricsQuery.data?.threshold ?? "—"}</span></div>
                <div className="flex items-center justify-between gap-3"><span className="text-muted-foreground">Last training</span><span>{formatDateTimeIST(modelStatusQuery.data?.last_trained_at)}</span></div>
                <div className="rounded-lg border border-border bg-muted/30 p-3 text-[11px] leading-relaxed text-muted-foreground">
                  Anomaly scores are review signals only. They are never represented as confirmed loss or compliance findings.
                </div>
                <Button variant="secondary" size="sm" className="w-full" onClick={() => selectView("anomalies")}>
                  <ShieldAlert className="h-3.5 w-3.5" />
                  Inspect anomalies
                </Button>
              </CardContent>
            </Card>
          </div>
        </div>
      ) : null}

      {state.view === "active" || state.view === "history" ? (
        <AlertExplorer
          state={state}
          onStateChange={onStateChange}
          data={alertsQuery.data}
          isLoading={alertsQuery.isLoading}
          isError={Boolean(alertsQuery.isError)}
          error={alertsQuery.error}
          onRetry={() => void alertsQuery.refetch()}
        />
      ) : null}

      {state.view === "anomalies" ? (
        <AnomaliesWorkspace
          state={state}
          onStateChange={onStateChange}
          data={anomaliesQuery.data}
          summary={anomalySummaryQuery.data}
          modelStatus={modelStatusQuery.data}
          modelMetrics={modelMetricsQuery.data}
          isLoading={anomaliesQuery.isLoading}
          isError={Boolean(anomaliesQuery.isError)}
          error={anomaliesQuery.error}
          onRetry={() => void anomaliesQuery.refetch()}
        />
      ) : null}

      {state.view === "rules" ? (
        <RulesWorkspace
          state={state}
          onStateChange={onStateChange}
          rules={rulesQuery.data}
          isLoading={rulesQuery.isLoading}
          isError={Boolean(rulesQuery.isError)}
          error={rulesQuery.error}
          onRetry={() => void rulesQuery.refetch()}
        />
      ) : null}

      <p className={cn("text-[11px] text-muted-foreground")}>
        All timestamps use Asia/Kolkata. Monetary values remain integer paise in PostgreSQL.
      </p>
    </div>
  );
}
