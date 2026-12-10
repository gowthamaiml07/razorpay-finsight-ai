import { createEventSource, type EventSourceFactory, type EventSourceLike, type StreamMessageEvent } from "@/lib/events/event-client";
import { parseStreamFrameJson } from "@/lib/events/event-schemas";
import type {
  EventDispatchMeta,
  FinancialStreamEvent,
  StreamDataMode,
  StreamEvent,
  StreamSnapshot,
} from "@/lib/events/event-types";

const INITIAL_SNAPSHOT: StreamSnapshot = {
  state: "DISCONNECTED",
  cursor: null,
  reconnectAttempts: 0,
  retryMs: 1_000,
  lastHeartbeatAt: null,
  lastFinancialEventAt: null,
  lastEventSequence: null,
  activeConnections: null,
  simulationSpeed: null,
  dataMode: null,
  serverTime: null,
  lastError: null,
  malformedEvents: 0,
  receivedEvents: 0,
  lastResyncReason: null,
};

const MAX_DELAY_MS = 30_000;
const MAX_BASE_DELAY_MS = 5_000;
const MAX_ATTEMPTS_BEFORE_ERROR = 6;
const DEDUPE_LIMIT = 512;

type SnapshotListener = (snapshot: StreamSnapshot) => void;
type EventListener = (event: StreamEvent, meta: EventDispatchMeta) => void;

export type StartOptions = {
  cursor?: number;
  eventType?: string;
  factory?: EventSourceFactory;
  refreshAuth?: () => Promise<boolean>;
  onUnauthorized?: () => void;
  onReset?: () => void;
};

type BoundHandler = [string, (event: StreamMessageEvent) => void];

function rememberBounded(set: Set<string>, value: string): boolean {
  if (set.has(value)) return false;
  if (set.size >= DEDUPE_LIMIT) {
    const oldest = set.values().next().value;
    if (typeof oldest === "string") set.delete(oldest);
  }
  set.add(value);
  return true;
}

function rememberSequence(set: Set<number>, value: number): boolean {
  if (set.has(value)) return false;
  if (set.size >= DEDUPE_LIMIT) {
    const oldest = set.values().next().value;
    if (typeof oldest === "number") set.delete(oldest);
  }
  set.add(value);
  return true;
}

function readSimulationSpeed(payload: Record<string, unknown>): number | null {
  for (const key of ["speed", "speed_multiplier", "simulation_speed"]) {
    const value = payload[key];
    if (value === 1 || value === 2 || value === 5) return value;
  }
  return null;
}

export class EventStreamManager {
  private source: EventSourceLike | null = null;
  private boundHandlers: BoundHandler[] = [];
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private listeners = new Set<SnapshotListener>();
  private eventListeners = new Set<EventListener>();
  private desiredActive = false;
  private cursor: number | null = null;
  private eventType: string | undefined;
  private factory: EventSourceFactory | undefined;
  private refreshAuth: (() => Promise<boolean>) | undefined;
  private onUnauthorized: (() => void) | undefined;
  private onReset: (() => void) | undefined;
  private authRefreshInFlight = false;
  private generation = 0;
  private connectedAt = 0;
  private connectedServerTimeMs: number | null = null;
  private seenEventIds = new Set<string>();
  private seenSequences = new Set<number>();
  private seenEventSequences = new Set<number>();
  private snapshot: StreamSnapshot = INITIAL_SNAPSHOT;
  private snapshotNotificationTimer: ReturnType<typeof setTimeout> | null = null;

  start(options: StartOptions = {}): void {
    if (this.desiredActive) return;
    this.desiredActive = true;
    this.eventType = options.eventType;
    this.factory = options.factory;
    this.refreshAuth = options.refreshAuth;
    this.onUnauthorized = options.onUnauthorized;
    this.onReset = options.onReset;
    if (typeof options.cursor === "number" && Number.isSafeInteger(options.cursor) && options.cursor >= 0) {
      this.cursor = options.cursor;
    }
    this.setSnapshot({ state: "CONNECTING", lastError: null, reconnectAttempts: 0 });
    this.open();
  }

  stop(): void {
    if (!this.desiredActive && !this.source && !this.reconnectTimer) return;
    this.desiredActive = false;
    this.clearReconnectTimer();
    this.closeSource();
    this.connectedServerTimeMs = null;
    this.setSnapshot({ state: "DISCONNECTED" });
  }

