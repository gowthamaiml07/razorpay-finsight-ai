"use client";

import { useRef, useState, type ReactNode } from "react";
import type { ColumnDef } from "@tanstack/react-table";
import { AlertTriangle, LoaderCircle } from "lucide-react";
import { useAuth } from "@/components/auth/auth-provider";
import {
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
  AI_SYNTHETIC_NOTICE,
  generateAI,
  streamAI,
  type AIConfiguration,
  type AIConfigurationPatch,
  type AIGenerateInput,
  type AIResponse,
} from "@/lib/api/ai";
import { RAG_SYNTHETIC_NOTICE } from "@/lib/api/rag";
import { formatDateTimeIST, formatPaise } from "@/lib/format";
import {
  useAIConfiguration,
  useAIDiagnostics,
  useAIModels,
  useAIRequests,
  useAIStatus,
  useAITools,
  useAIUsage,
  useAIUsageTrends,
  useAICapabilities,
  useAnalyzeAIDocument,
  useCancelAIRequest,
  usePatchAIConfiguration,
  useTestAIConnection,
} from "@/lib/ai/queries";
import { useRAGCapabilities, useRAGDiagnostics } from "@/lib/rag/queries";

const MFA_NOTICE =
  "MFA is not implemented in this prototype. No MFA enrollment or verification controls are available.";

const CAPABILITY_OPTIONS = [
  { key: "text", label: "Text explanations" },
  { key: "structured_output", label: "Structured output" },
  { key: "streaming", label: "Streaming" },
  { key: "function_calling", label: "Function calling" },
  { key: "multimodal_documents", label: "Multimodal documents" },
  { key: "embeddings", label: "Embeddings" },
  { key: "full_rag", label: "Full RAG" },
  { key: "official_tax_filing", label: "Official tax filing" },
  { key: "real_payment_execution", label: "Real payment execution" },
] as const;

const CATEGORY_OPTIONS: { value: NonNullable<AIGenerateInput["category"]>; label: string }[] = [
  { value: "financial_question", label: "Financial question" },
  { value: "payout_explanation", label: "Payout explanation" },
  { value: "document_analysis", label: "Document analysis" },
  { value: "general", label: "General" },
];

function AISurface({
  title,
  description,
  actions,
  children,
}: {
  title: string;
  description: string;
  actions?: ReactNode;
  children: ReactNode;
}) {
  return (
    <SettingsSurface title={title} description={description} actions={actions}>
      <div role="note" className="flex items-start gap-2 rounded-lg border border-blue-200 bg-primary-soft/60 px-3 py-2 text-xs leading-relaxed text-primary">
        <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>{AI_SYNTHETIC_NOTICE}</span>
      </div>
      {children}
    </SettingsSurface>
  );
}

function describe(error: unknown): string {
  return error instanceof Error ? error.message : "The AI request could not be completed.";
}

function recordOf(value: unknown): Record<string, unknown> {
  return value !== null && typeof value === "object" ? (value as Record<string, unknown>) : {};
}

function stringOf(value: unknown, fallback = "—"): string {
  if (value === null || value === undefined || value === "") return fallback;
  return String(value);
}

function numberOf(value: unknown): number {
  return typeof value === "number" && Number.isFinite(value) ? value : 0;
}

function booleanOf(value: unknown): boolean {
  return value === true;
}

function stateItems(source: Record<string, unknown>) {
  return Object.entries(source).map(([key, value]) => ({
    label: key.replaceAll("_", " "),
    value:
      typeof value === "boolean"
        ? value
          ? "Yes"
          : "No"
        : Array.isArray(value)
          ? value.map((item) => stringOf(item)).join(", ")
          : stringOf(value),
  }));
}

function CapabilityCheckbox({ label, checked }: { label: string; checked: boolean }) {
  return (
    <label className="flex items-center gap-2 text-xs text-foreground">
      <input type="checkbox" checked={checked} readOnly disabled aria-label={label} className="h-3.5 w-3.5 accent-primary" />
      <span>{label}</span>
    </label>
  );
}

function TrendBars({ items }: { items: Record<string, unknown>[] }) {
  if (items.length === 0) return <p className="text-xs text-muted-foreground">No usage records in this range.</p>;
  const maximum = Math.max(...items.map((item) => numberOf(recordOf(item).total_tokens)), 1);
  return (
    <div className="space-y-3">
      {items.map((item, index) => {
        const row = recordOf(item);
        const total = numberOf(row.total_tokens);
        const label = stringOf(row.date ?? row.model_id ?? row.category ?? `Bucket ${index + 1}`);
        return (
          <div key={`${label}-${index}`} className="space-y-1">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="text-foreground">{label}</span>
              <span className="tabular-nums text-muted-foreground">
                {total.toLocaleString("en-IN")} tokens · {numberOf(row.duration_ms).toLocaleString("en-IN")} ms
              </span>
            </div>
            <div className="h-1.5 overflow-hidden rounded-full bg-secondary">
              <div className="h-full rounded-full bg-primary" style={{ width: `${Math.max(2, Math.round((total / maximum) * 100))}%` }} />
            </div>
          </div>
        );
      })}
    </div>
  );
}

