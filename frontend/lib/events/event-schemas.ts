import { z } from "zod";
import type { FinancialStreamEvent, StreamEvent } from "@/lib/events/event-types";

const cursorSchema = z.number().int().nonnegative();
const timestampSchema = z.string().min(1);

export const connectedEventSchema = z.object({
  type: z.literal("connected"),
  merchant_id: z.string().min(1),
  replay_cursor: cursorSchema,
  server_time: timestampSchema,
  retry_ms: z.number().int().positive().max(120_000),
  data_mode: z.literal("synthetic"),
});

export const financialEventDataSchema = z.object({
  event_id: z.string().min(1),
  event_sequence: cursorSchema,
  sequence_number: cursorSchema,
  event_type: z.string().min(1).max(128),
  merchant_id: z.string().min(1),
  entity_id: z.string().min(1),
  occurred_at: timestampSchema,
  simulation_run_id: z.string().nullable(),
  schema_version: z.string().min(1),
  payload: z.record(z.string(), z.unknown()),
  data_mode: z.literal("synthetic"),
});

export const heartbeatEventSchema = z.object({
  type: z.literal("heartbeat"),
  server_time: timestampSchema,
  last_event_sequence: cursorSchema,
  active_connections: z.number().int().nonnegative(),
});

export const resyncEventSchema = z.object({
  type: z.literal("resync"),
  reason: z.string().min(1),
  cursor: cursorSchema.nullable(),
  server_cursor: cursorSchema,
  server_time: timestampSchema,
  refetch: z.literal(true),
});

export const streamFrameNames = ["connected", "financial", "heartbeat", "resync"] as const;
export type StreamFrameName = (typeof streamFrameNames)[number];

export type StreamFrameParseResult =
  | { success: true; event: StreamEvent }
  | { success: false; error: string };

function publicationSequenceFrom(lastEventId: string | null | undefined, fallback: number): number {
  if (!lastEventId) return fallback;
  const parsed = Number(lastEventId);
  if (!Number.isSafeInteger(parsed) || parsed < 0) return fallback;
  return parsed;
}

export function parseFinancialEvent(raw: unknown, lastEventId?: string | null): FinancialStreamEvent | null {
  const parsed = financialEventDataSchema.safeParse(raw);
  if (!parsed.success) return null;
  return {
    type: "financial",
    publication_sequence: publicationSequenceFrom(lastEventId, parsed.data.event_sequence),
    ...parsed.data,
  };
}

export function parseStreamFrame(
  frameName: string,
  raw: unknown,
  lastEventId?: string | null,
): StreamFrameParseResult {
  if (frameName === "connected") {
    const parsed = connectedEventSchema.safeParse(raw);
    return parsed.success
      ? { success: true, event: parsed.data }
      : { success: false, error: "Malformed connected frame" };
  }

  if (frameName === "financial") {
    const event = parseFinancialEvent(raw, lastEventId);
    return event
      ? { success: true, event }
      : { success: false, error: "Malformed financial frame" };
  }

  if (frameName === "heartbeat") {
    const parsed = heartbeatEventSchema.safeParse(raw);
    return parsed.success
      ? { success: true, event: parsed.data }
      : { success: false, error: "Malformed heartbeat frame" };
  }

  if (frameName === "resync") {
    const parsed = resyncEventSchema.safeParse(raw);
    return parsed.success
      ? { success: true, event: parsed.data }
      : { success: false, error: "Malformed resync frame" };
  }

  return { success: false, error: `Unsupported frame: ${frameName}` };
}

export function parseStreamFrameJson(
  frameName: string,
  raw: string | unknown,
  lastEventId?: string | null,
): StreamFrameParseResult {
  let data: unknown = raw;
  if (typeof raw === "string") {
    try {
      data = JSON.parse(raw) as unknown;
    } catch {
      return { success: false, error: "Invalid JSON in stream frame" };
    }
  }
  return parseStreamFrame(frameName, data, lastEventId);
}
