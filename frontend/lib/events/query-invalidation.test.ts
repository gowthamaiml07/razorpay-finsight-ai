import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { QueryClient } from "@tanstack/react-query";
import {
  alertKeys,
  backendKeys,
  financialKeys,
  invoiceKeys,
  isFallbackPollingActive,
  refundKeys,
  reconciliationKeys,
  reportKeys,
  settlementKeys,
  setFallbackPolling,
  simulationKeys,
  taxKeys,
  transactionKeys,
} from "@/lib/api/queries";
import { aiKeys } from "@/lib/ai/queries";
import { assistantKeys } from "@/lib/assistant/queries";
import { handleStreamEvent } from "@/lib/events/query-invalidation";
import type {
  ConnectedStreamEvent,
  FinancialStreamEvent,
  HeartbeatStreamEvent,
  ResyncStreamEvent,
} from "@/lib/events/event-types";

const keyLabels = {
  aiRoot: aiKeys.all,
  assistantRoot: assistantKeys.all,
  assistantConversations: assistantKeys.conversations({}),
  assistantConversation: assistantKeys.conversation(""),
  assistantMessages: assistantKeys.messages("", {}),
  assistantEvidence: assistantKeys.evidence(""),
  assistantSummary: assistantKeys.summary(),
  assistantDiagnostics: assistantKeys.diagnostics(),
  assistantActivity: assistantKeys.activity({}),
  assistantSaved: assistantKeys.saved({}),
  health: backendKeys.health(),
  config: backendKeys.config(),
  database: backendKeys.database(),
  simulationStatus: simulationKeys.status(),
  simulationMetrics: simulationKeys.metrics(),
  simulationEvents: simulationKeys.events({}),
  simulationRuns: simulationKeys.runs({}),
  simulationOperations: simulationKeys.operations({}),
  dashboardOverview: financialKeys.dashboardOverview({ range: "30d" }),
  dashboardSummary: financialKeys.dashboardSummary("365d"),
  dashboardActivity: financialKeys.dashboardActivity("365d"),
  metrics: financialKeys.metrics("365d"),
  transactions: financialKeys.transactions({}),
  settlements: financialKeys.settlements({}),
  alerts: financialKeys.alerts({}),
  refunds: financialKeys.refunds({}),
  invoices: financialKeys.invoices({}),
  invoiceSummary: invoiceKeys.summary({}),
  invoiceTrends: invoiceKeys.trends({}),
  invoiceAging: invoiceKeys.aging({}),
  invoiceCustomers: invoiceKeys.customers({}),
  invoiceExplorer: invoiceKeys.explorer({}),
  invoiceDetail: invoiceKeys.detail(""),
  invoiceLineItems: invoiceKeys.lineItems(""),
  invoicePayments: invoiceKeys.payments(""),
  invoiceTimeline: invoiceKeys.timeline(""),
  invoiceEvidence: invoiceKeys.evidence(""),
  invoiceReminders: invoiceKeys.reminders(""),
  refundSummary: refundKeys.summary({}),
  refundTrends: refundKeys.trends({}),
  refundReasons: refundKeys.reasons({}),
  refundFailures: refundKeys.failures({}),
  refundAging: refundKeys.aging({}),
  refundExplorer: refundKeys.explorer({}),
  refundDetail: refundKeys.detail(""),
  refundTimeline: refundKeys.timeline(""),
  refundFinancialImpact: refundKeys.financialImpact(""),
  refundSettlements: refundKeys.settlements(""),
  refundInvoice: refundKeys.invoice(""),
  refundEvidence: refundKeys.evidence(""),
  refundEligibility: refundKeys.eligibility(""),
  taxSummary: financialKeys.taxSummary("__all"),
  taxRecords: financialKeys.taxRecords({}),
  taxIntelligenceSummary: taxKeys.summary({}),
  taxTrends: taxKeys.trends({}),
  taxBreakdown: taxKeys.breakdown({}),
  taxPeriods: taxKeys.periods({}),
  taxAnomalies: taxKeys.anomalies({}),
  taxReconciliation: taxKeys.reconciliation({}),
  taxFilingChecklist: taxKeys.filingChecklist({}),
  taxExplorer: taxKeys.explorer({}),
  taxDetail: taxKeys.detail(""),
  taxEvidence: taxKeys.evidence(""),
  taxLinkedSource: taxKeys.linkedSource(""),
  taxTimeline: taxKeys.timeline(""),
  taxAdjustments: taxKeys.adjustments(""),
  taxFinancialYears: taxKeys.financialYears({}),
  taxProcessingFees: taxKeys.processingFees({}),
  taxInvoiceGst: taxKeys.invoiceGst({}),
  taxGstComponents: taxKeys.gstComponents({}),
  taxGstRates: taxKeys.gstRates({}),
  taxSettlementDeductions: taxKeys.settlementDeductions({}),
  taxRefundAdjustments: taxKeys.refundAdjustments({}),
  taxCreditAdjustments: taxKeys.creditAdjustments({}),
  taxReconciliationV2: taxKeys.reconciliationV2({}),
  taxDataQuality: taxKeys.dataQuality({}),
  taxInsights: taxKeys.insights({}),
  taxEvidenceFeed: taxKeys.evidenceFeed({}),
  taxReviewNote: taxKeys.reviewNote("", ""),
  taxReviewReminders: taxKeys.reviewReminders(""),
  reports: financialKeys.reports({}),
  reportRoot: reportKeys.all,
  reportTemplates: reportKeys.templates(),
  reportSummary: reportKeys.summary(),
  reportHistory: reportKeys.history({}),
  reportDetail: reportKeys.detail(""),
  reportSnapshot: reportKeys.snapshot(""),
  reportRecords: reportKeys.records("", {}),
  reportEvidence: reportKeys.evidence(""),
  reportAudit: reportKeys.audit(""),
  reportAssistantContext: reportKeys.assistantContext(""),
  reportConfigurations: reportKeys.configurations(),
  reportSchedules: reportKeys.schedules(),
  reportScheduleRuns: reportKeys.scheduleRuns(""),
  reportPreview: reportKeys.preview(""),
  reconciliationRoot: reconciliationKeys.all,
  reconciliationSummary: reconciliationKeys.summary({}),
  reconciliationTrends: reconciliationKeys.trends({}),
  reconciliationSettlements: reconciliationKeys.settlements({}),
  reconciliationTransactions: reconciliationKeys.transactions({}),
  reconciliationRefunds: reconciliationKeys.refunds({}),
  reconciliationInvoices: reconciliationKeys.invoices({}),
  reconciliationFees: reconciliationKeys.fees({}),
  reconciliationTax: reconciliationKeys.tax({}),
  reconciliationDiscrepancies: reconciliationKeys.discrepancies({}),
  reconciliationPayoutAnalysis: reconciliationKeys.payoutAnalysis({}),
  reconciliationPayoutExplanation: reconciliationKeys.payoutExplanation({}),
  reconciliationExecutions: reconciliationKeys.executions({}),
  reconciliationExecution: reconciliationKeys.execution(""),
  reconciliationResult: reconciliationKeys.detail(""),
  reconciliationEvidence: reconciliationKeys.evidence(""),
  reconciliationCalculation: reconciliationKeys.calculation(""),
  reconciliationRelationships: reconciliationKeys.relationships(""),
  reconciliationAssistantContext: reconciliationKeys.assistantContext(""),
  alertSummary: alertKeys.summary(),
  alertList: alertKeys.list({}),
  alertTrends: alertKeys.trends("day"),
  alertCategories: alertKeys.categories(),
  alertSeverities: alertKeys.severities(),
  alertRules: alertKeys.rules(),
  alertRule: alertKeys.rule(""),
  alertRuleVersions: alertKeys.ruleVersions(""),
  alertRulePreview: alertKeys.rulePreview(""),
  alertDetail: alertKeys.detail(""),
  alertEvidence: alertKeys.evidence(""),
  alertTimeline: alertKeys.timeline(""),
  alertAssistantContext: alertKeys.assistantContext(""),
  alertNotifications: alertKeys.notifications(),
  anomalyList: alertKeys.anomalies({}),
  anomalySummary: alertKeys.anomalySummary(),
  alertModelStatus: alertKeys.modelStatus(),
  alertModelMetrics: alertKeys.modelMetrics(),
  settlementSummary: settlementKeys.summary({}),
  settlementTrends: settlementKeys.trends({}),
  settlementExplorer: settlementKeys.explorer({}),
  settlementDetail: settlementKeys.detail(""),
  settlementBreakdown: settlementKeys.breakdown(""),
  settlementTransactions: settlementKeys.transactions("", {}),
  settlementRefunds: settlementKeys.refunds("", {}),
  settlementAdjustments: settlementKeys.adjustments("", {}),
  settlementTimeline: settlementKeys.timeline(""),
  settlementEvidence: settlementKeys.evidence(""),
  settlementDiscrepancy: settlementKeys.discrepancy(""),
  transactionSummary: transactionKeys.summary({}),
  transactionTrends: transactionKeys.trends({}),
  transactionPaymentMethods: transactionKeys.paymentMethods({}),
  transactionFailures: transactionKeys.failures({}),
  transactionExplorer: transactionKeys.explorer({}),
  transactionDetail: transactionKeys.detail(""),
  transactionBreakdown: transactionKeys.breakdown(""),
  transactionSettlements: transactionKeys.settlements(""),
  transactionRefunds: transactionKeys.refunds(""),
  transactionInvoice: transactionKeys.invoice(""),
  transactionTimeline: transactionKeys.timeline(""),
  transactionEvidence: transactionKeys.evidence(""),
} as const;

