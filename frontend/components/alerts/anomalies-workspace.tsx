"use client";

import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { ColumnDef } from "@tanstack/react-table";
import { BrainCircuit, Play, RefreshCw } from "lucide-react";
import { toast } from "sonner";
import {
  AlertNotice,
  formatScore,
  humanize,
  RelatedRecordLink,
} from "@/components/alerts/alerts-primitives";
import { DataTable } from "@/components/shared/data-table";
import { ErrorState } from "@/components/shared/error-state";
import { FilterBar } from "@/components/shared/filter-bar";
import { StatusBadge } from "@/components/shared/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { NativeSelect } from "@/components/ui/native-select";
import { ApiError } from "@/lib/api/client";
import type {
  AlertModelMetrics,
  AlertModelStatus,
  AnomalyPage,
  AnomalyRecord,
  AnomalySummary,
} from "@/lib/api/alerts";
import {
  runDetectionWithInvalidation,
  trainModelWithInvalidation,
} from "@/lib/api/queries";
import {
  alertPageCount,
  ANOMALY_DETECTION_KINDS,
  ALERT_SEVERITIES,
  ALERT_PAGE_SIZES,
  type AlertUrlState,
} from "@/lib/data/alerts";
import { formatDateTimeIST, formatPaise } from "@/lib/format";

type AnomaliesWorkspaceProps = {
  state: AlertUrlState;
  onStateChange: (patch: Partial<AlertUrlState>) => void;
  data?: AnomalyPage;
  summary?: AnomalySummary;
  modelStatus?: AlertModelStatus;
  modelMetrics?: AlertModelMetrics;
  isLoading: boolean;
  isError: boolean;
  error: unknown;
  onRetry: () => void;
};

