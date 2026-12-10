"use client";

import { Suspense } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { ArrowUpRight, Info, Sparkles } from "lucide-react";
import { useAuth } from "@/components/auth/auth-provider";
import { KnowledgeWorkspacePanels } from "@/components/knowledge/knowledge-panels";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { RAG_SYNTHETIC_NOTICE } from "@/lib/api/rag";
import { useRAGCapabilities } from "@/lib/rag/queries";
import { KNOWLEDGE_VIEW_IDS, parseKnowledgeView, type KnowledgeViewId } from "@/lib/rag/view-state";

const VIEW_LABELS: Record<KnowledgeViewId, string> = {
  overview: "Overview",
  sources: "Sources",
  retrieval: "Retrieval",
  answers: "Answers",
  evaluation: "Evaluation",
  diagnostics: "Diagnostics",
};

function KnowledgeWorkspaceContent() {
  const router = useRouter();
  const params = useSearchParams();
  const { can } = useAuth();
  const capabilities = useRAGCapabilities();
  const view = parseKnowledgeView(params.get("view"));
  const canRead = can("knowledge:read");

  function navigate(next: KnowledgeViewId) {
    const search = new URLSearchParams(params.toString());
    search.set("view", next);
    router.push(`/knowledge?${search.toString()}`, { scroll: false });
  }

  return (
    <div className="space-y-4" data-testid="knowledge-workspace">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <Tabs value={view} onValueChange={(value) => navigate(parseKnowledgeView(value))}>
          <TabsList className="flex h-auto w-full flex-wrap gap-1 overflow-x-auto">
            {KNOWLEDGE_VIEW_IDS.map((item) => (
              <TabsTrigger key={item} value={item} className="flex-1 whitespace-nowrap">
                {VIEW_LABELS[item]}
              </TabsTrigger>
            ))}
          </TabsList>
        </Tabs>
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant={capabilities.data?.read_only ? "success" : "ai"}>
            {capabilities.data?.read_only ? "Read-only RAG" : "Checking capabilities"}
          </Badge>
          <Badge variant="neutral">Backend-only Gemini key</Badge>
          <Button variant="secondary" size="sm" onClick={() => router.push("/assistant")}>
            Open assistant <ArrowUpRight className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>
      <div role="note" data-testid="rag-synthetic-notice" className="flex items-start gap-2 rounded-lg border border-indigo-200 bg-ai-soft/60 p-3 text-[11px] leading-relaxed text-foreground">
        <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-ai" />
        <span>{RAG_SYNTHETIC_NOTICE}</span>
      </div>
      {!canRead ? (
        <Card className="border-amber-200 bg-amber-50 p-4 text-[11px] leading-relaxed text-foreground">
          <p className="flex items-center gap-2 font-semibold"><Sparkles className="h-3.5 w-3.5" /> Knowledge read access is required.</p>
          <p className="mt-1">The workspace does not retrieve or display evidence for roles without <code>knowledge:read</code>.</p>
        </Card>
      ) : null}
      <KnowledgeWorkspacePanels view={view} canRead={canRead} />
    </div>
  );
}

export function KnowledgeWorkspace() {
  return (
    <Suspense fallback={<Card className="p-4 text-[11px] text-muted-foreground">Loading knowledge workspace…</Card>}>
      <KnowledgeWorkspaceContent />
    </Suspense>
  );
}
