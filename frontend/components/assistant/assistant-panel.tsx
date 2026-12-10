"use client";

import { Suspense, useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { ArrowUpRight, Bot, ChevronLeft, Info, Send, Sparkles, Square } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { SuggestedQuestions } from "@/components/assistant/suggested-questions";
import { FinancialBreakdown } from "@/components/assistant/financial-breakdown";
import { EvidenceList } from "@/components/assistant/evidence-list";
import { useAuth } from "@/components/auth/auth-provider";
import {
  AI_SYNTHETIC_NOTICE,
  cancelAIRequest,
  generateAI,
  streamAI,
  type AIGenerateInput,
  type AIResponse,
} from "@/lib/api/ai";
import { ALERT_SYNTHETIC_NOTICE } from "@/lib/data/alerts";
import { alertQueries } from "@/lib/api/queries";
import { useAIStatus } from "@/lib/ai/queries";
import { RAG_SYNTHETIC_NOTICE } from "@/lib/api/rag";
import { useRAGCapabilities } from "@/lib/rag/queries";

type Message = {
  id: number;
  role: "user" | "assistant" | "error";
  content: string;
  response?: AIResponse;
  streamed?: boolean;
  requestId?: string;
};

type AssistantPanelProps = {
  collapsed?: boolean;
  onToggle?: () => void;
  fullPage?: boolean;
};

const CATEGORY_OPTIONS: { value: NonNullable<AIGenerateInput["category"]>; label: string }[] = [
  { value: "financial_question", label: "Financial question" },
  { value: "payout_explanation", label: "Payout explanation" },
  { value: "document_analysis", label: "Document analysis" },
  { value: "general", label: "General" },
];

function describe(error: unknown): string {
  return error instanceof Error ? error.message : "The AI request could not be completed.";
}

function AssistantPanelContent({ collapsed = false, onToggle, fullPage = false }: AssistantPanelProps) {
  const [input, setInput] = useState("");
  const [category, setCategory] = useState<NonNullable<AIGenerateInput["category"]>>("financial_question");
  const [documentId, setDocumentId] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [busy, setBusy] = useState(false);
  const [streamText, setStreamText] = useState("");
  const [streamStatus, setStreamStatus] = useState<string | null>(null);
  const [streamRequestId, setStreamRequestId] = useState<string | null>(null);
  const streamTextRef = useRef("");
  const abortRef = useRef<AbortController | null>(null);
  const idRef = useRef(1);
  const params = useSearchParams();
  const { can } = useAuth();
  const statusQuery = useAIStatus();
  const ragCapabilities = useRAGCapabilities();

  const paymentId = params.get("payment_id");
  const refundId = params.get("refund_id");
  const refundReference = params.get("reference");
  const alertId = params.get("alert_id");
  const anomalyId = params.get("anomaly_id");
  const alertContextQuery = useQuery({
    ...alertQueries.assistantContext(alertId ?? ""),
    enabled: Boolean(alertId),
  });

  const contextParts = [
    paymentId ? `payment ${paymentId}` : null,
    refundId ? `refund ${refundReference || refundId}` : null,
    alertId ? `alert ${alertId}` : null,
    anomalyId ? `anomaly ${anomalyId}` : null,
  ].filter((item): item is string => Boolean(item));

  const suggestions = paymentId
    ? [
        "Explain the authoritative financial breakdown for this payment.",
        "Which evidence records support this payment outcome?",
        "Did this payment create any refund or settlement deductions?",
      ]
    : refundId
      ? [
          "Explain this refund using authoritative records.",
          "What settlement deduction resulted from this refund?",
          "Which invoice records support this refund?",
        ]
      : alertId || anomalyId
        ? [
            "Explain this finding using verified evidence only.",
            "What financial records are linked to this finding?",
            "Which limitations prevent a confirmed conclusion?",
          ]
        : undefined;

  const status = statusQuery.data;
  const canRead = can("ai:read");
  const canGenerate = can("ai:generate") && Boolean(status?.configured) && !busy;
  const stateLabel = statusQuery.isLoading
    ? "Checking configuration"
    : statusQuery.isError
      ? "Backend unavailable"
      : status?.configured
        ? "Gemini configured"
        : status?.state ?? "Gemini not configured";

  const lastResponse = [...messages].reverse().find((message) => message.response)?.response;

  function nextId() {
    const value = idRef.current;
    idRef.current += 1;
    return value;
  }

  function composePrompt(question: string) {
    const clean = question.trim();
    if (contextParts.length === 0) return clean;
    return `${clean}\n\nUse only these merchant-owned evidence anchors: ${contextParts.join("; ")}.`;
  }

  function payloadFor(question: string): AIGenerateInput {
    const payload: AIGenerateInput = { prompt: composePrompt(question), category };
    if (documentId.trim()) payload.document_id = documentId.trim();
    return payload;
  }

  async function submitGenerate(question: string) {
    setBusy(true);
    try {
      const response = await generateAI(payloadFor(question));
      setMessages((current) => [
        ...current,
        { id: nextId(), role: "assistant", content: response.generated_explanation, response },
      ]);
      setStreamText("");
      setStreamStatus(null);
    } catch (error) {
      toast.error("Gemini response failed", { description: describe(error) });
      setMessages((current) => [
        ...current,
        { id: nextId(), role: "error", content: `The AI request failed: ${describe(error)}` },
      ]);
    } finally {
      setBusy(false);
    }
  }

  async function submitStream(question: string) {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    streamTextRef.current = "";
    setStreamText("");
    setStreamStatus("started");
    setStreamRequestId(null);
    setBusy(true);
    try {
      await streamAI(payloadFor(question), (event) => {
        if (event.event === "started") setStreamRequestId(event.request_id);
        if (event.event === "delta") {
          streamTextRef.current += event.text;
          setStreamText(streamTextRef.current);
        }
        if (event.event === "completed") setStreamStatus("completed");
        if (event.event === "error") setStreamStatus(event.error_category ?? "provider_error");
      }, controller.signal);
      const text = streamTextRef.current.trim();
      setMessages((current) => [
        ...current,
        {
          id: nextId(),
          role: "assistant",
          content: text || "The Gemini stream completed without generated text. Authoritative figures remain in the financial breakdown.",
          streamed: true,
          requestId: streamRequestId ?? undefined,
        },
      ]);
    } catch (error) {
      if (controller.signal.aborted) {
        setStreamStatus("cancelled");
      } else {
        setStreamStatus("failed");
        toast.error("Gemini stream failed", { description: describe(error) });
      }
    } finally {
      abortRef.current = null;
      setBusy(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const question = input.trim();
    if (!question || !canGenerate) return;
    setMessages((current) => [...current, { id: nextId(), role: "user", content: question }]);
    setInput("");
    void submitGenerate(question);
  }

  async function cancelStream() {
    abortRef.current?.abort();
    if (streamRequestId) {
      try {
        await cancelAIRequest(streamRequestId);
      } catch (error) {
        toast.error("Cancellation could not be recorded", { description: describe(error) });
      }
    }
    setStreamStatus("cancelled");
    setBusy(false);
  }

  if (collapsed) {
    return (
      <Card className="flex h-full flex-col items-center gap-4 p-3">
        <Button variant="ghost" size="icon" onClick={onToggle} aria-label="Expand assistant panel">
          <Bot className="h-4 w-4 text-ai" />
        </Button>
        <span className="text-[10px] font-semibold uppercase tracking-[0.16em] text-muted-foreground [writing-mode:vertical-rl]">
          FinSight Assistant
        </span>
        <Badge variant="ai">AI</Badge>
      </Card>
    );
  }

  return (
    <Card className="flex min-w-0 flex-col border-indigo-200 h-full">
      <div className="flex items-start justify-between gap-3 border-b border-border p-4">
        <div className="flex min-w-0 items-start gap-2.5">
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-ai-soft text-ai">
            <Sparkles className="h-4 w-4" />
          </span>
          <div className="min-w-0">
            <p className="text-sm font-semibold text-foreground">FinSight Assistant</p>
            <p className="mt-0.5 text-[11px] text-muted-foreground">Financial Q&A · Gemini demonstration</p>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-1.5">
          <Badge variant={statusQuery.isError ? "danger" : status?.configured ? "success" : "ai"}>{stateLabel}</Badge>
          {onToggle ? (
            <Button variant="ghost" size="icon-sm" onClick={onToggle} aria-label="Collapse assistant panel">
              <ChevronLeft className="h-4 w-4" />
            </Button>
          ) : null}
        </div>
      </div>

      <div className="thin-scrollbar flex-1 space-y-4 overflow-y-auto p-4">
        <div role="note" data-testid="ai-synthetic-notice" className="flex items-start gap-2 rounded-lg border border-indigo-200 bg-ai-soft/60 p-3 text-[11px] leading-relaxed text-foreground">
          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-ai" />
          <span>{AI_SYNTHETIC_NOTICE}</span>
        </div>

        {!canRead ? (
          <div className="rounded-lg border border-border bg-muted/40 p-3 text-[11px] leading-relaxed text-muted-foreground">
            Your role does not include AI read access. No generated explanation or evidence is shown.
          </div>
        ) : null}

        {statusQuery.isError ? (
          <div className="rounded-lg border border-border bg-muted/40 p-3 text-[11px] leading-relaxed text-muted-foreground">
            Backend AI status is unavailable. Generation stays disabled rather than showing an unverified answer.
          </div>
        ) : null}

        {refundId ? (
          <div className="rounded-lg border border-border bg-muted/40 p-3 text-[11px]" data-testid="assistant-refund-context">
            <p className="font-semibold text-foreground">Refund context</p>
            <p className="mt-1 break-all font-mono text-muted-foreground">{refundReference || refundId}</p>
            <p className="mt-1 text-muted-foreground">Generated explanations are grounded only in merchant-scoped evidence selected by the backend.</p>
          </div>
        ) : null}

        {alertId ? (
          <div className="space-y-2 rounded-lg border border-border bg-muted/40 p-3 text-[11px]" data-testid="assistant-alert-context">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-semibold text-foreground">Alert context</p>
              <Badge variant="ai">{alertContextQuery.data?.ai_status ?? "development_not_configured"}</Badge>
            </div>
            <p className="break-all font-mono text-muted-foreground">{alertId}</p>
            {alertContextQuery.data ? (
              <>
                <p className="text-muted-foreground">{alertContextQuery.data.category} · {alertContextQuery.data.severity} · {alertContextQuery.data.alert_status}</p>
                {alertContextQuery.data.suggested_questions.length ? (
                  <div className="space-y-1">
                    {alertContextQuery.data.suggested_questions.map((question) => (
                      <button
                        key={question}
                        type="button"
                        className="block w-full rounded-md border border-border bg-card px-2 py-1.5 text-left text-[11px] text-foreground transition-colors hover:bg-muted"
                        onClick={() => setInput(question)}
                      >
                        {question}
                      </button>
                    ))}
                  </div>
                ) : null}
              </>
            ) : (
              <p className="text-muted-foreground">Loading evidence context from the alert API…</p>
            )}
            <p className="leading-relaxed text-muted-foreground">{ALERT_SYNTHETIC_NOTICE}</p>
          </div>
        ) : null}

        {anomalyId ? (
          <div className="space-y-2 rounded-lg border border-border bg-muted/40 p-3 text-[11px]" data-testid="assistant-anomaly-context">
            <p className="font-semibold text-foreground">Anomaly context</p>
            <p className="break-all font-mono text-muted-foreground">{anomalyId}</p>
            <p className="leading-relaxed text-muted-foreground">Evidence is retrieved from the anomaly and alert APIs. No anomaly is presented as a confirmed finding.</p>
            <p className="leading-relaxed text-muted-foreground">{ALERT_SYNTHETIC_NOTICE}</p>
          </div>
        ) : null}

        {canRead ? <SuggestedQuestions onSelect={setInput} disabled={!canGenerate} questions={suggestions} /> : null}

        <div className="space-y-3">
          {messages.length === 0 ? (
            <div className="rounded-lg border border-dashed border-border p-4 text-center text-[11px] text-muted-foreground">
              No conversation yet. Select a suggested question or ask about a payout, fee, refund or document.
            </div>
          ) : (
            messages.map((message) => (
              <div
                key={message.id}
                className={`rounded-lg p-3 text-[11px] leading-relaxed ${
                  message.role === "user"
                    ? "ml-6 bg-primary-soft text-foreground"
                    : message.role === "error"
                      ? "mr-3 border border-destructive/30 bg-destructive/5 text-destructive"
                      : "mr-3 border border-border bg-muted/40 text-foreground"
                }`}
              >
                <p className="mb-1 text-[10px] font-semibold uppercase tracking-wide">
                  {message.role === "user" ? "You" : message.role === "error" ? "Request error" : message.streamed ? "Gemini stream" : "Gemini explanation"}
                </p>
                {message.content}
                {message.response ? (
                  <div className="mt-2 flex flex-wrap gap-2 text-[10px] text-muted-foreground">
                    <span>Model {message.response.model_id}</span>
                    <span>Evidence {message.response.evidence_status}</span>
                    <span>{message.response.latency_ms} ms</span>
                  </div>
                ) : null}
                {message.requestId ? <p className="mt-2 break-all font-mono text-[10px] text-muted-foreground">{message.requestId}</p> : null}
              </div>
            ))
          )}
          {streamText ? (
            <div className="mr-3 rounded-lg border border-indigo-200 bg-ai-soft/40 p-3 text-[11px] leading-relaxed text-foreground">
              <p className="mb-1 text-[10px] font-semibold uppercase tracking-wide text-ai">Live stream · not authoritative</p>
              <p className="whitespace-pre-wrap">{streamText}</p>
              {streamStatus ? <p className="mt-2 text-[10px] text-muted-foreground">Stream state: {streamStatus}</p> : null}
            </div>
          ) : null}
        </div>

        {canRead ? <FinancialBreakdown trace={lastResponse?.calculation_trace} /> : null}

        {canRead ? (
          <Tabs defaultValue="evidence">
            <TabsList className="w-full">
              <TabsTrigger value="evidence" className="flex-1">Evidence</TabsTrigger>
              <TabsTrigger value="status" className="flex-1">Status</TabsTrigger>
            </TabsList>
            <TabsContent value="evidence">
              <EvidenceList evidence={lastResponse?.evidence} evidenceStatus={lastResponse?.evidence_status} />
            </TabsContent>
            <TabsContent value="status">
              <div className="space-y-2 rounded-lg border border-border bg-muted/40 p-3 text-[11px]">
                <div className="flex justify-between gap-3"><span className="text-muted-foreground">Gemini key</span><span className="font-medium text-foreground">Backend only</span></div>
                <div className="flex justify-between gap-3"><span className="text-muted-foreground">Model</span><span className="font-medium text-foreground">{status?.selected_model ?? "—"}</span></div>
                <div className="flex justify-between gap-3"><span className="text-muted-foreground">SDK</span><span className="font-medium text-foreground">{status?.sdk_version ?? "—"}</span></div>
                <div className="flex justify-between gap-3"><span className="text-muted-foreground">Streaming</span><span className="font-medium text-foreground">{status?.streaming_enabled ? "Enabled" : "Disabled"}</span></div>
                <div className="flex justify-between gap-3"><span className="text-muted-foreground">Tool calling</span><span className="font-medium text-foreground">{status?.tool_calling_enabled ? "Enabled" : "Disabled"}</span></div>
                <div className="flex justify-between gap-3"><span className="text-muted-foreground">Verification</span><span className="font-medium text-foreground">{lastResponse?.evidence_status ?? "Not evaluated"}</span></div>
                <div className="flex justify-between gap-3" data-testid="ai-full-rag-status">
                  <span className="text-muted-foreground">Full RAG</span>
                  <span className="font-medium text-foreground">
                    {ragCapabilities.data?.read_only ? "Available (read-only)" : "Unavailable"}
                  </span>
                </div>
              </div>
              <div role="note" data-testid="rag-assistant-notice" className="rounded-lg border border-indigo-200 bg-ai-soft/40 p-3 text-[10px] leading-relaxed text-foreground">
                {RAG_SYNTHETIC_NOTICE}
              </div>
              <Link href="/knowledge" className="inline-flex items-center gap-1.5 text-[11px] font-medium text-accent hover:underline">
                Open Knowledge &amp; Evidence workspace
                <ArrowUpRight className="h-3 w-3" />
              </Link>
            </TabsContent>
          </Tabs>
        ) : null}
      </div>

      <form onSubmit={submit} className="border-t border-border p-4">
        {fullPage ? (
          <div className="mb-3 grid gap-2 sm:grid-cols-2">
            <NativeSelect
              aria-label="AI category"
              value={category}
              onChange={(event) => setCategory(event.target.value as NonNullable<AIGenerateInput["category"]>)}
              disabled={!canGenerate}
            >
              {CATEGORY_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>{option.label}</option>
              ))}
            </NativeSelect>
            <Input
              aria-label="Document ID for evidence"
              placeholder="Optional document ID"
              value={documentId}
              onChange={(event) => setDocumentId(event.target.value)}
              disabled={!canGenerate}
            />
          </div>
        ) : null}
        <div className="flex gap-2">
          <Input
            aria-label="Ask FinSight Assistant"
            placeholder="Ask about payouts, fees, refunds..."
            value={input}
            onChange={(event) => setInput(event.target.value)}
            disabled={!canGenerate}
          />
          <Button type="submit" size="icon" aria-label="Send question" disabled={!canGenerate || !input.trim()}>
            <Send className="h-4 w-4" />
          </Button>
          {busy && streamRequestId ? (
            <Button type="button" variant="outline" size="icon" aria-label="Cancel AI request" onClick={() => void cancelStream()}>
              <Square className="h-4 w-4" />
            </Button>
          ) : null}
        </div>
        {fullPage && canGenerate ? (
          <Button
            type="button"
            variant="secondary"
            size="sm"
            className="mt-2"
            disabled={!input.trim()}
            onClick={() => {
              const question = input.trim();
              if (!question) return;
              setMessages((current) => [...current, { id: nextId(), role: "user", content: question }]);
              setInput("");
              void submitStream(question);
            }}
          >
            Stream response
          </Button>
        ) : null}
        <p className="mt-2 text-[10px] leading-relaxed text-muted-foreground">
          {canGenerate
            ? "Generated text is for review only. Authoritative figures come from PostgreSQL-backed financial tools."
            : "Generation is unavailable until the backend confirms Gemini access and your role includes ai:generate."}
        </p>
      </form>
    </Card>
  );
}

export function AssistantPanel(props: AssistantPanelProps) {
  return (
    <Suspense fallback={<Card className="h-full p-4 text-[11px] text-muted-foreground">Loading assistant context…</Card>}>
      <AssistantPanelContent {...props} />
    </Suspense>
  );
}
