import type { QueryClient } from "@tanstack/react-query";
import {
  acknowledgeAlert,
  addAlertNote,
  dismissAlert,
  getAlertAssistantContext,
  getAlertCategories,
  getAlertDetail,
  getAlertEvidence,
  getAlertModelMetrics,
  getAlertModelStatus,
  getAlertRule,
  getAlertSeverities,
  getAlertSummary,
  getAlertTimeline,
  getAlertTrends,
  getAlertsPage,
  getAnomalies,
  getAnomalySummary,
  listAlertNotifications,
  listAlertRuleVersions,
  listAlertRules,
  markAlertNotificationRead,
  markAllAlertNotificationsRead,
  patchAlertRule,
  reopenAlert,
  resolveAlert,
  restoreAlertRule,
  reviewAlert,
  runAnomalyDetection,
  testAlertRule,
  trainAlertModel,
  type AlertLifecyclePayload,
  type AlertQueryParams,
  type AlertRulePatch,
  type AnomalyQueryParams,
  type DetectionRequest,
} from "@/lib/api/alerts";
import {
  createRefund,
  failRefund,
  getRefundAging,
  getRefundDetail,
  getRefundEligibility,
  getRefundEvidence,
  getRefundExplorer,
  getRefundFailures,
  getRefundFinancialImpact,
  getRefundInvoice,
  getRefundReasons,
  getRefundSettlements,
  getRefundSummary,
  getRefundTimeline,
  getRefundTrends,
  processRefund,
  type RefundCreateRequest,
  type RefundFailRequest,
  type RefundIntelligenceParams,
} from "@/lib/api/refunds";
import {
  createTaxReviewReminder,
  getTaxAdjustments,
  getTaxAnomalies,
  getTaxBreakdown,
  getTaxCreditAdjustments,
  getTaxDataQuality,
  getTaxDetail,
  getTaxEvidence,
  getTaxEvidenceFeed,
  getTaxExplorer,
  getTaxFilingChecklist,
  getTaxFinancialYears,
  getTaxGstComponents,
  getTaxGstRates,
  getTaxInsights,
  getTaxInvoiceGst,
  getTaxLinkedSource,
  getTaxPeriods,
  getTaxProcessingFees,
  getTaxReconciliation,
  getTaxReconciliationV2,
  getTaxRefundAdjustments,
  getTaxReviewNote,
  getTaxReviewReminders,
  getTaxSettlementDeductions,
  getTaxSummary as getTaxIntelligenceSummary,
  getTaxTimeline,
  getTaxTrends,
  patchTaxReviewReminder,
  putTaxReviewNote,
  type TaxComplianceParams,
  type TaxIntelligenceParams,
  type TaxReviewNoteInput,
  type TaxReviewReminderInput,
  type TaxReviewReminderPatch,
} from "@/lib/api/tax";
import {
  createReportConfiguration,
  createReportSchedule,
  deleteGeneratedReport,
  deleteReportConfiguration,
  generateReport,
  getGeneratedReport,
  getReportAssistantContext,
  getReportAudit,
  getReportEvidence,
  getReportHistory,
  getReportRecords,
  getReportScheduleRuns,
  getReportSnapshot,
  getReportSummary,
  listReportConfigurations,
  listReportSchedules,
  listReportTemplates,
  patchReportConfiguration,
  patchReportSchedule,
  previewReport,
  retryReport,
  runReportSchedule,
  type GenerateReportRequest,
  type ReportConfig,
  type ReportConfigurationInput,
  type ReportHistoryParams,
  type ReportRecordParams,
  type ReportScheduleInput,
} from "@/lib/api/reports";
import {
  addReconciliationNote,
  getReconciliationAssistantContext,
  getReconciliationCalculation,
  getReconciliationDiscrepancies,
  getReconciliationExecution,
  getReconciliationExecutions,
  getReconciliationEvidence,
  getReconciliationFees,
  getReconciliationInvoices,
  getReconciliationPayoutAnalysis,
  getReconciliationPayoutExplanation,
  getReconciliationRefunds,
  getReconciliationRelationships,
  getReconciliationResult,
  getReconciliationSettlements,
  getReconciliationSummary,
  getReconciliationTax,
  getReconciliationTransactions,
  getReconciliationTrends,
  reviewReconciliationResult,
  runReconciliation,
  type ReconciliationNoteRequest,
  type ReconciliationQueryParams,
  type ReconciliationReviewRequest,
  type ReconciliationRunRequest,
} from "@/lib/api/reconciliation";
import {
  getInvoiceAging,
  getInvoiceCustomers,
  getInvoiceDetail,
  getInvoiceEvidence,
  getInvoiceExplorer,
  getInvoiceLineItems,
  getInvoicePayments,
  getInvoiceReminders,
  getInvoiceSummary,
  getInvoiceTimeline,
  getInvoiceTrends,
  type InvoiceExplorerParams,
} from "@/lib/api/invoices";
import {
  getAlerts,
  getConfig,
  getDashboardActivity,
  getDashboardOverview,
  getDashboardSummary,
  getDatabaseHealth,
  getEventStreamMetrics,
  getEventStreamStatus,
  getFinancialMetrics,
  getHealth,
  getInvoices,
  getRefunds,
  getReports,
  getSettlementAdjustments,
  getSettlementBreakdown,
  getSettlementDetail,
  getSettlementDiscrepancy,
  getSettlementEvidence,
  getSettlementExplorer,
  getSettlementRefunds,
  getSettlementSummary,
  getSettlementTimeline,
  getSettlementTransactions,
  getSettlementTrends,
  getSettlements,
  getSimulationEvents,
  getSimulationMetrics,
  getSimulationOperations,
  getSimulationRuns,
  getSimulationStatus,
  getRecentEvents,
  getTaxRecords,
  getTaxSummary,
  getTransactionBreakdown,
  getTransactionDetail,
  getTransactionEvidence,
  getTransactionExplorer,
  getTransactions,
  getTransactionFailures,
  getTransactionInvoice,
  getTransactionPaymentMethods,
  getTransactionRefunds,
  getTransactionSettlements,
  getTransactionSummary,
  getTransactionTimeline,
  getTransactionTrends,
  type DashboardOverviewParams,
  type ListParams,
  type RangeParam,
  type SettlementExplorerParams,
  type TransactionExplorerParams,
  type SettlementNestedParams,
  type SimulationEventsParams,
  type SimulationOperationsParams,
  type SimulationRunsParams,
  type SimulationStateStatus,
} from "@/lib/api/client";

export const backendKeys = {
  all: ["backend"] as const,
  health: () => [...backendKeys.all, "health"] as const,
  config: () => [...backendKeys.all, "config"] as const,
  database: () => [...backendKeys.all, "database"] as const,
  simulation: () => [...backendKeys.all, "simulation"] as const,
};

export const simulationKeys = {
  all: ["simulation"] as const,
  status: () => backendKeys.simulation(),
  metrics: () => [...simulationKeys.all, "metrics"] as const,
  events: (params: SimulationEventsParams) => [...simulationKeys.all, "events", params] as const,
  runs: (params: SimulationRunsParams) => [...simulationKeys.all, "runs", params] as const,
  operations: (params: SimulationOperationsParams) => [...simulationKeys.all, "operations", params] as const,
};

export const eventKeys = {
  all: ["events"] as const,
  status: () => [...eventKeys.all, "status"] as const,
  metrics: () => [...eventKeys.all, "metrics"] as const,
  recent: (params: { limit?: number; cursor?: number; eventType?: string } = {}) =>
    [...eventKeys.all, "recent", params] as const,
};

