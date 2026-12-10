import { describe, expect, it } from "vitest";
import { MAX_LIVE_ACTIVITY_ITEMS } from "@/components/events/event-stream-provider";
import {
  getEventFamily,
  shouldCreateToast,
  toastForEvent,
  toLiveActivityItem,
} from "@/lib/events/event-handlers";
import type {
  ConnectedStreamEvent,
  EventDispatchMeta,
  FinancialStreamEvent,
  LiveActivityItem,
  StreamEvent,
} from "@/lib/events/event-types";

const meta: EventDispatchMeta = { receivedAt: 1_000, isReplay: false };

const connectedEvent: ConnectedStreamEvent = {
  type: "connected",
  merchant_id: "merchant_demo",
  replay_cursor: 4,
  server_time: "2026-11-24T10:00:00Z",
  retry_ms: 1_000,
  data_mode: "synthetic",
};

function financialEvent(overrides: Partial<FinancialStreamEvent> = {}): FinancialStreamEvent {
  return {
    type: "financial",
    publication_sequence: 12,
    event_id: "evt-1",
    event_sequence: 12,
    sequence_number: 12,
    event_type: "payment.captured",
    merchant_id: "merchant_demo",
    entity_id: "txn_1",
    occurred_at: "2026-11-24T10:01:00Z",
    simulation_run_id: "run_1",
    schema_version: "1.0",
    payload: {
      amount_paise: 125_000,
      payment_status: "captured",
      payment_method: "upi",
      order_id: "order_1",
    },
    data_mode: "synthetic",
    ...overrides,
  };
}

function appendActivity(
  current: LiveActivityItem[],
  event: StreamEvent,
  dispatchMeta: EventDispatchMeta,
): LiveActivityItem[] {
  const item = toLiveActivityItem(event, dispatchMeta);
  if (!item) return current;
  return [item, ...current.filter((entry) => entry.id !== item.id)].slice(0, MAX_LIVE_ACTIVITY_ITEMS);
}