export function AnomaliesWorkspace({
  state,
  onStateChange,
  data,
  summary,
  modelStatus,
  modelMetrics,
  isLoading,
  isError,
  error,
  onRetry,
}: AnomaliesWorkspaceProps) {
  const queryClient = useQueryClient();
  const [selected, setSelected] = useState<AnomalyRecord | null>(null);
  const update = (patch: Partial<AlertUrlState>) => onStateChange({ ...patch, page: patch.page ?? 1 });

  const detect = useMutation({
    mutationFn: () => runDetectionWithInvalidation(queryClient, { trigger_type: "manual", include_ml: true, limit_records: 5000 }),
    onSuccess: (result) =>
      toast.success("Detection run completed", {
        description: `${result.alerts_created} alerts created · ${result.alerts_updated} updated · ${result.records_evaluated} records evaluated.`,
      }),
    onError: (detectError) =>
      toast.error("Detection run failed", { description: detectError instanceof ApiError ? detectError.message : "The detection API could not be reached." }),
  });
  const train = useMutation({
    mutationFn: () => trainModelWithInvalidation(queryClient, 5000),
    onSuccess: () => toast.success("Model trained on synthetic records"),
    onError: (trainError) =>
      toast.error("Model training failed", { description: trainError instanceof ApiError ? trainError.message : "The model API could not be reached." }),
  });

  const columns: ColumnDef<AnomalyRecord>[] = [
    {
      id: "entity",
      header: "Observation",
      cell: ({ row }) => (
        <div className="min-w-0 max-w-xs">
          <p className="truncate text-xs font-semibold text-foreground">{humanize(row.original.category)} · {humanize(row.original.entity_type)}</p>
          <p className="truncate font-mono text-[10px] text-muted-foreground">{row.original.entity_id}</p>
        </div>
      ),
    },
    {
      id: "kind",
      header: "Detection",
      cell: ({ row }) => <Badge variant="ai">{humanize(row.original.detection_kind)}</Badge>,
    },
    {
      id: "score",
      header: "Score",
      cell: ({ row }) => <span className="financial-number text-xs">{formatScore(row.original.anomaly_score)}</span>,
    },
    {
      id: "severity",
      header: "Severity",
      cell: ({ row }) => <StatusBadge status={row.original.severity} />,
    },
    {
      id: "observed",
      header: "Observed / baseline",
      cell: ({ row }) => (
        <span className="financial-number text-xs text-muted-foreground">
          {row.original.observed_value_paise === null || row.original.observed_value_paise === undefined
            ? "—"
            : `${formatPaise(row.original.observed_value_paise, { compact: true })} / ${row.original.baseline_value_paise === null || row.original.baseline_value_paise === undefined ? "—" : formatPaise(row.original.baseline_value_paise, { compact: true })}`}
        </span>
      ),
    },
    {
      id: "occurred_at",
      header: "Occurred",
      cell: ({ row }) => <span className="text-xs text-muted-foreground">{formatDateTimeIST(row.original.occurred_at)}</span>,
    },
    {
      id: "linked",
      header: "Linked record",
      cell: ({ row }) => <RelatedRecordLink entityType={row.original.entity_type} entityId={row.original.entity_id} />,
    },
    {
      id: "explain",
      header: "Evidence",
      cell: ({ row }) => (
        <Button variant="secondary" size="sm" onClick={() => setSelected(row.original)}>Explain</Button>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <AlertNotice />
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2"><BrainCircuit className="h-4 w-4 text-accent" /> Model status</CardTitle>
            <CardDescription>{modelStatus?.algorithm ?? "No model metadata"} · {modelStatus?.execution_backend ?? "—"}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            <div className="flex justify-between gap-3"><span className="text-muted-foreground">Status</span><StatusBadge status={modelStatus?.trained ? "ready" : "scheduled"} /></div>
            <div className="flex justify-between gap-3"><span className="text-muted-foreground">Version</span><span>{modelStatus?.model_version ?? "—"}</span></div>
            <div className="flex justify-between gap-3"><span className="text-muted-foreground">Features</span><span>{modelStatus?.feature_count ?? 0}</span></div>
            <div className="flex justify-between gap-3"><span className="text-muted-foreground">Training samples</span><span>{modelStatus?.training_samples ?? 0}</span></div>
            <div className="flex justify-between gap-3"><span className="text-muted-foreground">Threshold</span><span className="financial-number">{modelMetrics?.threshold ?? modelStatus?.threshold ?? "—"}</span></div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Detection summary</CardTitle>
            <CardDescription>{summary?.model_version ?? "Model version unavailable"}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            <div className="flex justify-between gap-3"><span className="text-muted-foreground">Total detections</span><span className="financial-number">{summary?.total_detections ?? 0}</span></div>
            <div className="flex justify-between gap-3"><span className="text-muted-foreground">Rule detections</span><span>{summary?.by_kind.rule ?? 0}</span></div>
            <div className="flex justify-between gap-3"><span className="text-muted-foreground">Statistical detections</span><span>{summary?.by_kind.statistical ?? 0}</span></div>
            <div className="flex justify-between gap-3"><span className="text-muted-foreground">ML detections</span><span>{summary?.by_kind.ml ?? 0}</span></div>
            <div className="flex justify-between gap-3"><span className="text-muted-foreground">Mean score</span><span>{formatScore(summary?.mean_anomaly_score)}</span></div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Detection controls</CardTitle>
            <CardDescription>Synchronous deterministic run over seeded records.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-2">
            <Button size="sm" disabled={detect.isPending} onClick={() => detect.mutate()} data-testid="run-detection">
              <Play className="h-3.5 w-3.5" />
              {detect.isPending ? "Running…" : "Run detection"}
            </Button>
            <Button variant="secondary" size="sm" disabled={train.isPending} onClick={() => train.mutate()} data-testid="train-model">
              <BrainCircuit className="h-3.5 w-3.5" />
              {train.isPending ? "Training…" : "Train model"}
            </Button>
            <Button variant="ghost" size="sm" onClick={onRetry} disabled={isLoading}>
              <RefreshCw className={`h-3.5 w-3.5 ${isLoading ? "animate-spin" : ""}`} />
              Refresh anomalies
            </Button>
            <p className="mt-1 text-[11px] leading-relaxed text-muted-foreground">
              Scores indicate relative deviation only. They are not confirmed fraud, loss or compliance findings.
            </p>
          </CardContent>
        </Card>
      </div>

      <Card className="overflow-hidden">
        <FilterBar placeholder="Anomaly evidence is filtered by category and severity" value={state.search} onChange={(search) => update({ search })}>
          <NativeSelect aria-label="Filter anomalies by kind" value={state.anomalyKind} onChange={(event) => update({ anomalyKind: event.target.value })}>
            <option value="all">All detection kinds</option>
            {ANOMALY_DETECTION_KINDS.map((kind) => <option key={kind} value={kind}>{humanize(kind)}</option>)}
          </NativeSelect>
          <NativeSelect aria-label="Filter anomalies by severity" value={state.anomalySeverity} onChange={(event) => update({ anomalySeverity: event.target.value })}>
            <option value="all">All severities</option>
            {ALERT_SEVERITIES.map((severity) => <option key={severity} value={severity}>{humanize(severity)}</option>)}
          </NativeSelect>
          <NativeSelect aria-label="Anomaly page size" value={state.pageSize} onChange={(event) => update({ pageSize: Number(event.target.value) })}>
            {ALERT_PAGE_SIZES.map((size) => <option key={size} value={size}>{size} / page</option>)}
          </NativeSelect>
        </FilterBar>
        {isError ? (
          <div className="p-4">
            <ErrorState
              title="Anomalies unavailable"
              message={error instanceof ApiError ? error.message : "The anomaly API could not be reached."}
              onRetry={onRetry}
            />
          </div>
        ) : (
          <DataTable
            columns={columns}
            data={data?.items ?? []}
            getRowId={(row) => row.id}
            isLoading={isLoading}
            page={state.page}
            pageSize={state.pageSize}
            total={data?.total}
            onPageChange={(page) => update({ page })}
            emptyMessage="No anomalies match these filters"
          />
        )}
        <div className="border-t border-border px-4 py-2 text-[11px] text-muted-foreground">
          Page {state.page} of {alertPageCount(data?.total, state.pageSize)} · anomaly scores are deterministic demonstrations
        </div>
      </Card>

      <Dialog open={Boolean(selected)} onOpenChange={(open) => !open && setSelected(null)}>
        <DialogContent className="max-w-xl">
          <DialogHeader>
            <DialogTitle>Anomaly explanation</DialogTitle>
            <DialogDescription>Observed features and evaluation context from the authoritative anomaly record.</DialogDescription>
          </DialogHeader>
          {selected ? (
            <div className="space-y-4">
              <div className="grid grid-cols-2 gap-2 text-xs">
                <div className="rounded-lg border border-border p-3"><p className="text-[10px] uppercase text-muted-foreground">Score</p><p className="financial-number mt-1 font-medium">{formatScore(selected.anomaly_score)}</p></div>
                <div className="rounded-lg border border-border p-3"><p className="text-[10px] uppercase text-muted-foreground">Threshold</p><p className="financial-number mt-1 font-medium">{formatScore(selected.threshold)}</p></div>
                <div className="rounded-lg border border-border p-3"><p className="text-[10px] uppercase text-muted-foreground">Deviation</p><p className="financial-number mt-1 font-medium">{selected.deviation_bps ?? "—"} bps</p></div>
                <div className="rounded-lg border border-border p-3"><p className="text-[10px] uppercase text-muted-foreground">Method</p><p className="mt-1 font-medium">{humanize(selected.detection_kind)}</p></div>
              </div>
              <div className="rounded-lg border border-border bg-muted/30 p-3">
                <p className="text-xs font-semibold text-foreground">Observed features</p>
                <div className="mt-2 space-y-1.5">
                  {Object.entries(selected.details ?? {}).length === 0 ? (
                    <p className="text-[11px] text-muted-foreground">No additional features recorded.</p>
                  ) : (
                    Object.entries(selected.details ?? {}).map(([key, value]) => (
                      <div key={key} className="flex justify-between gap-3 text-[11px]">
                        <span className="text-muted-foreground">{humanize(key)}</span>
                        <span className="max-w-[60%] truncate text-right font-medium text-foreground" title={String(value)}>{String(value)}</span>
                      </div>
                    ))
                  )}
                </div>
              </div>
              <p className="text-[11px] leading-relaxed text-muted-foreground">
                Scores are derived from synthetic PostgreSQL records. Review the linked evidence before drawing any conclusion; no loss or fraud is confirmed by this score.
              </p>
            </div>
          ) : null}
        </DialogContent>
      </Dialog>
    </div>
  );
}
