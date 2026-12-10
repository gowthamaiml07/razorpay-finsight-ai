"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AlertCircle, CheckCircle2, ShieldCheck } from "lucide-react";
import { toast } from "sonner";
import { BackendConnectionCard } from "@/components/dashboard/backend-connection-card";
import { useConnectionStatus } from "@/components/events/event-stream-provider";
import {
  ConfirmActionDialog,
  KeyValueList,
  SettingsCard,
  SettingsError,
  SettingsField,
  SettingsLoading,
  SettingsSurface,
} from "@/components/settings/settings-ui";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { useBackendStatus } from "@/lib/hooks/use-backend-status";
import { formatDateTimeWithPreferences } from "@/lib/format";
import {
  applyPreferencesPatch,
  anomalyPreferencesSchema,
  appearancePreferencesSchema,
  financialPreferencesSchema,
  generalPreferencesSchema,
  merchantSettingsSchema,
  notificationPreferencesSchema,
  reportPreferencesSchema,
  type AnomalyPreferences,
  type AppearancePreferences,
  type FinancialPreferences,
  type NotificationPreferences,
  type SettingsAggregate,
} from "@/lib/settings/preferences";
import {
  describeSettingsError,
  usePatchSettings,
  useRestoreDefaults,
  useSettingsCategory,
} from "@/lib/settings/hooks";
import {
  DETECTION_INDEPENDENT_NOTICE,
  DARK_THEME_REASON,
  MODEL_THRESHOLD_NOTE,
  type SettingsView,
} from "@/lib/settings/constants";
import { settingsViewHref } from "@/lib/settings/view-state";

function CheckboxRow({
  label,
  description,
  checked,
  onChange,
  disabled = false,
}: {
  label: string;
  description?: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
  disabled?: boolean;
}) {
  return (
    <label className="flex items-start gap-3 rounded-lg border border-border bg-secondary/35 px-3 py-2.5">
      <input
        type="checkbox"
        className="mt-0.5 h-4 w-4 rounded border-border accent-blue-600"
        checked={checked}
        disabled={disabled}
        onChange={(event) => onChange(event.target.checked)}
      />
      <span className="min-w-0">
        <span className="block text-sm text-foreground">{label}</span>
        {description ? <span className="mt-0.5 block text-xs text-muted-foreground">{description}</span> : null}
      </span>
    </label>
  );
}

function useEditableForm<T>(data: T | undefined): [T | null, (patch: Partial<T>) => void] {
  const [form, setForm] = useState<T | null>(null);
  const [source, setSource] = useState<T | undefined>(undefined);
  if (data !== source) {
    setSource(data);
    setForm(data ?? null);
  }
  return [form, (patch) => setForm((current) => (current ? { ...current, ...patch } : current))];
}

function useMutationError(error: unknown): string | null {
  return error ? describeSettingsError(error) : null;
}

