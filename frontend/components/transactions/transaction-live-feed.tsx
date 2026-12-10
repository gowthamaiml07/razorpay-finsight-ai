"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { ArrowUpRight, Pause, Play, Radio } from "lucide-react";
import { useConnectionStatus, useLiveActivity } from "@/components/events/event-stream-provider";
import { EmptyState } from "@/components/shared/empty-state";
import { StatusBadge } from "@/components/shared/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { NativeSelect } from "@/components/ui/native-select";
import { eventStreamManager } from "@/lib/events/event-manager";
import { getEventFamily } from "@/lib/events/event-handlers";
import type { LiveActivityItem } from "@/lib/events/event-types";
import { formatDateTimeIST, formatPaise } from "@/lib/format";
import { cn } from "@/lib/utils";

const FEED_LIMIT = 24;

type Category = "all" | "captured" | "pending" | "failed" | "refunded";

const CATEGORY_OPTIONS: { value: Category; label: string }[] = [
  { value: "all", label: "All payment events" },
  { value: "captured", label: "Captured" },
  { value: "pending", label: "Pending" },
  { value: "failed", label: "Failed" },
  { value: "refunded", label: "Refunded" },
];

function categoryOf(item: LiveActivityItem): Category {
  const value = `${item.eventType} ${item.status}`.toLowerCase();
  if (value.includes("refund")) return "refunded";
  if (value.includes("fail")) return "failed";
  if (value.includes("captur")) return "captured";
  return "pending";
}

function looksLikePaymentId(value: string | null | undefined): value is string {
  return Boolean(value && /(^|[_-])pay[_-]/i.test(value.trim()));
}

export function TransactionLiveFeed() {
  const activity = useLiveActivity();
  const connection = useConnectionStatus();
  const [paused, setPaused] = useState(false);
  const [unseen, setUnseen] = useState(0);
  const [category, setCategory] = useState<Category>("all");
  const [method, setMethod] = useState("all");
  const seenIds = useRef<Set<string> | null>(null);

  useEffect(
    () =>
      eventStreamManager.subscribeEvents((event, meta) => {
        if (event.type !== "financial") return;
        const family = getEventFamily(event.event_type);
        if (family !== "payment" && family !== "refund") return;
        const id = `${event.event_id}:${event.publication_sequence}`;
        if (meta.isReplay || seenIds.current === null || seenIds.current.has(id)) return;
        seenIds.current.add(id);
        if (paused) setUnseen((current) => current + 1);
      }),
    [paused],
  );

  useEffect(() => {
    const ids = new Set(activity.map((item) => item.id));
    if (seenIds.current === null) seenIds.current = ids;
    else {
      for (const id of ids) seenIds.current.add(id);
    }
  }, [activity]);

  const items = useMemo(
    () =>
      activity.filter(
        (item) =>
          (getEventFamily(item.eventType) === "payment" || getEventFamily(item.eventType) === "refund") &&
          (category === "all" || categoryOf(item) === category) &&
          (method === "all" || item.paymentMethod === method),
      ),
    [activity, category, method],
  );

  const methods = useMemo(
    () => Array.from(new Set(activity.map((item) => item.paymentMethod).filter((value): value is string => Boolean(value)))).sort(),
    [activity],
  );

  const resume = () => {
    setPaused(false);
    setUnseen(0);
  };

  return (
    <section className="min-w-0" data-testid="live-payment-feed" aria-label="Live payment feed">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <Radio className="h-4 w-4 text-primary" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-foreground">Live payment feed</h2>
          <Badge variant={connection.state === "CONNECTED" ? "success" : "warning"}>
            Stream {connection.state.toLowerCase()}
          </Badge>
          {paused ? <Badge variant="neutral">Display paused</Badge> : null}
          {unseen > 0 ? <Badge variant="primary">{unseen} new</Badge> : null}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <NativeSelect
            aria-label="Filter live feed by category"
            value={category}
            onChange={(event) => setCategory(event.target.value as Category)}
            className="h-8 text-xs"
          >
            {CATEGORY_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </NativeSelect>
          <NativeSelect
            aria-label="Filter live feed by payment method"
            value={method}
            onChange={(event) => setMethod(event.target.value)}
            className="h-8 text-xs"
          >
            <option value="all">All methods</option>
            {methods.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </NativeSelect>
          <Button
            type="button"
            size="sm"
            variant="secondary"
            onClick={() => (paused ? resume() : setPaused(true))}
            aria-label={paused ? "Resume live feed display" : "Pause live feed display"}
          >
            {paused ? <Play className="h-3.5 w-3.5" /> : <Pause className="h-3.5 w-3.5" />}
            {paused ? "Resume display" : "Pause display"}
          </Button>
        </div>
      </div>

      {paused && unseen > 0 ? (
        <div className="mb-2 flex items-center justify-between gap-2 rounded-lg border border-primary/20 bg-primary-soft px-3 py-2">
          <span className="text-[11px] font-medium text-primary">{unseen} new payment event(s) buffered</span>
          <Button type="button" size="sm" variant="outline" onClick={resume}>
            Show latest
          </Button>
        </div>
      ) : null}

      {items.length === 0 ? (
        <EmptyState
          title="No live payment events"
          description="Events appear here after PostgreSQL commits and the stream delivers them. Replayed events are deduplicated by event ID and publication sequence."
        />
      ) : (
        <ul className="divide-y divide-border rounded-card border border-border bg-card">
          {items.slice(0, FEED_LIMIT).map((item) => {
            const paymentId = looksLikePaymentId(item.reference) ? item.reference : null;
            const content = (
              <span className="flex min-w-0 flex-1 flex-wrap items-center gap-2">
                <span className="financial-number min-w-0 truncate text-xs font-medium text-foreground">
                  {item.reference}
                </span>
                <StatusBadge status={item.status} />
                {item.paymentMethod ? <Badge variant="neutral">{item.paymentMethod}</Badge> : null}
                {item.amountPaise !== null ? (
                  <span className="financial-number text-xs text-foreground">{formatPaise(item.amountPaise)}</span>
                ) : null}
                {item.isReplay ? <Badge variant="ai">Replayed</Badge> : null}
                <span className="text-[10px] text-muted-foreground">{formatDateTimeIST(item.occurredAt)} IST</span>
              </span>
            );
            return (
              <li key={item.id} className="flex min-w-0 items-center gap-2 px-3 py-2.5">
                {paymentId ? (
                  <Link
                    href={`/transactions/${encodeURIComponent(paymentId)}`}
                    className={cn("flex min-w-0 flex-1 items-center gap-1 hover:text-primary")}
                    aria-label={`Open payment ${paymentId}`}
                  >
                    {content}
                    <ArrowUpRight className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
                  </Link>
                ) : (
                  content
                )}
              </li>
            );
          })}
        </ul>
      )}
      <p className="mt-2 text-[10px] text-muted-foreground">
        Feed display pause does not pause the simulator. Stream state is shown independently from simulation status.
      </p>
    </section>
  );
}
