"use client";

import { ShieldAlert } from "lucide-react";
import { useParams } from "next/navigation";
import { GuardDetail } from "@/components/guard/guard-detail";
import { DemoNotice } from "@/components/shared/demo-notice";
import { PageHeader } from "@/components/shared/page-header";
import { Badge } from "@/components/ui/badge";
import { GUARD_SYNTHETIC_NOTICE } from "@/lib/api/guard";

function decodeParam(value: string | string[] | undefined): string {
  const raw = Array.isArray(value) ? value[0] : value ?? "";
  try {
    return decodeURIComponent(raw);
  } catch {
    return raw;
  }
}

export default function GuardValidationPage() {
  const params = useParams<{ validationId: string }>();
  const validationId = decodeParam(params?.validationId);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Validation detail"
        title="Guard Investigation"
        description={GUARD_SYNTHETIC_NOTICE}
        badge={<DemoNotice />}
        actions={<Badge variant="ai"><ShieldAlert className="h-3 w-3" /> Claim review</Badge>}
      />
      <GuardDetail validationId={validationId} />
    </div>
  );
}