export function AIProviderPanel() {
  const { can } = useAuth();
  const statusQuery = useAIStatus();
  const capabilitiesQuery = useAICapabilities();
  const connection = useTestAIConnection();

  if (statusQuery.isError || capabilitiesQuery.isError) {
    return (
      <AISurface title="AI provider" description="Gemini configuration state and provider readiness.">
        <SettingsError
          message="AI provider status could not be loaded."
          onRetry={() => {
            if (statusQuery.isError) void statusQuery.refetch();
            if (capabilitiesQuery.isError) void capabilitiesQuery.refetch();
          }}
        />
      </AISurface>
    );
  }
  if (statusQuery.isLoading || capabilitiesQuery.isLoading || !statusQuery.data || !capabilitiesQuery.data) {
    return (
      <AISurface title="AI provider" description="Gemini configuration state and provider readiness.">
        <SettingsLoading label="Loading AI provider status" />
      </AISurface>
    );
  }

  const status = statusQuery.data;
  const capabilities = capabilitiesQuery.data;

  return (
    <AISurface
      title="AI provider"
      description="Backend-only Gemini readiness with evidence-first limits."
      actions={<Badge variant={status.configured ? "success" : "warning"}>{status.state}</Badge>}
    >
      <SettingsCard title="Provider status" badge={status.provider}>
        <KeyValueList
          items={[
            { label: "Configured", value: status.configured ? "Yes" : "No" },
            { label: "State", value: status.state },
            { label: "Provider", value: status.provider },
            { label: "Selected model", value: status.selected_model },
            { label: "Embedding model", value: status.embedding_model },
            { label: "SDK version", value: status.sdk_version },
            { label: "Models available", value: status.models_available },
            { label: "Streaming", value: status.streaming_enabled ? "Enabled" : "Disabled" },
            { label: "Tool calling", value: status.tool_calling_enabled ? "Enabled" : "Disabled" },
            { label: "Checked at", value: formatDateTimeIST(status.checked_at) },
          ]}
        />
        <div className="mt-4 space-y-1">
          <StatusLine label="Streaming" status={status.streaming_enabled ? "enabled" : "disabled"} />
          <StatusLine label="Tool calling" status={status.tool_calling_enabled ? "enabled" : "disabled"} />
          <StatusLine label="MFA" status="unavailable" detail="Prototype only" />
        </div>
      </SettingsCard>

      <SettingsCard
        title="Connection test"
        description="Uses a harmless synthetic prompt. No real transaction is created."
        actions={
          <Button
            type="button"
            size="sm"
            variant="outline"
            disabled={!can("ai:generate") || connection.isPending}
            onClick={() => connection.mutate(undefined)}
          >
            {connection.isPending ? <LoaderCircle className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : null}
            Test connection
          </Button>
        }
      >
        {!can("ai:generate") ? <p className="text-xs text-muted-foreground">Your role does not include ai:generate, so a provider probe cannot be sent.</p> : null}
        {connection.error ? <p role="alert" className="text-xs text-destructive">{describe(connection.error)}</p> : null}
        {connection.data ? (
          <>
            <KeyValueList
              items={[
                { label: "Success", value: connection.data.success ? "Yes" : "No" },
                { label: "Model", value: connection.data.model },
                { label: "Latency", value: `${connection.data.latency_ms} ms` },
                { label: "Structured output", value: connection.data.structured_output_valid ? "Valid" : "Invalid" },
                { label: "Streaming available", value: connection.data.streaming_available ? "Yes" : "No" },
                { label: "Checked at", value: formatDateTimeIST(connection.data.checked_at) },
              ]}
            />
            <ul className="mt-3 list-disc space-y-1 pl-5 text-xs text-muted-foreground">
              {connection.data.limitations.map((limitation) => <li key={limitation}>{limitation}</li>)}
            </ul>
          </>
        ) : null}
      </SettingsCard>

      <SettingsCard title="Capabilities" badge="Backend reported">
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {CAPABILITY_OPTIONS.map((capability) => (
            <CapabilityCheckbox
              key={capability.key}
              label={capability.label}
              checked={capabilities[capability.key]}
            />
          ))}
        </div>
        <div className="mt-4 flex flex-wrap gap-2">
          <Badge variant="warning">embeddings unavailable</Badge>
          <Badge variant="warning">full RAG unavailable</Badge>
          <Badge variant="warning">no official filings</Badge>
          <Badge variant="warning">no real payments</Badge>
        </div>
      </SettingsCard>

      <SettingsCard title="Authentication limitations" badge="Unavailable">
        <div role="note" className="flex items-start gap-2 rounded-lg border border-blue-200 bg-primary-soft/60 px-3 py-2 text-xs leading-relaxed text-primary">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>{MFA_NOTICE}</span>
        </div>
        <p className="mt-3 text-xs text-muted-foreground"><code>mfa_available: false</code></p>
      </SettingsCard>
    </AISurface>
  );
}

export function AIModelsPanel() {
  const { can } = useAuth();
  const canConfigure = can("ai:configure");
  const modelsQuery = useAIModels();
  const configurationQuery = useAIConfiguration();
  const patch = usePatchAIConfiguration();

  if (modelsQuery.isError || configurationQuery.isError) {
    return (
      <AISurface title="AI models" description="Available models and their declared capabilities.">
        <SettingsError
          message="AI models could not be loaded."
          onRetry={() => {
            if (modelsQuery.isError) void modelsQuery.refetch();
            if (configurationQuery.isError) void configurationQuery.refetch();
          }}
        />
      </AISurface>
    );
  }
  if (modelsQuery.isLoading || configurationQuery.isLoading || !modelsQuery.data || !configurationQuery.data) {
    return (
      <AISurface title="AI models" description="Available models and their declared capabilities.">
        <SettingsLoading label="Loading AI models" />
      </AISurface>
    );
  }

  const models = modelsQuery.data;
  const configuration = configurationQuery.data;

  return (
    <AISurface
      title="AI models"
      description="Read-only model metadata with explicit selection through merchant configuration."
      actions={<Badge variant="neutral">{models.items.length} models</Badge>}
    >
      {patch.error ? <p role="alert" className="text-xs text-destructive">{describe(patch.error)}</p> : null}
      <SettingsCard title="Model registry" badge={`Selected · ${models.selected_model}`}>
        <div className="space-y-3">
          {models.items.map((model) => {
            const selected = model.id === configuration.model_id;
            return (
              <div key={model.id} className="rounded-lg border border-border bg-secondary/30 p-3">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="text-sm font-medium text-foreground">{model.display_name}</p>
                      <Badge variant={model.available ? "success" : "neutral"}>{model.available ? "Available" : "Unavailable"}</Badge>
                      {selected ? <Badge variant="ai">Selected</Badge> : null}
                    </div>
                    <p className="mt-1 break-all font-mono text-[11px] text-muted-foreground">{model.id}</p>
                  </div>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    disabled={!canConfigure || !model.available || selected || patch.isPending}
                    onClick={() => patch.mutate({ model_id: model.id })}
                  >
                    {selected ? "Current model" : "Select model"}
                  </Button>
                </div>
                <KeyValueList
                  className="mt-3 sm:grid-cols-2 xl:grid-cols-2"
                  items={[
                    { label: "Input token limit", value: model.input_token_limit.toLocaleString("en-IN") },
                    { label: "Output token limit", value: model.output_token_limit.toLocaleString("en-IN") },
                  ]}
                />
                <div className="mt-3 grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
                  {CAPABILITY_OPTIONS.map((capability) => (
                    <CapabilityCheckbox
                      key={`${model.id}-${capability.key}`}
                      label={capability.label}
                      checked={model.capabilities.includes(capability.key)}
                    />
                  ))}
                </div>
              </div>
            );
          })}
        </div>
        {!canConfigure ? <p className="mt-3 text-xs text-muted-foreground">Model selection requires ai:configure. Metadata remains read-only for your role.</p> : null}
      </SettingsCard>

      <SettingsCard title="Unavailable capabilities" description="No embeddings, vector retrieval or complete RAG pipeline is enabled in this prototype.">
        <div className="flex flex-wrap gap-2">
          <Badge variant="warning">embeddings unavailable</Badge>
          <Badge variant="warning">full RAG unavailable</Badge>
        </div>
        <p className="mt-3 text-xs text-muted-foreground">
          AI responses are grounded only in the supplied authoritative evidence and never replace PostgreSQL calculations.
        </p>
      </SettingsCard>
    </AISurface>
  );
}