export function OverviewPanel({
  aggregate,
  onNavigate,
}: {
  aggregate: SettingsAggregate;
  onNavigate: (view: SettingsView) => void;
}) {
  const { config, isLoading, isError } = useBackendStatus();
  const connection = useConnectionStatus();
  const configQuery = useQuery({
    queryKey: ["backend", "config"],
    queryFn: async () => {
      const response = await fetch("/api/v1/config", { cache: "no-store" });
      if (!response.ok) throw new Error("Backend configuration is unavailable.");
      return (await response.json()) as Record<string, unknown>;
    },
  });

  return (
    <SettingsSurface
      title="Settings overview"
      description="A single view of merchant context, local configuration readiness and backend connectivity."
    >
      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_360px]">
        <div className="space-y-4">
          <SettingsCard title="Configuration snapshot" badge={`Version ${aggregate.configuration_version}`}>
            <KeyValueList
              items={[
                { label: "Merchant", value: aggregate.merchant.business_name },
                { label: "Currency", value: aggregate.financial.currency },
                { label: "Timezone", value: aggregate.financial.timezone },
                { label: "Financial year", value: aggregate.general.preferred_financial_period },
                { label: "Theme", value: aggregate.appearance.theme },
                { label: "Last configured", value: formatDateTimeWithPreferences(aggregate.last_configured_at) },
                { label: "Detection rules", value: aggregate.anomaly_detection.active_rules_count ?? "—" },
                { label: "Saved reports", value: aggregate.reports.saved_configuration_count ?? "—" },
              ]}
            />
          </SettingsCard>
          <SettingsCard title="Quick navigation" description="Open a configuration surface without losing the current workspace state.">
            <div className="flex flex-wrap gap-2">
              {(["merchant", "appearance", "financial", "simulation", "notifications", "diagnostics"] as SettingsView[]).map(
                (view) => (
                  <a key={view} href={settingsViewHref(view)} onClick={(event) => { event.preventDefault(); onNavigate(view); }}>
                    <Button type="button" variant="secondary" size="sm">
                      {view.replace("-", " ")}
                    </Button>
                  </a>
                ),
              )}
            </div>
          </SettingsCard>
          <SettingsCard title="Credential safety" description="Secrets stay backend-only.">
            <p className="flex items-start gap-2 text-xs leading-relaxed text-muted-foreground">
              <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-success" aria-hidden="true" />
              Gemini, database and Redis credentials are read on the backend and are never sent through frontend environment variables or browser bundles.
            </p>
            <div className="mt-3 grid gap-2 text-xs sm:grid-cols-3">
              <span>Gemini key: {isLoading ? "Checking…" : isError ? "Unavailable" : config?.gemini_configured ? "Configured on backend" : "Not configured"}</span>
              <span>Chat model: {isLoading ? "—" : String(config?.gemini_model ?? "—")}</span>
              <span>Embedding model: {isLoading ? "—" : String(config?.gemini_embedding_model ?? "—")}</span>
            </div>
            {configQuery.isError ? (
              <p role="alert" className="mt-3 text-xs text-destructive">
                Backend configuration could not be loaded.
              </p>
            ) : null}
          </SettingsCard>
        </div>
        <BackendConnectionCard />
      </div>
      <p className="text-xs text-muted-foreground">
        Event stream: <Badge variant={connection.state === "CONNECTED" ? "success" : "warning"}>{connection.state}</Badge>
      </p>
    </SettingsSurface>
  );
}

export function MerchantPanel() {
  const query = useSettingsCategory("merchant", merchantSettingsSchema);
  const [form, update] = useEditableForm(query.data);
  const mutation = usePatchSettings("merchant", "Merchant profile updated");
  const error = useMutationError(mutation.error);

  if (query.isError) return <SettingsError message="Merchant profile could not be loaded." onRetry={() => void query.refetch()} />;
  if (query.isLoading || !form) return <SettingsLoading label="Loading merchant profile" />;

  const save = () => {
    if (!form.email.includes("@")) {
      toast.error("Enter a valid email address");
      return;
    }
    mutation.mutate({
      expected_version: form.configuration_version,
      name: form.name,
      business_name: form.business_name,
      business_category: form.business_category,
      email: form.email,
      currency: form.currency,
      timezone: form.timezone,
    });
  };

  return (
    <SettingsSurface title="Merchant profile" description="Server-controlled merchant identity used for every financial record.">
      <SettingsCard title="Editable identity" description="Currency and timezone are fixed to the supported demo values.">
        <div className="grid gap-4 sm:grid-cols-2">
          <SettingsField label="Merchant name">
            <Input value={form.name} onChange={(event) => update({ name: event.target.value })} />
          </SettingsField>
          <SettingsField label="Business name">
            <Input value={form.business_name} onChange={(event) => update({ business_name: event.target.value })} />
          </SettingsField>
          <SettingsField label="Business category">
            <Input value={form.business_category} onChange={(event) => update({ business_category: event.target.value })} />
          </SettingsField>
          <SettingsField label="Contact email">
            <Input type="email" value={form.email} onChange={(event) => update({ email: event.target.value })} />
          </SettingsField>
          <SettingsField label="Currency" hint="Only INR is supported in this prototype.">
            <NativeSelect value={form.currency} onChange={(event) => update({ currency: event.target.value as "INR" })}>
              <option value="INR">INR</option>
            </NativeSelect>
          </SettingsField>
          <SettingsField label="Timezone" hint="Stored in UTC; displayed in Asia/Kolkata by default.">
            <NativeSelect value={form.timezone} onChange={(event) => update({ timezone: event.target.value as "Asia/Kolkata" })}>
              <option value="Asia/Kolkata">Asia/Kolkata</option>
            </NativeSelect>
          </SettingsField>
        </div>
        <KeyValueList
          className="mt-4"
          items={[
            { label: "Merchant ID", value: form.id },
            { label: "Slug", value: form.slug },
            { label: "Code", value: form.merchant_code },
            { label: "Status", value: form.status },
          ]}
        />
        {error ? <p role="alert" className="mt-3 text-xs text-destructive">{error}</p> : null}
        <div className="mt-4 flex justify-end">
          <Button type="button" onClick={save} disabled={mutation.isPending}>Save merchant profile</Button>
        </div>
      </SettingsCard>
    </SettingsSurface>
  );
}

