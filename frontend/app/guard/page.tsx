import { ShieldAlert } from "lucide-react";
import { DemoNotice } from "@/components/shared/demo-notice";
import { PageHeader } from "@/components/shared/page-header";
import { GuardWorkspace } from "@/components/guard/guard-workspace";
import { Badge } from "@/components/ui/badge";
import { GUARD_SYNTHETIC_NOTICE } from "@/lib/api/guard";

export default function GuardPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Evidence integrity"
        title="Hallucination Guard"
        description={GUARD_SYNTHETIC_NOTICE}
        badge={<DemoNotice />}
        actions={<Badge variant="ai"><ShieldAlert className="h-3 w-3" /> Phase 22 guard</Badge>}
      />
      <GuardWorkspace />
    </div>
  );
}
