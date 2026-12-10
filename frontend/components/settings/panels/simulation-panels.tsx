"use client";

import { useEffect, useState, type ReactNode } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import type { ColumnDef } from "@tanstack/react-table";
import {
  Activity,
  AlertTriangle,
  Ban,
  Download,
  FlaskConical,
  Gauge,
  Pause,
  Play,
  RotateCcw,
  Square,
} from "lucide-react";
import { toast } from "sonner";
import { useConnectionStatus } from "@/components/events/event-stream-provider";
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
  exportSimulationSessions,
  type ScenarioDefinition,
  type ScenarioExecution,
  type SimulationConfig,
  type SimulationConfigPatch,
  type SimulationSession,
  type SimulationSpeed,
} from "@/lib/api/settings-phase15";
import type { SimulationEventRecord as ClientSimulationEventRecord } from "@/lib/api/client";
import { isSimulationActive, simulationQueries } from "@/lib/api/queries";
import { formatDateTimeWithPreferences, formatPaiseWithPreferences } from "@/lib/format";
import { useBackendStatus } from "@/lib/hooks/use-backend-status";
import { useSimulationControls } from "@/lib/hooks/use-simulation-controls";
import { phase15Queries } from "@/lib/settings/queries";
import {
  useCancelScenario,
  useDevAnomalyTrigger,
  usePatchSimulationConfig,
  useQueueScenario,
  useResetCircuitBreaker,
  useRestoreSimulationConfig,
} from "@/lib/settings/simulation-hooks";

function metricRecord(value: unknown): Record<string, unknown> {
  return value && typeof value === "object" ? (value as Record<string, unknown>) : {};
}

function metricNumber(source: unknown, key: string): number {
  const value: unknown = metricRecord(source)[key];
  return typeof value === "number" ? value : 0;
}

function useForm<T>(data: T | undefined): [T | null, (patch: Partial<T>) => void] {
  const [form, setForm] = useState<T | null>(null);
  const [source, setSource] = useState<T | undefined>(undefined);
  if (data !== source) {
    setSource(data);
    setForm(data ?? null);
  }
  return [form, (patch) => setForm((current) => (current ? { ...current, ...patch } : current))];
}

function BpsField({
  label,
  value,
  onChange,
  hint,
}: {
  label: string;
  value: number;
  onChange: (value: number) => void;
  hint?: string;
}) {
  return (
    <SettingsField label={label} hint={hint ?? "Integer basis points; 10000 = 100%."}>
      <Input type="number" min={0} max={10000} step={1} value={value} onChange={(event) => onChange(Number(event.target.value))} />
    </SettingsField>
  );
}

function IntegerField({
  label,
  value,
  onChange,
  min,
  max,
  hint,
}: {
  label: string;
  value: number;
  onChange: (value: number) => void;
  min: number;
  max: number;
  hint?: string;
}) {
  return (
    <SettingsField label={label} hint={hint}>
      <Input type="number" min={min} max={max} step={1} value={value} onChange={(event) => onChange(Number(event.target.value))} />
    </SettingsField>
  );
}

function validateConfig(patch: SimulationConfigPatch): string | null {
  if (patch.min_amount_paise !== undefined && patch.max_amount_paise !== undefined && patch.min_amount_paise > patch.max_amount_paise) {
    return "Minimum amount must not exceed maximum amount (integer paise).";
  }
  if (
    patch.payment_success_bps !== undefined &&
    patch.payment_failure_bps !== undefined &&
    patch.payment_pending_bps !== undefined &&
    patch.payment_success_bps + patch.payment_failure_bps + patch.payment_pending_bps !== 10_000
  ) {
    return "Payment outcome basis points must sum to 10000.";
  }
  if (patch.payment_methods && patch.payment_methods.reduce((sum, item) => sum + item.target_bps, 0) !== 10_000) {
    return "Payment method target basis points must sum to 10000.";
  }
  if (
    patch.partial_refund_min_bps !== undefined &&
    patch.partial_refund_max_bps !== undefined &&
    patch.partial_refund_min_bps > patch.partial_refund_max_bps
  ) {
    return "Partial refund minimum basis points must not exceed maximum.";
  }
  if (
    patch.invoice_paid_bps !== undefined &&
    patch.invoice_overdue_bps !== undefined &&
    patch.invoice_paid_bps + patch.invoice_overdue_bps > 10_000
  ) {
    return "Invoice paid and overdue basis points must not exceed 10000.";
  }
  return null;
}

function ConfigPanelShell({
  title,
  description,
  children,
}: {
  title: string;
  description: string;
  children: ConfigRender;
}) {
  const query = useQuery(phase15Queries.simulationConfig());
  const [form, update] = useForm(query.data);
  const mutation = usePatchSimulationConfig();

  if (query.isError) return <SettingsSurface title={title} description={description}><SettingsError message="Simulation configuration could not be loaded." onRetry={() => void query.refetch()} /></SettingsSurface>;
  if (query.isLoading || !form) return <SettingsSurface title={title} description={description}><SettingsLoading label="Loading simulation configuration" /></SettingsSurface>;

  return (
    <SettingsSurface title={title} description={description}>
      <SettingsCard title="Authoritative configuration" badge={`Version ${form.version}`} description="Changes are validated locally and persisted through the typed simulation config API.">
        {children(form, update, mutation, validateConfig)}
      </SettingsCard>
    </SettingsSurface>
  );
}

type ConfigRender = (
  form: SimulationConfig,
  update: (patch: Partial<SimulationConfig>) => void,
  mutation: ReturnType<typeof usePatchSimulationConfig>,
  validate: typeof validateConfig,
) => ReactNode;

