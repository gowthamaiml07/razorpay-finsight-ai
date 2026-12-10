import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { EventSourceLike, StreamMessageEvent } from "@/lib/events/event-client";
import { EventStreamManager } from "@/lib/events/event-manager";
import type { EventDispatchMeta, FinancialStreamEvent, StreamConnectionState, StreamEvent } from "@/lib/events/event-types";

type FrameListener = (event: StreamMessageEvent) => void;

class FakeEventSource implements EventSourceLike {
  private readonly listeners = new Map<string, Set<FrameListener>>();
  closed = false;

  readonly addEventListener = vi.fn((type: string, listener: FrameListener) => {
    const listeners = this.listeners.get(type) ?? new Set<FrameListener>();
    listeners.add(listener);
    this.listeners.set(type, listeners);
  });

  readonly removeEventListener = vi.fn((type: string, listener: FrameListener) => {
    this.listeners.get(type)?.delete(listener);
  });

  readonly close = vi.fn(() => {
    this.closed = true;
  });

  emit(type: string, data?: unknown, lastEventId?: string): void {
    const message: StreamMessageEvent = { data, lastEventId };
    for (const listener of Array.from(this.listeners.get(type) ?? [])) {
      listener(message);
    }
  }
}

function createFactory(order: string[] = []) {
  const sources: FakeEventSource[] = [];
  const urls: string[] = [];
  const factory = vi.fn((url: string): EventSourceLike => {
    const index = sources.length + 1;
    const source = new FakeEventSource();
    source.close.mockImplementation(() => {
      source.closed = true;
      order.push(`close:${index}`);
    });
    sources.push(source);
    urls.push(url);
    order.push(`open:${index}`);
    return source;
  });
  return { factory, sources, order, urls };
}

function emitFrame(source: FakeEventSource, name: string, data: unknown, lastEventId?: string): void {
  source.emit(name, JSON.stringify(data), lastEventId);
}

function connectedFrame(overrides: Record<string, unknown> = {}) {
  return {
    type: "connected",
    merchant_id: "merchant_demo",
    replay_cursor: 4,
    server_time: "2026-11-24T10:00:00Z",
    retry_ms: 1_000,
    data_mode: "synthetic",
    ...overrides,
  };
}

function heartbeatFrame(overrides: Record<string, unknown> = {}) {
  return {
    type: "heartbeat",
    server_time: "2026-11-24T10:02:00Z",
    last_event_sequence: 9,
    active_connections: 3,
    ...overrides,
  };
}

function resyncFrame(overrides: Record<string, unknown> = {}) {
  return {
    type: "resync",
    reason: "sequence gap",
    cursor: 6,
    server_cursor: 12,
    server_time: "2026-11-24T10:03:00Z",
    refetch: true,
    ...overrides,
  };
}

function financialFrame(overrides: Record<string, unknown> = {}) {
  return {
    event_id: "evt-1",
    event_sequence: 6,
    sequence_number: 6,
    event_type: "payment.captured",
    merchant_id: "merchant_demo",
    entity_id: "txn_1",
    occurred_at: "2026-11-24T10:05:00Z",
    simulation_run_id: null,
    schema_version: "1.0",
    payload: { amount_paise: 125_000, payment_status: "captured" },
    data_mode: "synthetic",
    ...overrides,
  };
}

