import { Bot } from "lucide-react";
import { AssistantPanel } from "@/components/assistant/assistant-panel";
import { AssistantWorkspace } from "@/components/assistant/assistant-workspace";
import { PageHeader } from "@/components/shared/page-header";
import { DemoNotice } from "@/components/shared/demo-notice";
import { Badge } from "@/components/ui/badge";
import { ASSISTANT_SYNTHETIC_NOTICE } from "@/lib/api/assistant";

export default function AssistantPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Advanced AI assistant"
        title="Persistent Financial Assistant"
        description={ASSISTANT_SYNTHETIC_NOTICE}
        badge={<DemoNotice />}
        actions={<Badge variant="ai"><Bot className="h-3 w-3" /> Gemini demonstrations</Badge>}
      />
      <AssistantWorkspace />
      <section className="space-y-3" data-testid="legacy-assistant-playground">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold text-foreground">Financial Q&A</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              The original Gemini playground remains available for contextual evidence review.
            </p>
          </div>
          <Badge variant="neutral">Phase 19 controls</Badge>
        </div>
        <AssistantPanel fullPage />
      </section>
    </div>
  );
}