export function AIConfigurationPanel() {
  const { can } = useAuth();
  const canConfigure = can("ai:configure");
  const configurationQuery = useAIConfiguration();
  const patch = usePatchAIConfiguration();
  const [formOverrides, setFormOverrides] = useState<Partial<AIConfiguration>>({});
  const form = configurationQuery.data ? { ...configurationQuery.data, ...formOverrides } : null;

  if (configurationQuery.isError) {
    return (
      <AISurface title="AI configuration" description="Merchant-scoped Gemini behavior and evidence bounds.">
        <SettingsError message="AI configuration could not be loaded." onRetry={() => void configurationQuery.refetch()} />
      </AISurface>
    );
  }
  if (configurationQuery.isLoading || !form) {
    return (
      <AISurface title="AI configuration" description="Merchant-scoped Gemini behavior and evidence bounds.">
        <SettingsLoading label="Loading AI configuration" />
      </AISurface>
    );
  }

  const update = <K extends keyof AIConfiguration>(key: K, value: AIConfiguration[K]) => {
    setFormOverrides((current) => ({ ...current, [key]: value }));
  };

  const save = () => {
    const payload: AIConfigurationPatch = {
      enabled: form.enabled,
      model_id: form.model_id,
      temperature: form.temperature,
      max_output_tokens: form.max_output_tokens,
      evidence_limit: form.evidence_limit,
      tools_enabled: form.tools_enabled,
      document_analysis_enabled: form.document_analysis_enabled,
      streaming_enabled: form.streaming_enabled,
      prompt_version: form.prompt_version,
    };
    patch.mutate(payload);
  };

  return (
    <AISurface
      title="AI configuration"
      description="Versioned local settings saved through the authoritative configuration API."
      actions={<Badge variant="neutral">Source · {form.effective_source}</Badge>}
    >
      {!canConfigure ? (
        <SettingsCard title="Access denied" badge="ai:configure required" description="Your role can inspect configuration but cannot change it.">
          <p className="text-xs text-muted-foreground">An owner or admin must update these values. All controls below are disabled.</p>
        </SettingsCard>
      ) : null}
      <SettingsCard
        title="Generation settings"
        description="Changes apply to the active merchant only and do not alter financial records."
        actions={
          <Button type="button" size="sm" disabled={!canConfigure || patch.isPending} onClick={save}>
            {patch.isPending ? <LoaderCircle className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : null}
            Save configuration
          </Button>
        }
      >
        {patch.error ? <p role="alert" className="mb-3 text-xs text-destructive">{describe(patch.error)}</p> : null}
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          <SettingsField label="Enabled">
            <NativeSelect disabled={!canConfigure} value={String(form.enabled)} onChange={(event) => update("enabled", event.target.value === "true")}>
              <option value="true">Enabled</option>
              <option value="false">Disabled</option>
            </NativeSelect>
          </SettingsField>
          <SettingsField label="Model" hint="Must be an available model identifier.">
            <Input disabled={!canConfigure} value={form.model_id} maxLength={80} onChange={(event) => update("model_id", event.target.value)} />
          </SettingsField>
          <SettingsField label="Temperature" hint="Between 0 and 1. Lower values are more deterministic.">
            <Input disabled={!canConfigure} type="number" min={0} max={1} step={0.1} value={form.temperature} onChange={(event) => update("temperature", Number(event.target.value))} />
          </SettingsField>
          <SettingsField label="Max output tokens" hint="Integer from 128 to 32768.">
            <Input disabled={!canConfigure} type="number" min={128} max={32768} step={1} value={form.max_output_tokens} onChange={(event) => update("max_output_tokens", Number(event.target.value))} />
          </SettingsField>
          <SettingsField label="Evidence limit" hint="Integer from 1 to 20 evidence references.">
            <Input disabled={!canConfigure} type="number" min={1} max={20} step={1} value={form.evidence_limit} onChange={(event) => update("evidence_limit", Number(event.target.value))} />
          </SettingsField>
          <SettingsField label="Prompt version">
            <Input disabled={!canConfigure} value={form.prompt_version} maxLength={40} onChange={(event) => update("prompt_version", event.target.value)} />
          </SettingsField>
          <SettingsField label="Allowlisted tools">
            <NativeSelect disabled={!canConfigure} value={String(form.tools_enabled)} onChange={(event) => update("tools_enabled", event.target.value === "true")}>
              <option value="true">Enabled</option>
              <option value="false">Disabled</option>
            </NativeSelect>
          </SettingsField>
          <SettingsField label="Document analysis">
            <NativeSelect disabled={!canConfigure} value={String(form.document_analysis_enabled)} onChange={(event) => update("document_analysis_enabled", event.target.value === "true")}>
              <option value="true">Enabled</option>
              <option value="false">Disabled</option>
            </NativeSelect>
          </SettingsField>
          <SettingsField label="Streaming">
            <NativeSelect disabled={!canConfigure} value={String(form.streaming_enabled)} onChange={(event) => update("streaming_enabled", event.target.value === "true")}>
              <option value="true">Enabled</option>
              <option value="false">Disabled</option>
            </NativeSelect>
          </SettingsField>
        </div>
      </SettingsCard>
      <SettingsCard title="Configuration metadata" description="The effective source distinguishes stored merchant settings from environment defaults.">
        <KeyValueList
          items={[
            { label: "Effective source", value: form.effective_source },
            { label: "Updated at", value: form.updated_at ? formatDateTimeIST(form.updated_at) : "—" },
            { label: "Prompt version", value: form.prompt_version },
            { label: "Can configure", value: canConfigure ? "Yes" : "No" },
          ]}
        />
      </SettingsCard>
    </AISurface>
  );
}

