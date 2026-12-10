export const STREAM_CONNECTION_STATES = [
  "CONNECTING",
  "CONNECTED",
  "RECONNECTING",
  "DISCONNECTED",
  "ERROR",
] as const;

export type StreamConnectionState = (typeof STREAM_CONNECTION_STATES)[number];

export type StreamDataMode = "synthetic";

export type EventFamily =
  | "payment"
  | "refund"
  | "settlement"
  | "invoice"
  | "adjustment"
  | "alert"
  | "anomaly"
  | "rule"
  | "detection"
  | "notification"
  | "report"
  | "reconciliation"
  | "guard"
  | "simulation"
  | "assistant"
  | "ai"
  | "knowledge"
  | "rag"
  | "other";

export type ConnectedStreamEvent = {
  type: "connected";
  merchant_id: string;
  replay_cursor: number;
  server_time: string;
  retry_ms: number;
  data_mode: StreamDataMode;
};

export type FinancialStreamEvent = {
  type: "financial";
  publication_sequence: number;
  event_id: string;
  event_sequence: number;
  sequence_number: number;
  event_type: string;
  merchant_id: string;
  entity_id: string;
  occurred_at: string;
  simulation_run_id: string | null;
  schema_version: string;
  payload: Record<string, unknown>;
  data_mode: StreamDataMode;
};

export type HeartbeatStreamEvent = {
  type: "heartbeat";
  server_time: string;
  last_event_sequence: number;
  active_connections: number;
};

export type ResyncStreamEvent = {
  type: "resync";
  reason: string;
  cursor: number | null;
  server_cursor: number;
  server_time: string;
  refetch: boolean;
};

export type StreamEvent = ConnectedStreamEvent | FinancialStreamEvent | HeartbeatStreamEvent | ResyncStreamEvent;

export type LiveActivityItem = {
  id: string;
  eventId: string;
  eventType: string;
  family: EventFamily;
  occurredAt: string;
  receivedAt: number;
  reference: string;
  status: string;
  amountPaise: number | null;
  paymentMethod: string | null;
  simulationRunId: string | null;
  dataMode: StreamDataMode;
  isReplay: boolean;
  href: string;
};

export type StreamSnapshot = {
  state: StreamConnectionState;
  cursor: number | null;
  reconnectAttempts: number;
  retryMs: number;
  lastHeartbeatAt: string | null;
  lastFinancialEventAt: string | null;
  lastEventSequence: number | null;
  activeConnections: number | null;
  simulationSpeed: number | null;
  dataMode: StreamDataMode | null;
  serverTime: string | null;
  lastError: string | null;
  malformedEvents: number;
  receivedEvents: number;
  lastResyncReason: string | null;
};

export type EventDispatchMeta = {
  receivedAt: number;
  isReplay: boolean;
};