export function GeneralPanel() {
  const query = useSettingsCategory("general", generalPreferencesSchema);
  const [form, update] = useEditableForm(query.data);
  const mutation = usePatchSettings("general", "General preferences saved");
  const error = useMutationError(mutation.error);

  if (query.isError) return <SettingsError message="General preferences could not be loaded." onRetry={() => void query.refetch()} />;
  if (query.isLoading || !form) return <SettingsLoading label="Loading general preferences" />;

  const save = () => {
    if (form.page_size < 5 || form.page_size > 200) {
      toast.error("Page size must be between 5 and 200");
      return;
    }
    mutation.mutate({ expected_version: form.configuration_version, ...form });
    applyPreferencesPatch({ general: { preferred_financial_period: form.preferred_financial_period, table_density: form.table_density } });
  };

  return (
    <SettingsSurface title="General preferences" description="Defaults for navigation, ranges, paging and comparison behaviour.">
      <SettingsCard title="Workspace defaults">
        <div className="grid gap-4 sm:grid-cols-2">
          <SettingsField label="Landing page">
            <NativeSelect value={form.landing_page} onChange={(event) => update({ landing_page: event.target.value })}>
              {["/dashboard", "/transactions", "/settlements", "/invoices", "/reports"].map((value) => (
                <option key={value} value={value}>{value}</option>
              ))}
            </NativeSelect>
          </SettingsField>
          <SettingsField label="Default date range">
            <NativeSelect value={form.date_range} onChange={(event) => update({ date_range: event.target.value })}>
              {["today", "yesterday", "7d", "30d", "90d", "12m", "current_month", "previous_month", "current_quarter", "current_fy"].map((value) => (
                <option key={value} value={value}>{value}</option>
              ))}
            </NativeSelect>
          </SettingsField>
          <SettingsField label="Page size">
            <Input type="number" min={5} max={200} value={form.page_size} onChange={(event) => update({ page_size: Number(event.target.value) })} />
          </SettingsField>
          <SettingsField label="Chart aggregation">
            <NativeSelect value={form.chart_aggregation} onChange={(event) => update({ chart_aggregation: event.target.value })}>
              {["auto", "day", "week", "month"].map((value) => <option key={value} value={value}>{value}</option>)}
            </NativeSelect>
          </SettingsField>
          <SettingsField label="Report export format">
            <NativeSelect value={form.report_export_format} onChange={(event) => update({ report_export_format: event.target.value })}>
              {["csv", "xlsx", "pdf"].map((value) => <option key={value} value={value}>{value}</option>)}
            </NativeSelect>
          </SettingsField>
          <SettingsField label="Comparison period">
            <NativeSelect value={form.comparison_period} onChange={(event) => update({ comparison_period: event.target.value })}>
              <option value="previous_period">Previous period</option>
              <option value="none">None</option>
            </NativeSelect>
          </SettingsField>
          <SettingsField label="Notification display">
            <NativeSelect value={form.notification_display} onChange={(event) => update({ notification_display: event.target.value })}>
              {["toast", "inline", "none"].map((value) => <option key={value} value={value}>{value}</option>)}
            </NativeSelect>
          </SettingsField>
          <SettingsField label="Preferred financial period">
            <NativeSelect value={form.preferred_financial_period} onChange={(event) => update({ preferred_financial_period: event.target.value as "Apr-Mar" | "Jan-Dec" })}>
              <option value="Apr-Mar">Apr-Mar</option>
              <option value="Jan-Dec">Jan-Dec</option>
            </NativeSelect>
          </SettingsField>
        </div>
        <div className="mt-4 grid gap-2 sm:grid-cols-2">
          <CheckboxRow label="Compact table density" checked={form.table_density === "compact"} onChange={(checked) => update({ table_density: checked ? "compact" : "comfortable" })} />
          <CheckboxRow label="Expanded sidebar" checked={form.sidebar_expanded} onChange={(checked) => update({ sidebar_expanded: checked })} />
        </div>
        {error ? <p role="alert" className="mt-3 text-xs text-destructive">{error}</p> : null}
        <div className="mt-4 flex justify-end">
          <Button type="button" onClick={save} disabled={mutation.isPending}>Save general preferences</Button>
        </div>
      </SettingsCard>
    </SettingsSurface>
  );
}