export function AIUsagePanel() {
  const [days, setDays] = useState(30);
  const [status, setStatus] = useState("");
  const [category, setCategory] = useState("");
  const [page, setPage] = useState(1);
  const usageQuery = useAIUsage(days);
  const trendsQuery = useAIUsageTrends(days);
  const requestsQuery = useAIRequests({
    page,
    page_size: 10,
    status: status || undefined,
    category: category || undefined,
  });

  const requestColumns: ColumnDef<{ id: string; category: string; status: string; model_id: string; input_tokens: number; output_tokens: number; total_tokens: number; duration_ms: number; tool_calls: number; created_at: string }>[] = [
    {
      accessorKey: "created_at",
      header: "Created",
      cell: ({ row }) => <span className="text-xs text-muted-foreground">{formatDateTimeIST(row.original.created_at)}</span>,
    },
    { accessorKey: "category", header: "Category", cell: ({ row }) => <Badge variant="neutral">{row.original.category}</Badge> },
    { accessorKey: "status", header: "Status", cell: ({ row }) => <Badge variant={row.original.status === "completed" ? "success" : row.original.status === "failed" ? "danger" : "warning"}>{row.original.status}</Badge> },
    { accessorKey: "model_id", header: "Model", cell: ({ row }) => <span className="font-mono text-[11px]">{row.original.model_id}</span> },
    { accessorKey: "total_tokens", header: "Tokens", cell: ({ row }) => <span className="financial-number text-xs">{row.original.total_tokens.toLocaleString("en-IN")}</span> },
    { accessorKey: "duration_ms", header: "Latency", cell: ({ row }) => <span className="financial-number text-xs">{row.original.duration_ms.toLocaleString("en-IN")} ms</span> },
    { accessorKey: "tool_calls", header: "Tools", cell: ({ row }) => <span className="financial-number text-xs">{row.original.tool_calls}</span> },
  ];

  return (
    <AISurface
      title="AI usage"
      description="Request counts, token consumption and latency derived from recorded AI activity."
      actions={
        <NativeSelect aria-label="Usage window" value={days} onChange={(event) => setDays(Number(event.target.value))}>
          <option value={7}>Last 7 days</option>
          <option value={30}>Last 30 days</option>
          <option value={90}>Last 90 days</option>
        </NativeSelect>
      }
    >
      {usageQuery.isError ? <SettingsError message="AI usage could not be loaded." onRetry={() => void usageQuery.refetch()} /> : null}
      {usageQuery.isLoading || !usageQuery.data ? <SettingsLoading label="Loading AI usage" /> : null}
      {usageQuery.data ? (
        <>
          <SettingsCard title="Usage summary" badge={`${usageQuery.data.summary.request_count} requests`}>
            <KeyValueList
              items={[
                { label: "Requests", value: usageQuery.data.summary.request_count },
                { label: "Input tokens", value: usageQuery.data.summary.input_tokens.toLocaleString("en-IN") },
                { label: "Output tokens", value: usageQuery.data.summary.output_tokens.toLocaleString("en-IN") },
                { label: "Total tokens", value: usageQuery.data.summary.total_tokens.toLocaleString("en-IN") },
                { label: "Average latency", value: `${usageQuery.data.summary.average_latency_ms.toLocaleString("en-IN")} ms` },
                { label: "Tool calls", value: usageQuery.data.summary.tool_calls },
                { label: "Failed requests", value: usageQuery.data.summary.failed_requests },
                { label: "Cost estimate", value: booleanOf(recordOf(usageQuery.data.cost_estimate).available) ? "Available" : "Unavailable" },
              ]}
            />
            <p className="mt-3 text-xs text-muted-foreground">{stringOf(recordOf(usageQuery.data.cost_estimate).reason, "No cost is invented.")}</p>
          </SettingsCard>
          <SettingsCard title="Token trend" description="Daily recorded token totals with duration for the selected range.">
            {trendsQuery.isError ? <SettingsError message="AI usage trends could not be loaded." onRetry={() => void trendsQuery.refetch()} /> : null}
            {trendsQuery.isLoading ? <SettingsLoading label="Loading AI usage trends" /> : null}
            {trendsQuery.data ? <TrendBars items={trendsQuery.data.trend} /> : null}
          </SettingsCard>
          <SettingsCard title="Breakdowns" description="Counts and tokens grouped by model and request category.">
            <div className="grid gap-4 lg:grid-cols-2">
              <div>
                <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">By model</p>
                <TrendBars items={trendsQuery.data?.by_model ?? usageQuery.data.by_model} />
              </div>
              <div>
                <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">By category</p>
                <TrendBars items={trendsQuery.data?.by_category ?? usageQuery.data.by_category} />
              </div>
            </div>
          </SettingsCard>
        </>
      ) : null}

      <SettingsCard title="Request history" description="Filters and pagination stay local to this workspace view.">
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <span className="text-xs text-muted-foreground">Status:</span>
          <NativeSelect
            aria-label="AI request status filter"
            value={status}
            onChange={(event) => {
              setStatus(event.target.value);
              setPage(1);
            }}
          >
            <option value="">All</option>
            {["completed", "failed", "cancelled", "insufficient_evidence", "provider_error", "rate_limited", "timeout"].map((value) => (
              <option key={value} value={value}>{value}</option>
            ))}
          </NativeSelect>
          <span className="text-xs text-muted-foreground">Category:</span>
          <NativeSelect
            aria-label="AI request category filter"
            value={category}
            onChange={(event) => {
              setCategory(event.target.value);
              setPage(1);
            }}
          >
            <option value="">All</option>
            {CATEGORY_OPTIONS.map((option) => <option key={option.value} value={option.value}>{option.value}</option>)}
          </NativeSelect>
        </div>
        {requestsQuery.isError ? <SettingsError message="AI request history could not be loaded." onRetry={() => void requestsQuery.refetch()} /> : null}
        <DataTable
          columns={requestColumns}
          data={requestsQuery.data?.items ?? []}
          isLoading={requestsQuery.isLoading}
          emptyMessage="No AI requests match these filters."
          page={page}
          pageSize={10}
          total={requestsQuery.data?.total}
          onPageChange={setPage}
          maxHeight="420px"
        />
      </SettingsCard>
    </AISurface>
  );
}