type KeyLabel = keyof typeof keyLabels;

const assistantQueryKeys = [
  "assistantRoot",
  "assistantConversations",
  "assistantConversation",
  "assistantMessages",
  "assistantEvidence",
  "assistantSummary",
  "assistantDiagnostics",
  "assistantActivity",
  "assistantSaved",
] satisfies KeyLabel[];

const allSettlementKeys = [
  "settlementSummary",
  "settlementTrends",
  "settlementExplorer",
  "settlementDetail",
  "settlementBreakdown",
  "settlementTransactions",
  "settlementRefunds",
  "settlementAdjustments",
  "settlementTimeline",
  "settlementEvidence",
  "settlementDiscrepancy",
] satisfies KeyLabel[];

const paymentSettlementKeys = allSettlementKeys;

const anomalySettlementKeys = allSettlementKeys;

const transactionAnalyticsKeys = [
  "transactionSummary",
  "transactionTrends",
  "transactionPaymentMethods",
  "transactionFailures",
] satisfies KeyLabel[];

const transactionDetailKeys = [
  "transactionDetail",
  "transactionBreakdown",
  "transactionSettlements",
  "transactionRefunds",
  "transactionInvoice",
  "transactionTimeline",
  "transactionEvidence",
] satisfies KeyLabel[];