const EVENT_COLUMNS: ColumnDef<ClientSimulationEventRecord>[] = [
  { accessorKey: "event_type", header: "Event", cell: ({ row }) => <Badge variant="neutral" className="max-w-[220px] truncate">{row.original.event_type}</Badge> },
  { accessorKey: "entity_id", header: "Entity", cell: ({ row }) => <span className="block max-w-[180px] truncate font-mono text-[11px] text-muted-foreground">{row.original.entity_id}</span> },
  { accessorKey: "sequence_number", header: "Seq", cell: ({ row }) => <span className="financial-number text-xs">#{row.original.sequence_number}</span> },
  { accessorKey: "occurred_at", header: "Occurred", cell: ({ row }) => <span className="text-xs text-muted-foreground">{formatDateTimeWithPreferences(row.original.occurred_at)}</span> },
];

export function SimulationControlPanel() {
  const { simulation, isLoading, isError } = useBackendStatus();
  const connection = useConnectionStatus();
  const controls = useSimulationControls();
  const metricsQuery = useQuery(simulationQueries.metrics());
  const eventsQuery = useQuery(simulationQueries.events({ limit: 8 }));
  const configQuery = useQuery(phase15Queries.simulationConfig());
  const restore = useRestoreSimulationConfig();
  const reset = useResetCircuitBreaker();
  const [speedOverride, setSpeedOverride] = useState<SimulationSpeed | null>(null);
  const [appliedSpeed, setAppliedSpeed] = useState<SimulationSpeed | null>(null);
  const [restoreOpen, setRestoreOpen] = useState(false);
  const [resetOpen, setResetOpen] = useState(false);
  const savedSpeed = appliedSpeed ?? configQuery.data?.speed ?? simulation?.speed ?? 1;
  const speed = speedOverride ?? savedSpeed;
  const currentStatus = simulation?.status;
  const active = isSimulationActive(currentStatus);
  const busy = controls.isBusy || restore.isPending || reset.isPending;
  const canStart = currentStatus === "stopped" || currentStatus === "error";
  const canPause = currentStatus === "running";
  const canResume = currentStatus === "paused";
  const canStop = Boolean(currentStatus && currentStatus !== "stopped" && currentStatus !== "stopping");
  const errorMessage =
    controls.errorMessage ??
    (isError ? "Backend simulation status is unavailable." : null) ??
    simulation?.last_error_message ??
    (metricsQuery.isError ? "Simulation metrics could not be loaded." : null) ??
    (eventsQuery.isError ? "Simulation events could not be loaded." : null);

  return (
    <SettingsSurface title="Simulation control center" description="Local simulation lifecycle, speed and bounded event controls. Every event is committed before totals refresh.">
      <SettingsCard
        title="Real-time engine"
        badge="Simulated"
        description="Local synthetic simulator. No real payment, refund, settlement or payout is created."
        actions={
          <>
            <Badge variant="ai">Simulated</Badge>
            <Badge variant={active ? "success" : "neutral"} className="whitespace-nowrap">
              <span className={`h-1.5 w-1.5 rounded-full bg-current ${active ? "animate-pulse" : ""}`} />
              {active ? "Live" : isLoading ? "Checking" : currentStatus ?? "Unavailable"}
              {currentStatus === "running" ? <span className="font-normal lowercase">running</span> : null}
            </Badge>
            <Badge variant={connection.state === "CONNECTED" ? "success" : "warning"}>{connection.state}</Badge>
          </>
        }
      >
        {errorMessage ? (
          <div role="alert" className="mb-4 flex items-start gap-2 rounded-lg border border-destructive/20 bg-destructive/5 p-3 text-xs text-destructive">
            <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" /> {errorMessage}
          </div>
        ) : null}

        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_280px]">
          <div className="rounded-lg border border-border bg-secondary/40 p-4">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Lifecycle controls</p>
            <div className="mt-3 flex flex-wrap gap-2">
              <Button size="sm" onClick={() => controls.start.mutate({ speed })} disabled={!canStart || busy}><Play className="h-3.5 w-3.5" /> Start</Button>
              <Button size="sm" variant="secondary" onClick={() => controls.pause.mutate()} disabled={!canPause || busy}><Pause className="h-3.5 w-3.5" /> Pause</Button>
              <Button size="sm" variant="secondary" onClick={() => controls.resume.mutate()} disabled={!canResume || busy}><RotateCcw className="h-3.5 w-3.5" /> Resume</Button>
              <Button size="sm" variant="destructive" onClick={() => controls.stop.mutate()} disabled={!canStop || busy}><Square className="h-3.5 w-3.5" /> Stop</Button>
            </div>
            <div className="mt-4 flex flex-wrap gap-2">
              <Button size="sm" variant="outline" onClick={() => setRestoreOpen(true)} disabled={busy}><RotateCcw className="h-3.5 w-3.5" /> Restore config</Button>
              <Button size="sm" variant="outline" onClick={() => setResetOpen(true)} disabled={busy}><Gauge className="h-3.5 w-3.5" /> Reset breaker</Button>
            </div>
            <p className="mt-3 text-[11px] leading-relaxed text-muted-foreground">
              Controls are local-development only. State is stored in PostgreSQL and published after commit.
            </p>
          </div>
          <div className="rounded-lg border border-border p-4">
            <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground"><Gauge className="h-3.5 w-3.5" /> Event speed</p>
            <div className="mt-3 flex gap-2">
              <SettingsField label="Simulation speed">
                <NativeSelect aria-label="Simulation speed" className="h-8 min-w-0 flex-1 text-xs" value={speed} onChange={(event) => setSpeedOverride(Number(event.target.value) as SimulationSpeed)} disabled={busy}>
                  <option value={1}>1x · standard</option>
                  <option value={2}>2x · fast</option>
                  <option value={5}>5x · stress</option>
                </NativeSelect>
              </SettingsField>
              <div className="self-end">
                <Button size="sm" variant="outline" onClick={() => controls.configure.mutate({ speed }, { onSuccess: () => setAppliedSpeed(speed) })} disabled={speed === savedSpeed || busy}>Apply</Button>
              </div>
            </div>
            <p className="mt-3 text-[11px] text-muted-foreground">
              Interval {simulation?.event_interval_ms ?? "—"} ms · config version {configQuery.data?.version ?? "—"} · display Asia/Kolkata
            </p>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4 xl:grid-cols-8">
          {[
            { label: "Events", value: metricsQuery.data?.total_events_generated ?? simulation?.total_events_generated ?? 0 },
            { label: "Transactions", value: metricsQuery.data?.generated_transactions ?? simulation?.generated_transactions ?? 0 },
            { label: "Operations", value: metricsQuery.data?.generated_operations ?? simulation?.generated_operations ?? 0 },
            { label: "Failed", value: metricsQuery.data?.failed_operations ?? simulation?.failed_operations ?? 0 },
            { label: "Queued", value: metricsQuery.data?.queued_operations ?? simulation?.queued_operations ?? 0 },
            { label: "Refunds", value: metricNumber(metricsQuery.data, "generated_refunds") || metricNumber(simulation, "generated_refunds") },
            { label: "Settlements", value: metricNumber(metricsQuery.data, "generated_settlements") || metricNumber(simulation, "generated_settlements") },
            { label: "Alerts", value: metricNumber(metricsQuery.data, "generated_alerts") || metricNumber(simulation, "generated_alerts") },
          ].map((tile) => (
            <div key={tile.label} className="rounded-lg border border-border bg-muted/40 p-3">
              <p className="text-[11px] text-muted-foreground">{tile.label}</p>
              <p className="financial-number mt-1 text-sm font-semibold">{tile.value}</p>
            </div>
          ))}
        </div>
      </SettingsCard>

      <SettingsCard
        title="Recent simulation events"
        description="Committed simulated events displayed in Asia/Kolkata."
        actions={<Badge variant={active ? "success" : "neutral"}>{active ? "Live" : "Idle"}</Badge>}
        className="overflow-hidden"
      >
        <DataTable columns={EVENT_COLUMNS} data={eventsQuery.data?.items ?? []} isLoading={eventsQuery.isLoading} emptyMessage="No simulated events yet." maxHeight="320px" />
      </SettingsCard>

      <ConfirmActionDialog
        open={restoreOpen}
        onOpenChange={setRestoreOpen}
        title="Restore simulation configuration?"
        description="This resets the saved simulation parameters to backend defaults and creates an audited configuration event."
        confirmLabel="Restore configuration"
        destructive
        pending={restore.isPending}
        onConfirm={() => restore.mutate(undefined, { onSuccess: () => setRestoreOpen(false) })}
      />
      <ConfirmActionDialog
        open={resetOpen}
        onOpenChange={setResetOpen}
        title="Reset circuit breaker?"
        description="This clears the local simulator failure state. It does not alter financial records."
        confirmLabel="Reset breaker"
        pending={reset.isPending}
        onConfirm={() => reset.mutate(undefined, { onSuccess: () => setResetOpen(false) })}
      />
    </SettingsSurface>
  );
}