export function AppearancePanel() {
  const query = useSettingsCategory("appearance", appearancePreferencesSchema);
  const [form, update] = useEditableForm(query.data);
  const mutation = usePatchSettings("appearance", "Appearance preferences saved");
  const error = useMutationError(mutation.error);

  if (query.isError) return <SettingsError message="Appearance preferences could not be loaded." onRetry={() => void query.refetch()} />;
  if (query.isLoading || !form) return <SettingsLoading label="Loading appearance preferences" />;

  const save = () => {
    const patch: Partial<AppearancePreferences> = {
      expected_version: form.configuration_version,
      compact_layout: form.compact_layout,
      reduced_motion: form.reduced_motion,
      sidebar: form.sidebar,
      table_density: form.table_density,
    };
    mutation.mutate(patch as Record<string, unknown>);
    const { expected_version: _expectedVersion, ...appearancePatch } = patch;
    void _expectedVersion;
    applyPreferencesPatch({ appearance: appearancePatch });
  };

  return (
    <SettingsSurface title="Appearance" description="Light-theme controls with explicit disabled dark theme state.">
      <SettingsCard title="Theme" description="Themes are limited to verified financial tokens.">
        <div className="grid gap-3 sm:grid-cols-2">
          <button
            type="button"
            className="rounded-lg border border-primary bg-primary-soft p-4 text-left"
            aria-pressed="true"
          >
            <span className="block text-sm font-semibold text-foreground">Light</span>
            <span className="mt-1 block text-xs text-muted-foreground">Active verified theme</span>
          </button>
          <button type="button" disabled className="cursor-not-allowed rounded-lg border border-border bg-muted/50 p-4 text-left opacity-70" aria-disabled="true">
            <span className="block text-sm font-semibold text-foreground">Dark</span>
            <span className="mt-1 block text-xs text-muted-foreground">{form.theme_unavailable_reason || DARK_THEME_REASON}</span>
          </button>
        </div>
        <p className="mt-3 text-xs text-muted-foreground">Backend reason: {form.theme_unavailable_reason || DARK_THEME_REASON}</p>
      </SettingsCard>
      <SettingsCard title="Density and motion">
        <div className="grid gap-2 sm:grid-cols-2">
          <CheckboxRow label="Compact layout" checked={form.compact_layout} onChange={(checked) => update({ compact_layout: checked })} />
          <CheckboxRow label="Reduced motion" checked={form.reduced_motion} onChange={(checked) => update({ reduced_motion: checked })} />
        </div>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <SettingsField label="Sidebar">
            <NativeSelect value={form.sidebar} onChange={(event) => update({ sidebar: event.target.value as "expanded" | "collapsed" })}>
              <option value="expanded">Expanded</option>
              <option value="collapsed">Collapsed</option>
            </NativeSelect>
          </SettingsField>
          <SettingsField label="Table density">
            <NativeSelect value={form.table_density} onChange={(event) => update({ table_density: event.target.value as "comfortable" | "compact" })}>
              <option value="comfortable">Comfortable</option>
              <option value="compact">Compact</option>
            </NativeSelect>
          </SettingsField>
        </div>
        {error ? <p role="alert" className="mt-3 text-xs text-destructive">{error}</p> : null}
        <div className="mt-4 flex justify-end">
          <Button type="button" onClick={save} disabled={mutation.isPending}>Save appearance</Button>
        </div>
      </SettingsCard>
    </SettingsSurface>
  );
}

