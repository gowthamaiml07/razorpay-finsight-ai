"use client";

import { CircleCheck, CircleAlert, LoaderCircle, RefreshCw } from "lucide-react";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { useBackendStatus } from "@/lib/hooks/use-backend-status";
import { cn } from "@/lib/utils";

export function BackendStatus({ showLabel = true }: { showLabel?: boolean }) {
  const { isLoading, isError, isFetching, errorMessage, health, database, refetch } = useBackendStatus();

  const state = isLoading ? "loading" : isError ? "error" : "connected";
  const label = state === "loading" ? "Connecting" : state === "error" ? "Backend offline" : "Backend connected";
  const Icon = state === "loading" ? LoaderCircle : state === "error" ? CircleAlert : CircleCheck;

  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <button
          type="button"
          onClick={refetch}
          disabled={isFetching}
          aria-label={`Backend status: ${label}. Click to retry.`}
          className={cn(
            "inline-flex h-8 items-center gap-1.5 rounded-control border px-2 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/30",
            state === "connected" && "border-success/20 bg-success/10 text-success",
            state === "error" && "border-destructive/20 bg-destructive/10 text-destructive",
            state === "loading" && "border-border bg-muted/40 text-muted-foreground",
          )}
        >
          <Icon className={cn("h-3.5 w-3.5", isFetching && "animate-spin")} />
          {showLabel ? <span className="hidden sm:inline">{label}</span> : null}
          {state === "error" ? <RefreshCw className="h-3 w-3" /> : null}
        </button>
      </TooltipTrigger>
      <TooltipContent>
        {state === "error"
          ? errorMessage
          : health && database
            ? `API ${health.version} · ${database.ready ? "PostgreSQL ready" : "Database unavailable"} · ${database.latency_ms}ms`
            : "Checking API and PostgreSQL health..."}
      </TooltipContent>
    </Tooltip>
  );
}