describe("event handlers", () => {
  it("maps event types to financial families", () => {
    expect(getEventFamily("payment.captured")).toBe("payment");
    for (const eventType of [
      "refund.created",
      "refund.pending",
      "refund.processed",
      "refund.failed",
      "refund.reservation_released",
      "refund.settlement_deducted",
      "refund.invoice_adjusted",
    ]) {
      expect(getEventFamily(eventType)).toBe("refund");
    }
    expect(getEventFamily("settlement.completed")).toBe("settlement");
    expect(getEventFamily("invoice.paid")).toBe("invoice");
    expect(getEventFamily("adjustment.created")).toBe("adjustment");
    expect(getEventFamily("alert.created")).toBe("alert");
    expect(getEventFamily("alert.acknowledged")).toBe("alert");
    expect(getEventFamily("anomaly.detected")).toBe("anomaly");
    expect(getEventFamily("rule.updated")).toBe("rule");
    expect(getEventFamily("detection.completed")).toBe("detection");
    expect(getEventFamily("notification.updated")).toBe("notification");
    for (const eventType of [
      "reconciliation.started",
      "reconciliation.completed",
      "reconciliation.failed",
      "reconciliation.reviewed",
      "reconciliation.note_added",
    ]) {
      expect(getEventFamily(eventType)).toBe("reconciliation");
    }
    expect(getEventFamily("simulation.paused")).toBe("simulation");
    expect(getEventFamily("ai.request.completed")).toBe("ai");
    expect(getEventFamily("ai.configuration.updated")).toBe("ai");
    for (const eventType of [
      "assistant.conversation.created",
      "assistant.conversation.updated",
      "assistant.conversation.deleted",
      "assistant.message.completed",
      "assistant.message.failed",
      "assistant.message.cancelled",
    ]) {
      expect(getEventFamily(eventType)).toBe("assistant");
    }
    expect(getEventFamily("unknown.event")).toBe("other");
  });

  it("maps financial events to live activity items and ignores non-financial frames", () => {
    const event = financialEvent({
      event_type: "settlement.completed",
      entity_id: "settlement_1",
      payload: {
        settlement_reference: "sett_1",
        settlement_status: "completed",
        expected_payout_paise: 450_000,
      },
    });

    const item = toLiveActivityItem(event, { receivedAt: 2_000, isReplay: true });

    expect(item).toMatchObject({
      id: "evt-1:12",
      eventId: "evt-1",
      eventType: "settlement.completed",
      family: "settlement",
      reference: "sett_1",
      status: "completed",
      amountPaise: 450_000,
      paymentMethod: null,
      simulationRunId: "run_1",
      dataMode: "synthetic",
      isReplay: true,
      href: "/settlements/settlement_1",
    });
    expect(toLiveActivityItem(connectedEvent, meta)).toBeNull();
  });

  it("links refund activity to the refund detail view using the payload id", () => {
    const event = financialEvent({
      event_type: "refund.settlement_deducted",
      entity_id: "txn_1",
      payload: { refund_id: "refund_1", refund_reference: "RFD-1", refund_status: "processed" },
    });

    expect(toLiveActivityItem(event, meta)).toMatchObject({
      family: "refund",
      href: "/refunds/refund_1",
    });
  });

  it("links alert activity to the alert detail view and intelligence activity to the alert workspace", () => {
    const alert = financialEvent({
      event_type: "alert.created",
      entity_id: "alert_1",
      payload: { alert_id: "alert_1", title: "Settlement shortfall" },
    });
    expect(toLiveActivityItem(alert, meta)).toMatchObject({
      family: "alert",
      href: "/alerts/alert_1",
      reference: "alert_1",
    });

    for (const [eventType, href] of [
      ["anomaly.detected", "/alerts?view=anomalies"],
      ["rule.updated", "/alerts?view=anomalies"],
      ["detection.completed", "/alerts?view=anomalies"],
      ["notification.updated", "/alerts"],
    ]) {
      expect(toLiveActivityItem(financialEvent({ event_type: eventType }), meta)).toMatchObject({ href });
    }
  });

  it("links reconciliation activity to the reconciliation workspace and raises a toast", () => {
    const completion = financialEvent({
      event_type: "reconciliation.completed",
      entity_id: "exec-1",
      payload: { result_id: "result-1", reconciliation_status: "matched", signed_difference_paise: -1_400 },
    });
    const item = toLiveActivityItem(completion, meta);
    expect(item).toMatchObject({
      family: "reconciliation",
      status: "matched",
      amountPaise: -1_400,
      href: "/reconciliation/result-1",
    });
    expect(shouldCreateToast(completion, meta)).toBe(true);
    expect(toastForEvent(completion)?.title).toContain("Reconciliation engine");
  });

  it("links assistant activity to the persistent conversation workspace", () => {
    const completion = financialEvent({
      event_type: "assistant.message.completed",
      entity_id: "msg_1",
      payload: { conversation_id: "conv_1", status: "supported", evidence_count: 3 },
    });
    expect(toLiveActivityItem(completion, meta)).toMatchObject({
      family: "assistant",
      status: "supported",
      href: "/assistant/conv_1?view=conversation",
    });
    expect(toLiveActivityItem(financialEvent({ event_type: "assistant.message.failed" }), meta)).toMatchObject({
      href: "/assistant/txn_1?view=conversation",
    });
  });

  it("deduplicates replayed activity by item id and keeps the newest copy", () => {
    const event = financialEvent();
    let activity = appendActivity([], event, { receivedAt: 100, isReplay: false });
    activity = appendActivity(activity, event, { receivedAt: 200, isReplay: true });

    expect(activity).toHaveLength(1);
    expect(activity[0]).toMatchObject({ id: "evt-1:12", receivedAt: 200, isReplay: true });
  });

  it("bounds live activity history", () => {
    let activity: LiveActivityItem[] = [];
    const total = MAX_LIVE_ACTIVITY_ITEMS + 2;

    for (let index = 1; index <= total; index += 1) {
      activity = appendActivity(
        activity,
        financialEvent({
          event_id: `evt-${index}`,
          publication_sequence: index,
          event_sequence: index,
        }),
        { receivedAt: index, isReplay: false },
      );
    }

    expect(activity).toHaveLength(MAX_LIVE_ACTIVITY_ITEMS);
    expect(activity[0].eventId).toBe(`evt-${total}`);
    expect(activity.at(-1)?.eventId).toBe("evt-3");
    expect(activity.some((item) => item.eventId === "evt-1")).toBe(false);
  });

  it("toasts only live alert intelligence and simulation lifecycle events", () => {
    expect(shouldCreateToast(financialEvent(), { isReplay: false })).toBe(false);

    for (const eventType of [
      "alert.created",
      "anomaly.detected",
      "rule.updated",
      "detection.completed",
      "notification.updated",
      "simulation.paused",
    ]) {
      const event = financialEvent({ event_type: eventType, payload: { message: "Check this event" } });
      expect(shouldCreateToast(event, { isReplay: false })).toBe(true);
      expect(toastForEvent(event)).toMatchObject({
        title: expect.stringContaining(eventType),
        description: "Check this event · Synthetic simulation event",
      });
    }
  });

  it("suppresses replay and duplicate toast dispatches", () => {
    const alert = financialEvent({ event_type: "alert.created", event_id: "alert-1" });
    const seenToastIds = new Set<string>();

    function dispatchToast(event: StreamEvent, dispatchMeta: { isReplay: boolean }): boolean {
      if (!shouldCreateToast(event, dispatchMeta)) return false;
      if (event.type !== "financial") return false;
      if (seenToastIds.has(event.event_id)) return false;
      seenToastIds.add(event.event_id);
      return toastForEvent(event) !== null;
    }

    expect(dispatchToast(alert, { isReplay: false })).toBe(true);
    expect(dispatchToast(alert, { isReplay: true })).toBe(false);
    expect(dispatchToast(alert, { isReplay: false })).toBe(false);
    expect(dispatchToast(financialEvent(), { isReplay: false })).toBe(false);
    expect(toastForEvent(financialEvent())).toBeNull();
  });
});