export const financialKeys = {
  all: ["financial"] as const,
  dashboardOverview: (params: DashboardOverviewParams) =>
    [...financialKeys.all, "dashboard-overview", params] as const,
  dashboardSummary: (range: RangeParam) => [...financialKeys.all, "dashboard-summary", range] as const,
  dashboardActivity: (range: RangeParam) => [...financialKeys.all, "dashboard-activity", range] as const,
  metrics: (range: RangeParam) => [...financialKeys.all, "metrics", range] as const,
  transactions: (params: ListParams) => [...financialKeys.all, "transactions", params] as const,
  settlements: (params: ListParams) => [...financialKeys.all, "settlements", params] as const,
  alerts: (params: ListParams) => [...financialKeys.all, "alerts", params] as const,
  refunds: (params: ListParams) => [...financialKeys.all, "refunds", params] as const,
  invoices: (params: ListParams) => [...financialKeys.all, "invoices", params] as const,
  taxRecords: (params: ListParams) => [...financialKeys.all, "tax-records", params] as const,
  reports: (params: ListParams) => [...financialKeys.all, "reports", params] as const,
  taxSummary: (period: string) => [...financialKeys.all, "tax-summary", period] as const,
};

export const settlementKeys = {
  all: ["settlement-explorer"] as const,
  summary: (params: SettlementExplorerParams) => [...settlementKeys.all, "summary", params] as const,
  trends: (params: SettlementExplorerParams) => [...settlementKeys.all, "trends", params] as const,
  explorer: (params: SettlementExplorerParams) => [...settlementKeys.all, "explorer", params] as const,
  detail: (settlementId: string) => [...settlementKeys.all, "detail", settlementId] as const,
  breakdown: (settlementId: string) => [...settlementKeys.all, "breakdown", settlementId] as const,
  transactions: (settlementId: string, params: SettlementNestedParams) =>
    [...settlementKeys.all, "transactions", settlementId, params] as const,
  refunds: (settlementId: string, params: SettlementNestedParams) =>
    [...settlementKeys.all, "refunds", settlementId, params] as const,
  adjustments: (settlementId: string, params: SettlementNestedParams) =>
    [...settlementKeys.all, "adjustments", settlementId, params] as const,
  timeline: (settlementId: string) => [...settlementKeys.all, "timeline", settlementId] as const,
  evidence: (settlementId: string) => [...settlementKeys.all, "evidence", settlementId] as const,
  discrepancy: (settlementId: string) => [...settlementKeys.all, "discrepancy", settlementId] as const,
};

export const transactionKeys = {
  all: ["transaction-intelligence"] as const,
  summary: (params: TransactionExplorerParams) => [...transactionKeys.all, "summary", params] as const,
  trends: (params: TransactionExplorerParams) => [...transactionKeys.all, "trends", params] as const,
  paymentMethods: (params: TransactionExplorerParams) => [...transactionKeys.all, "payment-methods", params] as const,
  failures: (params: TransactionExplorerParams) => [...transactionKeys.all, "failures", params] as const,
  explorer: (params: TransactionExplorerParams) => [...transactionKeys.all, "explorer", params] as const,
  detail: (paymentId: string) => [...transactionKeys.all, "detail", paymentId] as const,
  breakdown: (paymentId: string) => [...transactionKeys.all, "breakdown", paymentId] as const,
  settlements: (paymentId: string) => [...transactionKeys.all, "settlements", paymentId] as const,
  refunds: (paymentId: string) => [...transactionKeys.all, "refunds", paymentId] as const,
  invoice: (paymentId: string) => [...transactionKeys.all, "invoice", paymentId] as const,
  timeline: (paymentId: string) => [...transactionKeys.all, "timeline", paymentId] as const,
  evidence: (paymentId: string) => [...transactionKeys.all, "evidence", paymentId] as const,
};

export const invoiceKeys = {
  all: ["invoice-intelligence"] as const,
  summary: (params: InvoiceExplorerParams) => [...invoiceKeys.all, "summary", params] as const,
  trends: (params: InvoiceExplorerParams) => [...invoiceKeys.all, "trends", params] as const,
  aging: (params: InvoiceExplorerParams) => [...invoiceKeys.all, "aging", params] as const,
  customers: (params: InvoiceExplorerParams) => [...invoiceKeys.all, "customers", params] as const,
  explorer: (params: InvoiceExplorerParams) => [...invoiceKeys.all, "explorer", params] as const,
  detail: (invoiceId: string) => [...invoiceKeys.all, "detail", invoiceId] as const,
  lineItems: (invoiceId: string) => [...invoiceKeys.all, "line-items", invoiceId] as const,
  payments: (invoiceId: string) => [...invoiceKeys.all, "payments", invoiceId] as const,
  timeline: (invoiceId: string) => [...invoiceKeys.all, "timeline", invoiceId] as const,
  evidence: (invoiceId: string) => [...invoiceKeys.all, "evidence", invoiceId] as const,
  reminders: (invoiceId: string) => [...invoiceKeys.all, "reminders", invoiceId] as const,
};

export const refundKeys = {
  all: ["refund-intelligence"] as const,
  summary: (params: RefundIntelligenceParams) => [...refundKeys.all, "summary", params] as const,
  trends: (params: RefundIntelligenceParams) => [...refundKeys.all, "trends", params] as const,
  reasons: (params: RefundIntelligenceParams) => [...refundKeys.all, "reasons", params] as const,
  failures: (params: RefundIntelligenceParams) => [...refundKeys.all, "failures", params] as const,
  aging: (params: RefundIntelligenceParams) => [...refundKeys.all, "aging", params] as const,
  explorer: (params: RefundIntelligenceParams) => [...refundKeys.all, "explorer", params] as const,
  detail: (refundId: string) => [...refundKeys.all, "detail", refundId] as const,
  timeline: (refundId: string) => [...refundKeys.all, "timeline", refundId] as const,
  financialImpact: (refundId: string) => [...refundKeys.all, "financial-impact", refundId] as const,
  settlements: (refundId: string) => [...refundKeys.all, "settlements", refundId] as const,
  invoice: (refundId: string) => [...refundKeys.all, "invoice", refundId] as const,
  evidence: (refundId: string) => [...refundKeys.all, "evidence", refundId] as const,
  eligibility: (paymentId: string) => [...refundKeys.all, "eligibility", paymentId] as const,
};

export const taxKeys = {
  all: ["tax-intelligence"] as const,
  summary: (params: TaxIntelligenceParams) => [...taxKeys.all, "summary", params] as const,
  trends: (params: TaxIntelligenceParams) => [...taxKeys.all, "trends", params] as const,
  breakdown: (params: TaxIntelligenceParams) => [...taxKeys.all, "breakdown", params] as const,
  periods: (params: TaxIntelligenceParams) => [...taxKeys.all, "periods", params] as const,
  anomalies: (params: TaxIntelligenceParams) => [...taxKeys.all, "anomalies", params] as const,
  reconciliation: (params: TaxIntelligenceParams) => [...taxKeys.all, "reconciliation", params] as const,
  filingChecklist: (params: TaxIntelligenceParams) => [...taxKeys.all, "filing-checklist", params] as const,
  explorer: (params: TaxIntelligenceParams) => [...taxKeys.all, "explorer", params] as const,
  detail: (recordId: string) => [...taxKeys.all, "detail", recordId] as const,
  evidence: (recordId: string) => [...taxKeys.all, "evidence", recordId] as const,
  linkedSource: (recordId: string) => [...taxKeys.all, "linked-source", recordId] as const,
  timeline: (recordId: string) => [...taxKeys.all, "timeline", recordId] as const,
  adjustments: (recordId: string) => [...taxKeys.all, "adjustments", recordId] as const,
  financialYears: (params: TaxComplianceParams) => [...taxKeys.all, "financial-years", params] as const,
  processingFees: (params: TaxComplianceParams) => [...taxKeys.all, "processing-fees", params] as const,
  invoiceGst: (params: TaxComplianceParams) => [...taxKeys.all, "invoice-gst", params] as const,
  gstComponents: (params: TaxComplianceParams) => [...taxKeys.all, "gst-components", params] as const,
  gstRates: (params: TaxComplianceParams) => [...taxKeys.all, "gst-rates", params] as const,
  settlementDeductions: (params: TaxComplianceParams) => [...taxKeys.all, "settlement-deductions", params] as const,
  refundAdjustments: (params: TaxComplianceParams) => [...taxKeys.all, "refund-adjustments", params] as const,
  creditAdjustments: (params: TaxComplianceParams) => [...taxKeys.all, "credit-adjustments", params] as const,
  reconciliationV2: (params: TaxComplianceParams) => [...taxKeys.all, "reconciliation-v2", params] as const,
  dataQuality: (params: TaxComplianceParams) => [...taxKeys.all, "data-quality", params] as const,
  insights: (params: TaxComplianceParams) => [...taxKeys.all, "insights", params] as const,
  evidenceFeed: (params: TaxComplianceParams) => [...taxKeys.all, "evidence", params] as const,
  reviewNote: (financialYear: string, taxPeriod: string) =>
    [...taxKeys.all, "review-note", financialYear, taxPeriod] as const,
  reviewReminders: (financialYear: string) => [...taxKeys.all, "review-reminders", financialYear] as const,
};

