import type { QueryClient, QueryKey } from "@tanstack/react-query";
import { simulationStatusSchema, type SimulationStatusResponse } from "@/lib/api/client";
import {
  alertKeys,
  backendKeys,
  financialKeys,
  invoiceKeys,
  refundKeys,
  reconciliationKeys,
  reportKeys,
  settlementKeys,
  setFallbackPolling,
  simulationKeys,
  taxKeys,
  transactionKeys,
} from "@/lib/api/queries";
import { documentKeys } from "@/lib/api/documents";
import { assistantInvalidationKeys } from "@/lib/assistant/queries";
import { aiKeys } from "@/lib/ai/queries";
import { ragKeys } from "@/lib/rag/queries";
import { guardKeys } from "@/lib/guard/queries";
import { getEventFamily } from "@/lib/events/event-handlers";
import type { StreamEvent } from "@/lib/events/event-types";
import { phase15Keys } from "@/lib/settings/queries";

const BATCH_DELAY_MS = 300;

type PendingInvalidation = { key: QueryKey };

const pendingInvalidations = new Map<string, PendingInvalidation>();
let flushTimer: ReturnType<typeof setTimeout> | null = null;

const dashboardOverviewKey = financialKeys.dashboardOverview({ range: "30d" }).slice(0, 2);
const dashboardSummaryKey = financialKeys.dashboardSummary("365d").slice(0, 2);
const dashboardActivityKey = financialKeys.dashboardActivity("365d").slice(0, 2);
const financialMetricsKey = financialKeys.metrics("365d").slice(0, 2);
const taxSummaryKey = financialKeys.taxSummary("__all").slice(0, 2);
const settlementKey = financialKeys.settlements({}).slice(0, 2);
const settlementSummaryKey = settlementKeys.summary({}).slice(0, 2);
const settlementTrendsKey = settlementKeys.trends({}).slice(0, 2);
const settlementExplorerKey = settlementKeys.explorer({}).slice(0, 2);
const settlementDetailKey = settlementKeys.detail("").slice(0, 2);
const settlementBreakdownKey = settlementKeys.breakdown("").slice(0, 2);
const settlementTransactionsKey = settlementKeys.transactions("", {}).slice(0, 2);
const settlementRefundsKey = settlementKeys.refunds("", {}).slice(0, 2);
const settlementAdjustmentsKey = settlementKeys.adjustments("", {}).slice(0, 2);
const settlementTimelineKey = settlementKeys.timeline("").slice(0, 2);
const settlementEvidenceKey = settlementKeys.evidence("").slice(0, 2);
const settlementDiscrepancyKey = settlementKeys.discrepancy("").slice(0, 2);
const settlementExplorerKeys = [
  settlementSummaryKey,
  settlementTrendsKey,
  settlementExplorerKey,
  settlementDetailKey,
  settlementBreakdownKey,
  settlementTransactionsKey,
  settlementRefundsKey,
  settlementAdjustmentsKey,
  settlementTimelineKey,
  settlementEvidenceKey,
  settlementDiscrepancyKey,
];
const settlementPaymentKeys = settlementExplorerKeys;
const settlementAnomalyKeys = settlementExplorerKeys;
const transactionSummaryKey = transactionKeys.summary({}).slice(0, 2);
const transactionTrendsKey = transactionKeys.trends({}).slice(0, 2);
const transactionPaymentMethodsKey = transactionKeys.paymentMethods({}).slice(0, 2);
const transactionFailuresKey = transactionKeys.failures({}).slice(0, 2);
const transactionDetailKey = transactionKeys.detail("").slice(0, 2);
const transactionBreakdownKey = transactionKeys.breakdown("").slice(0, 2);
const transactionSettlementsKey = transactionKeys.settlements("").slice(0, 2);
const transactionRefundsKey = transactionKeys.refunds("").slice(0, 2);
const transactionInvoiceKey = transactionKeys.invoice("").slice(0, 2);
const transactionTimelineKey = transactionKeys.timeline("").slice(0, 2);
const transactionEvidenceKey = transactionKeys.evidence("").slice(0, 2);
const transactionAnalyticsKeys = [
  transactionSummaryKey,
  transactionTrendsKey,
  transactionPaymentMethodsKey,
  transactionFailuresKey,
];
const transactionDetailKeys = [
  transactionDetailKey,
  transactionBreakdownKey,
  transactionSettlementsKey,
  transactionRefundsKey,
  transactionInvoiceKey,
  transactionTimelineKey,
  transactionEvidenceKey,
];
const transactionPaymentKeys = [...transactionAnalyticsKeys, ...transactionDetailKeys];
const refundTransactionKeys = [
  transactionSummaryKey,
  transactionTrendsKey,
  transactionFailuresKey,
  transactionDetailKey,
  transactionBreakdownKey,
  transactionRefundsKey,
  transactionEvidenceKey,
];
const settlementTransactionKeys = [
  transactionSummaryKey,
  transactionDetailKey,
  transactionBreakdownKey,
  transactionSettlementsKey,
  transactionEvidenceKey,
];
const invoiceSummaryKey = invoiceKeys.summary({}).slice(0, 2);
const invoiceTrendsKey = invoiceKeys.trends({}).slice(0, 2);
const invoiceAgingKey = invoiceKeys.aging({}).slice(0, 2);
const invoiceCustomersKey = invoiceKeys.customers({}).slice(0, 2);
const invoiceExplorerKey = invoiceKeys.explorer({}).slice(0, 2);
const invoiceDetailKey = invoiceKeys.detail("").slice(0, 2);
const invoiceLineItemsKey = invoiceKeys.lineItems("").slice(0, 2);
const invoicePaymentsKey = invoiceKeys.payments("").slice(0, 2);
const invoiceTimelineKey = invoiceKeys.timeline("").slice(0, 2);
const invoiceEvidenceKey = invoiceKeys.evidence("").slice(0, 2);
const invoiceRemindersKey = invoiceKeys.reminders("").slice(0, 2);
const invoiceQueryKeys = [
  invoiceSummaryKey,
  invoiceTrendsKey,
  invoiceAgingKey,
  invoiceCustomersKey,
  invoiceExplorerKey,
  invoiceDetailKey,
  invoiceLineItemsKey,
  invoicePaymentsKey,
  invoiceTimelineKey,
  invoiceEvidenceKey,
  invoiceRemindersKey,
];
const refundSummaryKey = refundKeys.summary({}).slice(0, 2);
const refundTrendsKey = refundKeys.trends({}).slice(0, 2);
const refundReasonsKey = refundKeys.reasons({}).slice(0, 2);
const refundFailuresKey = refundKeys.failures({}).slice(0, 2);
const refundAgingKey = refundKeys.aging({}).slice(0, 2);
const refundExplorerKey = refundKeys.explorer({}).slice(0, 2);
const refundDetailKey = refundKeys.detail("").slice(0, 2);
const refundTimelineKey = refundKeys.timeline("").slice(0, 2);
const refundFinancialImpactKey = refundKeys.financialImpact("").slice(0, 2);
const refundSettlementsKey = refundKeys.settlements("").slice(0, 2);
const refundInvoiceKey = refundKeys.invoice("").slice(0, 2);
const refundEvidenceKey = refundKeys.evidence("").slice(0, 2);
const refundEligibilityKey = refundKeys.eligibility("").slice(0, 2);
const refundQueryKeys = [
  refundSummaryKey,
  refundTrendsKey,
  refundReasonsKey,
  refundFailuresKey,
  refundAgingKey,
  refundExplorerKey,
  refundDetailKey,
  refundTimelineKey,
  refundFinancialImpactKey,
  refundSettlementsKey,
  refundInvoiceKey,
  refundEvidenceKey,
  refundEligibilityKey,
];
const taxIntelligenceSummaryKey = taxKeys.summary({}).slice(0, 2);
const taxTrendsKey = taxKeys.trends({}).slice(0, 2);
const taxBreakdownKey = taxKeys.breakdown({}).slice(0, 2);
const taxPeriodsKey = taxKeys.periods({}).slice(0, 2);
const taxAnomaliesKey = taxKeys.anomalies({}).slice(0, 2);
const taxReconciliationKey = taxKeys.reconciliation({}).slice(0, 2);
const taxFilingChecklistKey = taxKeys.filingChecklist({}).slice(0, 2);
const taxExplorerKey = taxKeys.explorer({}).slice(0, 2);
const taxDetailKey = taxKeys.detail("").slice(0, 2);
const taxEvidenceKey = taxKeys.evidence("").slice(0, 2);
const taxLinkedSourceKey = taxKeys.linkedSource("").slice(0, 2);
const taxTimelineKey = taxKeys.timeline("").slice(0, 2);
const taxAdjustmentsKey = taxKeys.adjustments("").slice(0, 2);
const taxWorkspaceKeys = [
  taxIntelligenceSummaryKey,
  taxTrendsKey,
  taxBreakdownKey,
  taxPeriodsKey,
  taxExplorerKey,
];
const taxReconciliationKeys = [taxReconciliationKey, taxFilingChecklistKey];
const taxAnomalyKeys = [taxAnomaliesKey, taxDetailKey, taxEvidenceKey, taxTimelineKey];
const taxAdjustmentKeys = [taxAdjustmentsKey, taxDetailKey, taxEvidenceKey, taxLinkedSourceKey];
const taxQueryKeys = [
  taxKeys.all,
  ...taxWorkspaceKeys,
  ...taxReconciliationKeys,
  ...taxAnomalyKeys,
  ...taxAdjustmentKeys,
  taxLinkedSourceKey,
];
const alertKey = financialKeys.alerts({}).slice(0, 2);
const alertSummaryKey = alertKeys.summary();
const alertListKey = alertKeys.list({}).slice(0, 2);
const alertTrendsKey = alertKeys.trends("").slice(0, 2);
const alertCategoriesKey = alertKeys.categories();
const alertSeveritiesKey = alertKeys.severities();
const alertRulesKey = alertKeys.rules();
const alertRuleKey = alertKeys.rule("").slice(0, 2);
const alertRuleVersionsKey = alertKeys.ruleVersions("").slice(0, 2);
const alertRulePreviewKey = alertKeys.rulePreview("").slice(0, 2);
const alertDetailKey = alertKeys.detail("").slice(0, 2);
const alertEvidenceKey = alertKeys.evidence("").slice(0, 2);
const alertTimelineKey = alertKeys.timeline("").slice(0, 2);
const alertAssistantContextKey = alertKeys.assistantContext("").slice(0, 2);
const alertNotificationsKey = alertKeys.notifications();
const anomalyListKey = alertKeys.anomalies({}).slice(0, 2);
const anomalySummaryKey = alertKeys.anomalySummary();
const alertModelStatusKey = alertKeys.modelStatus();
const alertModelMetricsKey = alertKeys.modelMetrics();
const alertIntelligenceQueryKeys = [
  alertSummaryKey,
  alertListKey,
  alertTrendsKey,
  alertCategoriesKey,
  alertSeveritiesKey,
  alertRulesKey,
  alertRuleKey,
  alertRuleVersionsKey,
  alertRulePreviewKey,
  alertDetailKey,
  alertEvidenceKey,
  alertTimelineKey,
  alertAssistantContextKey,
  alertNotificationsKey,
  anomalyListKey,
  anomalySummaryKey,
  alertModelStatusKey,
  alertModelMetricsKey,
];
const refundKey = financialKeys.refunds({}).slice(0, 2);
const invoiceKey = financialKeys.invoices({}).slice(0, 2);
const reportKey = reportKeys.all;
const reportHistoryKey = reportKeys.history({}).slice(0, 2);
const reconciliationRootKey = reconciliationKeys.all;
const reconciliationSummaryKey = reconciliationKeys.summary({}).slice(0, 2);
const reconciliationTrendsKey = reconciliationKeys.trends({}).slice(0, 2);
const reconciliationSettlementsKey = reconciliationKeys.settlements({}).slice(0, 2);
const reconciliationTransactionsKey = reconciliationKeys.transactions({}).slice(0, 2);
const reconciliationRefundsKey = reconciliationKeys.refunds({}).slice(0, 2);
const reconciliationInvoicesKey = reconciliationKeys.invoices({}).slice(0, 2);
const reconciliationFeesKey = reconciliationKeys.fees({}).slice(0, 2);
const reconciliationTaxKey = reconciliationKeys.tax({}).slice(0, 2);
const reconciliationDiscrepanciesKey = reconciliationKeys.discrepancies({}).slice(0, 2);
const reconciliationPayoutAnalysisKey = reconciliationKeys.payoutAnalysis({}).slice(0, 2);
const reconciliationPayoutExplanationKey = reconciliationKeys.payoutExplanation({}).slice(0, 2);
const reconciliationExecutionsKey = reconciliationKeys.executions({}).slice(0, 2);
const reconciliationExecutionKey = reconciliationKeys.execution("").slice(0, 2);
const reconciliationResultKey = reconciliationKeys.detail("").slice(0, 2);
const reconciliationEvidenceKey = reconciliationKeys.evidence("").slice(0, 2);
const reconciliationCalculationKey = reconciliationKeys.calculation("").slice(0, 2);
const reconciliationRelationshipsKey = reconciliationKeys.relationships("").slice(0, 2);
const reconciliationAssistantContextKey = reconciliationKeys.assistantContext("").slice(0, 2);
const reconciliationQueryKeys = [
  reconciliationSummaryKey,
  reconciliationTrendsKey,
  reconciliationSettlementsKey,
  reconciliationTransactionsKey,
  reconciliationRefundsKey,
  reconciliationInvoicesKey,
  reconciliationFeesKey,
  reconciliationTaxKey,
  reconciliationDiscrepanciesKey,
  reconciliationPayoutAnalysisKey,
  reconciliationPayoutExplanationKey,
  reconciliationExecutionsKey,
  reconciliationExecutionKey,
  reconciliationResultKey,
  reconciliationEvidenceKey,
  reconciliationCalculationKey,
  reconciliationRelationshipsKey,
  reconciliationAssistantContextKey,
];
const documentQueryKeys = [documentKeys.all];
const simulationEventsKey = simulationKeys.events({}).slice(0, 2);
const simulationRunsKey = simulationKeys.runs({}).slice(0, 2);
const simulationOperationsKey = simulationKeys.operations({}).slice(0, 2);

