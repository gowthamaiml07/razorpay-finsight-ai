"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { ColumnDef } from "@tanstack/react-table";
import { Sparkles } from "lucide-react";
import {
  ConfirmActionDialog,
  KeyValueList,
  SettingsCard,
  SettingsError,
  SettingsField,
  SettingsLoading,
  SettingsSurface,
  StatusLine,
} from "@/components/settings/settings-ui";
import { DataTable } from "@/components/shared/data-table";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import {
  activateModelVersion,
  getSettingsActivity,
  getSettingsActivityDetail,
  restoreModelVersion,
  trainAnomalyModel,
  type SettingsActivity,
} from "@/lib/api/settings-phase15";
import { formatDateTimeWithPreferences, formatPaiseWithPreferences } from "@/lib/format";
import { useDataSummary, useDiagnostics, useModelManagement, useSystemHealth } from "@/lib/settings/hooks";
import { phase15Keys } from "@/lib/settings/queries";
import { MODEL_THRESHOLD_NOTE } from "@/lib/settings/constants";

function useModelAction() {
  const queryClient = useQueryClient();
  const invalidate = async () => {
    await queryClient.invalidateQueries({ queryKey: phase15Keys.modelManagement() });
  };
  const train = useMutation({ mutationFn: (limit: number) => trainAnomalyModel(limit), onSuccess: invalidate });
  const activate = useMutation({ mutationFn: (id: string) => activateModelVersion(id), onSuccess: invalidate });
  const restore = useMutation({ mutationFn: (id: string) => restoreModelVersion(id), onSuccess: invalidate });
  return {
    train,
    activate,
    restore,
    isPending: train.isPending || activate.isPending || restore.isPending,
    error: train.error ?? activate.error ?? restore.error,
  };
}

function describe(error: unknown): string {
  return error instanceof Error ? error.message : "The model action failed.";
}