export const reportKeys = {
  all: ["report-intelligence"] as const,
  templates: () => [...reportKeys.all, "templates"] as const,
  summary: () => [...reportKeys.all, "summary"] as const,
  history: (params: ReportHistoryParams) => [...reportKeys.all, "history", params] as const,
  detail: (reportId: string) => [...reportKeys.all, "detail", reportId] as const,
  snapshot: (reportId: string) => [...reportKeys.all, "snapshot", reportId] as const,
  records: (reportId: string, params: ReportRecordParams) => [...reportKeys.all, "records", reportId, params] as const,
  evidence: (reportId: string) => [...reportKeys.all, "evidence", reportId] as const,
  audit: (reportId: string) => [...reportKeys.all, "audit", reportId] as const,
  assistantContext: (reportId: string) => [...reportKeys.all, "assistant-context", reportId] as const,
  configurations: () => [...reportKeys.all, "configurations"] as const,
  schedules: () => [...reportKeys.all, "schedules"] as const,
  scheduleRuns: (scheduleId: string) => [...reportKeys.all, "schedule-runs", scheduleId] as const,
  preview: (configKey: string) => [...reportKeys.all, "preview", configKey] as const,
};

export const alertKeys = {
  all: ["alert-intelligence"] as const,
  summary: () => [...alertKeys.all, "summary"] as const,
  list: (params: AlertQueryParams) => [...alertKeys.all, "list", params] as const,
  trends: (granularity: string) => [...alertKeys.all, "trends", granularity] as const,
  categories: () => [...alertKeys.all, "categories"] as const,
  severities: () => [...alertKeys.all, "severities"] as const,
  rules: () => [...alertKeys.all, "rules"] as const,
  rule: (ruleId: string) => [...alertKeys.all, "rule", ruleId] as const,
  ruleVersions: (ruleId: string) => [...alertKeys.all, "rule-versions", ruleId] as const,
  rulePreview: (ruleId: string) => [...alertKeys.all, "rule-preview", ruleId] as const,
  detail: (alertId: string) => [...alertKeys.all, "detail", alertId] as const,
  evidence: (alertId: string) => [...alertKeys.all, "evidence", alertId] as const,
  timeline: (alertId: string) => [...alertKeys.all, "timeline", alertId] as const,
  assistantContext: (alertId: string) => [...alertKeys.all, "assistant-context", alertId] as const,
  notifications: () => [...alertKeys.all, "notifications"] as const,
  anomalies: (params: AnomalyQueryParams) => [...alertKeys.all, "anomalies", params] as const,
  anomalySummary: () => [...alertKeys.all, "anomaly-summary"] as const,
  modelStatus: () => [...alertKeys.all, "model-status"] as const,
  modelMetrics: () => [...alertKeys.all, "model-metrics"] as const,
};

export const reconciliationKeys = {
  all: ["reconciliation-intelligence"] as const,
  summary: (params: ReconciliationQueryParams) => [...reconciliationKeys.all, "summary", params] as const,
  trends: (params: ReconciliationQueryParams) => [...reconciliationKeys.all, "trends", params] as const,
  settlements: (params: ReconciliationQueryParams) => [...reconciliationKeys.all, "settlements", params] as const,
  transactions: (params: ReconciliationQueryParams) => [...reconciliationKeys.all, "transactions", params] as const,
  refunds: (params: ReconciliationQueryParams) => [...reconciliationKeys.all, "refunds", params] as const,
  invoices: (params: ReconciliationQueryParams) => [...reconciliationKeys.all, "invoices", params] as const,
  fees: (params: ReconciliationQueryParams) => [...reconciliationKeys.all, "fees", params] as const,
  tax: (params: ReconciliationQueryParams) => [...reconciliationKeys.all, "tax", params] as const,
  discrepancies: (params: ReconciliationQueryParams) => [...reconciliationKeys.all, "discrepancies", params] as const,
  payoutAnalysis: (params: ReconciliationQueryParams) => [...reconciliationKeys.all, "payout-analysis", params] as const,
  payoutExplanation: (params: ReconciliationQueryParams) =>
    [...reconciliationKeys.all, "payout-explanation", params] as const,
  executions: (params: ReconciliationQueryParams) => [...reconciliationKeys.all, "executions", params] as const,
  execution: (executionId: string) => [...reconciliationKeys.all, "execution", executionId] as const,
  detail: (resultId: string) => [...reconciliationKeys.all, "detail", resultId] as const,
  evidence: (resultId: string) => [...reconciliationKeys.all, "evidence", resultId] as const,
  calculation: (resultId: string) => [...reconciliationKeys.all, "calculation", resultId] as const,
  relationships: (resultId: string) => [...reconciliationKeys.all, "relationships", resultId] as const,
  assistantContext: (resultId: string) => [...reconciliationKeys.all, "assistant-context", resultId] as const,
};

let fallbackPollingActive = false;

export function setFallbackPolling(active: boolean): void {
  fallbackPollingActive = active;
}

export function isFallbackPollingActive(): boolean {
  return fallbackPollingActive;
}

function simulationRefetchInterval(): number | false {
  return fallbackPollingActive ? 15_000 : false;
}

export const backendQueries = {
  health: () => ({
    queryKey: backendKeys.health(),
    queryFn: getHealth,
    retry: 1,
    refetchInterval: 30_000,
  }),
  config: () => ({
    queryKey: backendKeys.config(),
    queryFn: getConfig,
    retry: 1,
    staleTime: 60_000,
  }),
  database: () => ({
    queryKey: backendKeys.database(),
    queryFn: getDatabaseHealth,
    retry: 1,
    refetchInterval: 15_000,
  }),
  simulation: () => ({
    queryKey: backendKeys.simulation(),
    queryFn: getSimulationStatus,
    retry: 1,
    refetchInterval: simulationRefetchInterval(),
  }),
};

export function isSimulationActive(status?: SimulationStateStatus): boolean {
  return status === "starting" || status === "running" || status === "pausing";
}

export function invalidateSimulationData(queryClient: QueryClient) {
  return Promise.all([
    queryClient.invalidateQueries({ queryKey: simulationKeys.all }),
    queryClient.invalidateQueries({ queryKey: backendKeys.all }),
    queryClient.invalidateQueries({ queryKey: financialKeys.all }),
    queryClient.invalidateQueries({ queryKey: settlementKeys.all }),
    queryClient.invalidateQueries({ queryKey: transactionKeys.all }),
    queryClient.invalidateQueries({ queryKey: invoiceKeys.all }),
    queryClient.invalidateQueries({ queryKey: refundKeys.all }),
    queryClient.invalidateQueries({ queryKey: taxKeys.all }),
    queryClient.invalidateQueries({ queryKey: reportKeys.all }),
    queryClient.invalidateQueries({ queryKey: alertKeys.all }),
    queryClient.invalidateQueries({ queryKey: reconciliationKeys.all }),
    queryClient.invalidateQueries({ queryKey: financialKeys.dashboardOverview({ range: "30d" }).slice(0, 2) }),
  ]);
}