const phase15SettingsCategoryPrefix = phase15Keys.settingsCategory("").slice(0, -1);
const phase15SettingsActivityPrefix = phase15Keys.settingsActivity({}).slice(0, -1);
const phase15SimulationPrefix = ["phase15-settings", "simulation"] as const;
const phase15SessionsPrefix = phase15Keys.sessions({}).slice(0, -1);
const phase15ScenarioExecutionsPrefix = phase15Keys.scenarioExecutions({}).slice(0, -1);
const SETTINGS_EVENT_TYPES = new Set(["settings.updated", "merchant.updated"]);
const NOTIFICATION_SETTINGS_EVENT_TYPES = new Set(["notification.preferences_updated"]);
const SIMULATION_SETTINGS_EVENT_TYPES = new Set([
  "simulation.config_updated",
  "simulation.scenario_started",
  "simulation.scenario_completed",
  "simulation.scenario_failed",
]);
const MODEL_SETTINGS_EVENT_TYPES = new Set(["model.status_updated"]);
const KNOWLEDGE_EVENT_TYPES = new Set([
  "knowledge.source.created",
  "knowledge.source.updated",
  "knowledge.source.indexed",
  "knowledge.source.excluded",
  "knowledge.embedding.completed",
  "knowledge.job.started",
  "knowledge.job.completed",
  "knowledge.job.failed",
  "rag.answer.generated",
  "rag.evaluation.completed",
]);
const ASSISTANT_EVENT_TYPES = new Set([
  "assistant.conversation.created",
  "assistant.conversation.updated",
  "assistant.conversation.deleted",
  "assistant.message.completed",
  "assistant.message.failed",
  "assistant.message.cancelled",
]);
const GUARD_EVENT_TYPES = new Set([
  "guard.validation.completed",
  "guard.evidence.conflict.detected",
  "guard.evaluation.completed",
  "guard.policy.updated",
]);
const AI_EVENT_TYPES = new Set([
  "ai.request.completed",
  "ai.request.failed",
  "ai.usage.updated",
  "ai.configuration.updated",
  "ai.document.candidate.created",
]);