export function AIDiagnosticsPanel() {
  const diagnosticsQuery = useAIDiagnostics();
  const ragCapabilities = useRAGCapabilities();
  const ragDiagnostics = useRAGDiagnostics();

  if (diagnosticsQuery.isError) {
    return (
      <AISurface title="AI diagnostics" description="Provider limits, cache, concurrency and privacy signals.">
        <SettingsError message="AI diagnostics could not be loaded." onRetry={() => void diagnosticsQuery.refetch()} />
      </AISurface>
    );
  }
  if (diagnosticsQuery.isLoading || !diagnosticsQuery.data) {
    return (
      <AISurface title="AI diagnostics" description="Provider limits, cache, concurrency and privacy signals.">
        <SettingsLoading label="Loading AI diagnostics" />
      </AISurface>
    );
  }

  const diagnostics = diagnosticsQuery.data;

  return (
    <AISurface
      title="AI diagnostics"
      description="Read-only operational signals for the local Gemini integration."
      actions={
        <Button type="button" size="sm" variant="outline" disabled={diagnosticsQuery.isFetching} onClick={() => void diagnosticsQuery.refetch()}>
          {diagnosticsQuery.isFetching ? <LoaderCircle className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : null}
          Refresh
        </Button>
      }
    >
      <SettingsCard title="Runtime" badge={diagnostics.configured ? "Configured" : "Not configured"}>
        <KeyValueList
          items={[
            { label: "Provider", value: diagnostics.provider },
            { label: "Selected model", value: diagnostics.selected_model },
            { label: "SDK version", value: diagnostics.sdk_version },
            { label: "Checked at", value: formatDateTimeIST(diagnostics.checked_at) },
          ]}
        />
      </SettingsCard>
      <SettingsCard title="RAG evidence retrieval" badge={ragCapabilities.data?.read_only ? "Read-only" : "Unavailable"}>
        <KeyValueList
          items={[
            { label: "Retrieval strategies", value: (ragCapabilities.data?.retrieval_strategies ?? []).join(", ") || "—" },
            { label: "Embedding model", value: ragCapabilities.data?.embedding_model ?? "—" },
            { label: "Vector backend", value: ragCapabilities.data?.vector_backend ?? "—" },
            { label: "Citation validity", value: ragDiagnostics.data ? `${(ragDiagnostics.data.citation_validation_rate * 100).toFixed(1)}%` : "—" },
          ]}
        />
        <div role="note" data-testid="rag-settings-notice" className="mt-3 rounded-lg border border-indigo-200 bg-ai-soft/50 p-3 text-[11px] leading-relaxed text-foreground">
          {RAG_SYNTHETIC_NOTICE}
        </div>
      </SettingsCard>
      <SettingsCard title="Request and rate limits">
        <div className="grid gap-4 lg:grid-cols-2">
          <div>
            <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Request limits</p>
            <KeyValueList items={stateItems(recordOf(diagnostics.request_limits))} className="sm:grid-cols-1" />
          </div>
          <div>
            <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Rate limits</p>
            <KeyValueList items={stateItems(recordOf(diagnostics.rate_limits))} className="sm:grid-cols-1" />
          </div>
        </div>
      </SettingsCard>
      <SettingsCard title="Cache and concurrency">
        <div className="grid gap-4 lg:grid-cols-2">
          <div>
            <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Cache</p>
            <KeyValueList items={stateItems(recordOf(diagnostics.cache))} className="sm:grid-cols-1" />
          </div>
          <div>
            <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Concurrency</p>
            <KeyValueList items={stateItems(recordOf(diagnostics.concurrency))} className="sm:grid-cols-1" />
          </div>
        </div>
      </SettingsCard>
      <SettingsCard title="Error counts">
        {Object.keys(diagnostics.error_counts).length === 0 ? (
          <p className="text-xs text-muted-foreground">No error categories recorded.</p>
        ) : (
          <KeyValueList items={Object.entries(diagnostics.error_counts).map(([key, value]) => ({ label: key, value }))} />
        )}
      </SettingsCard>
      <SettingsCard title="Privacy">
        <div className="flex items-start gap-2 rounded-lg border border-blue-200 bg-primary-soft/60 px-3 py-2 text-xs leading-relaxed text-primary">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>Credentials remain backend-only. Prompts and documents are not persisted by default.</span>
        </div>
        <KeyValueList className="mt-3" items={stateItems(recordOf(diagnostics.privacy))} />
      </SettingsCard>
    </AISurface>
  );
}