export function FinancialPanel() {
  const query = useSettingsCategory("financial", financialPreferencesSchema);
  const [form, update] = useEditableForm(query.data);
  const mutation = usePatchSettings("financial", "Financial preferences saved");
  const error = useMutationError(mutation.error);

  if (query.isError) return <SettingsError message="Financial preferences could not be loaded." onRetry={() => void query.refetch()} />;
  if (query.isLoading || !form) return <SettingsLoading label="Loading financial preferences" />;

  const save = () => {
    const patch: Partial<FinancialPreferences> = {
      expected_version: form.configuration_version,
      currency: form.currency,
      digit_grouping: form.digit_grouping,
      amount_format: form.amount_format,
      date_format: form.date_format,
      time_format: form.time_format,
      financial_year: form.financial_year,
      percentage_precision: form.percentage_precision,
      negative_amount_format: form.negative_amount_format,
      timezone: form.timezone,
    };
    mutation.mutate(patch as Record<string, unknown>);
    const { expected_version: _expectedVersion, ...financialPatch } = patch;
    void _expectedVersion;
    applyPreferencesPatch({ financial: financialPatch });
  };

  return (
    <SettingsSurface title="Financial preferences" description="Money, date, percentage and period formatting used across financial surfaces.">
      <SettingsCard title="Formatting defaults" description="All monetary values remain integer paise in storage.">
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          <SettingsField label="Currency"><NativeSelect value={form.currency} onChange={(event) => update({ currency: event.target.value as "INR" })}><option value="INR">INR</option></NativeSelect></SettingsField>
          <SettingsField label="Digit grouping"><NativeSelect value={form.digit_grouping} onChange={(event) => update({ digit_grouping: event.target.value as "indian" })}><option value="indian">Indian</option></NativeSelect></SettingsField>
          <SettingsField label="Amount format"><NativeSelect value={form.amount_format} onChange={(event) => update({ amount_format: event.target.value as "full" | "compact" })}><option value="full">Full</option><option value="compact">Compact</option></NativeSelect></SettingsField>
          <SettingsField label="Date format"><NativeSelect value={form.date_format} onChange={(event) => update({ date_format: event.target.value as typeof form.date_format })}>{["DD MMM YYYY", "DD/MM/YYYY", "YYYY-MM-DD"].map((value) => <option key={value} value={value}>{value}</option>)}</NativeSelect></SettingsField>
          <SettingsField label="Time format"><NativeSelect value={form.time_format} onChange={(event) => update({ time_format: event.target.value as "12h" | "24h" })}><option value="12h">12 hour</option><option value="24h">24 hour</option></NativeSelect></SettingsField>
          <SettingsField label="Financial year"><NativeSelect value={form.financial_year} onChange={(event) => update({ financial_year: event.target.value as "Apr-Mar" | "Jan-Dec" })}><option value="Apr-Mar">Apr-Mar</option><option value="Jan-Dec">Jan-Dec</option></NativeSelect></SettingsField>
          <SettingsField label="Percentage precision"><Input type="number" min={0} max={4} value={form.percentage_precision} onChange={(event) => update({ percentage_precision: Number(event.target.value) })} /></SettingsField>
          <SettingsField label="Negative amounts"><NativeSelect value={form.negative_amount_format} onChange={(event) => update({ negative_amount_format: event.target.value as "minus" | "parentheses" })}><option value="minus">Minus sign</option><option value="parentheses">Parentheses</option></NativeSelect></SettingsField>
          <SettingsField label="Timezone"><NativeSelect value={form.timezone} onChange={(event) => update({ timezone: event.target.value as "Asia/Kolkata" })}><option value="Asia/Kolkata">Asia/Kolkata</option></NativeSelect></SettingsField>
        </div>
        {error ? <p role="alert" className="mt-3 text-xs text-destructive">{error}</p> : null}
        <div className="mt-4 flex justify-end">
          <Button type="button" onClick={save} disabled={mutation.isPending}>Save financial preferences</Button>
        </div>
      </SettingsCard>
    </SettingsSurface>
  );
}