  forceReconnect(): void {
    this.desiredActive = true;
    this.clearReconnectTimer();
    this.closeSource();
    this.setSnapshot({ state: "RECONNECTING", reconnectAttempts: 0, lastError: null });
    this.open();
  }

  getSnapshot = (): StreamSnapshot => this.snapshot;

  getServerSnapshot = (): StreamSnapshot => INITIAL_SNAPSHOT;

  subscribe = (listener: SnapshotListener): (() => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };

  unsubscribe = (listener: SnapshotListener): void => {
    this.listeners.delete(listener);
  };

  subscribeEvents(listener: EventListener): () => void {
    this.eventListeners.add(listener);
    return () => this.eventListeners.delete(listener);
  }

  private setSnapshot(patch: Partial<StreamSnapshot>): void {
    this.snapshot = { ...this.snapshot, ...patch };
    if (this.snapshotNotificationTimer !== null) return;
    this.snapshotNotificationTimer = setTimeout(() => {
      this.snapshotNotificationTimer = null;
      const snapshot = this.snapshot;
      for (const listener of this.listeners) listener(snapshot);
    }, 50);
  }

  private dispatch(event: StreamEvent, meta: EventDispatchMeta): void {
    for (const listener of this.eventListeners) listener(event, meta);
  }

  private open(): void {
    if (!this.desiredActive || this.source || this.reconnectTimer) return;
    const generation = ++this.generation;
    try {
      const { source } = createEventSource({
        cursor: this.cursor ?? undefined,
        eventType: this.eventType,
        factory: this.factory,
      });
      this.source = source;
      this.attachHandlers(source, generation);
    } catch {
      this.setSnapshot({ lastError: "Event stream could not be opened in this browser." });
      this.scheduleReconnect();
    }
  }

  private attachHandlers(source: EventSourceLike, generation: number): void {
    const add = (type: string, listener: (event: StreamMessageEvent) => void) => {
      source.addEventListener(type, listener);
      this.boundHandlers.push([type, listener]);
    };

    add("connected", (event) => this.onFrame("connected", event, generation));
    add("financial", (event) => this.onFrame("financial", event, generation));
    add("heartbeat", (event) => this.onFrame("heartbeat", event, generation));
    add("resync", (event) => this.onFrame("resync", event, generation));
    add("error", () => {
      if (generation !== this.generation || !this.desiredActive) return;
      this.setSnapshot({ lastError: "Event stream connection interrupted." });
      if (!this.refreshAuth) {
        this.scheduleReconnect();
        return;
      }
      this.refreshSessionForStream(generation);
    });
  }

  private refreshSessionForStream(generation: number): void {
    if (this.authRefreshInFlight) return;
    this.authRefreshInFlight = true;
    void this.refreshAuth!()
      .catch(() => false)
      .then((valid) => {
        this.authRefreshInFlight = false;
        if (!this.desiredActive || generation !== this.generation) return;
        if (!valid) {
          this.setSnapshot({ state: "ERROR", lastError: "Session expired. Sign in again." });
          this.onUnauthorized?.();
          return;
        }
        this.scheduleReconnect();
      });
  }

  resetIdentity(): void {
    this.stop();
    this.onReset?.();
    this.cursor = null;
    this.eventType = undefined;
    this.refreshAuth = undefined;
    this.onUnauthorized = undefined;
    this.authRefreshInFlight = false;
    this.seenEventIds.clear();
    this.seenSequences.clear();
    this.seenEventSequences.clear();
    this.connectedAt = 0;
    this.setSnapshot({ ...INITIAL_SNAPSHOT });
  }