export const simulationQueries = {
  status: () => ({
    queryKey: simulationKeys.status(),
    queryFn: getSimulationStatus,
    retry: 1,
    refetchInterval: simulationRefetchInterval(),
  }),
  metrics: () => ({
    queryKey: simulationKeys.metrics(),
    queryFn: getSimulationMetrics,
    retry: 1,
    refetchInterval: simulationRefetchInterval(),
  }),
  events: (params: SimulationEventsParams) => ({
    queryKey: simulationKeys.events(params),
    queryFn: () => getSimulationEvents(params),
    retry: 1,
    refetchInterval: simulationRefetchInterval(),
  }),
  runs: (params: SimulationRunsParams) => ({
    queryKey: simulationKeys.runs(params),
    queryFn: () => getSimulationRuns(params),
    retry: 1,
    staleTime: 30_000,
  }),
  operations: (params: SimulationOperationsParams) => ({
    queryKey: simulationKeys.operations(params),
    queryFn: () => getSimulationOperations(params),
    retry: 1,
    refetchInterval: simulationRefetchInterval(),
  }),
};

export const eventQueries = {
  status: () => ({
    queryKey: eventKeys.status(),
    queryFn: getEventStreamStatus,
    retry: 1,
    staleTime: 15_000,
  }),
  metrics: () => ({
    queryKey: eventKeys.metrics(),
    queryFn: getEventStreamMetrics,
    retry: 1,
    staleTime: 15_000,
  }),
  recent: (params: { limit?: number; cursor?: number; eventType?: string } = {}) => ({
    queryKey: eventKeys.recent(params),
    queryFn: () => getRecentEvents(params),
    retry: 1,
    staleTime: 10_000,
  }),
};

export const financialQueries = {
  dashboardOverview: (params: DashboardOverviewParams) => ({
    queryKey: financialKeys.dashboardOverview(params),
    queryFn: () => getDashboardOverview(params),
    retry: 1,
    staleTime: 30_000,
  }),
  dashboardSummary: (range: RangeParam) => ({
    queryKey: financialKeys.dashboardSummary(range),
    queryFn: () => getDashboardSummary(range),
    retry: 1,
    staleTime: 30_000,
  }),
  dashboardActivity: (range: RangeParam) => ({
    queryKey: financialKeys.dashboardActivity(range),
    queryFn: () => getDashboardActivity(range),
    retry: 1,
    staleTime: 30_000,
  }),
  metrics: (range: RangeParam) => ({
    queryKey: financialKeys.metrics(range),
    queryFn: () => getFinancialMetrics(range),
    retry: 1,
    staleTime: 30_000,
  }),
  transactions: (params: ListParams) => ({
    queryKey: financialKeys.transactions(params),
    queryFn: () => getTransactions(params),
    retry: 1,
    staleTime: 30_000,
  }),
  settlements: (params: ListParams) => ({
    queryKey: financialKeys.settlements(params),
    queryFn: () => getSettlements(params),
    retry: 1,
    staleTime: 30_000,
  }),
  alerts: (params: ListParams) => ({
    queryKey: financialKeys.alerts(params),
    queryFn: () => getAlerts(params),
    retry: 1,
    staleTime: 30_000,
  }),
  refunds: (params: ListParams) => ({
    queryKey: financialKeys.refunds(params),
    queryFn: () => getRefunds(params),
    retry: 1,
    staleTime: 30_000,
  }),
  invoices: (params: ListParams) => ({
    queryKey: financialKeys.invoices(params),
    queryFn: () => getInvoices(params),
    retry: 1,
    staleTime: 30_000,
  }),
  taxRecords: (params: ListParams) => ({
    queryKey: financialKeys.taxRecords(params),
    queryFn: () => getTaxRecords(params),
    retry: 1,
    staleTime: 30_000,
  }),
  reports: (params: ListParams) => ({
    queryKey: financialKeys.reports(params),
    queryFn: () => getReports(params),
    retry: 1,
    staleTime: 60_000,
  }),
  taxSummary: (period: string) => ({
    queryKey: financialKeys.taxSummary(period),
    queryFn: () => getTaxSummary(period),
    retry: 1,
    staleTime: 60_000,
  }),
};

export const settlementQueries = {
  summary: (params: SettlementExplorerParams) => ({
    queryKey: settlementKeys.summary(params),
    queryFn: () => getSettlementSummary(params),
    retry: 1,
    staleTime: 30_000,
  }),
  trends: (params: SettlementExplorerParams) => ({
    queryKey: settlementKeys.trends(params),
    queryFn: () => getSettlementTrends(params),
    retry: 1,
    staleTime: 30_000,
  }),
  explorer: (params: SettlementExplorerParams) => ({
    queryKey: settlementKeys.explorer(params),
    queryFn: () => getSettlementExplorer(params),
    retry: 1,
    staleTime: 30_000,
  }),
  detail: (settlementId: string) => ({
    queryKey: settlementKeys.detail(settlementId),
    queryFn: () => getSettlementDetail(settlementId),
    retry: 1,
    staleTime: 30_000,
  }),
  breakdown: (settlementId: string) => ({
    queryKey: settlementKeys.breakdown(settlementId),
    queryFn: () => getSettlementBreakdown(settlementId),
    retry: 1,
    staleTime: 30_000,
  }),
  transactions: (settlementId: string, params: SettlementNestedParams) => ({
    queryKey: settlementKeys.transactions(settlementId, params),
    queryFn: () => getSettlementTransactions(settlementId, params),
    retry: 1,
    staleTime: 30_000,
  }),
  refunds: (settlementId: string, params: SettlementNestedParams) => ({
    queryKey: settlementKeys.refunds(settlementId, params),
    queryFn: () => getSettlementRefunds(settlementId, params),
    retry: 1,
    staleTime: 30_000,
  }),
  adjustments: (settlementId: string, params: SettlementNestedParams) => ({
    queryKey: settlementKeys.adjustments(settlementId, params),
    queryFn: () => getSettlementAdjustments(settlementId, params),
    retry: 1,
    staleTime: 30_000,
  }),
  timeline: (settlementId: string) => ({
    queryKey: settlementKeys.timeline(settlementId),
    queryFn: () => getSettlementTimeline(settlementId),
    retry: 1,
    staleTime: 30_000,
  }),
  evidence: (settlementId: string) => ({
    queryKey: settlementKeys.evidence(settlementId),
    queryFn: () => getSettlementEvidence(settlementId),
    retry: 1,
    staleTime: 30_000,
  }),
  discrepancy: (settlementId: string) => ({
    queryKey: settlementKeys.discrepancy(settlementId),
    queryFn: () => getSettlementDiscrepancy(settlementId),
    retry: 1,
    staleTime: 30_000,
  }),
};