export function NotificationsPanel() {
  const query = useSettingsCategory("notifications", notificationPreferencesSchema);
  const [form, update] = useEditableForm(query.data);
  const mutation = usePatchSettings("notifications", "Notification preferences saved");
  const error = useMutationError(mutation.error);

  if (query.isError) return <SettingsError message="Notification preferences could not be loaded." onRetry={() => void query.refetch()} />;
  if (query.isLoading || !form) return <SettingsLoading label="Loading notification preferences" />;

  const categories = Object.keys(form.categories) as (keyof NotificationPreferences["categories"])[];
  const save = () => {
    mutation.mutate({
      expected_version: form.configuration_version,
      in_app_enabled: form.in_app_enabled,
      categories: form.categories,
      minimum_severity: form.minimum_severity,
      group_similar: form.group_similar,
      unread_only: form.unread_only,
      quiet_hours: form.quiet_hours,
    });
  };

  return (
    <SettingsSurface title="Notifications" description="Display preferences only. Detection and alert creation are independent.">
      <SettingsCard title="Alert display rules" badge="Display only">
        <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs leading-relaxed text-warning">
          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>{form.detection_independent_notice || DETECTION_INDEPENDENT_NOTICE}</span>
        </div>
        <div className="mt-4 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          <SettingsField label="Minimum severity"><NativeSelect value={form.minimum_severity} onChange={(event) => update({ minimum_severity: event.target.value as typeof form.minimum_severity })}>{["critical", "high", "medium", "low", "info"].map((value) => <option key={value} value={value}>{value}</option>)}</NativeSelect></SettingsField>
          <SettingsField label="Quiet hours start"><Input type="time" value={form.quiet_hours.start} onChange={(event) => update({ quiet_hours: { ...form.quiet_hours, start: event.target.value } })} /></SettingsField>
          <SettingsField label="Quiet hours end"><Input type="time" value={form.quiet_hours.end} onChange={(event) => update({ quiet_hours: { ...form.quiet_hours, end: event.target.value } })} /></SettingsField>
        </div>
        <div className="mt-4 grid gap-2 sm:grid-cols-2">
          <CheckboxRow label="In-app notifications" checked={form.in_app_enabled} onChange={(checked) => update({ in_app_enabled: checked })} />
          <CheckboxRow label="Quiet hours enabled" checked={form.quiet_hours.enabled} onChange={(checked) => update({ quiet_hours: { ...form.quiet_hours, enabled: checked } })} />
          <CheckboxRow label="Group similar alerts" checked={form.group_similar} onChange={(checked) => update({ group_similar: checked })} />
          <CheckboxRow label="Unread only" checked={form.unread_only} onChange={(checked) => update({ unread_only: checked })} />
        </div>
        <div className="mt-4 grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
          {categories.map((category) => (
            <CheckboxRow
              key={category}
              label={category}
              checked={Boolean(form.categories[category])}
              onChange={(checked) => update({ categories: { ...form.categories, [category]: checked } })}
            />
          ))}
        </div>
        <p className="mt-3 text-xs text-muted-foreground">No email, SMS, webhook or external notification is sent by this prototype.</p>
        {error ? <p role="alert" className="mt-3 text-xs text-destructive">{error}</p> : null}
        <div className="mt-4 flex justify-end">
          <Button type="button" onClick={save} disabled={mutation.isPending}>Save notification display preferences</Button>
        </div>
      </SettingsCard>
    </SettingsSurface>
  );
}

