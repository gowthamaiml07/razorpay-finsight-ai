import { describe, expect, it } from "vitest";
import {
  financialEventDataSchema,
  parseFinancialEvent,
  parseStreamFrame,
  parseStreamFrameJson,
  streamFrameNames,
} from "@/lib/events/event-schemas";

const connectedFrame = {
  type: "connected",
  merchant_id: "merchant_demo",
  replay_cursor: 12,
  server_time: "2026-11-24T10:00:00Z",
  retry_ms: 1_000,
  data_mode: "synthetic",
};

const financialFrame: Record<string, unknown> = {
  event_id: "evt-100",
  event_sequence: 4,
  sequence_number: 4,
  event_type: "payment.captured",
  merchant_id: "merchant_demo",
  entity_id: "txn_100",
  occurred_at: "2026-11-24T10:01:00Z",
  simulation_run_id: null,
  schema_version: "1.0",
  payload: { amount_paise: 125_000, payment_status: "captured" },
  data_mode: "synthetic",
};

const heartbeatFrame = {
  type: "heartbeat",
  server_time: "2026-11-24T10:02:00Z",
  last_event_sequence: 9,
  active_connections: 2,
};

const resyncFrame = {
  type: "resync",
  reason: "sequence gap",
  cursor: 8,
  server_cursor: 10,
  server_time: "2026-11-24T10:03:00Z",
  refetch: true,
};

describe("stream frame validation", () => {
  it("parses connected, financial, heartbeat and resync frames", () => {
    const connected = parseStreamFrameJson("connected", JSON.stringify(connectedFrame));
    expect(connected.success).toBe(true);
    if (connected.success) {
      expect(connected.event).toMatchObject({
        type: "connected",
        merchant_id: "merchant_demo",
        replay_cursor: 12,
        data_mode: "synthetic",
      });
    }

    const financial = parseStreamFrameJson("financial", JSON.stringify(financialFrame), "7");
    expect(financial.success).toBe(true);
    if (financial.success && financial.event.type === "financial") {
      expect(financial.event).toMatchObject({
        type: "financial",
        event_id: "evt-100",
        publication_sequence: 7,
        event_type: "payment.captured",
      });
      expect(financialEventDataSchema.safeParse(financialFrame).success).toBe(true);
    }

    const heartbeat = parseStreamFrameJson("heartbeat", heartbeatFrame);
    expect(heartbeat.success).toBe(true);
    if (heartbeat.success) {
      expect(heartbeat.event).toEqual(heartbeatFrame);
    }

    const resync = parseStreamFrameJson("resync", JSON.stringify(resyncFrame));
    expect(resync.success).toBe(true);
    if (resync.success) {
      expect(resync.event).toEqual(resyncFrame);
    }

    expect(streamFrameNames).toEqual(["connected", "financial", "heartbeat", "resync"]);
  });

  it("uses Last-Event-ID as the financial publication sequence when it is a valid cursor", () => {
    expect(parseFinancialEvent(financialFrame, "21")?.publication_sequence).toBe(21);
    expect(parseFinancialEvent(financialFrame, "invalid")?.publication_sequence).toBe(4);
    expect(parseFinancialEvent(financialFrame, "-1")?.publication_sequence).toBe(4);
    expect(parseFinancialEvent(financialFrame, null)?.publication_sequence).toBe(4);
  });

  it("rejects malformed JSON, wrong types, missing fields and unknown frames", () => {
    const missingMerchant = { ...financialFrame };
    delete missingMerchant.merchant_id;

    const rejections = [
      parseStreamFrameJson("connected", "{not json"),
      parseStreamFrameJson("connected", financialFrame),
      parseStreamFrameJson("heartbeat", connectedFrame),
      parseStreamFrameJson("financial", missingMerchant),
      parseStreamFrameJson("financial", { ...financialFrame, payload: "not-an-object" }),
      parseStreamFrame("metrics", {}),
    ];

    expect(rejections).toHaveLength(6);
    expect(rejections.every((result) => !result.success)).toBe(true);
    expect(rejections[0]).toMatchObject({ success: false, error: "Invalid JSON in stream frame" });
    expect(rejections[1]).toMatchObject({ success: false, error: "Malformed connected frame" });
    expect(rejections[2]).toMatchObject({ success: false, error: "Malformed heartbeat frame" });
    expect(rejections[3]).toMatchObject({ success: false, error: "Malformed financial frame" });
    expect(rejections[4]).toMatchObject({ success: false, error: "Malformed financial frame" });
    expect(rejections[5]).toMatchObject({ success: false, error: "Unsupported frame: metrics" });
  });
});