describe("EventStreamManager", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-11-24T10:00:00Z"));
  });

  afterEach(() => {
    vi.clearAllTimers();
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it("opens exactly one EventSource and moves through the expected connection states", () => {
    const manager = new EventStreamManager();
    const { factory, sources } = createFactory();
    const states: StreamConnectionState[] = [manager.getSnapshot().state];
    manager.subscribe((snapshot) => states.push(snapshot.state));

    manager.start({ factory });
    manager.start({ factory });

    expect(factory).toHaveBeenCalledTimes(1);
    expect(sources).toHaveLength(1);
    expect(sources[0].closed).toBe(false);
    expect(manager.getSnapshot().state).toBe("CONNECTING");
    vi.advanceTimersByTime(50);
    expect(states).toContain("CONNECTING");

    emitFrame(sources[0], "connected", connectedFrame());
    expect(manager.getSnapshot().state).toBe("CONNECTED");
    vi.advanceTimersByTime(50);
    expect(states).toContain("CONNECTED");

    sources[0].emit("error");
    expect(manager.getSnapshot().state).toBe("RECONNECTING");
    expect(manager.getSnapshot().reconnectAttempts).toBe(1);
    expect(factory).toHaveBeenCalledTimes(1);
    vi.advanceTimersByTime(50);
    expect(states).toContain("RECONNECTING");

    manager.stop();
    expect(manager.getSnapshot().state).toBe("DISCONNECTED");
    expect(sources[0].close).toHaveBeenCalledTimes(1);
    vi.advanceTimersByTime(50);
    expect(states).toContain("DISCONNECTED");
    vi.advanceTimersByTime(60_000);
    expect(factory).toHaveBeenCalledTimes(1);
  });

  it("leaves one active connection after a StrictMode-like start, stop, start cycle", () => {
    const manager = new EventStreamManager();
    const { factory, sources } = createFactory();

    manager.start({ factory });
    manager.stop();
    manager.start({ factory });

    expect(factory).toHaveBeenCalledTimes(2);
    expect(sources[0].close).toHaveBeenCalledTimes(1);
    expect(sources[1].close).not.toHaveBeenCalled();
    expect(sources.filter((source) => !source.closed)).toHaveLength(1);

    emitFrame(sources[1], "connected", connectedFrame());
    expect(manager.getSnapshot().state).toBe("CONNECTED");
  });

  it("closes the previous connection before forceReconnect opens the next one", () => {
    const order: string[] = [];
    const manager = new EventStreamManager();
    const { factory, sources } = createFactory(order);

    manager.start({ factory });
    emitFrame(sources[0], "connected", connectedFrame());
    manager.forceReconnect();

    expect(order).toEqual(["open:1", "close:1", "open:2"]);
    expect(factory).toHaveBeenCalledTimes(2);
    expect(sources[0].closed).toBe(true);
    expect(sources[1].closed).toBe(false);
    expect(manager.getSnapshot().state).toBe("RECONNECTING");
    expect(manager.getSnapshot().reconnectAttempts).toBe(0);
  });

  it("uses exponential backoff with jitter and keeps a single reconnect timer", () => {
    vi.spyOn(Math, "random").mockReturnValue(0.5);
    const manager = new EventStreamManager();
    const { factory, sources } = createFactory();

    manager.start({ factory });
    emitFrame(sources[0], "connected", connectedFrame({ retry_ms: 1_000 }));

    const delays = [1_125, 2_250, 4_500];
    delays.forEach((delay, index) => {
      sources[index].emit("error");
      expect(manager.getSnapshot().reconnectAttempts).toBe(index + 1);
      expect(manager.getSnapshot().state).toBe("RECONNECTING");
      expect(factory).toHaveBeenCalledTimes(index + 1);

      vi.advanceTimersByTime(delay - 1);
      expect(factory).toHaveBeenCalledTimes(index + 1);
      vi.advanceTimersByTime(1);
      expect(factory).toHaveBeenCalledTimes(index + 2);
    });
  });

  it("caps exponential backoff and jitter at the configured maximum", () => {
    vi.spyOn(Math, "random").mockReturnValue(0.5);
    const manager = new EventStreamManager();
    const { factory, sources } = createFactory();

    manager.start({ factory });
    emitFrame(sources[0], "connected", connectedFrame({ retry_ms: 120_000 }));

    const delays = [5_625, 11_250, 22_500, 33_750, 33_750, 33_750, 33_750];
    delays.forEach((delay, index) => {
      sources[index].emit("error");
      vi.advanceTimersByTime(delay);
      expect(factory).toHaveBeenCalledTimes(index + 2);
    });

    expect(manager.getSnapshot().reconnectAttempts).toBe(7);
    expect(manager.getSnapshot().state).toBe("ERROR");
  });

  it("clears a pending reconnect timer when forceReconnect opens a new connection", () => {
    const manager = new EventStreamManager();
    const { factory, sources } = createFactory();

    manager.start({ factory });
    sources[0].emit("error");
    expect(factory).toHaveBeenCalledTimes(1);

    manager.forceReconnect();
    expect(factory).toHaveBeenCalledTimes(2);
    expect(sources[1].closed).toBe(false);

    vi.advanceTimersByTime(60_000);
    expect(factory).toHaveBeenCalledTimes(2);
  });

  it("emits duplicate financial frames once, advances the cursor and reconnects with the cursor URL", () => {
    const manager = new EventStreamManager();
    const { factory, sources, urls } = createFactory();
    const dispatched: FinancialStreamEvent[] = [];
    manager.subscribeEvents((event) => {
      if (event.type === "financial") dispatched.push(event);
    });

    manager.start({ cursor: 5, eventType: "payment.captured", factory });
    expect(urls[0]).toContain("cursor=5");

    emitFrame(sources[0], "connected", connectedFrame({ replay_cursor: 6 }));
    emitFrame(sources[0], "financial", financialFrame({ event_id: "evt-1", event_sequence: 6 }), "7");
    emitFrame(sources[0], "financial", financialFrame({ event_id: "evt-1", event_sequence: 8 }), "8");
    emitFrame(sources[0], "financial", financialFrame({ event_id: "evt-2", event_sequence: 9 }), "7");
    emitFrame(sources[0], "financial", financialFrame({ event_id: "evt-3", event_sequence: 10 }), "10");

    expect(dispatched.map((event) => event.event_id)).toEqual(["evt-1", "evt-3"]);
    expect(manager.getSnapshot().cursor).toBe(10);
    expect(manager.getSnapshot().lastEventSequence).toBe(10);
    expect(manager.getSnapshot().receivedEvents).toBe(2);

    manager.forceReconnect();
    expect(urls[1]).toContain("cursor=10");
    expect(urls[1]).toContain("event_type=payment.captured");
  });

  it("applies heartbeats and dispatches resync intent without crashing", () => {
    const manager = new EventStreamManager();
    const { factory, sources, urls } = createFactory();
    const dispatched: Array<{ event: StreamEvent; meta: EventDispatchMeta }> = [];
    manager.subscribeEvents((event, meta) => dispatched.push({ event, meta }));

    manager.start({ cursor: 2, factory });
    emitFrame(sources[0], "connected", connectedFrame({ replay_cursor: 4 }));
    emitFrame(sources[0], "heartbeat", heartbeatFrame());

    expect(manager.getSnapshot().state).toBe("CONNECTED");
    expect(manager.getSnapshot().lastHeartbeatAt).toBe("2026-11-24T10:02:00Z");
    expect(manager.getSnapshot().lastEventSequence).toBe(9);
    expect(manager.getSnapshot().activeConnections).toBe(3);
    expect(manager.getSnapshot().serverTime).toBe("2026-11-24T10:02:00Z");

    emitFrame(sources[0], "resync", resyncFrame());

    expect(manager.getSnapshot().state).toBe("RECONNECTING");
    expect(manager.getSnapshot().lastResyncReason).toBe("sequence gap");
    expect(manager.getSnapshot().cursor).toBe(6);
    expect(dispatched.at(-1)?.event).toMatchObject({
      type: "resync",
      reason: "sequence gap",
      refetch: true,
    });
    expect(sources[0].close).toHaveBeenCalled();
    expect(factory).toHaveBeenCalledTimes(1);

    vi.advanceTimersByTime(0);
    expect(factory).toHaveBeenCalledTimes(2);
    expect(urls[1]).toContain("cursor=6");
  });

  it("counts malformed and wrong-type frames without dispatching them", () => {
    const manager = new EventStreamManager();
    const { factory, sources } = createFactory();
    const dispatched: StreamEvent[] = [];
    manager.subscribeEvents((event) => dispatched.push(event));

    manager.start({ factory });
    emitFrame(sources[0], "financial", "{not json");
    emitFrame(sources[0], "connected", { type: "connected" });
    emitFrame(sources[0], "heartbeat", { type: "unknown" });

    expect(manager.getSnapshot().malformedEvents).toBe(3);
    expect(manager.getSnapshot().receivedEvents).toBe(0);
    expect(dispatched).toEqual([]);
  });
});