export const transactionQueries = {
  summary: (params: TransactionExplorerParams) => ({
    queryKey: transactionKeys.summary(params),
    queryFn: () => getTransactionSummary(params),
    retry: 1,
    staleTime: 30_000,
  }),
  trends: (params: TransactionExplorerParams) => ({
    queryKey: transactionKeys.trends(params),
    queryFn: () => getTransactionTrends(params),
    retry: 1,
    staleTime: 30_000,
  }),
  paymentMethods: (params: TransactionExplorerParams) => ({
    queryKey: transactionKeys.paymentMethods(params),
    queryFn: () => getTransactionPaymentMethods(params),
    retry: 1,
    staleTime: 30_000,
  }),
  failures: (params: TransactionExplorerParams) => ({
    queryKey: transactionKeys.failures(params),
    queryFn: () => getTransactionFailures(params),
    retry: 1,
    staleTime: 30_000,
  }),
  explorer: (params: TransactionExplorerParams) => ({
    queryKey: transactionKeys.explorer(params),
    queryFn: () => getTransactionExplorer(params),
    retry: 1,
    staleTime: 30_000,
  }),
  detail: (paymentId: string) => ({
    queryKey: transactionKeys.detail(paymentId),
    queryFn: () => getTransactionDetail(paymentId),
    retry: 1,
    staleTime: 30_000,
  }),
  breakdown: (paymentId: string) => ({
    queryKey: transactionKeys.breakdown(paymentId),
    queryFn: () => getTransactionBreakdown(paymentId),
    retry: 1,
    staleTime: 30_000,
  }),
  settlements: (paymentId: string) => ({
    queryKey: transactionKeys.settlements(paymentId),
    queryFn: () => getTransactionSettlements(paymentId),
    retry: 1,
    staleTime: 30_000,
  }),
  refunds: (paymentId: string) => ({
    queryKey: transactionKeys.refunds(paymentId),
    queryFn: () => getTransactionRefunds(paymentId),
    retry: 1,
    staleTime: 30_000,
  }),
  invoice: (paymentId: string) => ({
    queryKey: transactionKeys.invoice(paymentId),
    queryFn: () => getTransactionInvoice(paymentId),
    retry: 1,
    staleTime: 30_000,
  }),
  timeline: (paymentId: string) => ({
    queryKey: transactionKeys.timeline(paymentId),
    queryFn: () => getTransactionTimeline(paymentId),
    retry: 1,
    staleTime: 30_000,
  }),
  evidence: (paymentId: string) => ({
    queryKey: transactionKeys.evidence(paymentId),
    queryFn: () => getTransactionEvidence(paymentId),
    retry: 1,
    staleTime: 30_000,
  }),
};

export const invoiceQueries = {
  summary: (params: InvoiceExplorerParams) => ({
    queryKey: invoiceKeys.summary(params),
    queryFn: () => getInvoiceSummary(params),
    retry: 1,
    staleTime: 30_000,
  }),
  trends: (params: InvoiceExplorerParams) => ({
    queryKey: invoiceKeys.trends(params),
    queryFn: () => getInvoiceTrends(params),
    retry: 1,
    staleTime: 30_000,
  }),
  aging: (params: InvoiceExplorerParams) => ({
    queryKey: invoiceKeys.aging(params),
    queryFn: () => getInvoiceAging(params),
    retry: 1,
    staleTime: 30_000,
  }),
  customers: (params: InvoiceExplorerParams) => ({
    queryKey: invoiceKeys.customers(params),
    queryFn: () => getInvoiceCustomers(params),
    retry: 1,
    staleTime: 30_000,
  }),
  explorer: (params: InvoiceExplorerParams) => ({
    queryKey: invoiceKeys.explorer(params),
    queryFn: () => getInvoiceExplorer(params),
    retry: 1,
    staleTime: 30_000,
  }),
  detail: (invoiceId: string) => ({
    queryKey: invoiceKeys.detail(invoiceId),
    queryFn: () => getInvoiceDetail(invoiceId),
    retry: 1,
    staleTime: 30_000,
  }),
  lineItems: (invoiceId: string) => ({
    queryKey: invoiceKeys.lineItems(invoiceId),
    queryFn: () => getInvoiceLineItems(invoiceId),
    retry: 1,
    staleTime: 30_000,
  }),
  payments: (invoiceId: string) => ({
    queryKey: invoiceKeys.payments(invoiceId),
    queryFn: () => getInvoicePayments(invoiceId),
    retry: 1,
    staleTime: 30_000,
  }),
  timeline: (invoiceId: string) => ({
    queryKey: invoiceKeys.timeline(invoiceId),
    queryFn: () => getInvoiceTimeline(invoiceId),
    retry: 1,
    staleTime: 30_000,
  }),
  evidence: (invoiceId: string) => ({
    queryKey: invoiceKeys.evidence(invoiceId),
    queryFn: () => getInvoiceEvidence(invoiceId),
    retry: 1,
    staleTime: 30_000,
  }),
  reminders: (invoiceId: string) => ({
    queryKey: invoiceKeys.reminders(invoiceId),
    queryFn: () => getInvoiceReminders(invoiceId),
    retry: 1,
    staleTime: 30_000,
  }),
};

export const refundQueries = {
  summary: (params: RefundIntelligenceParams) => ({
    queryKey: refundKeys.summary(params),
    queryFn: () => getRefundSummary(params),
    retry: 1,
    staleTime: 30_000,
  }),
  trends: (params: RefundIntelligenceParams) => ({
    queryKey: refundKeys.trends(params),
    queryFn: () => getRefundTrends(params),
    retry: 1,
    staleTime: 30_000,
  }),
  reasons: (params: RefundIntelligenceParams) => ({
    queryKey: refundKeys.reasons(params),
    queryFn: () => getRefundReasons(params),
    retry: 1,
    staleTime: 30_000,
  }),
  failures: (params: RefundIntelligenceParams) => ({
    queryKey: refundKeys.failures(params),
    queryFn: () => getRefundFailures(params),
    retry: 1,
    staleTime: 30_000,
  }),
  aging: (params: RefundIntelligenceParams) => ({
    queryKey: refundKeys.aging(params),
    queryFn: () => getRefundAging(params),
    retry: 1,
    staleTime: 30_000,
  }),
  explorer: (params: RefundIntelligenceParams) => ({
    queryKey: refundKeys.explorer(params),
    queryFn: () => getRefundExplorer(params),
    retry: 1,
    staleTime: 30_000,
  }),
  detail: (refundId: string) => ({
    queryKey: refundKeys.detail(refundId),
    queryFn: () => getRefundDetail(refundId),
    retry: 1,
    staleTime: 30_000,
  }),
  timeline: (refundId: string) => ({
    queryKey: refundKeys.timeline(refundId),
    queryFn: () => getRefundTimeline(refundId),
    retry: 1,
    staleTime: 30_000,
  }),
  financialImpact: (refundId: string) => ({
    queryKey: refundKeys.financialImpact(refundId),
    queryFn: () => getRefundFinancialImpact(refundId),
    retry: 1,
    staleTime: 30_000,
  }),
  settlements: (refundId: string) => ({
    queryKey: refundKeys.settlements(refundId),
    queryFn: () => getRefundSettlements(refundId),
    retry: 1,
    staleTime: 30_000,
  }),
  invoice: (refundId: string) => ({
    queryKey: refundKeys.invoice(refundId),
    queryFn: () => getRefundInvoice(refundId),
    retry: 1,
    staleTime: 30_000,
  }),
  evidence: (refundId: string) => ({
    queryKey: refundKeys.evidence(refundId),
    queryFn: () => getRefundEvidence(refundId),
    retry: 1,
    staleTime: 30_000,
  }),
  eligibility: (paymentId: string) => ({
    queryKey: refundKeys.eligibility(paymentId),
    queryFn: () => getRefundEligibility(paymentId),
    retry: 1,
    enabled: paymentId.trim().length > 0,
    staleTime: 15_000,
  }),
};

