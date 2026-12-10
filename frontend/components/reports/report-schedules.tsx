"use client";

import { useMemo, useState } from "react";
import { CalendarClock, Play, RefreshCw } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { ErrorState } from "@/components/shared/error-state";
import { ReportNotice, ReportPanel, ReportKeyValue } from "@/components/reports/report-primitives";
import type { ReportConfiguration, ReportSchedule, ReportScheduleRun } from "@/lib/api/reports";
import type { ReportUrlState } from "@/lib/data/reports";
import { formatDateTimeIST } from "@/lib/format";

const FREQUENCIES: ReportSchedule["frequency"][] = ["daily", "weekly", "monthly", "quarterly"];

export function ReportSchedules({
  configurations,
  schedules,
  selectedScheduleId,
  runs,
  isLoading,
  error,
  creating,
  runningId,
  onStateChange,
  onCreateSchedule,
  onPatchSchedule,
  onRunSchedule,
  onRetry,
}: {
  configurations: ReportConfiguration[];
  schedules: ReportSchedule[];
  selectedScheduleId: string;
  runs: ReportScheduleRun[] | undefined;
  isLoading: boolean;
  error: unknown;
  creating: boolean;
  runningId: string | null;
  onStateChange: (patch: Partial<ReportUrlState>) => void;
  onCreateSchedule: (input: {
    configuration_id: string;
    name: string;
    frequency: ReportSchedule["frequency"];
    time_ist: string;
    enabled: boolean;
  }) => Promise<unknown>;
  onPatchSchedule: (scheduleId: string, patch: Partial<ReportSchedule>) => Promise<unknown>;
  onRunSchedule: (scheduleId: string) => Promise<unknown>;
  onRetry: () => void;
}) {
  const [configurationId, setConfigurationId] = useState("");
  const [name, setName] = useState("");
  const [frequency, setFrequency] = useState<ReportSchedule["frequency"]>("daily");
  const [timeIst, setTimeIst] = useState("09:00");
  const [enabled, setEnabled] = useState(true);

  const sortedSchedules = useMemo(
    () => [...schedules].sort((left, right) => left.next_run_at.localeCompare(right.next_run_at)),
    [schedules],
  );
  const selectedSchedule = schedules.find((item) => item.id === selectedScheduleId) ?? sortedSchedules[0];

  return (
    <div className="space-y-4">
      <ReportPanel
        title="Create report schedule"
        description="Schedules use server-controlled Asia/Kolkata timing and relative period configurations."
        testId="report-schedule-form"
        actions={<Badge variant="neutral">{configurations.length} saved configurations</Badge>}
      >
        <ReportNotice />
        <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
          <div className="min-w-0 space-y-1.5">
            <label htmlFor="report-schedule-config" className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
              Configuration
            </label>
            <NativeSelect
              id="report-schedule-config"
              value={configurationId}
              onChange={(event) => setConfigurationId(event.target.value)}
              data-testid="report-schedule-configuration"
            >
              <option value="">Select configuration</option>
              {configurations.map((configuration) => (
                <option key={configuration.id} value={configuration.id}>
                  {configuration.name}
                </option>
              ))}
            </NativeSelect>
          </div>
          <div className="min-w-0 space-y-1.5">
            <label htmlFor="report-schedule-name" className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
              Schedule name
            </label>
            <Input
              id="report-schedule-name"
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder="Daily finance pack"
              data-testid="report-schedule-name"
            />
          </div>
          <div className="min-w-0 space-y-1.5">
            <label htmlFor="report-schedule-frequency" className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
              Frequency
            </label>
            <NativeSelect
              id="report-schedule-frequency"
              value={frequency}
              onChange={(event) => setFrequency(event.target.value as ReportSchedule["frequency"])}
              data-testid="report-schedule-frequency"
            >
              {FREQUENCIES.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </NativeSelect>
          </div>
          <div className="min-w-0 space-y-1.5">
            <label htmlFor="report-schedule-time" className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
              Time (IST)
            </label>
            <Input
              id="report-schedule-time"
              type="time"
              value={timeIst}
              onChange={(event) => setTimeIst(event.target.value)}
              data-testid="report-schedule-time"
            />
          </div>
          <div className="flex items-end">
            <Button
              className="w-full"
              size="sm"
              disabled={!configurationId || name.trim().length < 2 || creating}
              onClick={() => {
                void onCreateSchedule({ configuration_id: configurationId, name: name.trim(), frequency, time_ist: timeIst, enabled })
                  .then(() => {
                    setName("");
                  });
              }}
              data-testid="report-schedule-create"
            >
              <CalendarClock className="h-3.5 w-3.5" />
              Create schedule
            </Button>
          </div>
        </div>
        <label htmlFor="report-schedule-enabled" className="mt-4 flex items-center gap-2 text-xs text-foreground">
          <input
            id="report-schedule-enabled"
            type="checkbox"
            checked={enabled}
            onChange={(event) => setEnabled(event.target.checked)}
            className="h-4 w-4 rounded border-border text-primary focus:ring-primary/20"
          />
          Enable schedule immediately
        </label>
      </ReportPanel>

      <ReportPanel
        title="Scheduled reports"
        description="Due schedules are materialized by the backend scheduler and emit report lifecycle events."
        testId="report-schedule-list"
        actions={<Badge variant="neutral">{sortedSchedules.length} schedules</Badge>}
      >
        {isLoading ? (
          <p className="py-8 text-center text-sm text-muted-foreground">Loading schedules…</p>
        ) : error ? (
          <ErrorState
            title="Report schedules unavailable"
            message={error instanceof Error ? error.message : "The schedule request failed."}
            onRetry={onRetry}
            testId="report-schedule-error"
          />
        ) : sortedSchedules.length === 0 ? (
          <p className="py-8 text-center text-sm text-muted-foreground">No schedules saved for this merchant.</p>
        ) : (
          <div className="space-y-3">
            {sortedSchedules.map((schedule) => (
              <div
                key={schedule.id}
                className={`rounded-card border p-4 transition-colors ${
                  selectedSchedule?.id === schedule.id ? "border-primary/40 bg-primary-soft/40" : "border-border bg-card"
                }`}
                data-testid="report-schedule-row"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-sm font-semibold text-foreground">{schedule.name}</p>
                    <p className="mt-1 font-mono text-[10px] text-muted-foreground">{schedule.id}</p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant={schedule.enabled ? "success" : "neutral"}>{schedule.enabled ? "enabled" : "paused"}</Badge>
                    <Badge variant="primary">{schedule.frequency}</Badge>
                  </div>
                </div>
                <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
                  <ReportKeyValue label="Scheduled time" value={`${schedule.time_ist} IST`} />
                  <ReportKeyValue label="Next run" value={formatDateTimeIST(schedule.next_run_at)} />
                  <ReportKeyValue label="Last run" value={formatDateTimeIST(schedule.last_run_at)} />
                  <ReportKeyValue label="Last result" value={schedule.last_result ?? "—"} />
                </div>
                <div className="mt-3 flex flex-wrap gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => {
                      onStateChange({ selectedScheduleId: schedule.id });
                      void onPatchSchedule(schedule.id, { enabled: !schedule.enabled });
                    }}
                    data-testid="report-schedule-toggle"
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                    {schedule.enabled ? "Pause" : "Resume"}
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={runningId === schedule.id}
                    onClick={() => void onRunSchedule(schedule.id)}
                    data-testid="report-schedule-run"
                  >
                    <Play className="h-3.5 w-3.5" />
                    Run now
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => onStateChange({ selectedScheduleId: schedule.id })}
                    data-testid="report-schedule-select-runs"
                  >
                    View runs
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </ReportPanel>

      {selectedSchedule ? (
        <ReportPanel
          title={`Schedule runs · ${selectedSchedule.name}`}
          description="Each run records an occurrence key and generated report identifier for idempotency."
          testId="report-schedule-runs"
        >
          {runs && runs.length ? (
            <div className="space-y-2">
              {runs.map((run) => (
                <div key={run.id} className="rounded-lg border border-border p-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="font-mono text-[11px] text-foreground">{run.occurrence_key}</p>
                    <Badge variant={run.run_status === "completed" ? "success" : run.run_status === "failed" ? "danger" : "neutral"}>
                      {run.run_status}
                    </Badge>
                  </div>
                  <p className="mt-1 text-[11px] text-muted-foreground">
                    {formatDateTimeIST(run.started_at)} · report {run.report_id ?? "—"} · {run.error_message ?? "no error"}
                  </p>
                </div>
              ))}
            </div>
          ) : (
            <p className="py-6 text-center text-xs text-muted-foreground">No runs recorded for this schedule yet.</p>
          )}
        </ReportPanel>
      ) : null}
    </div>
  );
}