const transactionConfig: ConfigRender = (form, update, mutation, validate) => {
  const patch = {
    expected_version: form.version,
    speed: form.speed,
    min_amount_paise: form.min_amount_paise,
    max_amount_paise: form.max_amount_paise,
    payment_success_bps: form.payment_success_bps,
    payment_failure_bps: form.payment_failure_bps,
    payment_pending_bps: form.payment_pending_bps,
    max_queued_operations: form.max_queued_operations,
  };
  const error = validate(patch);
  return (
    <>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <SettingsField label="Speed"><NativeSelect value={form.speed} onChange={(event) => update({ speed: Number(event.target.value) as SimulationSpeed })}><option value={1}>1x</option><option value={2}>2x</option><option value={5}>5x</option></NativeSelect></SettingsField>
        <IntegerField label="Minimum amount (paise)" value={form.min_amount_paise} min={100} max={10_000_000} onChange={(min_amount_paise) => update({ min_amount_paise })} />
        <IntegerField label="Maximum amount (paise)" value={form.max_amount_paise} min={100} max={10_000_000} onChange={(max_amount_paise) => update({ max_amount_paise })} />
        <BpsField label="Payment success" value={form.payment_success_bps} onChange={(payment_success_bps) => update({ payment_success_bps })} />
        <BpsField label="Payment failure" value={form.payment_failure_bps} onChange={(payment_failure_bps) => update({ payment_failure_bps })} />
        <BpsField label="Payment pending" value={form.payment_pending_bps} onChange={(payment_pending_bps) => update({ payment_pending_bps })} />
        <IntegerField label="Maximum queued operations" value={form.max_queued_operations} min={20} max={2000} onChange={(max_queued_operations) => update({ max_queued_operations })} />
      </div>
      <p className="mt-3 text-xs text-muted-foreground">Amount preview: {formatPaiseWithPreferences(form.min_amount_paise)} – {formatPaiseWithPreferences(form.max_amount_paise)} · paise stored as integers.</p>
      {error ? <p role="alert" className="mt-3 text-xs text-destructive">{error}</p> : null}
      <div className="mt-4 flex justify-end"><Button type="button" disabled={Boolean(error) || mutation.isPending} onClick={() => mutation.mutate(patch)}>Save transaction configuration</Button></div>
    </>
  );
};