export const taxQueries = {
  summary: (params: TaxIntelligenceParams) => ({
    queryKey: taxKeys.summary(params),
    queryFn: () => getTaxIntelligenceSummary(params),
    retry: 1,
    staleTime: 30_000,
  }),
  trends: (params: TaxIntelligenceParams) => ({
    queryKey: taxKeys.trends(params),
    queryFn: () => getTaxTrends(params),
    retry: 1,
    staleTime: 30_000,
  }),
  breakdown: (params: TaxIntelligenceParams) => ({
    queryKey: taxKeys.breakdown(params),
    queryFn: () => getTaxBreakdown(params),
    retry: 1,
    staleTime: 30_000,
  }),
  periods: (params: TaxIntelligenceParams) => ({
    queryKey: taxKeys.periods(params),
    queryFn: () => getTaxPeriods(params),
    retry: 1,
    staleTime: 30_000,
  }),
  anomalies: (params: TaxIntelligenceParams) => ({
    queryKey: taxKeys.anomalies(params),
    queryFn: () => getTaxAnomalies(params),
    retry: 1,
    staleTime: 30_000,
  }),
  reconciliation: (params: TaxIntelligenceParams) => ({
    queryKey: taxKeys.reconciliation(params),
    queryFn: () => getTaxReconciliation(params),
    retry: 1,
    staleTime: 30_000,
  }),
  filingChecklist: (params: TaxIntelligenceParams) => ({
    queryKey: taxKeys.filingChecklist(params),
    queryFn: () => getTaxFilingChecklist(params),
    retry: 1,
    staleTime: 30_000,
  }),
  explorer: (params: TaxIntelligenceParams) => ({
    queryKey: taxKeys.explorer(params),
    queryFn: () => getTaxExplorer(params),
    retry: 1,
    staleTime: 30_000,
  }),
  detail: (recordId: string) => ({
    queryKey: taxKeys.detail(recordId),
    queryFn: () => getTaxDetail(recordId),
    retry: 1,
    staleTime: 30_000,
  }),
  evidence: (recordId: string) => ({
    queryKey: taxKeys.evidence(recordId),
    queryFn: () => getTaxEvidence(recordId),
    retry: 1,
    staleTime: 30_000,
  }),
  linkedSource: (recordId: string) => ({
    queryKey: taxKeys.linkedSource(recordId),
    queryFn: () => getTaxLinkedSource(recordId),
    retry: 1,
    staleTime: 30_000,
  }),
  timeline: (recordId: string) => ({
    queryKey: taxKeys.timeline(recordId),
    queryFn: () => getTaxTimeline(recordId),
    retry: 1,
    staleTime: 30_000,
  }),
  adjustments: (recordId: string) => ({
    queryKey: taxKeys.adjustments(recordId),
    queryFn: () => getTaxAdjustments(recordId),
    retry: 1,
    staleTime: 30_000,
  }),
  financialYears: (params: TaxComplianceParams) => ({
    queryKey: taxKeys.financialYears(params),
    queryFn: () => getTaxFinancialYears(params),
    retry: 1,
    staleTime: 60_000,
  }),
  processingFees: (params: TaxComplianceParams) => ({
    queryKey: taxKeys.processingFees(params),
    queryFn: () => getTaxProcessingFees(params),
    retry: 1,
    staleTime: 30_000,
  }),
  invoiceGst: (params: TaxComplianceParams) => ({
    queryKey: taxKeys.invoiceGst(params),
    queryFn: () => getTaxInvoiceGst(params),
    retry: 1,
    staleTime: 30_000,
  }),
  gstComponents: (params: TaxComplianceParams) => ({
    queryKey: taxKeys.gstComponents(params),
    queryFn: () => getTaxGstComponents(params),
    retry: 1,
    staleTime: 30_000,
  }),
  gstRates: (params: TaxComplianceParams) => ({
    queryKey: taxKeys.gstRates(params),
    queryFn: () => getTaxGstRates(params),
    retry: 1,
    staleTime: 30_000,
  }),
  settlementDeductions: (params: TaxComplianceParams) => ({
    queryKey: taxKeys.settlementDeductions(params),
    queryFn: () => getTaxSettlementDeductions(params),
    retry: 1,
    staleTime: 30_000,
  }),
  refundAdjustments: (params: TaxComplianceParams) => ({
    queryKey: taxKeys.refundAdjustments(params),
    queryFn: () => getTaxRefundAdjustments(params),
    retry: 1,
    staleTime: 30_000,
  }),
  creditAdjustments: (params: TaxComplianceParams) => ({
    queryKey: taxKeys.creditAdjustments(params),
    queryFn: () => getTaxCreditAdjustments(params),
    retry: 1,
    staleTime: 30_000,
  }),
  reconciliationV2: (params: TaxComplianceParams) => ({
    queryKey: taxKeys.reconciliationV2(params),
    queryFn: () => getTaxReconciliationV2(params),
    retry: 1,
    staleTime: 30_000,
  }),
  dataQuality: (params: TaxComplianceParams) => ({
    queryKey: taxKeys.dataQuality(params),
    queryFn: () => getTaxDataQuality(params),
    retry: 1,
    staleTime: 30_000,
  }),
  insights: (params: TaxComplianceParams) => ({
    queryKey: taxKeys.insights(params),
    queryFn: () => getTaxInsights(params),
    retry: 1,
    staleTime: 30_000,
  }),
  evidenceFeed: (params: TaxComplianceParams) => ({
    queryKey: taxKeys.evidenceFeed(params),
    queryFn: () => getTaxEvidenceFeed(params),
    retry: 1,
    staleTime: 30_000,
  }),
  reviewNote: (financialYear: string, taxPeriod: string) => ({
    queryKey: taxKeys.reviewNote(financialYear, taxPeriod),
    queryFn: () => getTaxReviewNote(financialYear, taxPeriod || null),
    retry: 1,
    staleTime: 15_000,
    enabled: financialYear.trim().length > 0,
  }),
  reviewReminders: (financialYear: string) => ({
    queryKey: taxKeys.reviewReminders(financialYear),
    queryFn: () => getTaxReviewReminders(financialYear || undefined),
    retry: 1,
    staleTime: 15_000,
  }),
};

export const reportQueries = {
  templates: () => ({
    queryKey: reportKeys.templates(),
    queryFn: listReportTemplates,
    retry: 1,
    staleTime: 300_000,
  }),
  preview: (config: ReportConfig, page = 1, pageSize = 25) => ({
    queryKey: [...reportKeys.preview(JSON.stringify(config)), page, pageSize] as const,
    queryFn: () => previewReport(config, page, pageSize),
    retry: 1,
    staleTime: 30_000,
  }),
  summary: () => ({
    queryKey: reportKeys.summary(),
    queryFn: getReportSummary,
    retry: 1,
    staleTime: 30_000,
  }),
  history: (params: ReportHistoryParams) => ({
    queryKey: reportKeys.history(params),
    queryFn: () => getReportHistory(params),
    retry: 1,
    staleTime: 15_000,
  }),
  detail: (reportId: string) => ({
    queryKey: reportKeys.detail(reportId),
    queryFn: () => getGeneratedReport(reportId),
    retry: 1,
    enabled: reportId.length > 0,
  }),
  snapshot: (reportId: string) => ({
    queryKey: reportKeys.snapshot(reportId),
    queryFn: () => getReportSnapshot(reportId),
    retry: 1,
    enabled: reportId.length > 0,
    staleTime: 300_000,
  }),
  records: (reportId: string, params: ReportRecordParams) => ({
    queryKey: reportKeys.records(reportId, params),
    queryFn: () => getReportRecords(reportId, params),
    retry: 1,
    enabled: reportId.length > 0,
    staleTime: 300_000,
  }),
  evidence: (reportId: string) => ({
    queryKey: reportKeys.evidence(reportId),
    queryFn: () => getReportEvidence(reportId),
    retry: 1,
    enabled: reportId.length > 0,
    staleTime: 300_000,
  }),
  audit: (reportId: string) => ({
    queryKey: reportKeys.audit(reportId),
    queryFn: () => getReportAudit(reportId),
    retry: 1,
    enabled: reportId.length > 0,
    staleTime: 15_000,
  }),
  assistantContext: (reportId: string) => ({
    queryKey: reportKeys.assistantContext(reportId),
    queryFn: () => getReportAssistantContext(reportId),
    retry: 1,
    enabled: reportId.length > 0,
    staleTime: 300_000,
  }),
  configurations: () => ({
    queryKey: reportKeys.configurations(),
    queryFn: listReportConfigurations,
    retry: 1,
    staleTime: 30_000,
  }),
  schedules: () => ({
    queryKey: reportKeys.schedules(),
    queryFn: listReportSchedules,
    retry: 1,
    staleTime: 30_000,
  }),
  scheduleRuns: (scheduleId: string) => ({
    queryKey: reportKeys.scheduleRuns(scheduleId),
    queryFn: () => getReportScheduleRuns(scheduleId),
    retry: 1,
    enabled: scheduleId.length > 0,
    staleTime: 30_000,
  }),
};

