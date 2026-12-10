"use client";

import { Suspense, useCallback, useMemo } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { GitCompare } from "lucide-react";
import { ReconciliationNotice } from "@/components/reconciliation/reconciliation-shared";
import { ReconciliationWorkspace } from "@/components/reconciliation/reconciliation-workspace";
import { LoadingState } from "@/components/shared/loading-state";
import { PageHeader } from "@/components/shared/page-header";
import { Badge } from "@/components/ui/badge";
import {
  parseReconciliationUrlState,
  reconciliationSearchParams,
  type ReconciliationUrlState,
} from "@/lib/data/reconciliation";

function ReconciliationFallback() {
  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Financial intelligence"
        title="Reconciliation"
        description="Loading authoritative reconciliation summaries, discrepancies and evidence from PostgreSQL."
        badge={<Badge variant="primary"><GitCompare className="h-3 w-3" /> Phase 17</Badge>}
      />
      <ReconciliationNotice />
      <LoadingState cards={4} />
    </div>
  );
}

function ReconciliationRoute() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const state = useMemo(
    () => parseReconciliationUrlState(new URLSearchParams(searchParams.toString())),
    [searchParams],
  );

  const updateState = useCallback(
    (patch: Partial<ReconciliationUrlState>) => {
      const next = { ...state, ...patch };
      const query = reconciliationSearchParams(next).toString();
      router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
    },
    [pathname, router, state],
  );

  return <ReconciliationWorkspace state={state} onStateChange={updateState} />;
}

export default function ReconciliationPage() {
  return (
    <Suspense fallback={<ReconciliationFallback />}>
      <ReconciliationRoute />
    </Suspense>
  );
}