export function ModelManagementPanel() {
  const query = useModelManagement();
  const actions = useModelAction();
  const [trainOpen, setTrainOpen] = useState(false);
  const [limit, setLimit] = useState(1_000);
  const [target, setTarget] = useState<{ id: string; mode: "activate" | "restore" } | null>(null);

  if (query.isError) return <SettingsSurface title="Model management" description="Versioned anomaly model metadata and bounded training."><SettingsError message="Model management could not be loaded." onRetry={() => void query.refetch()} /></SettingsSurface>;
  if (query.isLoading || !query.data) return <SettingsSurface title="Model management" description="Versioned anomaly model metadata and bounded training."><SettingsLoading label="Loading model management" /></SettingsSurface>;

  const columns: ColumnDef<(typeof query.data.history)[number]>[] = [
    { accessorKey: "model_version", header: "Version", cell: ({ row }) => <span className="font-mono text-[11px]">{row.original.model_version}</span> },
    { accessorKey: "algorithm", header: "Algorithm", cell: ({ row }) => <span className="text-xs">{row.original.algorithm}</span> },
    { accessorKey: "training_samples", header: "Samples", cell: ({ row }) => <span className="financial-number text-xs">{row.original.training_samples}</span> },
    { accessorKey: "threshold", header: "Threshold", cell: ({ row }) => <span className="financial-number text-xs">{row.original.threshold.toFixed(4)}</span> },
    { accessorKey: "is_active", header: "State", cell: ({ row }) => <Badge variant={row.original.is_active ? "success" : "neutral"}>{row.original.is_active ? "Active" : "Stored"}</Badge> },
    {
      id: "actions",
      header: "Actions",
      cell: ({ row }) => (
        <div className="flex gap-1">
          <Button type="button" size="sm" variant="secondary" disabled={actions.isPending || row.original.is_active} onClick={() => setTarget({ id: row.original.id, mode: "activate" })}>Activate</Button>
          <Button type="button" size="sm" variant="ghost" disabled={actions.isPending} onClick={() => setTarget({ id: row.original.id, mode: "restore" })}>Restore</Button>
        </div>
      ),
    },
  ];

  return (
    <SettingsSurface title="Model management" description="Bounded training is explicit only; opening this tab never starts training.">
      <SettingsCard title="Current model" badge={query.data.status.trained ? "Trained" : "Unavailable"} description={MODEL_THRESHOLD_NOTE}>
        <KeyValueList
          items={[
            { label: "Algorithm", value: query.data.status.algorithm ?? "—" },
            { label: "Version", value: query.data.status.model_version ?? "—" },
            { label: "Execution backend", value: query.data.status.execution_backend ?? "—" },
            { label: "Training job", value: query.data.training_job.in_progress ? "In progress" : "Idle" },
            { label: "Stored versions", value: query.data.history.length },
          ]}
        />
        <div className="mt-4 flex justify-end">
          <Button type="button" size="sm" variant="outline" disabled={actions.isPending || query.data.training_job.in_progress} onClick={() => setTrainOpen(true)}>
            <Sparkles className="h-3.5 w-3.5" /> Train bounded model
          </Button>
        </div>
        {actions.error ? <p role="alert" className="mt-3 text-xs text-destructive">{describe(actions.error)}</p> : null}
      </SettingsCard>
      <SettingsCard title="Model history" description="Only compatible artifacts can be activated or restored.">
        <DataTable columns={columns} data={query.data.history} emptyMessage="No model metadata yet." maxHeight="360px" />
      </SettingsCard>
      <ConfirmActionDialog
        open={trainOpen}
        onOpenChange={setTrainOpen}
        title="Train a bounded anomaly model?"
        description="Training is limited to the selected number of records and creates a versioned artifact. It is not automatic."
        confirmLabel="Queue training"
        pending={actions.train.isPending}
        onConfirm={() => actions.train.mutate(limit, { onSuccess: () => setTrainOpen(false) })}
      >
        <SettingsField label="Record limit" hint="Between 100 and 50000 records.">
          <Input type="number" min={100} max={50_000} value={limit} onChange={(event) => setLimit(Number(event.target.value))} />
        </SettingsField>
      </ConfirmActionDialog>
      <ConfirmActionDialog
        open={Boolean(target)}
        onOpenChange={(open) => !open && setTarget(null)}
        title={target?.mode === "activate" ? "Activate this model version?" : "Restore this model version?"}
        description="This changes which compatible model metadata is active. It does not alter financial records."
        confirmLabel={target?.mode === "activate" ? "Activate" : "Restore"}
        pending={actions.isPending}
        onConfirm={() => {
          if (!target) return;
          const mutation = target.mode === "activate" ? actions.activate : actions.restore;
          mutation.mutate(target.id, { onSuccess: () => setTarget(null) });
        }}
      />
    </SettingsSurface>
  );
}

export function SystemHealthPanel() {
  const query = useSystemHealth();
  if (query.isError) return <SettingsSurface title="System health" description="Backend, database, SSE, outbox and scheduler checks."><SettingsError message="System health could not be loaded." onRetry={() => void query.refetch()} /></SettingsSurface>;
  if (query.isLoading || !query.data) return <SettingsSurface title="System health" description="Backend, database, SSE, outbox and scheduler checks."><SettingsLoading label="Loading system health" /></SettingsSurface>;
  return (
    <SettingsSurface title="System health" description="Live checks from the settings backend.">
      <SettingsCard title="Readiness" badge={query.data.status}>
        <KeyValueList
          items={[
            { label: "Liveness", value: query.data.liveness ? "Healthy" : "Failed" },
            { label: "Readiness", value: query.data.readiness ? "Ready" : "Not ready" },
            { label: "Version", value: query.data.version },
            { label: "Last checked", value: formatDateTimeWithPreferences(query.data.last_checked_at) },
          ]}
        />
      </SettingsCard>
      <SettingsCard title="Component checks">
        <div className="space-y-1">
          {Object.entries(query.data.checks).map(([name, check]) => (
            <StatusLine key={name} label={name} status={check.status} detail={check.latency_ms !== undefined ? `${check.latency_ms} ms` : undefined} />
          ))}
        </div>
      </SettingsCard>
    </SettingsSurface>
  );
}