export function TransactionConfigPanel() {
  return <ConfigPanelShell title="Transaction simulation" description="Bounded amount ranges, outcome distribution and queue limits." >{transactionConfig}</ConfigPanelShell>;
}

const paymentMethodsConfig: ConfigRender = (form, update, mutation, validate) => {
  const patch = { expected_version: form.version, payment_methods: form.payment_methods };
  const error = validate(patch);
  return (
    <>
      <div className="space-y-3">
        {form.payment_methods.map((method, index) => (
          <div key={method.method} className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_180px]">
            <SettingsField label="Method">
              <Input value={method.method} readOnly />
            </SettingsField>
            <BpsField label="Target basis points" value={method.target_bps} onChange={(target_bps) => update({
              payment_methods: form.payment_methods.map((item, itemIndex) => itemIndex === index ? { ...item, target_bps } : item),
            })} />
          </div>
        ))}
      </div>
      <div className="mt-4 overflow-x-auto rounded-lg border border-border">
        <table className="w-full min-w-[520px] text-left text-xs">
          <thead className="bg-secondary/80"><tr><th className="px-3 py-2">Method</th><th className="px-3 py-2">Target</th><th className="px-3 py-2">Observed</th><th className="px-3 py-2">Difference</th></tr></thead>
          <tbody>
            {form.observed_payment_methods.map((item) => (
              <tr key={item.method} className="border-t border-border/70">
                <td className="px-3 py-2">{item.method}</td>
                <td className="financial-number px-3 py-2">{item.observed_bps - item.difference_bps} bps</td>
                <td className="financial-number px-3 py-2">{item.observed_bps} bps</td>
                <td className="financial-number px-3 py-2">{item.difference_bps > 0 ? "+" : ""}{item.difference_bps} bps</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {error ? <p role="alert" className="mt-3 text-xs text-destructive">{error}</p> : null}
      <div className="mt-4 flex justify-end"><Button type="button" disabled={Boolean(error) || mutation.isPending} onClick={() => mutation.mutate(patch)}>Save payment distribution</Button></div>
    </>
  );
};

export function PaymentMethodsPanel() {
  return <ConfigPanelShell title="Payment method distribution" description="Target basis points must sum to 10000; observed values come from real seeded records.">{paymentMethodsConfig}</ConfigPanelShell>;
}

const settlementConfig: ConfigRender = (form, update, mutation, validate) => {
  const patch = {
    expected_version: form.version,
    settlement_batch_size: form.settlement_batch_size,
    settlement_delay_seconds: form.settlement_delay_seconds,
    settlement_discrepancy_bps: form.settlement_discrepancy_bps,
  };
  return (
    <>
      <div className="grid gap-4 sm:grid-cols-3">
        <IntegerField label="Batch size" value={form.settlement_batch_size} min={1} max={20} onChange={(settlement_batch_size) => update({ settlement_batch_size })} />
        <IntegerField label="Delay (seconds)" value={form.settlement_delay_seconds} min={0} max={60} onChange={(settlement_delay_seconds) => update({ settlement_delay_seconds })} />
        <BpsField label="Discrepancy" value={form.settlement_discrepancy_bps} onChange={(settlement_discrepancy_bps) => update({ settlement_discrepancy_bps })} hint="Controlled synthetic discrepancy basis points; always reconciled." />
      </div>
      {validate(patch) ? <p role="alert" className="mt-3 text-xs text-destructive">{validate(patch)}</p> : null}
      <div className="mt-4 flex justify-end"><Button type="button" disabled={mutation.isPending} onClick={() => mutation.mutate(patch)}>Save settlement configuration</Button></div>
    </>
  );
};

export function SettlementConfigPanel() {
  return <ConfigPanelShell title="Settlement simulation" description="Deterministic batch creation, delay and reconciled discrepancies.">{settlementConfig}</ConfigPanelShell>;
}

const refundConfig: ConfigRender = (form, update, mutation, validate) => {
  const patch = {
    expected_version: form.version,
    refund_probability_bps: form.refund_probability_bps,
    full_refund_bps: form.full_refund_bps,
    partial_refund_min_bps: form.partial_refund_min_bps,
    partial_refund_max_bps: form.partial_refund_max_bps,
    refund_failure_bps: form.refund_failure_bps,
  };
  const error = validate(patch);
  return (
    <>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <BpsField label="Refund probability" value={form.refund_probability_bps} onChange={(refund_probability_bps) => update({ refund_probability_bps })} />
        <BpsField label="Full refund share" value={form.full_refund_bps} onChange={(full_refund_bps) => update({ full_refund_bps })} />
        <BpsField label="Partial minimum" value={form.partial_refund_min_bps} onChange={(partial_refund_min_bps) => update({ partial_refund_min_bps })} />
        <BpsField label="Partial maximum" value={form.partial_refund_max_bps} onChange={(partial_refund_max_bps) => update({ partial_refund_max_bps })} />
        <BpsField label="Refund failure" value={form.refund_failure_bps} onChange={(refund_failure_bps) => update({ refund_failure_bps })} />
      </div>
      {error ? <p role="alert" className="mt-3 text-xs text-destructive">{error}</p> : null}
      <div className="mt-4 flex justify-end"><Button type="button" disabled={Boolean(error) || mutation.isPending} onClick={() => mutation.mutate(patch)}>Save refund configuration</Button></div>
    </>
  );
};

export function RefundConfigPanel() {
  return <ConfigPanelShell title="Refund simulation" description="Synthetic refund rates and bounds with integer basis points.">{refundConfig}</ConfigPanelShell>;
}

const invoiceConfig: ConfigRender = (form, update, mutation, validate) => {
  const patch = {
    expected_version: form.version,
    invoice_probability_bps: form.invoice_probability_bps,
    invoice_due_days: form.invoice_due_days,
    invoice_paid_bps: form.invoice_paid_bps,
    invoice_overdue_bps: form.invoice_overdue_bps,
    tax_rates_bps: form.tax_rates_bps,
  };
  const error = validate(patch);
  return (
    <>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <BpsField label="Invoice probability" value={form.invoice_probability_bps} onChange={(invoice_probability_bps) => update({ invoice_probability_bps })} />
        <IntegerField label="Due days" value={form.invoice_due_days} min={1} max={90} onChange={(invoice_due_days) => update({ invoice_due_days })} />
        <BpsField label="Paid share" value={form.invoice_paid_bps} onChange={(invoice_paid_bps) => update({ invoice_paid_bps })} />
        <BpsField label="Overdue share" value={form.invoice_overdue_bps} onChange={(invoice_overdue_bps) => update({ invoice_overdue_bps })} />
        <SettingsField label="Tax rates (bps, comma separated)" hint="Integers only; each value is between 0 and 5000.">
          <Input value={form.tax_rates_bps.join(", ")} onChange={(event) => update({
            tax_rates_bps: event.target.value.split(",").map((part) => Number(part.trim())).filter((value) => Number.isInteger(value)),
          })} />
        </SettingsField>
      </div>
      {error ? <p role="alert" className="mt-3 text-xs text-destructive">{error}</p> : null}
      <div className="mt-4 flex justify-end"><Button type="button" disabled={Boolean(error) || form.tax_rates_bps.length === 0 || mutation.isPending} onClick={() => mutation.mutate(patch)}>Save invoice configuration</Button></div>
    </>
  );
};

export function InvoiceConfigPanel() {
  return <ConfigPanelShell title="Invoice simulation" description="Invoice generation, due dates, outcomes and tax-rate evidence.">{invoiceConfig}</ConfigPanelShell>;
}

export function ScenariosPanel() {
  const definitionsQuery = useQuery(phase15Queries.scenarioDefinitions());
  const executionsQuery = useQuery(phase15Queries.scenarioExecutions({ page: 1, page_size: 10 }));
  const configQuery = useQuery(phase15Queries.simulationConfig());
  const statusQuery = useQuery(simulationQueries.status());
  const queue = useQueueScenario();
  const cancel = useCancelScenario();
  const [preview, setPreview] = useState<ScenarioDefinition | null>(null);
  const [pendingRun, setPendingRun] = useState<ScenarioDefinition | null>(null);
  const [activeId, setActiveId] = useState<string | null>(null);
  const activeQuery = useQuery({
    ...phase15Queries.scenarioExecution(activeId ?? ""),
    enabled: Boolean(activeId),
  });

  const refetchExecutions = executionsQuery.refetch;
  useEffect(() => {
    const status: string | undefined = activeQuery.data?.status;
    if (!status || !["completed", "failed", "cancelled"].includes(status)) return;
    void refetchExecutions();
  }, [activeQuery.data?.id, activeQuery.data?.status, refetchExecutions]);

  const activeScenario = executionsQuery.data?.items.find((item: ScenarioExecution) => ["pending", "running"].includes(item.status));
  const engineActive = isSimulationActive(statusQuery.data?.status);
  const blocked = engineActive || Boolean(activeScenario) || configQuery.data === undefined;

  return (
    <SettingsSurface title="Scenario library" description="Eleven deterministic, bounded scenarios with preview, confirmation, execution tracking and cancellation.">
      <SettingsCard title="Available scenarios" badge={`${definitionsQuery.data?.total ?? 0} definitions`} description="A scenario temporarily patches simulation configuration and restores the previous snapshot when it finishes.">
        {activeScenario ? (
          <div role="status" className="mb-4 flex items-center gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-warning">
            <Activity className="h-3.5 w-3.5" /> Active scenario {activeScenario.scenario_type} is {activeScenario.status}. Only one scenario may run at a time.
          </div>
        ) : null}
        {definitionsQuery.isLoading ? <SettingsLoading label="Loading scenario definitions" /> : null}
        {definitionsQuery.isError ? <SettingsError message="Scenario definitions could not be loaded." onRetry={() => void definitionsQuery.refetch()} /> : null}
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {(definitionsQuery.data?.items ?? []).map((definition) => (
            <div key={definition.id} className="flex flex-col rounded-lg border border-border bg-secondary/30 p-3">
              <div className="flex items-start justify-between gap-2">
                <p className="text-sm font-semibold text-foreground">{definition.name}</p>
                <Badge variant={definition.anomaly_required ? "warning" : "neutral"}>{definition.category}</Badge>
              </div>
              <p className="mt-1 text-xs leading-relaxed text-muted-foreground">{definition.description}</p>
              <p className="mt-2 text-[11px] text-muted-foreground">Est. operations: {definition.estimated_operations} · speed {definition.default_speed}x</p>
              <div className="mt-3 flex flex-wrap gap-2">
                <Button type="button" size="sm" variant="secondary" onClick={() => setPreview(definition)}>Preview</Button>
                <Button type="button" size="sm" disabled={blocked} onClick={() => setPendingRun(definition)}>Run scenario</Button>
              </div>
            </div>
          ))}
        </div>
        {engineActive ? <p role="status" className="mt-3 text-xs text-warning">Scenarios are disabled while the main engine is running. Stop it first.</p> : null}
      </SettingsCard>

      {activeId && activeQuery.data ? (
        <SettingsCard title="Execution detail" badge={activeQuery.data.status} description="Polled only while pending or running.">
          <KeyValueList
            items={[
              { label: "Execution", value: activeQuery.data.id },
              { label: "Scenario", value: activeQuery.data.scenario_type },
              { label: "Requested operations", value: activeQuery.data.requested_operations },
              { label: "Speed", value: `${activeQuery.data.speed}x` },
              { label: "Simulation run", value: activeQuery.data.simulation_run_id ?? "—" },
              { label: "Generated refs", value: activeQuery.data.generated_record_refs.length },
              { label: "Confirmation accepted", value: activeQuery.data.confirmation_accepted ? "Yes" : "No" },
              { label: "Created", value: formatDateTimeWithPreferences(activeQuery.data.created_at) },
            ]}
          />
          {["pending", "running"].includes(activeQuery.data.status) ? (
            <div className="mt-4"><Button type="button" variant="destructive" size="sm" onClick={() => cancel.mutate(activeQuery.data!.id)} disabled={cancel.isPending}><Ban className="h-3.5 w-3.5" /> Cancel scenario</Button></div>
          ) : null}
          {activeQuery.data.failure_message ? <p role="alert" className="mt-3 text-xs text-destructive">{activeQuery.data.failure_message}</p> : null}
        </SettingsCard>
      ) : null}

      <SettingsCard title="Recent executions" description="Real scenario execution records only.">
        <div className="divide-y divide-border rounded-lg border border-border">
          {(executionsQuery.data?.items ?? []).map((execution: ScenarioExecution) => (
            <button key={execution.id} type="button" className="flex w-full flex-wrap items-center justify-between gap-2 px-3 py-2 text-left transition-colors hover:bg-muted/40" onClick={() => setActiveId(execution.id)}>
              <span className="text-sm text-foreground">{execution.scenario_type}</span>
              <span className="flex items-center gap-2"><Badge variant="neutral">{execution.status}</Badge><span className="text-[11px] text-muted-foreground">{formatDateTimeWithPreferences(execution.created_at)}</span></span>
            </button>
          ))}
          {executionsQuery.data?.total === 0 ? <p className="px-3 py-4 text-xs text-muted-foreground">No scenario executions yet.</p> : null}
        </div>
      </SettingsCard>

      <ConfirmActionDialog
        open={Boolean(preview)}
        onOpenChange={(open) => !open && setPreview(null)}
        title={preview ? `Preview: ${preview.name}` : "Preview"}
        description={preview?.expected_behavior ?? ""}
        confirmLabel="Close preview"
        onConfirm={() => setPreview(null)}
      />
      {preview ? (
        <SettingsCard title="Scenario limitations" description="Review before running.">
          <ul className="list-disc space-y-1 pl-5 text-xs text-muted-foreground">{preview.limitations.map((item) => <li key={item}>{item}</li>)}</ul>
          <p className="mt-3 text-xs text-muted-foreground">Effects: {preview.supported_effects.join(", ")} · anomaly required: {preview.anomaly_required ? "yes" : "no"}</p>
          <details className="mt-3 text-xs text-muted-foreground"><summary>Configuration patch</summary><pre className="mt-2 overflow-x-auto rounded-lg bg-muted/60 p-3">{JSON.stringify(preview.config_patch, null, 2)}</pre></details>
        </SettingsCard>
      ) : null}
      <ConfirmActionDialog
        open={Boolean(pendingRun)}
        onOpenChange={(open) => !open && setPendingRun(null)}
        title={pendingRun ? `Run ${pendingRun.name}?` : "Run scenario?"}
        description="This is a local synthetic demonstration. It temporarily changes simulation configuration and creates bounded financial records."
        confirmLabel="Confirm and run"
        pending={queue.isPending}
        onConfirm={() => {
          if (!pendingRun || !configQuery.data) return;
          queue.mutate(
            {
              scenario_type: pendingRun.id as Parameters<typeof queue.mutate>[0]["scenario_type"],
              duration_seconds: 10,
              max_operations: pendingRun.default_max_operations,
              speed: pendingRun.default_speed,
              confirm: true,
              expected_version: configQuery.data.version,
            },
            {
              onSuccess: (result) => {
                setActiveId(result.id);
                setPendingRun(null);
              },
            },
          );
        }}
      />
    </SettingsSurface>
  );
}

type SessionFilterState = {
  page: number;
  page_size: number;
  status: string;
  start_date: string;
  end_date: string;
  speed: string;
  requested_by: string;
};

const SESSION_FILTER_KEYS: (keyof SessionFilterState)[] = [
  "page",
  "page_size",
  "status",
  "start_date",
  "end_date",
  "speed",
  "requested_by",
];
const SESSION_STATUSES = ["running", "paused", "stopped", "completed", "error"];
const SESSION_SPEEDS = ["1", "2", "5"];

function positiveParam(value: string | null, fallback: number, max: number): number {
  if (value === null) return fallback;
  const parsed = Number(value);
  return Number.isInteger(parsed) && parsed >= 1 && parsed <= max ? parsed : fallback;
}

function dateParam(value: string | null): string {
  return value && /^\d{4}-\d{2}-\d{2}$/.test(value) ? value : "";
}

function readSessionFilters(params: URLSearchParams): SessionFilterState {
  const status = params.get("status") ?? "all";
  const speed = params.get("speed") ?? "all";
  return {
    page: positiveParam(params.get("page"), 1, 10_000),
    page_size: positiveParam(params.get("page_size"), 25, 200),
    status: status === "all" || SESSION_STATUSES.includes(status) ? status : "all",
    start_date: dateParam(params.get("start_date")),
    end_date: dateParam(params.get("end_date")),
    speed: speed === "all" || SESSION_SPEEDS.includes(speed) ? speed : "all",
    requested_by: (params.get("requested_by") ?? "").slice(0, 64),
  };
}

export function SessionsPanel() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const filters = readSessionFilters(searchParams);
  const [selected, setSelected] = useState<string | null>(null);
  const columns: ColumnDef<SimulationSession>[] = [
    { accessorKey: "id", header: "Run", cell: ({ row }) => <button type="button" className="font-mono text-[11px] text-primary hover:underline" onClick={() => setSelected(row.original.id)}>{row.original.id}</button> },
    { accessorKey: "status", header: "Status", cell: ({ row }) => <Badge variant={row.original.status === "running" ? "success" : "neutral"}>{row.original.status}</Badge> },
    { accessorKey: "speed_multiplier", header: "Speed", cell: ({ row }) => <span className="financial-number">{row.original.speed_multiplier}x</span> },
    { accessorKey: "generated_events", header: "Events", cell: ({ row }) => <span className="financial-number">{row.original.generated_events}</span> },
    { accessorKey: "failed_operations", header: "Failed", cell: ({ row }) => <span className="financial-number">{row.original.failed_operations}</span> },
    { accessorKey: "started_at", header: "Started", cell: ({ row }) => <span className="text-xs text-muted-foreground">{formatDateTimeWithPreferences(row.original.started_at)}</span> },
  ];

  const updateFilters = (patch: Partial<SessionFilterState>, resetPage = true) => {
    const merged: SessionFilterState = { ...filters, ...patch, page: resetPage ? 1 : (patch.page ?? filters.page) };
    const next = new URLSearchParams(searchParams.toString());
    if (!next.has("view")) next.set("view", "sessions");
    for (const key of SESSION_FILTER_KEYS) {
      const value = merged[key];
      const text = String(value);
      const isDefault =
        (key === "status" && value === "all") ||
        (key === "speed" && value === "all") ||
        (key === "page" && value === 1) ||
        (key === "page_size" && value === 25) ||
        (key === "start_date" && !text) ||
        (key === "end_date" && !text) ||
        (key === "requested_by" && !text);
      if (isDefault) next.delete(key);
      else next.set(key, text);
    }
    router.replace(`${pathname}?${next.toString()}`, { scroll: false });
  };

  const serverFilters = {
    page: filters.page,
    page_size: filters.page_size,
    status: filters.status,
    start_date: filters.start_date || undefined,
    end_date: filters.end_date || undefined,
    speed: filters.speed === "all" ? undefined : Number(filters.speed),
    requested_by: filters.requested_by || undefined,
  };
  const query = useQuery(phase15Queries.sessions(serverFilters));
  const detailQuery = useQuery({ ...phase15Queries.session(selected ?? ""), enabled: Boolean(selected) });
  const items = query.data?.items ?? [];

  return (
    <SettingsSurface title="Simulation sessions" description="Real simulation run history from PostgreSQL with server-side filters and paging.">
      <SettingsCard
        title="Run history"
        badge={`${query.data?.total ?? 0} runs`}
        actions={<Button type="button" size="sm" variant="outline" onClick={async () => {
          try {
            const result = await exportSimulationSessions({
              status: serverFilters.status,
              start_date: serverFilters.start_date,
              end_date: serverFilters.end_date,
              speed: serverFilters.speed,
              requested_by: serverFilters.requested_by,
            });
            const blob = new Blob([result.csv], { type: result.contentType });
            const url = URL.createObjectURL(blob);
            const link = document.createElement("a");
            link.href = url;
            link.download = result.filename;
            document.body.appendChild(link);
            link.click();
            link.remove();
            URL.revokeObjectURL(url);
            toast.success("Session export prepared");
          } catch (error) {
            toast.error("Session export unavailable", { description: error instanceof Error ? error.message : "Backend endpoint is not available." });
          }
        }}><Download className="h-3.5 w-3.5" /> Export</Button>}
      >
        <div className="mb-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-5">
          <label className="text-xs text-muted-foreground">
            Status
            <NativeSelect className="mt-1 w-full" aria-label="Session status filter" value={filters.status} onChange={(event) => updateFilters({ status: event.target.value })}>
              <option value="all">All statuses</option>
              {SESSION_STATUSES.map((value) => <option key={value} value={value}>{value}</option>)}
            </NativeSelect>
          </label>
          <label className="text-xs text-muted-foreground">
            Speed
            <NativeSelect className="mt-1 w-full" aria-label="Session speed filter" value={filters.speed} onChange={(event) => updateFilters({ speed: event.target.value })}>
              <option value="all">All speeds</option>
              {SESSION_SPEEDS.map((value) => <option key={value} value={value}>{value}x</option>)}
            </NativeSelect>
          </label>
          <label className="text-xs text-muted-foreground">
            Start date
            <Input className="mt-1 w-full" type="date" aria-label="Session start date" value={filters.start_date} onChange={(event) => updateFilters({ start_date: event.target.value })} />
          </label>
          <label className="text-xs text-muted-foreground">
            End date
            <Input className="mt-1 w-full" type="date" aria-label="Session end date" value={filters.end_date} onChange={(event) => updateFilters({ end_date: event.target.value })} />
          </label>
          <label className="text-xs text-muted-foreground">
            Requested by
            <Input
              className="mt-1 w-full"
              aria-label="Session requested by"
              value={filters.requested_by}
              maxLength={64}
              placeholder="All users"
              onChange={(event) => updateFilters({ requested_by: event.target.value })}
            />
          </label>
        </div>
        {query.isError ? <SettingsError message="Simulation sessions could not be loaded." onRetry={() => void query.refetch()} /> : null}
        <DataTable
          columns={columns}
          data={items}
          isLoading={query.isLoading}
          emptyMessage="No simulation sessions yet."
          page={filters.page}
          pageSize={filters.page_size}
          total={query.data?.total}
          onPageChange={(nextPage) => updateFilters({ page: nextPage }, false)}
        />
      </SettingsCard>
      {detailQuery.data ? (
        <SettingsCard title="Session detail" badge={detailQuery.data.status}>
          <KeyValueList
            items={[
              { label: "Run ID", value: detailQuery.data.id },
              { label: "Transactions", value: detailQuery.data.generated_transactions },
              { label: "Operations", value: detailQuery.data.generated_operations },
              { label: "Events", value: detailQuery.data.generated_events },
              { label: "Refunds", value: detailQuery.data.generated_refunds },
              { label: "Settlements", value: detailQuery.data.generated_settlements },
              { label: "Invoices", value: detailQuery.data.generated_invoices },
              { label: "Alerts", value: detailQuery.data.generated_alerts },
              { label: "Phase 15 metrics", value: detailQuery.data.phase15_metrics_tracked ? "Tracked" : "Legacy" },
              { label: "Stop reason", value: detailQuery.data.stop_reason ?? "—" },
            ]}
          />
        </SettingsCard>
      ) : null}
    </SettingsSurface>
  );
}

export function LiveMonitorPanel() {
  const query = useQuery(phase15Queries.liveMonitor());
  const trigger = useDevAnomalyTrigger();
  const [scenario, setScenario] = useState<"settlement_discrepancy" | "refund_spike" | "fee_variance">("settlement_discrepancy");
  const [open, setOpen] = useState(false);

  if (query.isError) return <SettingsSurface title="Live monitor" description="Committed simulation state and recent events."><SettingsError message="Live monitor could not be loaded." onRetry={() => void query.refetch()} /></SettingsSurface>;
  if (query.isLoading || !query.data) return <SettingsSurface title="Live monitor" description="Committed simulation state and recent events."><SettingsLoading label="Loading live monitor" /></SettingsSurface>;

  const monitor = query.data;
  const eventColumns: ColumnDef<(typeof monitor.recent_events)[number]>[] = [
    { accessorKey: "event_type", header: "Event", cell: ({ row }) => <Badge variant="neutral">{row.original.event_type}</Badge> },
    { accessorKey: "entity_id", header: "Entity", cell: ({ row }) => <span className="font-mono text-[11px]">{row.original.entity_id}</span> },
    { accessorKey: "sequence_number", header: "Seq", cell: ({ row }) => <span className="financial-number">#{row.original.sequence_number}</span> },
    { accessorKey: "occurred_at", header: "Occurred", cell: ({ row }) => <span className="text-xs text-muted-foreground">{formatDateTimeWithPreferences(row.original.occurred_at)}</span> },
  ];

  return (
    <SettingsSurface title="Live monitor" description="Database-backed simulation state, metrics and committed event feed.">
      <SettingsCard title="Current state" badge={monitor.status.status} actions={<Badge variant={monitor.status.status === "running" ? "success" : "neutral"}>{monitor.status.status === "running" ? "Live" : "Idle"}</Badge>}>
        <KeyValueList
          items={[
            { label: "Speed", value: `${monitor.config.speed}x` },
            { label: "Events", value: monitor.metrics.total_events_generated },
            { label: "Transactions", value: monitor.metrics.generated_transactions },
            { label: "Operations", value: monitor.metrics.generated_operations },
            { label: "Failed", value: monitor.metrics.failed_operations },
            { label: "Queued", value: monitor.metrics.queued_operations },
            { label: "Breaker", value: monitor.metrics.circuit_breaker_state },
            { label: "Uptime", value: `${monitor.metrics.uptime_seconds}s` },
          ]}
        />
        <div className="mt-4 space-y-1">
          <StatusLine label="Database pool" status={`${monitor.metrics.db_pool.checked_out}/${monitor.metrics.db_pool.size}`} detail="checked out / size" />
          <StatusLine label="Recovery" status={monitor.status.recovery_status} />
        </div>
      </SettingsCard>
      <SettingsCard title="Recent committed events" description="Read from the authoritative event repository.">
        <DataTable columns={eventColumns} data={monitor.recent_events} emptyMessage="No events yet." maxHeight="320px" />
      </SettingsCard>
      <SettingsCard title="Developer anomaly trigger" description="Schedules a bounded anomaly operation on the active run.">
        <div className="flex flex-wrap items-center gap-2">
          <NativeSelect aria-label="Anomaly scenario" value={scenario} onChange={(event) => setScenario(event.target.value as typeof scenario)}>
            <option value="settlement_discrepancy">Settlement discrepancy</option>
            <option value="refund_spike">Refund spike</option>
            <option value="fee_variance">Fee variance</option>
          </NativeSelect>
          <Button type="button" size="sm" variant="outline" onClick={() => setOpen(true)}><FlaskConical className="h-3.5 w-3.5" /> Trigger</Button>
        </div>
      </SettingsCard>
      <ConfirmActionDialog
        open={open}
        onOpenChange={setOpen}
        title="Trigger synthetic anomaly?"
        description="This schedules a simulated anomaly operation. It is not a confirmed fraud or compliance finding."
        confirmLabel="Trigger anomaly"
        pending={trigger.isPending}
        onConfirm={() => trigger.mutate(scenario, { onSuccess: () => setOpen(false) })}
      />
    </SettingsSurface>
  );
}

