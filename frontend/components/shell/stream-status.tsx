"use client";

import { CircleAlert, CircleCheck, LoaderCircle, RadioTower, RotateCw } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useConnectionStatus } from "@/components/events/event-stream-provider";
import { useBackendStatus } from "@/lib/hooks/use-backend-status";
import { formatDateTimeIST } from "@/lib/format";
import { cn } from "@/lib/utils";

type Tone = "success" | "warning" | "danger" | "neutral";

const STATE_LABELS = {
  CONNECTED: "Live Stream Connected",
  RECONNECTING: "Reconnecting",
  DISCONNECTED: "Connection Lost",
  ERROR: "Connection Lost",
  CONNECTING: "Connecting",
} as const;

function DetailRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-start justify-between gap-3 px-2.5 py-1.5 text-[11px]">
      <span className="text-muted-foreground">{label}</span>
      <span className="text-right font-medium text-foreground">{value}</span>
    </div>
  );
}

export function StreamStatus() {
  const connection = useConnectionStatus();
  const { simulation } = useBackendStatus();
  const label = STATE_LABELS[connection.state];
  const tone: Tone =
    connection.state === "CONNECTED"
      ? "success"
      : connection.state === "RECONNECTING"
        ? "warning"
        : connection.state === "ERROR"
          ? "danger"
          : "neutral";
  const Icon =
    connection.state === "CONNECTED"
      ? CircleCheck
      : connection.state === "RECONNECTING"
        ? RotateCw
        : connection.state === "ERROR"
          ? CircleAlert
          : connection.state === "CONNECTING"
            ? LoaderCircle
            : RadioTower;

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          size="sm"
          className="hidden gap-1.5 px-2 text-xs lg:inline-flex"
          aria-label={`Stream status: ${label}`}
        >
          <span
            className={cn(
              "h-1.5 w-1.5 rounded-full",
              tone === "success" && "bg-success",
              tone === "warning" && "bg-warning",
              tone === "danger" && "bg-destructive",
              tone === "neutral" && "bg-muted-foreground/60",
            )}
          />
          <span className="text-muted-foreground">{label}</span>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-72">
        <DropdownMenuLabel className="flex items-center justify-between gap-2 px-2.5 py-2">
          <span className="flex items-center gap-2 text-xs font-semibold text-foreground">
            <Icon className={cn("h-3.5 w-3.5", connection.state === "RECONNECTING" && "animate-spin")} />
            {label}
          </span>
          <Badge variant={tone}>{connection.dataMode ?? "synthetic"}</Badge>
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DetailRow
          label="Last heartbeat"
          value={connection.lastHeartbeatAt ? formatDateTimeIST(connection.lastHeartbeatAt, true) : "—"}
        />
        <DetailRow
          label="Last financial event"
          value={connection.lastFinancialEventAt ? formatDateTimeIST(connection.lastFinancialEventAt, true) : "—"}
        />
        <DetailRow label="Reconnection attempts" value={String(connection.reconnectAttempts)} />
        <DetailRow label="Simulation speed" value={`${connection.simulationSpeed ?? simulation?.speed ?? "—"}x`} />
        <DetailRow label="Data mode" value={connection.dataMode ?? "synthetic"} />
        {connection.lastError ? (
          <>
            <DropdownMenuSeparator />
            <p className="px-2.5 py-2 text-[11px] leading-relaxed text-destructive">{connection.lastError}</p>
          </>
        ) : null}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