const paymentTransactionKeys = [
  ...transactionAnalyticsKeys,
  ...transactionDetailKeys,
] satisfies KeyLabel[];

const refundTransactionKeys = [
  "transactionSummary",
  "transactionTrends",
  "transactionFailures",
  "transactionDetail",
  "transactionBreakdown",
  "transactionRefunds",
  "transactionEvidence",
] satisfies KeyLabel[];

const settlementTransactionKeys = [
  "transactionSummary",
  "transactionDetail",
  "transactionBreakdown",
  "transactionSettlements",
  "transactionEvidence",
] satisfies KeyLabel[];

const invoiceQueryKeys = [
  "invoices",
  "invoiceSummary",
  "invoiceTrends",
  "invoiceAging",
  "invoiceCustomers",
  "invoiceExplorer",
  "invoiceDetail",
  "invoiceLineItems",
  "invoicePayments",
  "invoiceTimeline",
  "invoiceEvidence",
  "invoiceReminders",
] satisfies KeyLabel[];

const refundQueryKeys = [
  "refundSummary",
  "refundTrends",
  "refundReasons",
  "refundFailures",
  "refundAging",
  "refundExplorer",
  "refundDetail",
  "refundTimeline",
  "refundFinancialImpact",
  "refundSettlements",
  "refundInvoice",
  "refundEvidence",
  "refundEligibility",
] satisfies KeyLabel[];

