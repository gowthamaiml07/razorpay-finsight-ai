"use client";

import { Suspense, useCallback, useMemo } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { FileBarChart } from "lucide-react";
import { DEFAULT_REPORT_NOTICE } from "@/components/reports/report-primitives";
import { ReportWorkspace } from "@/components/reports/report-workspace";
import { DemoNotice } from "@/components/shared/demo-notice";
import { LoadingState } from "@/components/shared/loading-state";
import { PageHeader } from "@/components/shared/page-header";
import { Badge } from "@/components/ui/badge";
import { parseReportUrlState, reportSearchParams, type ReportUrlState } from "@/lib/data/reports";

function ReportsFallback() {
  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Financial intelligence"
        title="Reports & exports"
        description="Loading authoritative report templates and generated report history from PostgreSQL."
        badge={<DemoNotice />}
      />
      <p className="notice-rail px-3 py-2">{DEFAULT_REPORT_NOTICE}</p>
      <LoadingState cards={4} />
    </div>
  );
}

function ReportsWorkspace() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const state = useMemo(() => parseReportUrlState(new URLSearchParams(searchParams.toString())), [searchParams]);

  const updateState = useCallback(
    (patch: Partial<ReportUrlState>) => {
      const next = { ...state, ...patch };
      const query = reportSearchParams(next).toString();
      router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
    },
    [pathname, router, state],
  );

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Financial intelligence"
        title="Reports & exports"
        description="Build deterministic financial reports from authoritative PostgreSQL records, preview evidence-backed calculations, and generate CSV, XLSX or PDF exports."
        badge={
          <>
            <DemoNotice />
            <Badge variant="primary">
              <FileBarChart className="h-3 w-3" />
              Phase 13
            </Badge>
          </>
        }
      />
      <p className="notice-rail px-3 py-2">{DEFAULT_REPORT_NOTICE}</p>
      <ReportWorkspace state={state} onStateChange={updateState} />
    </div>
  );
}

export default function ReportsPage() {
  return (
    <Suspense fallback={<ReportsFallback />}>
      <ReportsWorkspace />
    </Suspense>
  );
}
