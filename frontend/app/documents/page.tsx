"use client";

import { Suspense, useCallback, useMemo } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { FileSearch } from "lucide-react";
import { DocumentWorkspace } from "@/components/documents/document-workspace";
import { DocumentNotice } from "@/components/documents/document-shared";
import { LoadingState } from "@/components/shared/loading-state";
import { PageHeader } from "@/components/shared/page-header";
import { Badge } from "@/components/ui/badge";
import { documentSearchParams, parseDocumentUrlState, type DocumentUrlState } from "@/lib/data/documents";

function DocumentsFallback() {
  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Document intelligence"
        title="Documents"
        description="Loading authoritative document processing data from PostgreSQL."
        badge={<Badge variant="primary"><FileSearch className="h-3 w-3" /> Phase 18</Badge>}
      />
      <DocumentNotice />
      <LoadingState cards={4} />
    </div>
  );
}

function DocumentsRoute() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const state = useMemo(() => parseDocumentUrlState(new URLSearchParams(searchParams.toString())), [searchParams]);
  const updateState = useCallback((patch: Partial<DocumentUrlState>) => {
    const next = { ...state, ...patch };
    const query = documentSearchParams(next).toString();
    router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
  }, [pathname, router, state]);
  return <DocumentWorkspace state={state} onStateChange={updateState} />;
}

export default function DocumentsPage() {
  return (
    <Suspense fallback={<DocumentsFallback />}>
      <DocumentsRoute />
    </Suspense>
  );
}