export function ReportsPanel() {
  const query = useSettingsCategory("reports", reportPreferencesSchema);
  const [form, update] = useEditableForm(query.data);
  const mutation = usePatchSettings("reports", "Report preferences saved");
  const error = useMutationError(mutation.error);

  if (query.isError) return <SettingsError message="Report preferences could not be loaded." onRetry={() => void query.refetch()} />;
  if (query.isLoading || !form) return <SettingsLoading label="Loading report preferences" />;

  const save = () => {
    mutation.mutate({
      expected_version: form.configuration_version,
      default_template_id: form.default_template_id,
      default_export_format: form.default_export_format,
      default_period: form.default_period,
      comparison: form.comparison,
      retention_days: form.retention_days,
    });
  };

  return (
    <SettingsSurface title="Report preferences" description="Defaults applied to the report builder and generated report history.">
      <SettingsCard title="Builder defaults" badge={`${form.saved_configuration_count ?? 0} saved · ${form.scheduled_report_count ?? 0} scheduled`}>
        <div className="grid gap-4 sm:grid-cols-2">
          <SettingsField label="Default template"><Input value={form.default_template_id} onChange={(event) => update({ default_template_id: event.target.value })} /></SettingsField>
          <SettingsField label="Export format"><NativeSelect value={form.default_export_format} onChange={(event) => update({ default_export_format: event.target.value as "csv" | "xlsx" | "pdf" })}>{["csv", "xlsx", "pdf"].map((value) => <option key={value} value={value}>{value}</option>)}</NativeSelect></SettingsField>
          <SettingsField label="Default period"><NativeSelect value={form.default_period} onChange={(event) => update({ default_period: event.target.value })}>{["today", "7d", "30d", "90d", "12m", "current_month", "current_quarter", "current_fy"].map((value) => <option key={value} value={value}>{value}</option>)}</NativeSelect></SettingsField>
          <SettingsField label="Retention days"><Input type="number" min={7} max={365} value={form.retention_days} onChange={(event) => update({ retention_days: Number(event.target.value) })} /></SettingsField>
        </div>
        <div className="mt-4"><CheckboxRow label="Include period comparison by default" checked={form.comparison} onChange={(checked) => update({ comparison: checked })} /></div>
        {error ? <p role="alert" className="mt-3 text-xs text-destructive">{error}</p> : null}
        <div className="mt-4 flex justify-end"><Button type="button" onClick={save} disabled={mutation.isPending}>Save report preferences</Button></div>
      </SettingsCard>
    </SettingsSurface>
  );
}

export function RestoreDefaultsPanel() {
  const options = ["general", "appearance", "financial", "notifications", "reports", "anomaly-detection"] as const;
  const [selected, setSelected] = useState<string[]>([]);
  const [open, setOpen] = useState(false);
  const mutation = useRestoreDefaults();

  return (
    <SettingsSurface title="Restore defaults" description="Explicitly restore preference categories to backend defaults.">
      <SettingsCard title="Select categories" description="Merchant identity and simulation configuration are not changed here.">
        <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
          {options.map((option) => (
            <CheckboxRow
              key={option}
              label={option}
              checked={selected.includes(option)}
              onChange={(checked) => setSelected((current) => checked ? [...current, option] : current.filter((item) => item !== option))}
            />
          ))}
        </div>
        <div className="mt-4 flex justify-end">
          <Button type="button" variant="destructive" disabled={selected.length === 0 || mutation.isPending} onClick={() => setOpen(true)}>
            Restore selected defaults
          </Button>
        </div>
      </SettingsCard>
      <ConfirmActionDialog
        open={open}
        onOpenChange={setOpen}
        title="Restore selected defaults?"
        description={`This will reset ${selected.length} preference categor${selected.length === 1 ? "y" : "ies"} and create an audited configuration change.`}
        confirmLabel="Restore defaults"
        destructive
        pending={mutation.isPending}
        onConfirm={() => {
          mutation.mutate(selected, { onSuccess: () => setOpen(false) });
        }}
      />
    </SettingsSurface>
  );
}