const taxWorkspaceKeys = [
  "taxIntelligenceSummary",
  "taxTrends",
  "taxBreakdown",
  "taxPeriods",
  "taxExplorer",
] satisfies KeyLabel[];

const taxReconciliationKeys = ["taxReconciliation", "taxFilingChecklist"] satisfies KeyLabel[];

const taxAdjustmentKeys = [
  "taxAdjustments",
  "taxDetail",
  "taxEvidence",
  "taxLinkedSource",
] satisfies KeyLabel[];

const taxQueryKeys = [
  ...taxWorkspaceKeys,
  ...taxReconciliationKeys,
  "taxAnomalies",
  "taxDetail",
  "taxEvidence",
  "taxTimeline",
  ...taxAdjustmentKeys,
  "taxFinancialYears",
  "taxProcessingFees",
  "taxInvoiceGst",
  "taxGstComponents",
  "taxGstRates",
  "taxSettlementDeductions",
  "taxRefundAdjustments",
  "taxCreditAdjustments",
  "taxReconciliationV2",
  "taxDataQuality",
  "taxInsights",
  "taxEvidenceFeed",
  "taxReviewNote",
  "taxReviewReminders",
] satisfies KeyLabel[];

const reportQueryKeys = [
  "reportRoot",
  "reportTemplates",
  "reportSummary",
  "reportHistory",
  "reportDetail",
  "reportSnapshot",
  "reportRecords",
  "reportEvidence",
  "reportAudit",
  "reportAssistantContext",
  "reportConfigurations",
  "reportSchedules",
  "reportScheduleRuns",
  "reportPreview",
] satisfies KeyLabel[];

const reconciliationQueryKeys = [
  "reconciliationSummary",
  "reconciliationTrends",
  "reconciliationSettlements",
  "reconciliationTransactions",
  "reconciliationRefunds",
  "reconciliationInvoices",
  "reconciliationFees",
  "reconciliationTax",
  "reconciliationDiscrepancies",
  "reconciliationPayoutAnalysis",
  "reconciliationPayoutExplanation",
  "reconciliationExecutions",
  "reconciliationExecution",
  "reconciliationResult",
  "reconciliationEvidence",
  "reconciliationCalculation",
  "reconciliationRelationships",
  "reconciliationAssistantContext",
] satisfies KeyLabel[];

const alertIntelligenceKeys = [
  "alertSummary",
  "alertList",
  "alertTrends",
  "alertCategories",
  "alertSeverities",
  "alertRules",
  "alertRule",
  "alertRuleVersions",
  "alertRulePreview",
  "alertDetail",
  "alertEvidence",
  "alertTimeline",
  "alertAssistantContext",
  "alertNotifications",
  "anomalyList",
  "anomalySummary",
  "alertModelStatus",
  "alertModelMetrics",
] satisfies KeyLabel[];

const connectedEvent: ConnectedStreamEvent = {
  type: "connected",
  merchant_id: "merchant_demo",
  replay_cursor: 4,
  server_time: "2026-11-24T10:00:00Z",
  retry_ms: 1_000,
  data_mode: "synthetic",
};

const heartbeatEvent: HeartbeatStreamEvent = {
  type: "heartbeat",
  server_time: "2026-11-24T10:01:00Z",
  last_event_sequence: 9,
  active_connections: 2,
};

const resyncEvent: ResyncStreamEvent = {
  type: "resync",
  reason: "sequence gap",
  cursor: 8,
  server_cursor: 10,
  server_time: "2026-11-24T10:02:00Z",
  refetch: true,
};

