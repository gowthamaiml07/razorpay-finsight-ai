import { BookOpenCheck } from "lucide-react";
import { PageHeader } from "@/components/shared/page-header";
import { DemoNotice } from "@/components/shared/demo-notice";
import { KnowledgeWorkspace } from "@/components/knowledge/knowledge-workspace";
import { Badge } from "@/components/ui/badge";

export default function KnowledgePage() {
  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Advanced RAG"
        title="Knowledge & Evidence"
        description="Index authoritative financial records, retrieve cited evidence and review Gemini explanations without mutating source data."
        badge={<DemoNotice />}
        actions={<Badge variant="ai"><BookOpenCheck className="h-3 w-3" /> Phase 20 retrieval</Badge>}
      />
      <KnowledgeWorkspace />
    </div>
  );
}