export function AboutPanel({ aggregate }: { aggregate: SettingsAggregate }) {
  return (
    <SettingsSurface title="About" description="Phase 15 settings and control center preparation.">
      <SettingsCard title="Product context">
        <p className="text-sm leading-relaxed text-muted-foreground">
          Razorpay FinSight AI is an independent AI Builders prototype for merchant financial intelligence. This workspace exposes authoritative local configuration, bounded simulation controls and diagnostics without real gateway, bank, tax or notification operations.
        </p>
      </SettingsCard>
      <SettingsCard title="Authoritative state">
        <KeyValueList
          items={[
            { label: "Configuration version", value: aggregate.configuration_version },
            { label: "Data mode", value: aggregate.data_mode },
            { label: "Currency", value: aggregate.currency },
            { label: "Timezone", value: aggregate.timezone },
            { label: "Last configured by", value: aggregate.last_configured_by },
          ]}
        />
      </SettingsCard>
    </SettingsSurface>
  );
}

export function AnomalyPreferencesPanel() {
  const query = useSettingsCategory("anomaly-detection", anomalyPreferencesSchema);
  const [form, update] = useEditableForm(query.data);
  const mutation = usePatchSettings("anomaly-detection", "Anomaly detection preferences saved");
  const error = useMutationError(mutation.error);

  if (query.isError) return <SettingsError message="Anomaly detection preferences could not be loaded." onRetry={() => void query.refetch()} />;
  if (query.isLoading || !form) return <SettingsLoading label="Loading anomaly detection preferences" />;

  const categories = ["payments", "settlements", "refunds", "invoices", "tax", "reporting", "integrity", "anomaly"];
  const save = () => {
    const patch: Partial<AnomalyPreferences> = {
      expected_version: form.configuration_version,
      enabled_categories: form.enabled_categories,
      statistical_window_days: form.statistical_window_days,
      min_sample_size: form.min_sample_size,
      evaluation_interval_minutes: form.evaluation_interval_minutes,
      detection_cooldown_minutes: form.detection_cooldown_minutes,
      include_ml: form.include_ml,
    };
    mutation.mutate(patch as Record<string, unknown>);
  };

  return (
    <SettingsSurface title="Anomaly detection" description="Detection remains active independently of notification display preferences.">
      <SettingsCard title="Detection scope" badge={`${form.active_rules_count ?? 0} active rules`}>
        <p className="flex items-start gap-2 text-xs text-muted-foreground"><CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-success" aria-hidden="true" />{form.model_threshold_note || MODEL_THRESHOLD_NOTE}</p>
        <div className="mt-4 grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
          {categories.map((category) => (
            <CheckboxRow
              key={category}
              label={category}
              checked={form.enabled_categories.includes(category)}
              onChange={(checked) => update({
                enabled_categories: checked ? [...form.enabled_categories, category] : form.enabled_categories.filter((item) => item !== category),
              })}
            />
          ))}
        </div>
        <div className="mt-4 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <SettingsField label="Statistical window days"><Input type="number" min={7} max={180} value={form.statistical_window_days} onChange={(event) => update({ statistical_window_days: Number(event.target.value) })} /></SettingsField>
          <SettingsField label="Minimum sample size"><Input type="number" min={1} max={100} value={form.min_sample_size} onChange={(event) => update({ min_sample_size: Number(event.target.value) })} /></SettingsField>
          <SettingsField label="Evaluation interval (minutes)"><Input type="number" min={5} max={1440} value={form.evaluation_interval_minutes} onChange={(event) => update({ evaluation_interval_minutes: Number(event.target.value) })} /></SettingsField>
          <SettingsField label="Cooldown (minutes)"><Input type="number" min={0} max={1440} value={form.detection_cooldown_minutes} onChange={(event) => update({ detection_cooldown_minutes: Number(event.target.value) })} /></SettingsField>
        </div>
        <div className="mt-4"><CheckboxRow label="Include ML score in detection" checked={form.include_ml} onChange={(checked) => update({ include_ml: checked })} /></div>
        {error ? <p role="alert" className="mt-3 text-xs text-destructive">{error}</p> : null}
        <div className="mt-4 flex justify-end"><Button type="button" onClick={save} disabled={mutation.isPending}>Save detection preferences</Button></div>
      </SettingsCard>
    </SettingsSurface>
  );
}

