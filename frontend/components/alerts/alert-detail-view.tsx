"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { ArrowLeft, Bot, RefreshCw, ShieldCheck } from "lucide-react";
import { toast } from "sonner";
import { useFallbackPolling } from "@/components/events/event-stream-provider";
import { AlertNotice, DetailRow, RelatedRecordLink, humanize } from "@/components/alerts/alerts-primitives";
import { ErrorState } from "@/components/shared/error-state";
import { StatusBadge } from "@/components/shared/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ApiError } from "@/lib/api/client";
import type { AlertLifecyclePayload } from "@/lib/api/alerts";
import { alertLifecycleWithInvalidation, alertQueries, addAlertNoteWithInvalidation } from "@/lib/api/queries";
import { formatBps, formatDateTimeIST, formatPaise } from "@/lib/format";
import { useActiveMerchant } from "@/components/auth/auth-provider";

type LifecycleAction = "acknowledge" | "review" | "resolve" | "dismiss" | "reopen";

const ACTIONS: { value: LifecycleAction; label: string }[] = [
  { value: "acknowledge", label: "Acknowledge" },
  { value: "review", label: "Mark under review" },
  { value: "resolve", label: "Resolve" },
  { value: "dismiss", label: "Dismiss" },
  { value: "reopen", label: "Reopen" },
];

