import type { EventFamily, FinancialStreamEvent, LiveActivityItem, StreamEvent } from "@/lib/events/event-types";

const PAYMENT_TYPES = new Set(["payment.created", "payment.authorized", "payment.captured", "payment.pending", "payment.failed"]);
const REFUND_TYPES = new Set([
  "refund.created",
  "refund.pending",
  "refund.processed",
  "refund.failed",
  "refund.reservation_released",
  "refund.settlement_deducted",
  "refund.invoice_adjusted",
]);
const SETTLEMENT_TYPES = new Set([
  "settlement.created",
  "settlement.processing",
  "settlement.completed",
  "settlement.failed",
]);
const INVOICE_TYPES = new Set(["invoice.created", "invoice.paid", "invoice.overdue"]);
const ADJUSTMENT_TYPES = new Set(["adjustment.created"]);
const ALERT_TYPES = new Set([
  "alert.created",
  "alert.generated",
  "alert.resolved",
  "alert.updated",
  "alert.acknowledged",
  "alert.dismissed",
  "alert.reopened",
  "alert.note_added",
]);
const ANOMALY_TYPES = new Set(["anomaly.detected", "anomaly.generated", "anomaly.resolved"]);
const RULE_TYPES = new Set(["rule.created", "rule.updated", "rule.restored", "rule.tested"]);
const DETECTION_TYPES = new Set([
  "detection.started",
  "detection.completed",
  "detection.failed",
  "detection.model_trained",
]);
const NOTIFICATION_TYPES = new Set(["notification.created", "notification.updated"]);
const REPORT_TYPES = new Set([
  "report.queued",
  "report.processing",
  "report.completed",
  "report.failed",
  "report.cancelled",
  "report.scheduled",
]);
const RECONCILIATION_TYPES = new Set([
  "reconciliation.started",
  "reconciliation.run",
  "reconciliation.executed",
  "reconciliation.completed",
  "reconciliation.failed",
  "reconciliation.updated",
  "reconciliation.result_created",
  "reconciliation.reviewed",
  "reconciliation.note_added",
]);
const GUARD_TYPES = new Set([
  "guard.validation.completed",
  "guard.evidence.conflict.detected",
  "guard.evaluation.completed",
  "guard.policy.updated",
]);
const KNOWLEDGE_TYPES = new Set([
  "knowledge.source.created",
  "knowledge.source.updated",
  "knowledge.source.indexed",
  "knowledge.source.excluded",
  "knowledge.embedding.completed",
  "knowledge.job.started",
  "knowledge.job.completed",
  "knowledge.job.failed",
]);
const RAG_TYPES = new Set(["rag.answer.generated", "rag.evaluation.completed"]);
const ASSISTANT_TYPES = new Set([
  "assistant.conversation.created",
  "assistant.conversation.updated",
  "assistant.conversation.deleted",
  "assistant.message.completed",
  "assistant.message.failed",
  "assistant.message.cancelled",
]);
const AI_TYPES = new Set([
  "ai.request.completed",
  "ai.request.failed",
  "ai.usage.updated",
  "ai.configuration.updated",
  "ai.document.candidate.created",
]);
const SIMULATION_TYPES = new Set([
  "simulation.started",
  "simulation.paused",
  "simulation.resumed",
  "simulation.stopped",
  "simulation.speed_changed",
  "simulation.completed",
  "simulation.cycle_completed",
  "simulation.error",
]);

const AMOUNT_KEYS = [
  "amount_paise",
  "refund_amount_paise",
  "gross_amount_paise",
  "expected_payout_paise",
  "actual_payout_paise",
  "total_amount_paise",
  "impact_paise",
  "observed_value_paise",
  "baseline_value_paise",
  "expected_value_paise",
  "signed_difference_paise",
  "absolute_difference_paise",
  "expected_payout_paise",
];

const STATUS_KEYS = [
  "payment_status",
  "refund_status",
  "settlement_status",
  "invoice_status",
  "alert_status",
  "detection_status",
  "model_status",
  "reconciliation_status",
  "evidence_status",
  "status",
];

const REFERENCE_KEYS = [
  "payment_id",
  "order_id",
  "refund_reference",
  "settlement_reference",
  "invoice_number",
  "utr_reference",
  "alert_id",
  "anomaly_id",
  "rule_id",
  "reconciliation_reference",
  "execution_id",
  "result_id",
  "validation_id",
  "request_id",
  "reference",
];

export function getEventFamily(eventType: string): EventFamily {
  if (PAYMENT_TYPES.has(eventType) || eventType.startsWith("payment.")) return "payment";
  if (REFUND_TYPES.has(eventType) || eventType.startsWith("refund.")) return "refund";
  if (SETTLEMENT_TYPES.has(eventType) || eventType.startsWith("settlement.")) return "settlement";
  if (INVOICE_TYPES.has(eventType) || eventType.startsWith("invoice.")) return "invoice";
  if (ADJUSTMENT_TYPES.has(eventType) || eventType.startsWith("adjustment.")) return "adjustment";
  if (ALERT_TYPES.has(eventType) || eventType.startsWith("alert.")) return "alert";
  if (ANOMALY_TYPES.has(eventType) || eventType.startsWith("anomaly.")) return "anomaly";
  if (RULE_TYPES.has(eventType) || eventType.startsWith("rule.")) return "rule";
  if (DETECTION_TYPES.has(eventType) || eventType.startsWith("detection.")) return "detection";
  if (NOTIFICATION_TYPES.has(eventType) || eventType.startsWith("notification.")) return "notification";
  if (REPORT_TYPES.has(eventType) || eventType.startsWith("report.")) return "report";
  if (RECONCILIATION_TYPES.has(eventType) || eventType.startsWith("reconciliation.")) return "reconciliation";
  if (GUARD_TYPES.has(eventType) || eventType.startsWith("guard.")) return "guard";
  if (ASSISTANT_TYPES.has(eventType) || eventType.startsWith("assistant.")) return "assistant";
  if (AI_TYPES.has(eventType) || eventType.startsWith("ai.")) return "ai";
  if (KNOWLEDGE_TYPES.has(eventType) || eventType.startsWith("knowledge.")) return "knowledge";
  if (RAG_TYPES.has(eventType) || eventType.startsWith("rag.")) return "rag";
  if (SIMULATION_TYPES.has(eventType) || eventType.startsWith("simulation.")) return "simulation";
  return "other";
}