export function AIPlaygroundPanel() {
  const { can } = useAuth();
  const canGenerate = can("ai:generate");
  const canAnalyze = can("ai:analyze_documents");
  const cancel = useCancelAIRequest();
  const analysis = useAnalyzeAIDocument();
  const [prompt, setPrompt] = useState("");
  const [category, setCategory] = useState<NonNullable<AIGenerateInput["category"]> | "">("financial_question");
  const [documentId, setDocumentId] = useState("");
  const [requestedModel, setRequestedModel] = useState("");
  const [analysisDocumentId, setAnalysisDocumentId] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [streamedText, setStreamedText] = useState("");
  const [response, setResponse] = useState<AIResponse | null>(null);
  const [requestMeta, setRequestMeta] = useState<{ id: string; status: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const runGeneration = async () => {
    if (prompt.trim().length < 3) {
      setError("Enter a prompt with at least 3 characters.");
      return;
    }
    const payload: AIGenerateInput = {
      prompt: prompt.trim(),
      category: category || null,
      document_id: documentId.trim() || null,
      requested_model: requestedModel.trim() || null,
    };
    setError(null);
    setResponse(null);
    setStreamedText("");
    setRequestMeta(null);
    setBusy(true);
    try {
      if (streaming) {
        const controller = new AbortController();
        abortRef.current = controller;
        try {
          await streamAI(payload, (event) => {
            setRequestMeta({ id: event.request_id, status: event.status ?? event.event });
            if (event.event === "delta") setStreamedText((current) => `${current}${event.text}`);
            if (event.event === "error") setError(event.error_category ?? "The AI stream reported an error.");
          }, controller.signal);
        } finally {
          abortRef.current = null;
        }
      } else {
        const result = await generateAI(payload);
        setResponse(result);
        setRequestMeta({ id: result.request_id, status: result.status });
      }
    } catch (cause) {
      setError(describe(cause));
    } finally {
      setBusy(false);
    }
  };

  const activeRequestId = response?.request_id ?? requestMeta?.id ?? null;

  return (
    <AISurface
      title="AI playground"
      description="Evidence-grounded demonstrations with authoritative calculations shown separately."
      actions={<Badge variant="ai">Explanations only</Badge>}
    >
      {!canGenerate && !canAnalyze ? (
        <SettingsCard title="Access denied" badge="AI permission required" description="Your role does not include generation or document analysis permissions.">
          <p className="text-xs text-muted-foreground">Ask an owner or admin for ai:generate or ai:analyze_documents to run this surface.</p>
        </SettingsCard>
      ) : null}
      <SettingsCard title="Prompt" description="Prompts are treated as untrusted input. Generated text is never authoritative.">
        <div className="grid gap-4">
          <SettingsField label="Prompt" hint="At least 3 characters. No financial figure is inferred from generated text.">
            <textarea
              aria-label="AI prompt"
              value={prompt}
              maxLength={12000}
              rows={5}
              disabled={!canGenerate || busy}
              onChange={(event) => setPrompt(event.target.value)}
              className="flex min-h-24 w-full rounded-lg border border-border bg-card px-3 py-2 text-sm text-foreground outline-none transition-colors placeholder:text-muted-foreground focus:border-primary focus:ring-2 focus:ring-primary/10 disabled:cursor-not-allowed disabled:opacity-60"
              placeholder="Ask about a recorded payout, refund or invoice..."
            />
          </SettingsField>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <SettingsField label="Category">
              <NativeSelect
                aria-label="AI category"
                value={category}
                disabled={!canGenerate || busy}
                onChange={(event) => setCategory(event.target.value as NonNullable<AIGenerateInput["category"]> | "")}
              >
                <option value="">Automatic</option>
                {CATEGORY_OPTIONS.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
              </NativeSelect>
            </SettingsField>
            <SettingsField label="Document ID" hint="Optional evidence scope.">
              <Input value={documentId} maxLength={36} disabled={!canGenerate || busy} onChange={(event) => setDocumentId(event.target.value)} />
            </SettingsField>
            <SettingsField label="Requested model" hint="Optional; falls back to configuration.">
              <Input value={requestedModel} maxLength={80} disabled={!canGenerate || busy} onChange={(event) => setRequestedModel(event.target.value)} />
            </SettingsField>
            <SettingsField label="Delivery">
              <NativeSelect aria-label="AI delivery mode" value={streaming ? "stream" : "standard"} disabled={!canGenerate || busy} onChange={(event) => setStreaming(event.target.value === "stream")}>
                <option value="standard">Standard response</option>
                <option value="stream">Streaming text</option>
              </NativeSelect>
            </SettingsField>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button type="button" disabled={!canGenerate || busy} onClick={() => void runGeneration()}>
              {busy ? <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" /> : null}
              Generate explanation
            </Button>
            <Button
              type="button"
              variant="outline"
              disabled={!activeRequestId || cancel.isPending}
              onClick={() => {
                abortRef.current?.abort();
                if (activeRequestId) cancel.mutate(activeRequestId);
              }}
            >
              Cancel request
            </Button>
          </div>
          {error ? <p role="alert" className="text-xs text-destructive">{error}</p> : null}
          {cancel.error ? <p role="alert" className="text-xs text-destructive">{describe(cancel.error)}</p> : null}
          {requestMeta ? (
            <KeyValueList
              items={[
                { label: "Request ID", value: requestMeta.id },
                { label: "Request status", value: requestMeta.status },
                { label: "Delivery", value: streaming ? "Streaming text" : "Standard response" },
              ]}
            />
          ) : null}
        </div>
      </SettingsCard>

      {streamedText ? (
        <SettingsCard title="Streamed explanation" badge="Not authoritative" description="Streaming delivers text only; structured evidence is provided by standard generation.">
          <p className="whitespace-pre-wrap text-sm leading-relaxed text-foreground">{streamedText}</p>
        </SettingsCard>
      ) : null}

      {response ? (
        <>
          <SettingsCard title="Generated explanation" badge="Not authoritative" description="Gemini output is explanatory text and must never replace authoritative financial calculations.">
            <p className="text-sm leading-relaxed text-foreground">{response.generated_explanation}</p>
            <KeyValueList
              className="mt-3"
              items={[
                { label: "Request ID", value: response.request_id },
                { label: "Status", value: response.status },
                { label: "Category", value: response.category },
                { label: "Model", value: response.model_id },
                { label: "Evidence status", value: response.evidence_status },
                { label: "Latency", value: `${response.latency_ms} ms` },
                { label: "Prompt version", value: response.prompt_version },
                { label: "Input tokens", value: stringOf(response.usage.input_tokens) },
                { label: "Output tokens", value: stringOf(response.usage.output_tokens) },
                { label: "Tokens estimated", value: response.usage.tokens_estimated ? "Yes" : "No" },
              ]}
            />
          </SettingsCard>

          <SettingsCard title="Structured claims" badge={`${response.financial_claims.length} claims`}>
            {response.financial_claims.length === 0 ? (
              <p className="text-xs text-muted-foreground">No structured claims were retained.</p>
            ) : (
              <div className="space-y-2">
                {response.financial_claims.map((claim, index) => {
                  const item = recordOf(claim);
                  const refs = Array.isArray(item.evidence_refs) ? item.evidence_refs.map((ref) => stringOf(ref)).join(", ") : "—";
                  return (
                    <div key={`${stringOf(item.label, `Claim ${index + 1}`)}-${index}`} className="rounded-lg border border-border bg-secondary/40 px-3 py-2">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p className="text-xs font-medium text-foreground">{stringOf(item.label, `Claim ${index + 1}`)}</p>
                        {typeof item.amount_paise === "number" ? <Badge variant="primary">{formatPaise(item.amount_paise, { showPaise: true })}</Badge> : null}
                      </div>
                      <p className="mt-1 text-xs text-muted-foreground">{stringOf(item.value)}</p>
                      <p className="mt-1 font-mono text-[11px] text-muted-foreground">Evidence: {refs}</p>
                    </div>
                  );
                })}
              </div>
            )}
          </SettingsCard>

          <SettingsCard title="Authoritative calculation trace" badge={response.calculation_trace.calculation_version} description={`Authority · ${response.calculation_trace.authority}`}>
            {response.calculation_trace.entries.length === 0 ? (
              <p className="text-xs text-muted-foreground">No recorded authoritative amounts were supplied.</p>
            ) : (
              <div className="space-y-2">
                {response.calculation_trace.entries.map((entry, index) => (
                  <div key={`${entry.label}-${index}`} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-secondary/40 px-3 py-2">
                    <div className="min-w-0">
                      <p className="text-xs font-medium text-foreground">{entry.label}</p>
                      <p className="text-[11px] text-muted-foreground">{entry.calculation} · {entry.source_refs.join(", ") || "—"}</p>
                    </div>
                    <span className="financial-number text-xs text-foreground">{formatPaise(entry.value_paise, { showPaise: true })}</span>
                  </div>
                ))}
              </div>
            )}
            {response.calculation_trace.residual_paise !== null ? (
              <p className="mt-3 text-xs text-muted-foreground">Residual: {formatPaise(response.calculation_trace.residual_paise, { showPaise: true })}</p>
            ) : null}
            <ul className="mt-3 list-disc space-y-1 pl-5 text-xs text-muted-foreground">
              {response.calculation_trace.limitations.map((limitation) => <li key={limitation}>{limitation}</li>)}
            </ul>
          </SettingsCard>

          <SettingsCard title="Evidence references" badge={response.evidence_status}>
            {response.evidence.length === 0 ? (
              <p className="text-xs text-muted-foreground">No evidence references were supplied.</p>
            ) : (
              <div className="space-y-2">
                {response.evidence.map((item) => (
                  <div key={item.ref} className="rounded-lg border border-border bg-secondary/40 px-3 py-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="min-w-0">
                        <p className="text-xs font-medium text-foreground">{item.label}</p>
                        <p className="font-mono text-[11px] text-muted-foreground">{item.ref} · {item.kind} · {item.source_path}</p>
                      </div>
                      <div className="flex flex-wrap items-center gap-2">
                        {item.amount_paise !== null ? <span className="financial-number text-xs text-foreground">{formatPaise(item.amount_paise, { showPaise: true })}</span> : null}
                        <Badge variant={item.verified ? "success" : "warning"}>{item.verified ? "Verified" : "Unverified"}</Badge>
                      </div>
                    </div>
                    <p className="mt-1 text-xs text-muted-foreground">{item.description}</p>
                    {item.record_id ? <p className="mt-1 font-mono text-[11px] text-muted-foreground">Record · {item.record_id}</p> : null}
                  </div>
                ))}
              </div>
            )}
          </SettingsCard>

          <SettingsCard title="Unsupported claims and limitations" badge="Review required">
            <div className="grid gap-4 lg:grid-cols-2">
              <div>
                <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Removed claims</p>
                {response.unsupported_claims_removed.length === 0 ? (
                  <p className="text-xs text-muted-foreground">None removed.</p>
                ) : (
                  <ul className="list-disc space-y-1 pl-5 text-xs text-muted-foreground">
                    {response.unsupported_claims_removed.map((claim) => <li key={claim}>{claim}</li>)}
                  </ul>
                )}
              </div>
              <div>
                <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Limitations</p>
                <ul className="list-disc space-y-1 pl-5 text-xs text-muted-foreground">
                  {response.limitations.map((limitation) => <li key={limitation}>{limitation}</li>)}
                </ul>
              </div>
            </div>
          </SettingsCard>
        </>
      ) : null}

      <SettingsCard
        title="Document analysis"
        description="Analyze extracted evidence for a local document. Candidates always require human review."
        actions={
          <Button
            type="button"
            size="sm"
            variant="outline"
            disabled={!canAnalyze || analysis.isPending || analysisDocumentId.trim().length === 0}
            onClick={() => analysis.mutate(analysisDocumentId.trim())}
          >
            {analysis.isPending ? <LoaderCircle className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : null}
            Analyze document
          </Button>
        }
      >
        {!canAnalyze ? <p className="mb-3 text-xs text-muted-foreground">Your role does not include ai:analyze_documents.</p> : null}
        <SettingsField label="Document ID" hint="Must be a document already present in the active merchant workspace.">
          <Input value={analysisDocumentId} maxLength={36} disabled={!canAnalyze || analysis.isPending} onChange={(event) => setAnalysisDocumentId(event.target.value)} />
        </SettingsField>
        {analysis.error ? <p role="alert" className="mt-3 text-xs text-destructive">{describe(analysis.error)}</p> : null}
        {analysis.data ? (
          <>
            <KeyValueList
              className="mt-3"
              items={[
                { label: "Request ID", value: analysis.data.request_id },
                { label: "Document ID", value: analysis.data.document_id },
                { label: "Model", value: analysis.data.model_id },
                { label: "Review required", value: analysis.data.review_required ? "Yes" : "No" },
                { label: "Checked at", value: formatDateTimeIST(analysis.data.checked_at) },
              ]}
            />
            <div className="mt-3 space-y-2">
              {analysis.data.candidates.length === 0 ? (
                <p className="text-xs text-muted-foreground">No field candidates were produced.</p>
              ) : (
                analysis.data.candidates.map((candidate) => (
                  <div key={candidate.id} className="rounded-lg border border-border bg-secondary/40 px-3 py-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-xs font-medium text-foreground">{candidate.field_name}</p>
                      <div className="flex flex-wrap gap-2">
                        <Badge variant="neutral">{candidate.confidence}</Badge>
                        <Badge variant="warning">{candidate.review_status}</Badge>
                      </div>
                    </div>
                    <p className="mt-1 text-xs text-foreground">Candidate · {candidate.candidate_value}</p>
                    <p className="mt-1 text-[11px] text-muted-foreground">Original OCR: {candidate.original_ocr} · {candidate.source_reference}</p>
                  </div>
                ))
              )}
            </div>
            {analysis.data.validation_findings.length > 0 ? (
              <ul className="mt-3 list-disc space-y-1 pl-5 text-xs text-muted-foreground">
                {analysis.data.validation_findings.map((finding) => <li key={finding}>{finding}</li>)}
              </ul>
            ) : null}
            {analysis.data.evidence.length > 0 ? (
              <div className="mt-3 space-y-2">
                {analysis.data.evidence.map((item) => (
                  <div key={item.ref} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border px-3 py-2">
                    <span className="text-xs text-foreground">{item.label} · {item.source_path}</span>
                    <span className="flex items-center gap-2">
                      {item.amount_paise !== null ? <span className="financial-number text-xs">{formatPaise(item.amount_paise, { showPaise: true })}</span> : null}
                      <Badge variant={item.verified ? "success" : "warning"}>{item.verified ? "Verified" : "Unverified"}</Badge>
                    </span>
                  </div>
                ))}
              </div>
            ) : null}
          </>
        ) : null}
      </SettingsCard>
    </AISurface>
  );
}

export function AIToolsPanel() {
  const toolsQuery = useAITools();
  const diagnosticsQuery = useAIDiagnostics();

  if (toolsQuery.isError) {
    return (
      <AISurface title="AI tools" description="Allowlisted read-only tools available to the assistant.">
        <SettingsError message="AI tools could not be loaded." onRetry={() => void toolsQuery.refetch()} />
      </AISurface>
    );
  }
  if (toolsQuery.isLoading || !toolsQuery.data) {
    return (
      <AISurface title="AI tools" description="Allowlisted read-only tools available to the assistant.">
        <SettingsLoading label="Loading AI tools" />
      </AISurface>
    );
  }

  const toolColumns: ColumnDef<(typeof toolsQuery.data.tools)[number]>[] = [
    { accessorKey: "name", header: "Tool", cell: ({ row }) => <span className="font-mono text-[11px]">{row.original.name}</span> },
    { accessorKey: "description", header: "Description", cell: ({ row }) => <span className="text-xs text-muted-foreground">{row.original.description}</span> },
    { accessorKey: "permission", header: "Permission", cell: ({ row }) => <Badge variant="neutral">{row.original.permission}</Badge> },
    {
      id: "flags",
      header: "Flags",
      cell: ({ row }) => (
        <div className="flex flex-wrap gap-1">
          <Badge variant={row.original.mutates_financial_records ? "danger" : "success"}>
            {row.original.mutates_financial_records ? "Mutates records" : "Read only"}
          </Badge>
          <Badge variant={row.original.accepts_merchant_id ? "warning" : "neutral"}>
            {row.original.accepts_merchant_id ? "Accepts merchant id" : "Server merchant context"}
          </Badge>
        </div>
      ),
    },
  ];

  return (
    <AISurface
      title="AI tools"
      description="Every tool is allowlisted, permission-checked and backed by deterministic calculations."
      actions={<Badge variant="neutral">{toolsQuery.data.tools.length} tools</Badge>}
    >
      <SettingsCard title="Calculation authority" badge={toolsQuery.data.calculation_version}>
        <KeyValueList
          items={[
            { label: "Calculation version", value: toolsQuery.data.calculation_version },
            { label: "Registered tools", value: toolsQuery.data.tools.length },
            { label: "Financial mutations", value: "None" },
            { label: "Merchant context", value: "Server controlled" },
          ]}
        />
      </SettingsCard>
      <SettingsCard title="Tool registry" description="Tools cannot change configuration, authorization, financial records or external requests.">
        <DataTable
          columns={toolColumns}
          data={toolsQuery.data.tools}
          emptyMessage="No AI tools are registered."
          maxHeight="480px"
        />
      </SettingsCard>
      <SettingsCard title="Privacy statement" description="Reported by the backend diagnostics endpoint when available.">
        <div role="note" className="flex items-start gap-2 rounded-lg border border-blue-200 bg-primary-soft/60 px-3 py-2 text-xs leading-relaxed text-primary">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>API credentials stay in the backend, merchant context is server-controlled, and prompts or documents are not persisted by default.</span>
        </div>
        {diagnosticsQuery.error ? <p role="alert" className="mt-3 text-xs text-destructive">{describe(diagnosticsQuery.error)}</p> : null}
        {diagnosticsQuery.data ? (
          <KeyValueList className="mt-3" items={stateItems(recordOf(diagnosticsQuery.data.privacy))} />
        ) : null}
      </SettingsCard>
    </AISurface>
  );
}