export function AlertDetailView({ alertId }: { alertId: string }) {
  const activeMerchant = useActiveMerchant();
  const queryClient = useQueryClient();
  const fallbackPolling = useFallbackPolling();
  const [action, setAction] = useState<LifecycleAction>("acknowledge");
  const [note, setNote] = useState("");
  const [noteInput, setNoteInput] = useState("");

  const detailQuery = useQuery({
    ...alertQueries.detail(alertId),
    refetchInterval: fallbackPolling ? 15_000 : false,
  });
  const evidenceQuery = useQuery({ ...alertQueries.evidence(alertId), enabled: Boolean(alertId) });
  const timelineQuery = useQuery({ ...alertQueries.timeline(alertId), enabled: Boolean(alertId) });
  const assistantQuery = useQuery({ ...alertQueries.assistantContext(alertId), enabled: Boolean(alertId) });

  const lifecycle = useMutation({
    mutationFn: ({ selectedAction, payload }: { selectedAction: LifecycleAction; payload: AlertLifecyclePayload }) =>
      alertLifecycleWithInvalidation(queryClient, alertId, selectedAction, payload),
    onSuccess: (_result, variables) => {
      toast.success(`Alert ${variables.selectedAction} recorded`, { description: "Timeline and authoritative alert state refreshed." });
      setNote("");
    },
    onError: (error) =>
      toast.error("Alert action failed", { description: error instanceof ApiError ? error.message : "The alert API could not be reached." }),
  });
  const addNote = useMutation({
    mutationFn: (value: string) => addAlertNoteWithInvalidation(queryClient, alertId, value, "demo-reviewer"),
    onSuccess: () => {
      toast.success("Review note added");
      setNoteInput("");
    },
    onError: (error) =>
      toast.error("Could not add note", { description: error instanceof ApiError ? error.message : "The alert API could not be reached." }),
  });

  const alert = detailQuery.data;

  if (!alertId) {
    return <ErrorState title="Alert not identified" message="Open this page from the alert explorer or notification center." />;
  }
  if (detailQuery.isLoading) {
    return <Card className="p-6 text-sm text-muted-foreground">Loading authoritative alert detail…</Card>;
  }
  if (detailQuery.isError || !alert) {
    return (
      <ErrorState
        title="Alert unavailable"
        message={detailQuery.error instanceof ApiError ? detailQuery.error.message : "The alert could not be loaded."}
        onRetry={() => void detailQuery.refetch()}
      />
    );
  }

  const refetchAll = () =>
    void Promise.all([
      detailQuery.refetch(),
      evidenceQuery.refetch(),
      timelineQuery.refetch(),
      assistantQuery.refetch(),
    ]);

  return (
    <div className="space-y-4">
      <AlertNotice />
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge status={alert.severity} />
          <StatusBadge status={alert.alert_status} />
          <Badge variant="neutral">{humanize(alert.category)}</Badge>
          <Badge variant="ai">{humanize(alert.detection_method)}</Badge>
        </div>
        <Button variant="secondary" size="sm" onClick={refetchAll} disabled={detailQuery.isFetching}>
          <RefreshCw className={`h-3.5 w-3.5 ${detailQuery.isFetching ? "animate-spin" : ""}`} />
          Refresh
        </Button>
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader>
            <CardTitle>Alert summary</CardTitle>
            <CardDescription>{alert.description}</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid gap-x-8 sm:grid-cols-2">
              <DetailRow label="Alert type">{humanize(alert.alert_type)}</DetailRow>
              <DetailRow label="Occurrences">{alert.occurrence_count}</DetailRow>
              <DetailRow label="Observed value">
                {alert.observed_value_paise === null || alert.observed_value_paise === undefined ? "—" : formatPaise(alert.observed_value_paise, { compact: true })}
              </DetailRow>
              <DetailRow label="Expected value">
                {alert.expected_value_paise === null || alert.expected_value_paise === undefined ? "—" : formatPaise(alert.expected_value_paise, { compact: true })}
              </DetailRow>
              <DetailRow label="Deviation">{alert.deviation_bps === null || alert.deviation_bps === undefined ? "—" : formatBps(alert.deviation_bps, { signed: true })}</DetailRow>
              <DetailRow label="Threshold">
                {alert.threshold_bps !== null && alert.threshold_bps !== undefined
                  ? formatBps(alert.threshold_bps)
                  : alert.threshold_value === null || alert.threshold_value === undefined
                    ? "—"
                    : alert.threshold_value.toLocaleString("en-IN")}
              </DetailRow>
              <DetailRow label="First detected">{formatDateTimeIST(alert.created_at)}</DetailRow>
              <DetailRow label="Last occurred">{formatDateTimeIST(alert.last_occurred_at)}</DetailRow>
              <DetailRow label="Rule">{alert.rule_id ?? "—"}</DetailRow>
              <DetailRow label="Anomaly">{alert.anomaly_id ?? "—"}</DetailRow>
              <DetailRow label="Linked record">
                <RelatedRecordLink entityType={alert.entity_type} entityId={alert.entity_id} />
              </DetailRow>
              <DetailRow label="Resolved at">{formatDateTimeIST(alert.resolved_at)}</DetailRow>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Review actions</CardTitle>
            <CardDescription>Review metadata changes only. Financial records remain unchanged.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <NativeSelect aria-label="Select lifecycle action" value={action} onChange={(event) => setAction(event.target.value as LifecycleAction)} className="w-full">
              {ACTIONS.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
            </NativeSelect>
            <Input aria-label="Review note" placeholder="Optional review note" value={note} onChange={(event) => setNote(event.target.value)} />
            <Button
              className="w-full"
              size="sm"
              disabled={lifecycle.isPending}
              onClick={() => lifecycle.mutate({ selectedAction: action, payload: { note: note || undefined, actor: "demo-reviewer" } })}
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              Apply action
            </Button>
            <div className="border-t border-border pt-3">
              <p className="text-[11px] font-medium text-muted-foreground">Additional note</p>
              <div className="mt-2 flex gap-2">
                <Input aria-label="Add note" placeholder="Add timeline note" value={noteInput} onChange={(event) => setNoteInput(event.target.value)} />
                <Button size="sm" variant="secondary" disabled={!noteInput.trim() || addNote.isPending} onClick={() => addNote.mutate(noteInput.trim())}>
                  Add
                </Button>
              </div>
            </div>
            <Link href={`/assistant?alert_id=${encodeURIComponent(alert.id)}`} className="inline-flex w-full justify-center">
              <Button variant="secondary" size="sm" className="w-full">
                <Bot className="h-3.5 w-3.5" />
                Open assistant context
              </Button>
            </Link>
          </CardContent>
        </Card>
      </div>

      <Tabs defaultValue="evidence">
        <TabsList className="w-full sm:w-auto">
          <TabsTrigger value="evidence">Evidence</TabsTrigger>
          <TabsTrigger value="timeline">Lifecycle timeline</TabsTrigger>
          <TabsTrigger value="assistant">Assistant context</TabsTrigger>
        </TabsList>
        <TabsContent value="evidence" className="mt-4">
          <Card className="overflow-hidden">
            <div className="border-b border-border px-4 py-3 text-sm font-semibold">Supporting evidence</div>
            {evidenceQuery.isError ? (
              <div className="p-4">
                <ErrorState title="Evidence unavailable" message="The alert evidence API could not be reached." onRetry={() => void evidenceQuery.refetch()} />
              </div>
            ) : evidenceQuery.data?.length ? (
              <div className="thin-scrollbar overflow-x-auto">
                <table className="w-full min-w-[820px] border-collapse text-left text-xs">
                  <thead className="bg-secondary/95">
                    <tr>
                      {["Record", "Reference", "Field", "Observed", "Baseline", "Detection", "Source"].map((heading) => (
                        <th key={heading} className="border-b border-border px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">{heading}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {evidenceQuery.data.map((item) => (
                      <tr key={item.id} className="border-b border-border/70 last:border-0">
                        <td className="px-4 py-3">{humanize(item.record_type)}</td>
                        <td className="px-4 py-3 font-mono text-[11px]">{item.entity_reference}</td>
                        <td className="px-4 py-3 text-muted-foreground">{humanize(item.recorded_field)}</td>
                        <td className="financial-number px-4 py-3">{item.observed_value ?? "—"}</td>
                        <td className="financial-number px-4 py-3 text-muted-foreground">{item.baseline_value ?? "—"}</td>
                        <td className="px-4 py-3">{humanize(item.detection_method)}</td>
                        <td className="px-4 py-3 text-muted-foreground">{item.source_resource}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="px-4 py-8 text-center text-xs text-muted-foreground">No evidence rows recorded.</p>
            )}
          </Card>
        </TabsContent>
        <TabsContent value="timeline" className="mt-4">
          <Card>
            <CardHeader>
              <CardTitle>Lifecycle timeline</CardTitle>
              <CardDescription>Review history and evidence snapshots for {activeMerchant.name}.</CardDescription>
            </CardHeader>
            <CardContent>
              {timelineQuery.data?.length ? (
                <ol className="space-y-3">
                  {timelineQuery.data.map((entry) => (
                    <li key={entry.id} className="rounded-lg border border-border p-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-xs font-semibold text-foreground">
                          {humanize(entry.previous_status)} → {humanize(entry.new_status)}
                        </span>
                        <span className="text-[11px] text-muted-foreground">{formatDateTimeIST(entry.created_at)}</span>
                      </div>
                      <p className="mt-1 text-[11px] text-muted-foreground">{entry.note || "No note recorded"}</p>
                      <p className="mt-1 text-[10px] uppercase tracking-wide text-muted-foreground">Actor: {entry.actor}</p>
                    </li>
                  ))}
                </ol>
              ) : (
                <p className="py-8 text-center text-xs text-muted-foreground">No lifecycle events recorded.</p>
              )}
            </CardContent>
          </Card>
        </TabsContent>
        <TabsContent value="assistant" className="mt-4">
          <Card>
            <CardHeader>
              <CardTitle>Assistant-ready evidence context</CardTitle>
              <CardDescription>Deterministic context for future grounded Q&A. No generated answer is presented.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <Badge variant={assistantQuery.data?.ai_status === "development_not_configured" ? "ai" : "danger"}>
                {assistantQuery.data?.ai_status ?? "development_not_configured"}
              </Badge>
              {assistantQuery.data?.suggested_questions.length ? (
                <ul className="space-y-2">
                  {assistantQuery.data.suggested_questions.map((question) => (
                    <li key={question} className="rounded-lg border border-border bg-muted/30 px-3 py-2 text-xs text-foreground">{question}</li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-muted-foreground">No suggested questions available.</p>
              )}
              <p className="text-[11px] leading-relaxed text-muted-foreground">
                Assistant integration is not configured. Citations and evidence verification are prepared as context only.
              </p>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>

      <Link href="/alerts?view=active" className="inline-flex items-center gap-1.5 text-xs font-medium text-primary hover:underline">
        <ArrowLeft className="h-3.5 w-3.5" />
        Back to alert explorer
      </Link>
    </div>
  );
}
