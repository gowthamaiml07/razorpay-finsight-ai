import { eventStreamUrl } from "@/lib/api/client";

export type StreamMessageEvent = {
  data?: unknown;
  lastEventId?: string;
};

export type EventSourceLike = {
  addEventListener: (type: string, listener: (event: StreamMessageEvent) => void) => void;
  removeEventListener: (type: string, listener: (event: StreamMessageEvent) => void) => void;
  close: () => void;
  readyState?: number;
};

export type EventSourceFactory = (url: string) => EventSourceLike;

export function defaultEventSourceFactory(url: string): EventSourceLike {
  if (typeof EventSource === "undefined") {
    throw new Error("Browser EventSource is unavailable.");
  }
  return new EventSource(url, { withCredentials: true }) as EventSourceLike;
}

export type EventSourceOptions = {
  cursor?: number;
  eventType?: string;
  factory?: EventSourceFactory;
};

export function createEventSource(options: EventSourceOptions = {}): { source: EventSourceLike; url: string } {
  const url = eventStreamUrl({ cursor: options.cursor, eventType: options.eventType });
  const factory = options.factory ?? defaultEventSourceFactory;
  return { source: factory(url), url };
}