function financialEvent(eventType: string, payload: Record<string, unknown> = {}): FinancialStreamEvent {
  return {
    type: "financial",
    publication_sequence: 11,
    event_id: `evt-${eventType}`,
    event_sequence: 11,
    sequence_number: 11,
    event_type: eventType,
    merchant_id: "merchant_demo",
    entity_id: "entity_1",
    occurred_at: "2026-11-24T10:03:00Z",
    simulation_run_id: null,
    schema_version: "1.0",
    payload: { amount_paise: 125_000, status: "recorded", ...payload },
    data_mode: "synthetic",
  };
}

function expectInvalidated(client: QueryClient, expected: KeyLabel[]): void {
  const actual = (Object.keys(keyLabels) as KeyLabel[]).filter(
    (label) => client.getQueryState(keyLabels[label])?.isInvalidated === true,
  );
  expect(new Set(actual)).toEqual(new Set(expected));
}

async function flushBatch(): Promise<void> {
  await vi.advanceTimersByTimeAsync(300);
}

describe("stream event query invalidation", () => {
  let queryClient: QueryClient;

  beforeEach(() => {
    vi.useFakeTimers();
    queryClient = new QueryClient();
    setFallbackPolling(false);
    for (const key of Object.values(keyLabels)) {
      queryClient.setQueryData(key, { placeholder: true });
    }
  });

  afterEach(async () => {
    await flushBatch();
    queryClient.clear();
    vi.clearAllTimers();
    vi.useRealTimers();
    vi.restoreAllMocks();
    setFallbackPolling(false);
  });

  it.each([
    {
      eventType: "payment.captured",
      expected: [
        "dashboardSummary",
        "dashboardActivity",
        "dashboardOverview",
        "metrics",
        "taxSummary",
        ...taxQueryKeys,
        "simulationMetrics",
        "simulationEvents",
        ...paymentSettlementKeys,
        ...paymentTransactionKeys,
        ...invoiceQueryKeys,
         "refunds",
         ...refundQueryKeys,
         ...reconciliationQueryKeys,
       ] satisfies KeyLabel[],
     },
     {
       eventType: "refund.processed",
      expected: [
        "dashboardSummary",
        "dashboardActivity",
        "dashboardOverview",
        "metrics",
        "refunds",
        ...refundQueryKeys,
        "settlements",
        ...allSettlementKeys,
        "simulationEvents",
        ...refundTransactionKeys,
         "invoices",
         ...invoiceQueryKeys,
         ...taxQueryKeys,
         ...reconciliationQueryKeys,
       ] satisfies KeyLabel[],
     },
     {
       eventType: "settlement.completed",
      expected: [
        "dashboardSummary",
        "dashboardActivity",
        "dashboardOverview",
        "settlements",
        "simulationEvents",
        ...allSettlementKeys,
        ...settlementTransactionKeys,
         "refunds",
         ...refundQueryKeys,
         ...taxQueryKeys,
         ...reconciliationQueryKeys,
       ] satisfies KeyLabel[],
     },
    {
      eventType: "adjustment.created",
      expected: [
        "dashboardSummary",
        "dashboardActivity",
        "dashboardOverview",
        "settlements",
        "simulationEvents",
        ...allSettlementKeys,
        ...settlementTransactionKeys,
         "refunds",
         ...refundQueryKeys,
         ...taxQueryKeys,
         ...reconciliationQueryKeys,
       ] satisfies KeyLabel[],
     },
    {
      eventType: "invoice.paid",
      expected: [
        ...invoiceQueryKeys,
         "refunds",
         ...refundQueryKeys,
         ...taxQueryKeys,
         ...reconciliationQueryKeys,
       ] satisfies KeyLabel[],
     },
    {
      eventType: "report.completed",
      expected: [...reportQueryKeys, "simulationEvents", ...reconciliationQueryKeys] satisfies KeyLabel[],
    },
    {
      eventType: "reconciliation.completed",
      expected: [
        "reconciliationRoot",
        ...reconciliationQueryKeys,
        "dashboardOverview",
        "simulationEvents",
      ] satisfies KeyLabel[],
    },
    {
      eventType: "alert.created",
      expected: [
        "alerts",
        ...alertIntelligenceKeys,
        "dashboardActivity",
        "dashboardOverview",
        "simulationEvents",
        ...anomalySettlementKeys,
        "transactionDetail",
        "transactionEvidence",
        ...taxQueryKeys,
        ...reconciliationQueryKeys,
      ] satisfies KeyLabel[],
    },
    {
      eventType: "anomaly.detected",
      expected: [
        "alerts",
        ...alertIntelligenceKeys,
        "dashboardActivity",
        "dashboardOverview",
        "simulationEvents",
        ...anomalySettlementKeys,
        "transactionDetail",
        "transactionEvidence",
        ...taxQueryKeys,
        ...reconciliationQueryKeys,
      ] satisfies KeyLabel[],
    },
    {
      eventType: "rule.updated",
      expected: [
        "alerts",
        ...alertIntelligenceKeys,
        "dashboardActivity",
        "dashboardOverview",
        "simulationEvents",
        ...anomalySettlementKeys,
        "transactionDetail",
        "transactionEvidence",
        ...taxQueryKeys,
        ...reconciliationQueryKeys,
      ] satisfies KeyLabel[],
    },
    {
      eventType: "detection.completed",
      expected: [
        "alerts",
        ...alertIntelligenceKeys,
        "dashboardActivity",
        "dashboardOverview",
        "simulationEvents",
        ...anomalySettlementKeys,
        "transactionDetail",
        "transactionEvidence",
        ...taxQueryKeys,
        ...reconciliationQueryKeys,
      ] satisfies KeyLabel[],
    },
    {
      eventType: "notification.updated",
      expected: [
        "alerts",
        ...alertIntelligenceKeys,
        "dashboardActivity",
        "dashboardOverview",
        "simulationEvents",
        ...anomalySettlementKeys,
        "transactionDetail",
        "transactionEvidence",
        ...taxQueryKeys,
        ...reconciliationQueryKeys,
      ] satisfies KeyLabel[],
    },
    {
      eventType: "assistant.message.completed",
      expected: [...assistantQueryKeys, "simulationEvents"] satisfies KeyLabel[],
    },
  ])("maps $eventType to the relevant query prefixes", async ({ eventType, expected }) => {
    handleStreamEvent(queryClient, financialEvent(eventType));
    expectInvalidated(queryClient, []);

    await flushBatch();

    expectInvalidated(queryClient, expected);
    expect(isFallbackPollingActive()).toBe(false);
  });

  it("maps simulation lifecycle events and applies status updates", async () => {
    queryClient.setQueryData(simulationKeys.status(), {
      status: "stopped",
      speed: 1,
      total_events_generated: 0,
      last_event_at: null,
    });

    handleStreamEvent(
      queryClient,
      financialEvent("simulation.paused", { status: "paused", speed: 2, total_events_generated: 42 }),
    );
    expect(queryClient.getQueryData(simulationKeys.status())).toMatchObject({
      status: "paused",
      speed: 2,
      total_events_generated: 42,
    });

    await flushBatch();

    expectInvalidated(queryClient, [
      "simulationStatus",
      "simulationMetrics",
      "simulationEvents",
      "simulationRuns",
      "simulationOperations",
    ]);
  });

  it("does not invalidate unrelated backend health and config queries for financial events", async () => {
    handleStreamEvent(queryClient, financialEvent("payment.failed"));
    await flushBatch();

    expect(queryClient.getQueryState(backendKeys.health())?.isInvalidated).toBe(false);
    expect(queryClient.getQueryState(backendKeys.config())?.isInvalidated).toBe(false);
    expect(queryClient.getQueryState(backendKeys.database())?.isInvalidated).toBe(false);
  });

  it("batches and debounces multiple events into one invalidation flush", async () => {
    const invalidateSpy = vi.spyOn(queryClient, "invalidateQueries");
    const expected = [
      "dashboardSummary",
      "dashboardActivity",
      "dashboardOverview",
      "metrics",
      "taxSummary",
      "simulationMetrics",
      "simulationEvents",
      "refunds",
      "settlements",
      ...paymentSettlementKeys,
      ...allSettlementKeys,
      ...paymentTransactionKeys,
      ...refundTransactionKeys,
       "invoices",
       ...invoiceQueryKeys,
       ...refundQueryKeys,
       ...taxQueryKeys,
       ...reconciliationQueryKeys,
     ] satisfies KeyLabel[];

     handleStreamEvent(queryClient, financialEvent("payment.captured"));
    handleStreamEvent(queryClient, financialEvent("refund.processed"));

    expect(invalidateSpy).not.toHaveBeenCalled();
    expectInvalidated(queryClient, []);

    await vi.advanceTimersByTimeAsync(299);
    expect(invalidateSpy).not.toHaveBeenCalled();

    await vi.advanceTimersByTimeAsync(1);
    expectInvalidated(queryClient, expected);
    expect(invalidateSpy.mock.calls.length).toBeGreaterThan(0);
    expect(invalidateSpy.mock.calls.length).toBeLessThanOrEqual(new Set(expected).size);
  });

  it("invalidates AI queries from committed AI lifecycle events without touching financial roots", async () => {
    handleStreamEvent(queryClient, financialEvent("ai.request.completed"));
    await flushBatch();
    expectInvalidated(queryClient, ["aiRoot", "simulationEvents"]);
  });

  it("invalidates assistant queries from committed assistant lifecycle events", async () => {
    handleStreamEvent(queryClient, financialEvent("assistant.message.completed"));
    await flushBatch();
    expectInvalidated(queryClient, [...assistantQueryKeys, "simulationEvents"]);
    expect(queryClient.getQueryState(backendKeys.health())?.isInvalidated).toBe(false);
  });

  it("handles connected, heartbeat and resync frames", async () => {
    setFallbackPolling(true);
    handleStreamEvent(queryClient, connectedEvent);
    expect(isFallbackPollingActive()).toBe(false);

    handleStreamEvent(queryClient, heartbeatEvent);
    expectInvalidated(queryClient, []);

    handleStreamEvent(queryClient, resyncEvent);
    expect(isFallbackPollingActive()).toBe(true);
    expectInvalidated(queryClient, []);

    await flushBatch();

    expectInvalidated(queryClient, [
      "aiRoot",
      ...assistantQueryKeys,
      "health",
      "config",
      "database",
      "simulationStatus",
      "simulationMetrics",
      "simulationEvents",
      "simulationRuns",
      "simulationOperations",
      "dashboardSummary",
      "dashboardActivity",
      "dashboardOverview",
      "metrics",
      "transactions",
      "settlements",
      "alerts",
      "refunds",
      "invoices",
      "invoiceSummary",
      "invoiceTrends",
      "invoiceAging",
      "invoiceCustomers",
      "invoiceExplorer",
      "invoiceDetail",
      "invoiceLineItems",
      "invoicePayments",
      "invoiceTimeline",
      "invoiceEvidence",
      "invoiceReminders",
      ...refundQueryKeys,
       "taxSummary",
       "taxRecords",
       ...taxQueryKeys,
       "reports",
       ...reportQueryKeys,
       ...alertIntelligenceKeys,
       "reconciliationRoot",
       ...reconciliationQueryKeys,
       ...allSettlementKeys,
       "transactionSummary",
      "transactionTrends",
      "transactionPaymentMethods",
      "transactionFailures",
      "transactionExplorer",
      "transactionDetail",
      "transactionBreakdown",
      "transactionSettlements",
      "transactionRefunds",
      "transactionInvoice",
      "transactionTimeline",
      "transactionEvidence",
    ]);
  });
});