export function DataManagementPanel() {
  const query = useDataSummary();
  if (query.isError) return <SettingsSurface title="Data management" description="Authoritative synthetic dataset inventory."><SettingsError message="Data summary could not be loaded." onRetry={() => void query.refetch()} /></SettingsSurface>;
  if (query.isLoading || !query.data) return <SettingsSurface title="Data management" description="Authoritative synthetic dataset inventory."><SettingsLoading label="Loading data summary" /></SettingsSurface>;
  const data = query.data;
  return (
    <SettingsSurface title="Data management" description="Read-only inventory of the synthetic persistence layer.">
      <SettingsCard title="Record counts" badge={data.dataset_mode}>
        <KeyValueList items={Object.entries(data.counts).map(([label, value]) => ({ label, value }))} />
      </SettingsCard>
      <SettingsCard title="Financial bounds" description="Stored in UTC and displayed in Asia/Kolkata.">
        <KeyValueList
          items={[
            { label: "Earliest record", value: formatDateTimeWithPreferences(data.earliest_financial_record_at) },
            { label: "Latest record", value: formatDateTimeWithPreferences(data.latest_financial_record_at) },
            { label: "Validator report", value: data.validator_result.available ? "Available" : "Unavailable" },
            { label: "Validator path", value: String((data.validator_result as { path?: string }).path ?? "—") },
          ]}
        />
      </SettingsCard>
      <SettingsCard title="Destructive operations" description="Resetting or dropping databases is intentionally unavailable in this UI.">
        <p className="text-xs text-muted-foreground">PostgreSQL remains the source of truth. Test databases are disposable only through the backend test workflow.</p>
      </SettingsCard>
    </SettingsSurface>
  );
}

export function ActivityPanel() {
  const [page, setPage] = useState(1);
  const [category, setCategory] = useState("");
  const [detailId, setDetailId] = useState<string | null>(null);
  const columns: ColumnDef<SettingsActivity["items"][number]>[] = [
    { accessorKey: "created_at", header: "Changed", cell: ({ row }) => <span className="text-xs text-muted-foreground">{formatDateTimeWithPreferences(row.original.created_at)}</span> },
    { accessorKey: "category", header: "Category", cell: ({ row }) => <Badge variant="neutral">{row.original.category}</Badge> },
    { accessorKey: "field", header: "Field", cell: ({ row }) => <button type="button" className="font-mono text-[11px] text-primary hover:underline" onClick={() => setDetailId(row.original.id)}>{row.original.field}</button> },
    { accessorKey: "previous_value", header: "Previous", cell: ({ row }) => <span className="text-xs text-muted-foreground">{JSON.stringify(row.original.previous_value)}</span> },
    { accessorKey: "new_value", header: "New", cell: ({ row }) => <span className="text-xs text-foreground">{JSON.stringify(row.original.new_value)}</span> },
    { accessorKey: "configuration_version", header: "Version", cell: ({ row }) => <span className="financial-number text-xs">v{row.original.configuration_version}</span> },
  ];
  const query = useQuery({
    queryKey: phase15Keys.settingsActivity({ page, page_size: 25, category }),
    queryFn: () => getSettingsActivity({ page, page_size: 25, category: category || undefined }),
  });
  const detailQuery = useQuery({ queryKey: ["phase15-settings", "settings", "activity-detail", detailId], queryFn: () => getSettingsActivityDetail(detailId ?? ""), enabled: Boolean(detailId) });

  return (
    <SettingsSurface title="Activity log" description="Authoritative audit trail for configuration changes.">
      <SettingsCard title="Configuration changes" badge={`${query.data?.total ?? 0} events`}>
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <span className="text-xs text-muted-foreground">Category:</span>
          <NativeSelect aria-label="Activity category" value={category} onChange={(event) => setCategory(event.target.value)}>
            <option value="">All</option>
            {["general", "merchant", "appearance", "financial", "notifications", "reports", "anomaly-detection", "simulation"].map((value) => <option key={value} value={value}>{value}</option>)}
          </NativeSelect>
        </div>
        {query.isError ? <SettingsError message="Activity log could not be loaded." onRetry={() => void query.refetch()} /> : null}
        <DataTable
          columns={columns}
          data={query.data?.items ?? []}
          isLoading={query.isLoading}
          emptyMessage="No configuration changes recorded."
          page={page}
          pageSize={25}
          total={query.data?.total}
          onPageChange={setPage}
        />
      </SettingsCard>
      {detailQuery.data ? (
        <SettingsCard title="Change detail" badge={String(detailQuery.data.configuration_version ?? "")}>
          <KeyValueList
            items={[
              { label: "Change ID", value: String(detailQuery.data.id ?? "—") },
              { label: "Field", value: String(detailQuery.data.field ?? "—") },
              { label: "Actor", value: String(detailQuery.data.actor ?? "—") },
              { label: "Source", value: String(detailQuery.data.source ?? "—") },
              { label: "Previous", value: JSON.stringify(detailQuery.data.previous_value ?? null) },
              { label: "New", value: JSON.stringify(detailQuery.data.new_value ?? null) },
            ]}
          />
        </SettingsCard>
      ) : null}
    </SettingsSurface>
  );
}