  private onFrame(frameName: string, message: StreamMessageEvent, generation: number): void {
    if (generation !== this.generation || !this.desiredActive) return;
    const result = parseStreamFrameJson(frameName, message.data, message.lastEventId);
    if (!result.success) {
      this.setSnapshot({ malformedEvents: this.snapshot.malformedEvents + 1 });
      return;
    }
    const event = result.event;
    const receivedAt = Date.now();

    if (event.type === "connected") {
      this.connectedAt = receivedAt;
      const serverTimeMs = Date.parse(event.server_time);
      this.connectedServerTimeMs = Number.isFinite(serverTimeMs) ? serverTimeMs : null;
      if (event.replay_cursor > (this.cursor ?? -1)) this.cursor = event.replay_cursor;
      this.setSnapshot({
        state: "CONNECTED",
        cursor: this.cursor,
        reconnectAttempts: 0,
        retryMs: event.retry_ms,
        lastError: null,
        serverTime: event.server_time,
        dataMode: event.data_mode as StreamDataMode,
      });
      this.dispatch(event, { receivedAt, isReplay: false });
      return;
    }

    if (event.type === "financial") {
      if (
        this.seenEventIds.has(event.event_id) ||
        this.seenSequences.has(event.publication_sequence) ||
        this.seenEventSequences.has(event.event_sequence)
      ) {
        return;
      }
      rememberBounded(this.seenEventIds, event.event_id);
      rememberSequence(this.seenSequences, event.publication_sequence);
      rememberSequence(this.seenEventSequences, event.event_sequence);
      const occurredMs = Date.parse(event.occurred_at);
      const isReplay =
        (this.cursor !== null && event.publication_sequence <= this.cursor && receivedAt - this.connectedAt < 2_000) ||
        (this.connectedServerTimeMs !== null &&
          Number.isFinite(occurredMs) &&
          occurredMs <= this.connectedServerTimeMs);
      const speed = readSimulationSpeed(event.payload);
      this.cursor = Math.max(this.cursor ?? 0, event.publication_sequence);
      this.setSnapshot({
        state: "CONNECTED",
        cursor: this.cursor,
        lastFinancialEventAt: event.occurred_at,
        lastEventSequence: Math.max(this.snapshot.lastEventSequence ?? 0, event.publication_sequence),
        receivedEvents: this.snapshot.receivedEvents + 1,
        simulationSpeed: speed ?? this.snapshot.simulationSpeed,
      });
      this.dispatch(event, { receivedAt, isReplay });
      return;
    }

    if (event.type === "heartbeat") {
      this.setSnapshot({
        state: "CONNECTED",
        lastHeartbeatAt: event.server_time,
        lastEventSequence: Math.max(this.snapshot.lastEventSequence ?? 0, event.last_event_sequence),
        activeConnections: event.active_connections,
        serverTime: event.server_time,
      });
      this.dispatch(event, { receivedAt, isReplay: false });
      return;
    }

    this.cursor = event.cursor ?? this.cursor;
    this.setSnapshot({
      state: "RECONNECTING",
      cursor: this.cursor,
      serverTime: event.server_time,
      lastResyncReason: event.reason,
      lastError: null,
    });
    this.dispatch(event, { receivedAt, isReplay: false });
    this.clearReconnectTimer();
    this.closeSource();
    this.scheduleReconnect(0);
  }

  private scheduleReconnect(delayOverride?: number): void {
    this.clearReconnectTimer();
    this.closeSource();
    if (!this.desiredActive) return;

    const attempts = this.snapshot.reconnectAttempts + 1;
    const base = Math.min(Math.max(this.snapshot.retryMs, 250), MAX_BASE_DELAY_MS);
    const exponential = Math.min(MAX_DELAY_MS, base * 2 ** Math.min(attempts - 1, 6));
    const jitter = Math.floor(Math.random() * Math.max(1, exponential * 0.25));
    const wait = delayOverride ?? exponential + jitter;
    this.setSnapshot({
      state: attempts >= MAX_ATTEMPTS_BEFORE_ERROR ? "ERROR" : "RECONNECTING",
      reconnectAttempts: attempts,
    });
    this.reconnectTimer = setTimeout(() => {
      this.reconnectTimer = null;
      this.open();
    }, wait);
  }

  private clearReconnectTimer(): void {
    if (this.reconnectTimer === null) return;
    clearTimeout(this.reconnectTimer);
    this.reconnectTimer = null;
  }

  private closeSource(): void {
    this.generation += 1;
    if (!this.source) return;
    for (const [type, listener] of this.boundHandlers) {
      this.source.removeEventListener(type, listener);
    }
    this.boundHandlers = [];
    this.source.close();
    this.source = null;
    this.connectedServerTimeMs = null;
  }
}

declare global {
  interface Window {
    __finsightEventStream?: {
      close: () => void;
      reconnect: () => void;
      getState: () => StreamSnapshot;
    };
  }
}

export const eventStreamManager = new EventStreamManager();

if (typeof window !== "undefined") {
  window.__finsightEventStream = {
    close: () => eventStreamManager.stop(),
    reconnect: () => eventStreamManager.forceReconnect(),
    getState: () => eventStreamManager.getSnapshot(),
  };
}

export function streamFinancialEvent(event: StreamEvent): FinancialStreamEvent | null {
  return event.type === "financial" ? event : null;
}