function queueInvalidations(keys: QueryKey[]): void {
  for (const key of keys) {
    pendingInvalidations.set(JSON.stringify(key), { key });
  }
  if (flushTimer !== null) return;
  flushTimer = setTimeout(() => {
    flushTimer = null;
    const pending = Array.from(pendingInvalidations.values());
    pendingInvalidations.clear();
    for (const { key } of pending) {
      void Promise.resolve(queryClientForBatch?.invalidateQueries({ queryKey: key, refetchType: "active" }));
    }
  }, BATCH_DELAY_MS);
}

let queryClientForBatch: QueryClient | null = null;

function scheduleInvalidations(queryClient: QueryClient, keys: QueryKey[]): void {
  queryClientForBatch = queryClient;
  queueInvalidations(keys);
}

function dashboardKeys(): QueryKey[] {
  return [dashboardSummaryKey, dashboardActivityKey, dashboardOverviewKey, financialMetricsKey];
}

function applyLifecycleStatus(queryClient: QueryClient, payload: Record<string, unknown>): void {
  const existing = queryClient.getQueryData<SimulationStatusResponse>(simulationKeys.status());
  if (!existing) return;
  const candidate: Record<string, unknown> = { ...existing };
  for (const key of [
    "status",
    "speed",
    "total_events_generated",
    "last_event_at",
    "active_run_id",
    "generated_transactions",
    "generated_operations",
    "failed_operations",
    "queued_operations",
    "circuit_breaker_state",
    "last_error_message",
    "started_at",
    "paused_at",
    "stopped_at",
  ]) {
    if (payload[key] !== undefined) candidate[key] = payload[key];
  }
  const parsed = simulationStatusSchema.safeParse(candidate);
  if (parsed.success) queryClient.setQueryData(simulationKeys.status(), parsed.data);
}