function stringFrom(payload: Record<string, unknown>, keys: string[]): string | null {
  for (const key of keys) {
    const value = payload[key];
    if (typeof value === "string" && value.trim().length > 0) return value;
  }
  return null;
}

function amountFrom(payload: Record<string, unknown>): number | null {
  for (const key of AMOUNT_KEYS) {
    const value = payload[key];
    if (typeof value === "number" && Number.isSafeInteger(value)) return value;
  }
  return null;
}

function settlementHref(settlementId: string): string {
  return settlementId ? `/settlements/${encodeURIComponent(settlementId)}` : "/settlements";
}

function hrefFor(family: EventFamily, event: FinancialStreamEvent): string {
  if (family === "settlement") return settlementHref(event.entity_id.trim());
  if (family === "refund") {
    const refundId = stringFrom(event.payload, ["refund_id"]) ?? event.entity_id;
    return refundId ? `/refunds/${encodeURIComponent(refundId)}` : "/refunds";
  }
  if (family === "adjustment") {
    return settlementHref(stringFrom(event.payload, ["settlement_id"]) ?? "");
  }
  if (family === "invoice") return "/invoices";
  if (family === "alert") {
    const alertId = stringFrom(event.payload, ["alert_id"]) ?? event.entity_id;
    return alertId ? `/alerts/${encodeURIComponent(alertId)}` : "/alerts?view=active";
  }
  if (family === "anomaly" || family === "detection" || family === "rule") return "/alerts?view=anomalies";
  if (family === "notification") return "/alerts";
  if (family === "reconciliation") {
    const resultId = stringFrom(event.payload, ["result_id", "reconciliation_id"]) ?? event.entity_id;
    if (resultId) return `/reconciliation/${encodeURIComponent(resultId)}`;
    return "/reconciliation?view=history";
  }
  if (family === "guard") {
    const validationId = stringFrom(event.payload, ["validation_id"]);
    if (validationId) return `/guard/${encodeURIComponent(validationId)}?view=validations`;
    return "/guard?view=overview";
  }
  if (family === "simulation") return "/settings";
  if (family === "assistant") {
    const conversationId = stringFrom(event.payload, ["conversation_id"]) ?? event.entity_id;
    return conversationId ? `/assistant/${encodeURIComponent(conversationId)}?view=conversation` : "/assistant";
  }
  if (family === "ai") return "/assistant";
  if (family === "knowledge" || family === "rag") return "/knowledge";
  return "/transactions";
}

export function toLiveActivityItem(
  event: StreamEvent,
  meta: { receivedAt: number; isReplay: boolean },
): LiveActivityItem | null {
  if (event.type !== "financial") return null;
  const family = getEventFamily(event.event_type);
  const reference = stringFrom(event.payload, REFERENCE_KEYS) ?? event.entity_id;
  const status = stringFrom(event.payload, STATUS_KEYS) ?? event.event_type.split(".").at(-1) ?? "recorded";
  return {
    id: `${event.event_id}:${event.publication_sequence}`,
    eventId: event.event_id,
    eventType: event.event_type,
    family,
    occurredAt: event.occurred_at,
    receivedAt: meta.receivedAt,
    reference,
    status,
    amountPaise: amountFrom(event.payload),
    paymentMethod: stringFrom(event.payload, ["payment_method", "method"]),
    simulationRunId: event.simulation_run_id,
    dataMode: event.data_mode,
    isReplay: meta.isReplay,
    href: hrefFor(family, event),
  };
}

export function shouldCreateToast(event: StreamEvent, meta: { isReplay: boolean }): boolean {
  if (meta.isReplay) return false;
  if (event.type !== "financial") return false;
  const family = getEventFamily(event.event_type);
  return (
    family === "alert" ||
    family === "anomaly" ||
    family === "rule" ||
    family === "detection" ||
    family === "notification" ||
    family === "reconciliation" ||
    family === "guard" ||
    family === "simulation"
  );
}

export function toastForEvent(event: FinancialStreamEvent): { title: string; description: string } | null {
  const family = getEventFamily(event.event_type);
  if (
    family !== "alert" &&
    family !== "anomaly" &&
    family !== "rule" &&
    family !== "detection" &&
    family !== "notification" &&
    family !== "reconciliation" &&
    family !== "guard" &&
    family !== "simulation"
  ) {
    return null;
  }
  const detail = stringFrom(event.payload, ["title", "message", "description", "reason"]) ?? event.entity_id;
  const label =
    family === "simulation"
      ? "Simulation lifecycle"
      : family === "reconciliation"
        ? "Reconciliation engine"
        : family === "guard"
          ? "Hallucination guard"
          : family === "alert"
        ? "Simulated alert"
        : family === "anomaly"
          ? "Simulated anomaly"
          : family === "rule"
            ? "Alert rule"
            : family === "detection"
              ? "Detection run"
              : "Alert notification";
  return {
    title: `${label}: ${event.event_type}`,
    description: `${detail} · Synthetic simulation event`,
  };
}