export const alertQueries = {
  summary: () => ({
    queryKey: alertKeys.summary(),
    queryFn: getAlertSummary,
    retry: 1,
    staleTime: 15_000,
  }),
  list: (params: AlertQueryParams) => ({
    queryKey: alertKeys.list(params),
    queryFn: () => getAlertsPage(params),
    retry: 1,
    staleTime: 15_000,
  }),
  trends: (granularity: "day" | "week" | "month") => ({
    queryKey: alertKeys.trends(granularity),
    queryFn: () => getAlertTrends(granularity),
    retry: 1,
    staleTime: 15_000,
  }),
  categories: () => ({
    queryKey: alertKeys.categories(),
    queryFn: getAlertCategories,
    retry: 1,
    staleTime: 60_000,
  }),
  severities: () => ({
    queryKey: alertKeys.severities(),
    queryFn: getAlertSeverities,
    retry: 1,
    staleTime: 60_000,
  }),
  rules: () => ({
    queryKey: alertKeys.rules(),
    queryFn: listAlertRules,
    retry: 1,
    staleTime: 30_000,
  }),
  rule: (ruleId: string) => ({
    queryKey: alertKeys.rule(ruleId),
    queryFn: () => getAlertRule(ruleId),
    retry: 1,
    enabled: ruleId.length > 0,
  }),
  ruleVersions: (ruleId: string) => ({
    queryKey: alertKeys.ruleVersions(ruleId),
    queryFn: () => listAlertRuleVersions(ruleId),
    retry: 1,
    enabled: ruleId.length > 0,
    staleTime: 15_000,
  }),
  rulePreview: (ruleId: string) => ({
    queryKey: alertKeys.rulePreview(ruleId),
    queryFn: () => testAlertRule(ruleId),
    retry: 1,
    enabled: ruleId.length > 0,
    staleTime: 15_000,
    refetchOnWindowFocus: false,
  }),
  detail: (alertId: string) => ({
    queryKey: alertKeys.detail(alertId),
    queryFn: () => getAlertDetail(alertId),
    retry: 1,
    enabled: alertId.length > 0,
    staleTime: 15_000,
  }),
  evidence: (alertId: string) => ({
    queryKey: alertKeys.evidence(alertId),
    queryFn: () => getAlertEvidence(alertId),
    retry: 1,
    enabled: alertId.length > 0,
    staleTime: 30_000,
  }),
  timeline: (alertId: string) => ({
    queryKey: alertKeys.timeline(alertId),
    queryFn: () => getAlertTimeline(alertId),
    retry: 1,
    enabled: alertId.length > 0,
    staleTime: 15_000,
  }),
  assistantContext: (alertId: string) => ({
    queryKey: alertKeys.assistantContext(alertId),
    queryFn: () => getAlertAssistantContext(alertId),
    retry: 1,
    enabled: alertId.length > 0,
    staleTime: 30_000,
  }),
  notifications: () => ({
    queryKey: alertKeys.notifications(),
    queryFn: listAlertNotifications,
    retry: 1,
    staleTime: 15_000,
  }),
  anomalies: (params: AnomalyQueryParams) => ({
    queryKey: alertKeys.anomalies(params),
    queryFn: () => getAnomalies(params),
    retry: 1,
    staleTime: 15_000,
  }),
  anomalySummary: () => ({
    queryKey: alertKeys.anomalySummary(),
    queryFn: getAnomalySummary,
    retry: 1,
    staleTime: 15_000,
  }),
  modelStatus: () => ({
    queryKey: alertKeys.modelStatus(),
    queryFn: getAlertModelStatus,
    retry: 1,
    staleTime: 30_000,
  }),
  modelMetrics: () => ({
    queryKey: alertKeys.modelMetrics(),
    queryFn: getAlertModelMetrics,
    retry: 1,
    staleTime: 60_000,
  }),
};

export const reconciliationQueries = {
  summary: (params: ReconciliationQueryParams) => ({
    queryKey: reconciliationKeys.summary(params),
    queryFn: () => getReconciliationSummary(params),
    retry: 1,
    staleTime: 15_000,
  }),
  trends: (params: ReconciliationQueryParams) => ({
    queryKey: reconciliationKeys.trends(params),
    queryFn: () => getReconciliationTrends(params),
    retry: 1,
    staleTime: 30_000,
  }),
  settlements: (params: ReconciliationQueryParams) => ({
    queryKey: reconciliationKeys.settlements(params),
    queryFn: () => getReconciliationSettlements(params),
    retry: 1,
    staleTime: 30_000,
  }),
  transactions: (params: ReconciliationQueryParams) => ({
    queryKey: reconciliationKeys.transactions(params),
    queryFn: () => getReconciliationTransactions(params),
    retry: 1,
    staleTime: 30_000,
  }),
  refunds: (params: ReconciliationQueryParams) => ({
    queryKey: reconciliationKeys.refunds(params),
    queryFn: () => getReconciliationRefunds(params),
    retry: 1,
    staleTime: 30_000,
  }),
  invoices: (params: ReconciliationQueryParams) => ({
    queryKey: reconciliationKeys.invoices(params),
    queryFn: () => getReconciliationInvoices(params),
    retry: 1,
    staleTime: 30_000,
  }),
  fees: (params: ReconciliationQueryParams) => ({
    queryKey: reconciliationKeys.fees(params),
    queryFn: () => getReconciliationFees(params),
    retry: 1,
    staleTime: 30_000,
  }),
  tax: (params: ReconciliationQueryParams) => ({
    queryKey: reconciliationKeys.tax(params),
    queryFn: () => getReconciliationTax(params),
    retry: 1,
    staleTime: 30_000,
  }),
  discrepancies: (params: ReconciliationQueryParams) => ({
    queryKey: reconciliationKeys.discrepancies(params),
    queryFn: () => getReconciliationDiscrepancies(params),
    retry: 1,
    staleTime: 15_000,
  }),
  payoutAnalysis: (params: ReconciliationQueryParams) => ({
    queryKey: reconciliationKeys.payoutAnalysis(params),
    queryFn: () => getReconciliationPayoutAnalysis(params),
    retry: 1,
    staleTime: 30_000,
  }),
  payoutExplanation: (params: ReconciliationQueryParams) => ({
    queryKey: reconciliationKeys.payoutExplanation(params),
    queryFn: () => getReconciliationPayoutExplanation(params),
    retry: 1,
    staleTime: 30_000,
  }),
  executions: (params: ReconciliationQueryParams) => ({
    queryKey: reconciliationKeys.executions(params),
    queryFn: () => getReconciliationExecutions(params),
    retry: 1,
    staleTime: 15_000,
  }),
  execution: (executionId: string) => ({
    queryKey: reconciliationKeys.execution(executionId),
    queryFn: () => getReconciliationExecution(executionId),
    retry: 1,
    enabled: executionId.length > 0,
    staleTime: 15_000,
  }),
  detail: (resultId: string) => ({
    queryKey: reconciliationKeys.detail(resultId),
    queryFn: () => getReconciliationResult(resultId),
    retry: 1,
    enabled: resultId.length > 0,
    staleTime: 15_000,
  }),
  evidence: (resultId: string) => ({
    queryKey: reconciliationKeys.evidence(resultId),
    queryFn: () => getReconciliationEvidence(resultId),
    retry: 1,
    enabled: resultId.length > 0,
    staleTime: 15_000,
  }),
  calculation: (resultId: string) => ({
    queryKey: reconciliationKeys.calculation(resultId),
    queryFn: () => getReconciliationCalculation(resultId),
    retry: 1,
    enabled: resultId.length > 0,
    staleTime: 15_000,
  }),
  relationships: (resultId: string) => ({
    queryKey: reconciliationKeys.relationships(resultId),
    queryFn: () => getReconciliationRelationships(resultId),
    retry: 1,
    enabled: resultId.length > 0,
    staleTime: 15_000,
  }),
  assistantContext: (resultId: string) => ({
    queryKey: reconciliationKeys.assistantContext(resultId),
    queryFn: () => getReconciliationAssistantContext(resultId),
    retry: 1,
    enabled: resultId.length > 0,
    staleTime: 15_000,
  }),
};

