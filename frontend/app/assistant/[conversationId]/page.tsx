"use client";

import { Bot } from "lucide-react";
import { useParams } from "next/navigation";
import { AssistantWorkspace } from "@/components/assistant/assistant-workspace";
import { PageHeader } from "@/components/shared/page-header";
import { DemoNotice } from "@/components/shared/demo-notice";
import { Badge } from "@/components/ui/badge";
import { ASSISTANT_SYNTHETIC_NOTICE } from "@/lib/api/assistant";

function decodeParam(value: string | string[] | undefined): string {
  const raw = Array.isArray(value) ? value[0] : value ?? "";
  try {
    return decodeURIComponent(raw);
  } catch {
    return raw;
  }
}

export default function AssistantConversationPage() {
  const params = useParams<{ conversationId: string }>();
  const conversationId = decodeParam(params?.conversationId);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Saved conversation"
        title="Assistant Investigation"
        description={ASSISTANT_SYNTHETIC_NOTICE}
        badge={<DemoNotice />}
        actions={<Badge variant="ai"><Bot className="h-3 w-3" /> Persistent workspace</Badge>}
      />
      <AssistantWorkspace conversationId={conversationId} />
    </div>
  );
}
