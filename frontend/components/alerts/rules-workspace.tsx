"use client";

import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Play, RotateCcw, Save } from "lucide-react";
import { toast } from "sonner";
import { AlertNotice, humanize } from "@/components/alerts/alerts-primitives";
import { ErrorState } from "@/components/shared/error-state";
import { StatusBadge } from "@/components/shared/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { Sheet, SheetBody, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { ApiError } from "@/lib/api/client";
import type { AlertRule } from "@/lib/api/alerts";
import { alertQueries, patchAlertRuleWithInvalidation, restoreAlertRuleWithInvalidation } from "@/lib/api/queries";
import {
  ALERT_EVALUATION_WINDOWS,
  ALERT_METRICS,
  ALERT_OPERATORS,
  ALERT_SEVERITIES,
  type AlertUrlState,
} from "@/lib/data/alerts";
import { formatDateTimeIST } from "@/lib/format";

type RuleForm = {
  name: string;
  description: string;
  metric: string;
  operator: string;
  thresholdValue: string;
  thresholdBps: string;
  evaluationWindow: string;
  minSampleSize: string;
  severity: string;
  cooldownMinutes: string;
  enabled: boolean;
};

function formFromRule(rule: AlertRule): RuleForm {
  return {
    name: rule.name,
    description: rule.description,
    metric: rule.metric,
    operator: rule.operator,
    thresholdValue: String(rule.threshold_value),
    thresholdBps: rule.threshold_bps === null || rule.threshold_bps === undefined ? "" : String(rule.threshold_bps),
    evaluationWindow: rule.evaluation_window,
    minSampleSize: String(rule.min_sample_size),
    severity: rule.severity,
    cooldownMinutes: String(rule.cooldown_minutes),
    enabled: rule.enabled,
  };
}

function integer(value: string, fallback: number): number {
  const parsed = Math.trunc(Number(value));
  return Number.isSafeInteger(parsed) ? parsed : fallback;
}

type RulesWorkspaceProps = {
  state: AlertUrlState;
  onStateChange: (patch: Partial<AlertUrlState>) => void;
  rules?: AlertRule[];
  isLoading: boolean;
  isError: boolean;
  error: unknown;
  onRetry: () => void;
};

