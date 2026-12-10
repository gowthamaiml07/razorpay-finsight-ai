"use client";

import { Suspense } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { ArrowUpRight, ShieldAlert } from "lucide-react";
import { useAuth } from "@/components/auth/auth-provider";
import { useConnectionStatus } from "@/components/events/event-stream-provider";
import { GuardNotice } from "@/components/guard/guard-primitives";
import { GuardPanels } from "@/components/guard/guard-panels";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  GUARD_VIEW_IDS,
  guardHref,
  parseGuardUrlState,
  type GuardViewId,
} from "@/lib/guard/view-state";

const VIEW_LABELS: Record<GuardViewId, string> = {
  overview: "Overview",
  validations: "Validations",
  claims: "Claims",
  citations: "Citations",
  conflicts: "Conflicts",
  evaluation: "Evaluation",
  policies: "Policies",
  diagnostics: "Diagnostics",
};

function GuardWorkspaceContent() {
  const router = useRouter();
  const params = useSearchParams();
  const { can } = useAuth();
  const connection = useConnectionStatus();
  const state = parseGuardUrlState(new URLSearchParams(params.toString()));
  const canRead = can("guard:read");
  const canValidate = can("guard:validate");
  const canEvaluate = can("guard:evaluate");
  const canDiagnostics = can("guard:diagnostics");
  const canManage = can("guard:manage");

  function navigate(view: GuardViewId) {
    router.push(guardHref(state, { view }), { scroll: false });
  }

  return (
    <div className="space-y-4" data-testid="phase22-guard-workspace">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <Tabs
          data-testid="phase22-guard-view-tabs"
          value={state.view}
          onValueChange={(value) => navigate(value as GuardViewId)}
        >
          <TabsList className="flex h-auto w-full flex-wrap gap-1 overflow-x-auto">
            {GUARD_VIEW_IDS.map((view) => (
              <TabsTrigger
                key={view}
                value={view}
                className="flex-1 whitespace-nowrap"
                disabled={!canRead || (view === "diagnostics" && !canDiagnostics)}
              >
                {VIEW_LABELS[view]}
              </TabsTrigger>
            ))}
          </TabsList>
        </Tabs>
        <div className="flex flex-wrap items-center gap-2">
          <Badge
            variant={connection.state === "CONNECTED" ? "success" : "warning"}
            data-testid="phase22-guard-sse-status"
          >
            SSE {connection.state}
          </Badge>
          <Badge variant="ai"><ShieldAlert className="h-3 w-3" /> Guard v1</Badge>
          <Button variant="secondary" size="sm" onClick={() => router.push("/assistant?view=conversation")}>
            Open assistant <ArrowUpRight className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>
      <GuardNotice variant="full" testId="phase22-guard-workspace-notice" />
      {!canRead ? (
        <Card className="p-6">
          <p className="text-sm font-semibold text-foreground">Hallucination Guard access is restricted</p>
          <p className="mt-2 text-[12px] leading-relaxed text-muted-foreground">
            Your role does not include <code>guard:read</code>. No validation, claim, citation, policy or diagnostic record is shown.
          </p>
        </Card>
      ) : (
        <GuardPanels
          state={state}
          onStateChange={(patch) => router.push(guardHref(state, patch), { scroll: false })}
          canDiagnostics={canDiagnostics}
          canEvaluate={canEvaluate}
          canManage={canManage}
          canValidate={canValidate}
        />
      )}
    </div>
  );
}

export function GuardWorkspace() {
  return (
    <Suspense fallback={<Card className="p-4 text-[11px] text-muted-foreground">Loading hallucination guard…</Card>}>
      <GuardWorkspaceContent />
    </Suspense>
  );
}