export function invalidateReconciliationData(queryClient: QueryClient): Promise<unknown> {
  return Promise.all([
    queryClient.invalidateQueries({ queryKey: reconciliationKeys.all }),
    queryClient.invalidateQueries({ queryKey: financialKeys.dashboardOverview({ range: "30d" }).slice(0, 2) }),
  ]);
}

export async function runReconciliationWithInvalidation(
  queryClient: QueryClient,
  body: ReconciliationRunRequest,
) {
  const result = await runReconciliation(body);
  await invalidateReconciliationData(queryClient);
  return result;
}

export async function reviewReconciliationWithInvalidation(
  queryClient: QueryClient,
  resultId: string,
  body: ReconciliationReviewRequest,
) {
  const result = await reviewReconciliationResult(resultId, body);
  await invalidateReconciliationData(queryClient);
  return result;
}

export async function addReconciliationNoteWithInvalidation(
  queryClient: QueryClient,
  resultId: string,
  body: ReconciliationNoteRequest,
) {
  const result = await addReconciliationNote(resultId, body);
  await invalidateReconciliationData(queryClient);
  return result;
}

export function invalidateAlertData(queryClient: QueryClient): Promise<unknown> {
  return Promise.all([
    queryClient.invalidateQueries({ queryKey: alertKeys.all }),
    queryClient.invalidateQueries({ queryKey: financialKeys.alerts({}).slice(0, 2) }),
    queryClient.invalidateQueries({ queryKey: financialKeys.dashboardOverview({ range: "30d" }).slice(0, 2) }),
  ]);
}

async function withAlertInvalidation<T>(queryClient: QueryClient, operation: () => Promise<T>): Promise<T> {
  const result = await operation();
  await invalidateAlertData(queryClient);
  return result;
}

export function patchAlertRuleWithInvalidation(queryClient: QueryClient, ruleId: string, patch: AlertRulePatch) {
  return withAlertInvalidation(queryClient, () => patchAlertRule(ruleId, patch));
}

export function restoreAlertRuleWithInvalidation(queryClient: QueryClient, ruleId: string) {
  return withAlertInvalidation(queryClient, () => restoreAlertRule(ruleId));
}

export function runDetectionWithInvalidation(queryClient: QueryClient, payload: DetectionRequest) {
  return withAlertInvalidation(queryClient, () => runAnomalyDetection(payload));
}

export function trainModelWithInvalidation(queryClient: QueryClient, limitRecords = 5000) {
  return withAlertInvalidation(queryClient, () => trainAlertModel(limitRecords));
}

export function alertLifecycleWithInvalidation(
  queryClient: QueryClient,
  alertId: string,
  action: "acknowledge" | "review" | "resolve" | "dismiss" | "reopen",
  payload: AlertLifecyclePayload,
) {
  const operations = {
    acknowledge: acknowledgeAlert,
    review: reviewAlert,
    resolve: resolveAlert,
    dismiss: dismissAlert,
    reopen: reopenAlert,
  } as const;
  return withAlertInvalidation(queryClient, () => operations[action](alertId, payload));
}

export function addAlertNoteWithInvalidation(queryClient: QueryClient, alertId: string, note: string, actor: string) {
  return withAlertInvalidation(queryClient, () => addAlertNote(alertId, note, actor));
}

export function markAlertNotificationReadWithInvalidation(queryClient: QueryClient, alertId: string) {
  return withAlertInvalidation(queryClient, () => markAlertNotificationRead(alertId));
}

export function markAllAlertNotificationsReadWithInvalidation(queryClient: QueryClient) {
  return withAlertInvalidation(queryClient, () => markAllAlertNotificationsRead());
}

export function invalidateReportData(queryClient: QueryClient): Promise<unknown> {
  return queryClient.invalidateQueries({ queryKey: reportKeys.all });
}

export async function generateReportWithInvalidation(queryClient: QueryClient, body: GenerateReportRequest) {
  const result = await generateReport(body);
  await invalidateReportData(queryClient);
  return result;
}

export async function createReportConfigurationWithInvalidation(queryClient: QueryClient, body: ReportConfigurationInput) {
  const result = await createReportConfiguration(body);
  await invalidateReportData(queryClient);
  return result;
}

export async function patchReportConfigurationWithInvalidation(
  queryClient: QueryClient,
  configurationId: string,
  body: Partial<ReportConfigurationInput>,
) {
  const result = await patchReportConfiguration(configurationId, body);
  await invalidateReportData(queryClient);
  return result;
}

export async function deleteReportConfigurationWithInvalidation(queryClient: QueryClient, configurationId: string) {
  const result = await deleteReportConfiguration(configurationId);
  await invalidateReportData(queryClient);
  return result;
}

export async function createReportScheduleWithInvalidation(queryClient: QueryClient, body: ReportScheduleInput) {
  const result = await createReportSchedule(body);
  await invalidateReportData(queryClient);
  return result;
}

export async function patchReportScheduleWithInvalidation(
  queryClient: QueryClient,
  scheduleId: string,
  body: Partial<ReportScheduleInput>,
) {
  const result = await patchReportSchedule(scheduleId, body);
  await invalidateReportData(queryClient);
  return result;
}

export async function runReportScheduleWithInvalidation(queryClient: QueryClient, scheduleId: string) {
  const result = await runReportSchedule(scheduleId);
  await invalidateReportData(queryClient);
  return result;
}

export async function retryReportWithInvalidation(queryClient: QueryClient, reportId: string) {
  const result = await retryReport(reportId);
  await invalidateReportData(queryClient);
  return result;
}

export async function deleteGeneratedReportWithInvalidation(queryClient: QueryClient, reportId: string) {
  const result = await deleteGeneratedReport(reportId);
  await invalidateReportData(queryClient);
  return result;
}

export function invalidateTaxComplianceData(queryClient: QueryClient): Promise<unknown> {
  return queryClient.invalidateQueries({ queryKey: taxKeys.all });
}

export async function saveTaxReviewNoteWithInvalidation(queryClient: QueryClient, body: TaxReviewNoteInput) {
  const result = await putTaxReviewNote(body);
  await invalidateTaxComplianceData(queryClient);
  return result;
}

export async function createTaxReviewReminderWithInvalidation(queryClient: QueryClient, body: TaxReviewReminderInput) {
  const result = await createTaxReviewReminder(body);
  await invalidateTaxComplianceData(queryClient);
  return result;
}

export async function patchTaxReviewReminderWithInvalidation(
  queryClient: QueryClient,
  id: string,
  patch: TaxReviewReminderPatch,
) {
  const result = await patchTaxReviewReminder(id, patch);
  await invalidateTaxComplianceData(queryClient);
  return result;
}

export function invalidateRefundData(queryClient: QueryClient): Promise<unknown> {
  return Promise.all([
    queryClient.invalidateQueries({ queryKey: refundKeys.all }),
    queryClient.invalidateQueries({ queryKey: financialKeys.refunds({}) }),
    queryClient.invalidateQueries({ queryKey: financialKeys.dashboardOverview({ range: "30d" }).slice(0, 2) }),
    queryClient.invalidateQueries({ queryKey: transactionKeys.all }),
    queryClient.invalidateQueries({ queryKey: settlementKeys.all }),
    queryClient.invalidateQueries({ queryKey: invoiceKeys.all }),
    queryClient.invalidateQueries({ queryKey: taxKeys.all }),
  ]);
}

export async function createRefundWithInvalidation(queryClient: QueryClient, body: RefundCreateRequest) {
  const result = await createRefund(body);
  await invalidateRefundData(queryClient);
  return result;
}

export async function processRefundWithInvalidation(queryClient: QueryClient, refundId: string) {
  const result = await processRefund(refundId);
  await invalidateRefundData(queryClient);
  return result;
}

export async function failRefundWithInvalidation(queryClient: QueryClient, refundId: string, body: RefundFailRequest) {
  const result = await failRefund(refundId, body);
  await invalidateRefundData(queryClient);
  return result;
}