export function handleStreamEvent(queryClient: QueryClient, event: StreamEvent): void {
  if (event.type === "connected") {
    setFallbackPolling(false);
    return;
  }

  if (event.type === "heartbeat") return;

  if (event.type === "resync") {
    setFallbackPolling(true);
    scheduleInvalidations(queryClient, [
      simulationKeys.all,
      backendKeys.all,
      financialKeys.all,
      settlementKeys.all,
      transactionKeys.all,
      invoiceKeys.all,
      refundKeys.all,
      taxKeys.all,
      reportKeys.all,
      alertKeys.all,
      reconciliationRootKey,
      documentKeys.all,
      assistantInvalidationKeys.all,
      aiKeys.all,
      ragKeys.all,
      guardKeys.all,
    ]);
    return;
  }

  setFallbackPolling(false);
  const eventType = event.event_type;

  if (SETTINGS_EVENT_TYPES.has(eventType)) {
    scheduleInvalidations(queryClient, [
      phase15Keys.settingsAggregate(),
      phase15SettingsCategoryPrefix,
      phase15SettingsActivityPrefix,
      phase15Keys.settingsHealth(),
      phase15Keys.settingsData(),
    ]);
    return;
  }

  if (NOTIFICATION_SETTINGS_EVENT_TYPES.has(eventType)) {
    scheduleInvalidations(queryClient, [
      phase15Keys.settingsAggregate(),
      phase15SettingsCategoryPrefix,
      phase15SettingsActivityPrefix,
      alertNotificationsKey,
    ]);
    return;
  }

  if (SIMULATION_SETTINGS_EVENT_TYPES.has(eventType)) {
    scheduleInvalidations(queryClient, [
      phase15SimulationPrefix,
      phase15Keys.simulationConfig(),
      phase15Keys.simulationStatus(),
      phase15Keys.simulationMetrics(),
      phase15Keys.liveMonitor(),
      phase15SessionsPrefix,
      phase15ScenarioExecutionsPrefix,
      simulationKeys.status(),
      simulationKeys.metrics(),
      simulationEventsKey,
      simulationRunsKey,
      simulationOperationsKey,
      backendKeys.simulation(),
    ]);
    return;
  }

  if (MODEL_SETTINGS_EVENT_TYPES.has(eventType)) {
    scheduleInvalidations(queryClient, [
      phase15Keys.modelManagement(),
      alertModelStatusKey,
      alertModelMetricsKey,
    ]);
    return;
  }

  if (ASSISTANT_EVENT_TYPES.has(eventType)) {
    scheduleInvalidations(queryClient, [
      assistantInvalidationKeys.all,
      assistantInvalidationKeys.conversations,
      assistantInvalidationKeys.conversation,
      assistantInvalidationKeys.messages,
      assistantInvalidationKeys.evidence,
      assistantInvalidationKeys.summary,
      assistantInvalidationKeys.diagnostics,
      assistantInvalidationKeys.activity,
      assistantInvalidationKeys.saved,
      simulationEventsKey,
    ]);
    return;
  }

  if (AI_EVENT_TYPES.has(eventType)) {
    scheduleInvalidations(queryClient, [aiKeys.all, simulationEventsKey]);
    return;
  }

  if (KNOWLEDGE_EVENT_TYPES.has(eventType)) {
    scheduleInvalidations(queryClient, [ragKeys.all, simulationEventsKey]);
    return;
  }

  const family = getEventFamily(eventType);

  if (GUARD_EVENT_TYPES.has(eventType) || family === "guard") {
    scheduleInvalidations(queryClient, [guardKeys.all, simulationEventsKey]);
    return;
  }

  if (family === "reconciliation") {
    scheduleInvalidations(queryClient, [reconciliationRootKey, dashboardOverviewKey, simulationEventsKey]);
    return;
  }

  if (eventType.startsWith("document.")) {
    scheduleInvalidations(queryClient, [...documentQueryKeys, simulationEventsKey]);
    return;
  }

  if (family === "simulation") {
    applyLifecycleStatus(queryClient, event.payload);
    scheduleInvalidations(queryClient, [
      simulationKeys.status(),
      simulationKeys.metrics(),
      simulationEventsKey,
      simulationRunsKey,
      simulationOperationsKey,
      backendKeys.simulation(),
    ]);
    return;
  }

  if (family === "payment") {
    const paymentInvoiceKeys =
      event.type === "financial" && event.event_type === "payment.captured"
        ? [invoiceKey, ...invoiceQueryKeys]
        : [];
    scheduleInvalidations(queryClient, [
      ...dashboardKeys(),
      taxSummaryKey,
      ...taxQueryKeys,
      simulationKeys.metrics(),
      simulationEventsKey,
      ...settlementPaymentKeys,
      ...transactionPaymentKeys,
      ...paymentInvoiceKeys,
      refundKey,
      ...refundQueryKeys,
      ...reconciliationQueryKeys,
    ]);
    return;
  }

  if (family === "refund") {
    scheduleInvalidations(queryClient, [
      ...dashboardKeys(),
      refundKey,
      ...refundQueryKeys,
      settlementKey,
      ...settlementExplorerKeys,
      simulationEventsKey,
      ...refundTransactionKeys,
      invoiceKey,
      ...invoiceQueryKeys,
      ...taxQueryKeys,
      ...reconciliationQueryKeys,
    ]);
    return;
  }

  if (family === "settlement" || family === "adjustment") {
    scheduleInvalidations(queryClient, [
      dashboardSummaryKey,
      dashboardActivityKey,
      dashboardOverviewKey,
      settlementKey,
      simulationEventsKey,
      ...settlementExplorerKeys,
      ...settlementTransactionKeys,
      refundKey,
      ...refundQueryKeys,
      ...taxQueryKeys,
      ...reconciliationQueryKeys,
    ]);
    return;
  }

  if (family === "report") {
    scheduleInvalidations(queryClient, [reportKey, reportHistoryKey, simulationEventsKey, ...reconciliationQueryKeys]);
    return;
  }

  if (family === "invoice") {
    scheduleInvalidations(queryClient, [
      invoiceKey,
      ...invoiceQueryKeys,
      refundKey,
      ...refundQueryKeys,
      ...taxQueryKeys,
      ...reconciliationQueryKeys,
    ]);
    return;
  }

  if (family === "alert" || family === "anomaly" || family === "rule" || family === "detection" || family === "notification") {
    scheduleInvalidations(queryClient, [
      alertKey,
      ...alertIntelligenceQueryKeys,
      dashboardActivityKey,
      dashboardOverviewKey,
      simulationEventsKey,
      ...settlementAnomalyKeys,
      transactionDetailKey,
      transactionEvidenceKey,
      ...taxQueryKeys,
      ...reconciliationQueryKeys,
    ]);
  }
}
