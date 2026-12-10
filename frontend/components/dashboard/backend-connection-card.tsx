"use client";

import { Database, RefreshCw, Server } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { useBackendStatus } from "@/lib/hooks/use-backend-status";

export function BackendConnectionCard() {
  const { isLoading, isError, errorMessage, health, config, isFetching, refetch } = useBackendStatus();

  return (
    <Card className="p-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold text-foreground">Backend connection</p>
          <p className="mt-1 text-[11px] text-muted-foreground">Live FastAPI health and configuration</p>
        </div>
        {isLoading ? (
          <Badge variant="neutral">Checking</Badge>
        ) : isError ? (
          <Badge variant="danger">Offline</Badge>
        ) : (
          <Badge variant="success">Connected</Badge>
        )}
      </div>

      {isError ? (
        <div className="mt-4 rounded-lg border border-destructive/20 bg-destructive/5 p-3 text-[11px] leading-relaxed text-destructive">
          {errorMessage}
        </div>
      ) : (
        <dl className="mt-4 space-y-2 text-[11px]">
          <div className="flex items-center justify-between gap-3">
            <dt className="flex items-center gap-1.5 text-muted-foreground"><Server className="h-3.5 w-3.5" /> API version</dt>
            <dd className="font-medium text-foreground">{isLoading ? "—" : config?.api_version}</dd>
          </div>
          <div className="flex items-center justify-between gap-3">
            <dt className="flex items-center gap-1.5 text-muted-foreground"><Database className="h-3.5 w-3.5" /> Storage driver</dt>
            <dd className="font-medium text-foreground">{isLoading ? "—" : config?.database_driver}</dd>
          </div>
          <div className="flex items-center justify-between gap-3">
            <dt className="text-muted-foreground">Display timezone</dt>
            <dd className="font-medium text-foreground">{isLoading ? "—" : config?.simulation_timezone}</dd>
          </div>
          <div className="flex items-center justify-between gap-3">
            <dt className="text-muted-foreground">API build</dt>
            <dd className="font-medium text-foreground">{isLoading ? "—" : health?.version}</dd>
          </div>
        </dl>
      )}

      <Button variant="secondary" size="sm" className="mt-4 w-full" onClick={refetch} disabled={isFetching}>
        <RefreshCw className={`h-3.5 w-3.5 ${isFetching ? "animate-spin" : ""}`} />
        Recheck backend
      </Button>
    </Card>
  );
}
