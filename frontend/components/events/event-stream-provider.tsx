"use client";

import { createContext, useContext, useEffect, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { useAuth } from "@/components/auth/auth-provider";
import { setFallbackPolling } from "@/lib/api/queries";
import { eventStreamManager } from "@/lib/events/event-manager";
import { shouldCreateToast, toastForEvent, toLiveActivityItem } from "@/lib/events/event-handlers";
import { handleStreamEvent } from "@/lib/events/query-invalidation";
import type { LiveActivityItem, StreamSnapshot } from "@/lib/events/event-types";

export const MAX_LIVE_ACTIVITY_ITEMS = 80;

type EventStreamContextValue = {
  snapshot: StreamSnapshot;
  activity: LiveActivityItem[];
  isFallbackPolling: boolean;
};

const EventStreamContext = createContext<EventStreamContextValue | null>(null);

export function EventStreamProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const { refreshSession, clearLocalSession } = useAuth();
  const [activity, setActivity] = useState<LiveActivityItem[]>([]);
  const pendingActivity = useRef<LiveActivityItem[]>([]);
  const activityFlushTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const snapshot = useSyncExternalStore(
    eventStreamManager.subscribe,
    eventStreamManager.getSnapshot,
    eventStreamManager.getServerSnapshot,
  );
  const isFallbackPolling = snapshot.state !== "CONNECTED";

  useEffect(() => {
    eventStreamManager.start({
      refreshAuth: refreshSession,
      onUnauthorized: clearLocalSession,
      onReset: () => {
        setActivity([]);
        pendingActivity.current = [];
      },
    });
    return () => {
      eventStreamManager.stop();
      setFallbackPolling(false);
    };
  }, [refreshSession, clearLocalSession]);

  useEffect(() => {
    setFallbackPolling(isFallbackPolling);
    return () => setFallbackPolling(false);
  }, [isFallbackPolling]);

  useEffect(() => {
    const flushActivity = () => {
      activityFlushTimer.current = null;
      const pending = pendingActivity.current;
      pendingActivity.current = [];
      if (pending.length === 0) return;
      setActivity((current) => {
        const seen = new Set<string>();
        const merged: LiveActivityItem[] = [];
        for (const item of [...pending, ...current]) {
          if (seen.has(item.id)) continue;
          seen.add(item.id);
          merged.push(item);
        }
        return merged.slice(0, MAX_LIVE_ACTIVITY_ITEMS);
      });
    };

    const unsubscribe = eventStreamManager.subscribeEvents((event, meta) => {
      handleStreamEvent(queryClient, event);
      if (event.type !== "financial") return;
      const item = toLiveActivityItem(event, meta);
      if (item) {
        pendingActivity.current.unshift(item);
        if (activityFlushTimer.current === null) {
          activityFlushTimer.current = setTimeout(flushActivity, 50);
        }
      }
      if (shouldCreateToast(event, meta)) {
        const message = toastForEvent(event);
        if (message) {
          toast(message.title, {
            id: event.event_id,
            description: message.description,
          });
        }
      }
    });

    return () => {
      unsubscribe();
      if (activityFlushTimer.current !== null) {
        clearTimeout(activityFlushTimer.current);
        activityFlushTimer.current = null;
      }
      pendingActivity.current = [];
    };
  }, [queryClient]);

  return (
    <EventStreamContext.Provider value={{ snapshot, activity, isFallbackPolling }}>
      {children}
    </EventStreamContext.Provider>
  );
}

export function useEventStream(): EventStreamContextValue {
  const context = useContext(EventStreamContext);
  if (!context) throw new Error("useEventStream must be used inside EventStreamProvider.");
  return context;
}

export function useConnectionStatus(): StreamSnapshot {
  return useEventStream().snapshot;
}

export function useLiveActivity(): LiveActivityItem[] {
  return useEventStream().activity;
}

export function useFallbackPolling(): boolean {
  return useEventStream().isFallbackPolling;
}
