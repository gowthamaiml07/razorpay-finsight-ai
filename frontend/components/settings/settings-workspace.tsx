"use client";

import { Suspense, useEffect } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/components/auth/auth-provider";
import { useConnectionStatus } from "@/components/events/event-stream-provider";
import { PageHeader } from "@/components/shared/page-header";
import { AnomalyPreferencesPanel, AboutPanel, AppearancePanel, FinancialPanel, GeneralPanel, MerchantPanel, NotificationsPanel, OverviewPanel, ReportsPanel, RestoreDefaultsPanel } from "@/components/settings/panels/preferences-panels";
import {
  InvoiceConfigPanel,
  LiveMonitorPanel,
  PaymentMethodsPanel,
  RefundConfigPanel,
  ScenariosPanel,
  SettlementConfigPanel,
  SessionsPanel,
  SimulationControlPanel,
  TransactionConfigPanel,
} from "@/components/settings/panels/simulation-panels";
import { ActivityPanel, DataManagementPanel, DiagnosticsPanel, ModelManagementPanel, SystemHealthPanel } from "@/components/settings/panels/monitoring-panels";
import { SecurityPanel, TeamPanel } from "@/components/settings/panels/security-panels";
import {
  AIConfigurationPanel,
  AIDiagnosticsPanel,
  AIModelsPanel,
  AIPlaygroundPanel,
  AIProviderPanel,
  AIToolsPanel,
  AIUsagePanel,
} from "@/components/settings/panels/ai-panels";
import { SettingsError, SettingsLoading, SettingsSurface } from "@/components/settings/settings-ui";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { phase15Queries } from "@/lib/settings/queries";
import { AI_SYNTHETIC_NOTICE } from "@/lib/api/ai";
import type { StreamConnectionState } from "@/lib/events/event-types";
import { applySettingsAggregate, settingsAggregateSchema } from "@/lib/settings/preferences";
import { SETTINGS_NAV_GROUPS, SYNTHETIC_NOTICE, VIEW_LABELS, type SettingsView } from "@/lib/settings/constants";
import { parseSettingsView, settingsViewHref } from "@/lib/settings/view-state";

const SETTINGS_STREAM_LABELS: Record<StreamConnectionState, string> = {
  CONNECTED: "Stream connected",
  RECONNECTING: "Stream reconnecting",
  CONNECTING: "Stream connecting",
  DISCONNECTED: "Stream disconnected",
  ERROR: "Stream error",
};

const AI_VIEW_IDS = new Set<SettingsView>([
  "ai-provider",
  "ai-configuration",
  "ai-models",
  "ai-usage",
  "ai-diagnostics",
  "ai-playground",
  "ai-tools",
]);

function SettingsStreamBadge() {
  const connection = useConnectionStatus();
  const variant =
    connection.state === "CONNECTED"
      ? "success"
      : connection.state === "RECONNECTING" || connection.state === "CONNECTING"
        ? "warning"
        : "danger";
  return (
    <Badge variant={variant} className="whitespace-nowrap" aria-label={`Settings stream status: ${connection.state}`}>
      {SETTINGS_STREAM_LABELS[connection.state]}
    </Badge>
  );
}

function canViewAI(view: SettingsView, can: (permission: string) => boolean): boolean {
  if (!AI_VIEW_IDS.has(view) || !can("ai:read")) return false;
  if (view === "ai-usage" || view === "ai-diagnostics") return can("ai:usage");
  if (view === "ai-playground") return can("ai:generate") || can("ai:analyze_documents");
  return true;
}

