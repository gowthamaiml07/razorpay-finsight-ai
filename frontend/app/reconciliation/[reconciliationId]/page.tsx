"use client";

import { useParams } from "next/navigation";
import { ReconciliationDetail } from "@/components/reconciliation/reconciliation-detail";

function decodeParam(value: string | string[] | undefined): string {
  const raw = Array.isArray(value) ? value[0] : value ?? "";
  try {
    return decodeURIComponent(raw);
  } catch {
    return raw;
  }
}

export default function ReconciliationResultPage() {
  const params = useParams<{ reconciliationId: string }>();
  return <ReconciliationDetail resultId={decodeParam(params?.reconciliationId)} />;
}
