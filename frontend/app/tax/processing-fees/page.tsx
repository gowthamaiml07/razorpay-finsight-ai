import { Suspense } from "react";
import { LoadingState } from "@/components/shared/loading-state";
import { TaxComplianceWorkspace } from "@/components/tax/tax-compliance-workspace";

export default function TaxProcessingFeesPage() {
  return (
    <Suspense fallback={<LoadingState cards={6} />}>
      <TaxComplianceWorkspace />
    </Suspense>
  );
}