function Workspace() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const view = parseSettingsView(searchParams.get("view"));
  const { can } = useAuth();
  const aggregateQuery = useQuery(phase15Queries.settingsAggregate());
  const aggregate = settingsAggregateSchema.safeParse(aggregateQuery.data);

  useEffect(() => {
    const parsed = settingsAggregateSchema.safeParse(aggregateQuery.data);
    if (parsed.success) applySettingsAggregate(parsed.data);
  }, [aggregateQuery.data]);

  const navigate = (next: SettingsView) => {
    router.push(settingsViewHref(next));
  };

  const heading = view === "simulation" ? "Engine controls" : VIEW_LABELS[view];
  const visibleGroups = SETTINGS_NAV_GROUPS.map((group) => ({
    ...group,
    items: group.items.filter((item) => {
      if (item.id === "security") return can("security:read");
      if (item.id === "team") return can("team:read");
      if (AI_VIEW_IDS.has(item.id)) return canViewAI(item.id, can);
      return true;
    }),
  })).filter((group) => group.items.length > 0);

  const renderPanel = () => {
    if (AI_VIEW_IDS.has(view) && !canViewAI(view, can)) {
      return (
        <SettingsSurface title="AI access restricted" description="This AI settings view is not available for the active role.">
          <div role="note" className="flex items-start gap-2 rounded-lg border border-blue-200 bg-primary-soft/60 px-3 py-2 text-xs leading-relaxed text-primary">
            <span>{AI_SYNTHETIC_NOTICE}</span>
          </div>
          <p className="mt-3 text-xs text-muted-foreground">An owner or admin with the required AI permission can open this view.</p>
        </SettingsSurface>
      );
    }
    switch (view) {
      case "overview":
        return aggregate.success ? <OverviewPanel aggregate={aggregate.data} onNavigate={navigate} /> : <SettingsError message="Settings overview could not be loaded." onRetry={() => void aggregateQuery.refetch()} />;
      case "merchant":
        return <MerchantPanel />;
      case "general":
        return <GeneralPanel />;
      case "appearance":
        return <AppearancePanel />;
      case "financial":
        return <FinancialPanel />;
      case "simulation":
        return <SimulationControlPanel />;
      case "transactions":
        return <TransactionConfigPanel />;
      case "payment-methods":
        return <PaymentMethodsPanel />;
      case "settlement":
        return <SettlementConfigPanel />;
      case "refund":
        return <RefundConfigPanel />;
      case "invoice":
        return <InvoiceConfigPanel />;
      case "scenarios":
        return <ScenariosPanel />;
      case "sessions":
        return <SessionsPanel />;
      case "security":
        return <SecurityPanel />;
      case "team":
        return <TeamPanel />;
      case "live-monitor":
        return <LiveMonitorPanel />;
      case "notifications":
        return <NotificationsPanel />;
      case "anomaly-detection":
        return <AnomalyPreferencesPanel />;
      case "model-management":
        return <ModelManagementPanel />;
      case "reports":
        return <ReportsPanel />;
      case "system":
        return <SystemHealthPanel />;
      case "data":
        return <DataManagementPanel />;
      case "activity":
        return <ActivityPanel />;
      case "about":
        return aggregate.success ? <AboutPanel aggregate={aggregate.data} /> : <SettingsError message="About information could not be loaded." onRetry={() => void aggregateQuery.refetch()} />;
      case "restore-defaults":
        return <RestoreDefaultsPanel />;
      case "diagnostics":
        return <DiagnosticsPanel />;
      case "ai-provider":
        return <AIProviderPanel />;
      case "ai-configuration":
        return <AIConfigurationPanel />;
      case "ai-models":
        return <AIModelsPanel />;
      case "ai-usage":
        return <AIUsagePanel />;
      case "ai-diagnostics":
        return <AIDiagnosticsPanel />;
      case "ai-playground":
        return <AIPlaygroundPanel />;
      case "ai-tools":
        return <AIToolsPanel />;
      default:
        return <SimulationControlPanel />;
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Workspace configuration"
        title="Settings"
        description="Settings and Control Center for merchant preferences, local simulation, monitoring and system diagnostics."
        badge={<Badge variant="neutral">Local development</Badge>}
      />
      <Tabs value={view} onValueChange={(value) => navigate(value as SettingsView)} orientation="vertical" className="flex flex-col gap-4 lg:flex-row">
        <TabsList
          aria-label="Settings sections"
          className="thin-scrollbar flex h-auto max-h-72 w-full flex-col gap-1 overflow-y-auto rounded-card border border-border bg-card p-2 lg:sticky lg:top-20 lg:h-fit lg:max-h-none lg:w-56 lg:shrink-0 lg:overflow-visible"
        >
          {visibleGroups.map((group) => (
            <div key={group.label} className="block w-full shrink-0">
              <p className="px-2 pb-1 pt-3 text-[10px] font-semibold uppercase tracking-[0.12em] text-muted-foreground">
                {group.label}
              </p>
              <div className="flex flex-col gap-1">
                {group.items.map((item) => (
                  <TabsTrigger
                    key={item.id}
                    value={item.id}
                    className="h-8 w-full shrink-0 justify-start whitespace-nowrap px-2.5 text-xs"
                  >
                    {item.label}
                  </TabsTrigger>
                ))}
              </div>
            </div>
          ))}
        </TabsList>

        <div className="min-w-0 flex-1 space-y-4">
          <div className="sticky top-16 z-20 flex flex-wrap items-center justify-between gap-2 rounded-card border border-border bg-background/95 px-4 py-3 backdrop-blur">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-sm font-semibold text-foreground">{heading}</h2>
              <Badge variant="ai">Synthetic</Badge>
              <SettingsStreamBadge />
            </div>
            <p className="max-w-xl text-[11px] leading-relaxed text-muted-foreground">{SYNTHETIC_NOTICE}</p>
          </div>
          {aggregateQuery.isLoading ? <SettingsLoading label="Loading settings workspace" /> : null}
          {aggregateQuery.isError ? (
            <p role="alert" className="text-xs text-destructive">
              Settings aggregate is unavailable. Individual surfaces still report their own load state.
            </p>
          ) : null}
          <TabsContent value={view} className="mt-0">
            {renderPanel()}
          </TabsContent>
        </div>
      </Tabs>
    </div>
  );
}

export function SettingsWorkspace() {
  return (
    <Suspense fallback={<SettingsLoading label="Loading settings workspace" />}>
      <Workspace />
    </Suspense>
  );
}
