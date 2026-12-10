"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { ArrowUpRight, Pause, Play, Radio } from "lucide-react";
import { useLiveActivity } from "@/components/events/event-stream-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { LiveActivityItem } from "@/lib/events/event-types";
import { formatDateTimeIST, formatPaise } from "@/lib/format";
import { cn } from "@/lib/utils";

const MAX_RENDERED_ITEMS = 20;

const FILTERS = [
  { value: "all", label: "All" },
  { value: "payments", label: "Payments" },
  { value: "refunds", label: "Refunds" },
  { value: "settlements", label: "Settlements" },
  { value: "alerts", label: "Alerts" },
  { value: "risk", label: "Risk" },
] as const;

type ActivityFilter = (typeof FILTERS)[number]["value"];

function matchesFilter(item: LiveActivityItem, filter: ActivityFilter): boolean {
  if (filter === "all") return true;
  if (filter === "payments") return item.family === "payment";
  if (filter === "refunds") return item.family === "refund";
  if (filter === "settlements") return item.family === "settlement" || item.family === "adjustment";
  if (filter === "alerts") return item.family === "alert";
  return item.family === "anomaly";
}

export function LiveActivityFeed() {
  const activity = useLiveActivity();
  const [filter, setFilter] = useState<ActivityFilter>("all");
  const [paused, setPaused] = useState(false);
  const [frozen, setFrozen] = useState<LiveActivityItem[]>([]);
  const source = paused ? frozen : activity;

  const items = useMemo(() => {
    const seen = new Set<string>();
    return source
      .filter((item) => {
        if (seen.has(item.id)) return false;
        seen.add(item.id);
        return matchesFilter(item, filter);
      })
      .slice(0, MAX_RENDERED_ITEMS);
  }, [source, filter]);

  return (
    <Card className="min-w-0">
      <CardHeader className="gap-3">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <CardTitle className="flex items-center gap-2">
              Live activity
              <Radio className="h-3.5 w-3.5 text-primary" />
            </CardTitle>
            <CardDescription className="mt-1">
              Latest committed simulation events. Amounts shown for display only.
            </CardDescription>
          </div>
          <Badge variant="ai">Synthetic simulation</Badge>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1" role="group" aria-label="Filter live activity">
            {FILTERS.map((option) => (
              <button
                key={option.value}
                type="button"
                aria-pressed={filter === option.value}
                onClick={() => setFilter(option.value)}
                className={cn(
                  "rounded-control border px-2 py-1 text-[11px] font-medium transition-colors",
                  filter === option.value
                    ? "border-primary/25 bg-primary-soft text-primary"
                    : "border-border bg-card text-muted-foreground hover:bg-muted/50",
                )}
              >
                {option.label}
              </button>
            ))}
          </div>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            aria-pressed={paused}
            aria-label={paused ? "Resume live activity display" : "Pause live activity display"}
            onClick={() => {
              if (paused) {
                setPaused(false);
                setFrozen([]);
              } else {
                setFrozen(activity);
                setPaused(true);
              }
            }}
          >
            {paused ? <Play className="h-3.5 w-3.5" /> : <Pause className="h-3.5 w-3.5" />}
            {paused ? "Resume" : "Pause"}
          </Button>
        </div>
        {paused ? (
          <p className="text-[10px] font-medium text-muted-foreground">
            Display paused. The event stream and authoritative totals keep updating.
          </p>
        ) : null}
      </CardHeader>
      <CardContent className="p-0">
        {items.length === 0 ? (
          <p className="px-4 py-6 text-center text-xs text-muted-foreground">
            {paused
              ? "No matching events in the paused snapshot."
              : "No matching committed events yet. Waiting for the synthetic simulation stream."}
          </p>
        ) : (
          <ul className="divide-y divide-border" data-testid="live-activity-list">
            {items.map((item, index) => (
              <li key={item.id} data-event-id={item.id} className="flex min-w-0 items-start gap-3 px-4 py-2.5">
                <span
                  className={`mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-primary ${index === 0 && !paused ? "motion-safe:animate-pulse" : ""}`}
                />
                <div className="min-w-0 flex-1">
                  <div className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1">
                    <span className="truncate text-xs font-medium text-foreground">{item.eventType}</span>
                    <span className="truncate text-[11px] text-muted-foreground">{item.reference}</span>
                    {item.amountPaise !== null ? (
                      <span className="financial-number text-[11px] font-semibold text-foreground">
                        {formatPaise(item.amountPaise, { showPaise: true })}
                      </span>
                    ) : null}
                    {item.paymentMethod ? (
                      <span className="text-[11px] text-muted-foreground">{item.paymentMethod}</span>
                    ) : null}
                  </div>
                  <div className="mt-0.5 flex flex-wrap items-center gap-x-2 text-[10px] text-muted-foreground">
                    <span>{formatDateTimeIST(item.occurredAt, true)} IST</span>
                    <span aria-hidden="true">·</span>
                    <span>{item.status}</span>
                    <span aria-hidden="true">·</span>
                    <span>Synthetic simulation</span>
                  </div>
                </div>
                <Link
                  href={item.href}
                  className="mt-0.5 inline-flex shrink-0 items-center gap-1 text-[11px] font-medium text-primary hover:underline"
                >
                  View All
                  <ArrowUpRight className="h-3 w-3" />
                </Link>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