export function DiagnosticsPanel() {
  const query = useDiagnostics();
  if (query.isError) return <SettingsSurface title="Performance diagnostics" description="Deferred performance and publication diagnostics."><SettingsError message="Diagnostics could not be loaded." onRetry={() => void query.refetch()} /></SettingsSurface>;
  if (query.isLoading || !query.data) return <SettingsSurface title="Performance diagnostics" description="Deferred performance and publication diagnostics."><SettingsLoading label="Loading diagnostics" /></SettingsSurface>;
  const diagnostics = query.data;
  return (
    <SettingsSurface title="Performance diagnostics" description="This data is fetched only when the diagnostics view is active.">
      <SettingsCard title="Runtime diagnostics">
        <KeyValueList
          items={[
            { label: "Database", value: `${diagnostics.database.status} · ${diagnostics.database.probe_latency_ms} ms` },
            { label: "SSE", value: diagnostics.sse.status },
            { label: "Events published", value: diagnostics.sse.events_published_total },
            { label: "Pending publications", value: diagnostics.sse.pending_publications },
            { label: "Simulation", value: diagnostics.simulation.status },
            { label: "Queued operations", value: diagnostics.simulation.queued_operations },
            { label: "Failed operations", value: diagnostics.simulation.failed_operations },
            { label: "Report queue", value: diagnostics.report_queue_count },
            { label: "Anomaly duration", value: diagnostics.anomaly_execution_available ? `${diagnostics.anomaly_execution_duration_ms} ms` : "Unavailable" },
            { label: "DB pool", value: `${diagnostics.db_pool.checked_out}/${diagnostics.db_pool.size}` },
            { label: "Request errors", value: diagnostics.recent_request_errors.available ? "Available" : "Not instrumented" },
          ]}
        />
      </SettingsCard>
      <SettingsCard title="Money formatting check" description="Values below use the saved financial preferences.">
        <KeyValueList
          items={[
            { label: "1,234.56", value: formatPaiseWithPreferences(123_456) },
            { label: "−9,50,000", value: formatPaiseWithPreferences(-95_000_000) },
          ]}
        />
      </SettingsCard>
    </SettingsSurface>
  );
}
