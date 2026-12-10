"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertCircle, CheckCircle2, Clock3, FileBarChart, FileClock } from "lucide-react";
import { toast } from "sonner";
import { ReportBuilder } from "@/components/reports/report-builder";
import { ReportHistory } from "@/components/reports/report-history";
import { ReportSchedules } from "@/components/reports/report-schedules";
import { KpiCard } from "@/components/shared/kpi-card";
import { Badge } from "@/components/ui/badge";
import {
  createReportConfigurationWithInvalidation,
  createReportScheduleWithInvalidation,
  deleteGeneratedReportWithInvalidation,
  generateReportWithInvalidation,
  patchReportScheduleWithInvalidation,
  reportKeys,
  reportQueries,
  retryReportWithInvalidation,
  runReportScheduleWithInvalidation,
} from "@/lib/api/queries";
import type { ReportConfig, ReportPreview, ReportSchedule, ReportScheduleInput, ReportTemplate } from "@/lib/api/reports";
import {
  REPORT_VIEWS,
  type ReportUrlState,
  reportConfigFromState,
  reportTemplateState,
} from "@/lib/data/reports";
import { cn } from "@/lib/utils";

function errorMessage(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback;
}

export function ReportWorkspace({
  state,
  onStateChange,
}: {
  state: ReportUrlState;
  onStateChange: (patch: Partial<ReportUrlState>) => void;
}) {
  const queryClient = useQueryClient();
  const router = useRouter();
  const [previewRequested, setPreviewRequested] = useState(true);

  const templatesQuery = useQuery(reportQueries.templates());
  const summaryQuery = useQuery(reportQueries.summary());
  const templates = useMemo(() => templatesQuery.data ?? [], [templatesQuery.data]);
  const activeTemplate = templates.find((template) => template.id === state.templateId) ?? templates[0];

  useEffect(() => {
    if (templates.length && !state.templateId) {
      onStateChange({ templateId: templates[0].id, name: templates[0].name });
    }
  }, [templates, state.templateId, onStateChange]);

  const config = useMemo<ReportConfig | null>(
    () => (activeTemplate ? reportConfigFromState(state, activeTemplate) : null),
    [activeTemplate, state],
  );

  const previewOptions = useMemo(() => {
    if (!config) {
      return {
        queryKey: [...reportKeys.preview("disabled"), state.page, state.pageSize] as const,
        queryFn: async () => null as ReportPreview | null,
        enabled: false,
        staleTime: 30_000,
      };
    }
    return reportQueries.preview(config, state.page, state.pageSize);
  }, [config, state.page, state.pageSize]);

  const previewQuery = useQuery({
    ...previewOptions,
    enabled: Boolean(config) && previewRequested && state.view === "builder",
  });

  const historyQuery = useQuery({
    ...reportQueries.history({
      page: state.page,
      pageSize: state.pageSize,
      search: state.search,
      templateId: state.templateId,
      status: state.status,
      format: state.format,
      sortBy: state.sortBy,
      sortOrder: state.sortOrder,
    }),
    enabled: state.view === "history",
  });

  const configurationsQuery = useQuery({
    ...reportQueries.configurations(),
    enabled: state.view === "schedules",
  });
  const schedulesQuery = useQuery({
    ...reportQueries.schedules(),
    enabled: state.view === "schedules",
  });
  const selectedScheduleId = state.selectedScheduleId || schedulesQuery.data?.[0]?.id || "";
  const runsQuery = useQuery({
    ...reportQueries.scheduleRuns(selectedScheduleId),
    enabled: state.view === "schedules" && selectedScheduleId.length > 0,
  });

  const generateMutation = useMutation({
    mutationFn: (nextConfig: ReportConfig) =>
      generateReportWithInvalidation(queryClient, { config: { ...nextConfig, idempotency_key: null } }),
    onSuccess: (report) => {
      toast.success("Report queued for generation", { description: `${report.name} · ${report.export_format.toUpperCase()}` });
      router.push(`/reports/${encodeURIComponent(report.id)}`);
    },
    onError: (error) => toast.error(errorMessage(error, "Unable to queue report generation.")),
  });

  const saveConfigurationMutation = useMutation({
    mutationFn: ({ name, nextConfig }: { name: string; nextConfig: ReportConfig }) =>
      createReportConfigurationWithInvalidation(queryClient, {
        name,
        description: activeTemplate?.description ?? "",
        config: nextConfig,
      }),
    onSuccess: (configuration) => toast.success("Report configuration saved", { description: configuration.name }),
    onError: (error) => toast.error(errorMessage(error, "Unable to save report configuration.")),
  });

  const createScheduleMutation = useMutation({
    mutationFn: (input: ReportScheduleInput) => createReportScheduleWithInvalidation(queryClient, input),
    onSuccess: (schedule) => {
      toast.success("Report schedule created", { description: `${schedule.name} · ${schedule.frequency} at ${schedule.time_ist} IST` });
      void configurationsQuery.refetch();
      void schedulesQuery.refetch();
    },
    onError: (error) => toast.error(errorMessage(error, "Unable to create report schedule.")),
  });

  const patchScheduleMutation = useMutation({
    mutationFn: ({ scheduleId, patch }: { scheduleId: string; patch: Partial<ReportSchedule> }) =>
      patchReportScheduleWithInvalidation(queryClient, scheduleId, patch as unknown as Partial<ReportScheduleInput>),
    onSuccess: () => {
      toast.success("Report schedule updated");
      void schedulesQuery.refetch();
    },
    onError: (error) => toast.error(errorMessage(error, "Unable to update report schedule.")),
  });

  const runScheduleMutation = useMutation({
    mutationFn: (scheduleId: string) => runReportScheduleWithInvalidation(queryClient, scheduleId),
    onSuccess: (result) => {
      toast.success("Schedule run queued", { description: `${result.occurrence_key} · ${result.status}` });
      void runsQuery.refetch();
    },
    onError: (error) => toast.error(errorMessage(error, "Unable to run report schedule.")),
  });

  const retryReportMutation = useMutation({
    mutationFn: (reportId: string) => retryReportWithInvalidation(queryClient, reportId),
    onSuccess: (report) => toast.success("Failed report queued for retry", { description: report.name }),
    onError: (error) => toast.error(errorMessage(error, "Unable to retry report generation.")),
  });

  const deleteReportMutation = useMutation({
    mutationFn: (reportId: string) => deleteGeneratedReportWithInvalidation(queryClient, reportId),
    onSuccess: () => {
      toast.success("Generated report deleted");
      void historyQuery.refetch();
      void summaryQuery.refetch();
    },
    onError: (error) => toast.error(errorMessage(error, "Unable to delete generated report.")),
  });

  const summary = summaryQuery.data;
  const templateLoadError = templatesQuery.error;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-2" role="tablist" aria-label="Report workspace views">
        {REPORT_VIEWS.map((view) => (
          <button
            key={view}
            id={`report-tab-${view}`}
            type="button"
            role="tab"
            aria-selected={state.view === view}
            aria-controls={`report-panel-${view}`}
            tabIndex={state.view === view ? 0 : -1}
            onClick={() => onStateChange({ view, page: 1 })}
            onKeyDown={(event) => {
              if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
              const index = REPORT_VIEWS.indexOf(view);
              const delta = event.key === "ArrowRight" ? 1 : REPORT_VIEWS.length - 1;
              const next = REPORT_VIEWS[(index + delta) % REPORT_VIEWS.length];
              onStateChange({ view: next, page: 1 });
              document.getElementById(`report-tab-${next}`)?.focus();
            }}
            data-testid={`report-view-${view}`}
            className={cn(
              "rounded-control border px-3 py-1.5 text-xs font-medium capitalize transition-colors",
              state.view === view
                ? "border-primary/25 bg-primary-soft text-primary"
                : "border-border bg-card text-muted-foreground hover:bg-muted/50",
            )}
          >
            {view}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard label="Templates available" value={summary ? summary.templates_available.toLocaleString("en-IN") : "—"} caption="Deterministic PostgreSQL templates" icon={FileBarChart} accent="blue" loading={summaryQuery.isLoading} />
        <KpiCard label="Generated reports" value={summary ? summary.total_reports.toLocaleString("en-IN") : "—"} caption={`${summary?.reports_this_month ?? 0} this month`} icon={FileClock} accent="indigo" loading={summaryQuery.isLoading} />
        <KpiCard label="Completed exports" value={summary ? summary.completed_reports.toLocaleString("en-IN") : "—"} caption="Downloadable snapshots" icon={CheckCircle2} accent="emerald" loading={summaryQuery.isLoading} />
        <KpiCard label="Attention required" value={summary ? (summary.failed_reports + summary.pending_reports).toLocaleString("en-IN") : "—"} caption={`${summary?.failed_reports ?? 0} failed · ${summary?.pending_reports ?? 0} pending`} icon={summary?.failed_reports ? AlertCircle : Clock3} accent={summary?.failed_reports ? "danger" : "amber"} loading={summaryQuery.isLoading} />
      </div>

      {templateLoadError ? (
        <div className="rounded-card border border-destructive/20 bg-destructive/5 p-4 text-xs text-destructive" role="alert" data-testid="report-templates-error">
          {errorMessage(templateLoadError, "The report template catalog could not be loaded.")}
        </div>
      ) : null}
      {summaryQuery.error ? (
        <div className="rounded-card border border-destructive/20 bg-destructive/5 p-4 text-xs text-destructive" role="alert" data-testid="report-summary-error">
          {errorMessage(summaryQuery.error, "The report summary could not be loaded.")}
        </div>
      ) : null}

      <div
        id={`report-panel-${state.view}`}
        role="tabpanel"
        aria-labelledby={`report-tab-${state.view}`}
        className="space-y-6"
      >
        {state.view === "builder" ? (
        <ReportBuilder
          templates={templates}
          state={state}
          preview={previewQuery.data ?? null}
          previewLoading={previewQuery.isFetching}
          previewError={previewQuery.error}
          generating={generateMutation.isPending}
          savingConfiguration={saveConfigurationMutation.isPending}
          onStateChange={onStateChange}
          onSelectTemplate={(template: ReportTemplate) => onStateChange(reportTemplateState(state, template))}
          onPreview={() => {
            setPreviewRequested(true);
            void previewQuery.refetch();
          }}
          onGenerate={() => {
            if (config) generateMutation.mutate(config);
          }}
          onSaveConfiguration={() => {
            if (config) {
              saveConfigurationMutation.mutate({
                name: state.name.trim() || activeTemplate?.name || "Saved report configuration",
                nextConfig: config,
              });
            }
          }}
          onPreviewPageChange={(page) => onStateChange({ page })}
        />
      ) : null}

      {state.view === "history" ? (
        <ReportHistory
          history={historyQuery.data}
          templates={templates}
          state={state}
          isLoading={historyQuery.isLoading}
          error={historyQuery.error}
          deletingId={deleteReportMutation.isPending ? deleteReportMutation.variables ?? null : null}
          retryingId={retryReportMutation.isPending ? retryReportMutation.variables ?? null : null}
          onStateChange={onStateChange}
          onRetry={() => void historyQuery.refetch()}
          onDelete={(reportId) => deleteReportMutation.mutate(reportId)}
          onRetryReport={(reportId) => retryReportMutation.mutate(reportId)}
        />
      ) : null}

      {state.view === "schedules" ? (
        <ReportSchedules
          configurations={configurationsQuery.data ?? []}
          schedules={schedulesQuery.data ?? []}
          selectedScheduleId={selectedScheduleId}
          runs={runsQuery.data}
          isLoading={schedulesQuery.isLoading || configurationsQuery.isLoading}
          error={schedulesQuery.error ?? configurationsQuery.error}
          creating={createScheduleMutation.isPending}
          runningId={runScheduleMutation.isPending ? runScheduleMutation.variables ?? null : null}
          onStateChange={onStateChange}
          onCreateSchedule={(input) => createScheduleMutation.mutateAsync(input)}
          onPatchSchedule={(scheduleId, patch) =>
            patchScheduleMutation.mutateAsync({
              scheduleId,
              patch: patch as Partial<ReportSchedule>,
            })
          }
          onRunSchedule={(scheduleId) => runScheduleMutation.mutateAsync(scheduleId)}
          onRetry={() => {
            void configurationsQuery.refetch();
            void schedulesQuery.refetch();
          }}
        />
      ) : null}
      </div>

      <div className="flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
        <Badge variant="neutral">Asia/Kolkata display</Badge>
        <Badge variant="neutral">Integer paise storage</Badge>
        <Badge variant="ai">SSE authoritative invalidation</Badge>
        {summary?.most_recent_report ? (
          <span>Last generated report: {summary.most_recent_report.name}</span>
        ) : (
          <span>No generated reports yet</span>
        )}
      </div>
    </div>
  );
}
