"use client";

import { Suspense, useCallback, useMemo } from "react";
import { useSearchParams } from "next/navigation";
import { AlertsWorkspace } from "@/components/alerts/alerts-workspace";
import { DemoNotice } from "@/components/shared/demo-notice";
import { LoadingState } from "@/components/shared/loading-state";
import { PageHeader } from "@/components/shared/page-header";
import { Badge } from "@/components/ui/badge";
import { parseAlertUrlState, alertSearchParams, type AlertUrlState } from "@/lib/data/alerts";

function AlertsFallback() {
  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Financial intelligence"
        title="Alerts and Anomaly Intelligence"
        description="Loading authoritative alerts, anomaly detections and rule configuration from PostgreSQL."
        badge={<DemoNotice />}
      />
      <LoadingState cards={4} />
    </div>
  );
}

function AlertsRouteWorkspace() {
  const searchParams = useSearchParams();
  const state = useMemo(() => parseAlertUrlState(new URLSearchParams(searchParams.toString())), [searchParams]);

  const updateState = useCallback((patch: Partial<AlertUrlState>) => {
    const current = parseAlertUrlState(new URLSearchParams(window.location.search));
    const query = alertSearchParams({ ...current, ...patch }).toString();
    const url = query ? `${window.location.pathname}?${query}` : window.location.pathname;
    window.history.replaceState(null, "", url);
  }, []);

  return (
    <div className="space-y-6">
      <Badge className="sr-only" variant="neutral">Alerts and anomaly intelligence</Badge>
      <AlertsWorkspace state={state} onStateChange={updateState} />
    </div>
  );
}

export default function AlertsPage() {
  return (
    <Suspense fallback={<AlertsFallback />}>
      <AlertsRouteWorkspace />
    </Suspense>
  );
}