export function RulesWorkspace({ state, onStateChange, rules, isLoading, isError, error, onRetry }: RulesWorkspaceProps) {
  const queryClient = useQueryClient();
  const selectedRule = rules?.find((rule) => rule.id === state.selectedRuleId);
  const [formOverride, setFormOverride] = useState<{ ruleId: string; form: RuleForm } | null>(null);
  const form = selectedRule
    ? formOverride?.ruleId === selectedRule.id
      ? formOverride.form
      : formFromRule(selectedRule)
    : null;

  const updateForm = (patch: Partial<RuleForm>) => {
    if (!selectedRule || !form) return;
    setFormOverride({ ruleId: selectedRule.id, form: { ...form, ...patch } });
  };

  const versionsQuery = useQuery({
    ...alertQueries.ruleVersions(state.selectedRuleId),
    enabled: Boolean(state.selectedRuleId),
  });
  const previewQuery = useQuery({
    ...alertQueries.rulePreview(state.selectedRuleId),
    enabled: Boolean(state.selectedRuleId),
  });

  const save = useMutation({
    mutationFn: ({ ruleId, patch }: { ruleId: string; patch: Parameters<typeof patchAlertRuleWithInvalidation>[2] }) =>
      patchAlertRuleWithInvalidation(queryClient, ruleId, patch),
    onSuccess: () => toast.success("Rule configuration saved", { description: "Rule versions and alert evaluations will refresh from PostgreSQL." }),
    onError: (saveError) =>
      toast.error("Could not save rule", { description: saveError instanceof ApiError ? saveError.message : "The rule API could not be reached." }),
  });
  const restore = useMutation({
    mutationFn: (ruleId: string) => restoreAlertRuleWithInvalidation(queryClient, ruleId),
    onSuccess: () => toast.success("Rule restored to defaults"),
    onError: (restoreError) =>
      toast.error("Could not restore rule", { description: restoreError instanceof ApiError ? restoreError.message : "The rule API could not be reached." }),
  });
  const previewRows = useMemo(() => previewQuery.data?.matches ?? [], [previewQuery.data]);

  const closeSheet = () => onStateChange({ selectedRuleId: "" });

  return (
    <div className="space-y-4">
      <AlertNotice />
      {isError ? (
        <ErrorState
          title="Alert rules unavailable"
          message={error instanceof ApiError ? error.message : "The rule API could not be reached."}
          onRetry={onRetry}
        />
      ) : (
        <Card className="overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border px-4 py-3">
            <div>
              <p className="text-sm font-semibold text-foreground">Detection rules</p>
              <p className="text-[11px] text-muted-foreground">Thresholds and evaluation windows are fixed to supported deterministic metrics.</p>
            </div>
            <Badge variant="primary">{rules?.length ?? 0} configured</Badge>
          </div>
          <div className="thin-scrollbar overflow-x-auto">
            <table className="w-full min-w-[900px] border-collapse text-left text-xs">
              <thead className="bg-secondary/95">
                <tr>
                  {["Rule", "Metric", "Threshold", "Window", "Sample", "Severity", "Cooldown", "Status", "Last evaluation"].map((heading) => (
                    <th key={heading} className="border-b border-border px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
                      {heading}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {isLoading ? (
                  <tr><td colSpan={9} className="px-4 py-8 text-center text-muted-foreground">Loading rules…</td></tr>
                ) : (rules ?? []).length === 0 ? (
                  <tr><td colSpan={9} className="px-4 py-8 text-center text-muted-foreground">No rules available.</td></tr>
                ) : (
                  rules?.map((rule) => (
                    <tr key={rule.id} className="border-b border-border/70 last:border-0 hover:bg-muted/40">
                      <td className="px-4 py-3">
                        <button
                          type="button"
                          className="block max-w-[240px] truncate text-left font-semibold text-primary hover:underline"
                          onClick={() => onStateChange({ selectedRuleId: rule.id })}
                        >
                          {rule.name}
                        </button>
                        <span className="text-[10px] text-muted-foreground">{humanize(rule.category)}</span>
                      </td>
                      <td className="px-4 py-3 text-muted-foreground">{humanize(rule.metric)}</td>
                      <td className="financial-number px-4 py-3">
                        {rule.threshold_bps !== null && rule.threshold_bps !== undefined
                          ? `${rule.threshold_bps} bps`
                          : rule.threshold_value.toLocaleString("en-IN")}
                      </td>
                      <td className="px-4 py-3">{rule.evaluation_window}</td>
                      <td className="px-4 py-3">{rule.min_sample_size}</td>
                      <td className="px-4 py-3"><StatusBadge status={rule.severity} /></td>
                      <td className="px-4 py-3">{rule.cooldown_minutes}m</td>
                      <td className="px-4 py-3"><StatusBadge status={rule.enabled ? "active" : "stopped"} /></td>
                      <td className="px-4 py-3 text-muted-foreground">{formatDateTimeIST(rule.last_evaluated_at)}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      <Sheet open={Boolean(selectedRule && form)} onOpenChange={(open) => !open && closeSheet()}>
        <SheetContent className="max-w-xl">
          <SheetHeader>
            <SheetTitle>Configure {selectedRule?.name ?? "rule"}</SheetTitle>
            <SheetDescription>
              {selectedRule?.rule_key} · {selectedRule?.rule_version} · changes create a new immutable version.
            </SheetDescription>
          </SheetHeader>
          <SheetBody className="space-y-5">
            {form && selectedRule ? (
              <>
                <div className="grid gap-3 sm:grid-cols-2">
                  <label className="space-y-1.5">
                    <span className="text-[11px] font-medium text-muted-foreground">Name</span>
                    <Input value={form.name} onChange={(event) => updateForm({ name: event.target.value })} />
                  </label>
                  <label className="space-y-1.5">
                    <span className="text-[11px] font-medium text-muted-foreground">Severity</span>
                    <NativeSelect value={form.severity} onChange={(event) => updateForm({ severity: event.target.value })}>
                      {ALERT_SEVERITIES.map((severity) => <option key={severity} value={severity}>{humanize(severity)}</option>)}
                    </NativeSelect>
                  </label>
                </div>
                <label className="block space-y-1.5">
                  <span className="text-[11px] font-medium text-muted-foreground">Description</span>
                  <Input value={form.description} onChange={(event) => updateForm({ description: event.target.value })} />
                </label>
                <div className="grid gap-3 sm:grid-cols-2">
                  <label className="space-y-1.5">
                    <span className="text-[11px] font-medium text-muted-foreground">Metric</span>
                    <NativeSelect value={form.metric} onChange={(event) => updateForm({ metric: event.target.value })}>
                      {ALERT_METRICS.map((metric) => <option key={metric} value={metric}>{humanize(metric)}</option>)}
                    </NativeSelect>
                  </label>
                  <label className="space-y-1.5">
                    <span className="text-[11px] font-medium text-muted-foreground">Operator</span>
                    <NativeSelect value={form.operator} onChange={(event) => updateForm({ operator: event.target.value })}>
                      {ALERT_OPERATORS.map((operator) => <option key={operator} value={operator}>{operator}</option>)}
                    </NativeSelect>
                  </label>
                  <label className="space-y-1.5">
                    <span className="text-[11px] font-medium text-muted-foreground">Threshold value</span>
                    <Input type="number" min={0} value={form.thresholdValue} onChange={(event) => updateForm({ thresholdValue: event.target.value })} />
                  </label>
                  <label className="space-y-1.5">
                    <span className="text-[11px] font-medium text-muted-foreground">Threshold bps</span>
                    <Input type="number" placeholder="Optional" value={form.thresholdBps} onChange={(event) => updateForm({ thresholdBps: event.target.value })} />
                  </label>
                  <label className="space-y-1.5">
                    <span className="text-[11px] font-medium text-muted-foreground">Evaluation window</span>
                    <NativeSelect value={form.evaluationWindow} onChange={(event) => updateForm({ evaluationWindow: event.target.value })}>
                      {ALERT_EVALUATION_WINDOWS.map((window) => <option key={window} value={window}>{window}</option>)}
                    </NativeSelect>
                  </label>
                  <label className="space-y-1.5">
                    <span className="text-[11px] font-medium text-muted-foreground">Minimum sample size</span>
                    <Input type="number" min={1} value={form.minSampleSize} onChange={(event) => updateForm({ minSampleSize: event.target.value })} />
                  </label>
                  <label className="space-y-1.5">
                    <span className="text-[11px] font-medium text-muted-foreground">Cooldown minutes</span>
                    <Input type="number" min={0} value={form.cooldownMinutes} onChange={(event) => updateForm({ cooldownMinutes: event.target.value })} />
                  </label>
                  <label className="flex items-end gap-2 pb-2 text-xs text-foreground">
                    <input
                      type="checkbox"
                      className="h-4 w-4 accent-blue-600"
                      checked={form.enabled}
                      onChange={(event) => updateForm({ enabled: event.target.checked })}
                    />
                    Rule enabled
                  </label>
                </div>

                <div className="flex flex-wrap gap-2">
                  <Button
                    size="sm"
                    disabled={save.isPending}
                    onClick={() =>
                      save.mutate({
                        ruleId: selectedRule.id,
                        patch: {
                          name: form.name,
                          description: form.description,
                          metric: form.metric,
                          operator: form.operator,
                          threshold_value: integer(form.thresholdValue, selectedRule.threshold_value),
                          threshold_bps: form.thresholdBps ? integer(form.thresholdBps, selectedRule.threshold_bps ?? 0) : null,
                          evaluation_window: form.evaluationWindow,
                          min_sample_size: integer(form.minSampleSize, selectedRule.min_sample_size),
                          severity: form.severity,
                          cooldown_minutes: integer(form.cooldownMinutes, selectedRule.cooldown_minutes),
                          enabled: form.enabled,
                        },
                      })
                    }
                  >
                    <Save className="h-3.5 w-3.5" />
                    Save configuration
                  </Button>
                  <Button variant="secondary" size="sm" disabled={previewQuery.isFetching} onClick={() => void previewQuery.refetch()}>
                    <Play className="h-3.5 w-3.5" />
                    Test rule
                  </Button>
                  <Button variant="ghost" size="sm" disabled={restore.isPending} onClick={() => restore.mutate(selectedRule.id)}>
                    <RotateCcw className="h-3.5 w-3.5" />
                    Restore default
                  </Button>
                </div>

                <Card>
                  <CardHeader>
                    <CardTitle className="text-sm">Latest test preview</CardTitle>
                    <CardDescription>Deterministic observations evaluated without changing financial records.</CardDescription>
                  </CardHeader>
                  <CardContent>
                    {previewQuery.isError ? (
                      <p className="text-xs text-destructive">Rule preview unavailable.</p>
                    ) : previewQuery.data ? (
                      <div className="space-y-2">
                        <Badge variant="neutral">{previewQuery.data.observations_evaluated} observations</Badge>
                        <p className="text-xs text-muted-foreground">{previewQuery.data.matches.length} matching records in the current evaluation window.</p>
                      </div>
                    ) : (
                      <p className="text-xs text-muted-foreground">Run a test to preview matches.</p>
                    )}
                    {previewRows.length ? (
                      <div className="thin-scrollbar mt-3 max-h-40 overflow-y-auto rounded-lg border border-border">
                        {previewRows.map((row, index) => (
                          <div key={index} className="border-b border-border/70 px-3 py-2 text-[11px] text-muted-foreground last:border-0">
                            {Object.entries(row).slice(0, 4).map(([key, value]) => `${humanize(key)}: ${String(value)}`).join(" · ")}
                          </div>
                        ))}
                      </div>
                    ) : null}
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <CardTitle className="text-sm">Version history</CardTitle>
                    <CardDescription>Authoritative rule configuration snapshots.</CardDescription>
                  </CardHeader>
                  <CardContent>
                    {versionsQuery.data?.length ? (
                      <div className="space-y-2">
                        {versionsQuery.data.map((version) => (
                          <div key={version.id} className="flex items-center justify-between gap-3 rounded-lg border border-border px-3 py-2 text-[11px]">
                            <span className="font-medium text-foreground">v{version.version} · {version.actor}</span>
                            <span className="text-muted-foreground">{formatDateTimeIST(version.created_at)}</span>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <p className="text-xs text-muted-foreground">No prior versions.</p>
                    )}
                  </CardContent>
                </Card>
              </>
            ) : null}
          </SheetBody>
        </SheetContent>
      </Sheet>
    </div>
  );
}
