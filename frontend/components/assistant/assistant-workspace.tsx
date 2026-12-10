"use client";

import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import {
  Archive,
  Bot,
  CircleStop,
  FileSearch,
  Info,
  Menu,
  MessageSquarePlus,
  Pin,
  Search,
  Send,
  Sparkles,
  Trash2,
  WandSparkles,
} from "lucide-react";
import { toast } from "sonner";
import { AssistantChartCard } from "@/components/assistant/assistant-chart-card";
import { AssistantMessageCard } from "@/components/assistant/assistant-message-card";
import { useAuth } from "@/components/auth/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { Sheet, SheetBody, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  ASSISTANT_SYNTHETIC_NOTICE,
  cancelAssistantRequest,
  sendAssistantMessage as sendAssistantMessageRequest,
  type AssistantContext,
  type AssistantMessage,
  type AssistantMessageInput,
} from "@/lib/api/assistant";
import {
  assistantKeys,
  useAssistantActivity,
  useAssistantCapabilities,
  useAssistantConversation,
  useAssistantConversations,
  useAssistantDiagnostics,
  useAssistantFeedback,
  useAssistantMessageEvidence,
  useAssistantMessages,
  useAssistantSavedResponses,
  useAssistantSummary,
  useCreateAssistantConversation,
  useDeleteAssistantConversation,
  usePatchAssistantConversation,
  useRegenerateAssistantMessage,
  useSaveAssistantResponse,
} from "@/lib/assistant/queries";
import { assistantViewHref, parseAssistantView, type AssistantViewId } from "@/lib/assistant/view-state";
import { formatDateTimeIST, formatPaise } from "@/lib/format";
import { streamAssistantMessage } from "@/lib/api/assistant";

const MESSAGE_LIMIT = 200;
const VIEWS: { id: AssistantViewId; label: string }[] = [
  { id: "conversation", label: "Conversation" },
  { id: "activity", label: "Activity" },
  { id: "saved", label: "Saved" },
  { id: "diagnostics", label: "Diagnostics" },
];

const CONTEXT_FIELDS: { key: keyof Omit<AssistantContext, "references">; label: string; placeholder: string }[] = [
  { key: "settlement_id", label: "Settlement", placeholder: "settlement id" },
  { key: "transaction_id", label: "Transaction", placeholder: "transaction id" },
  { key: "payment_id", label: "Payment", placeholder: "payment id" },
  { key: "invoice_id", label: "Invoice", placeholder: "invoice id" },
  { key: "refund_id", label: "Refund", placeholder: "refund id" },
  { key: "document_id", label: "Document", placeholder: "document id" },
  { key: "report_id", label: "Report", placeholder: "report id" },
];

const CONTEXT_LABELS: Record<string, string> = {
  settlement_id: "Settlement",
  transaction_id: "Transaction",
  payment_id: "Payment",
  invoice_id: "Invoice",
  refund_id: "Refund",
  document_id: "Document",
  report_id: "Report",
  period_start: "Period start",
  period_end: "Period end",
  references: "References",
};

function describe(error: unknown): string {
  return error instanceof Error ? error.message : "The assistant request could not be completed.";
}

function stringFrom(value: Record<string, unknown>, keys: string[]): string | null {
  for (const key of keys) {
    const raw = value[key];
    if (typeof raw === "string" && raw.trim()) return raw;
    if (typeof raw === "number") return String(raw);
  }
  return null;
}

function createRequestId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") return crypto.randomUUID();
  return `assistant-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

function parseContext(params: URLSearchParams): AssistantContext {
  const value: AssistantContext = { references: [] };
  for (const field of CONTEXT_FIELDS) {
    const raw = params.get(field.key);
    if (raw) value[field.key] = raw;
  }
  const periodStart = params.get("period_start");
  const periodEnd = params.get("period_end");
  if (periodStart) value.period_start = periodStart;
  if (periodEnd) value.period_end = periodEnd;
  const references = params.getAll("reference").filter(Boolean);
  if (references.length > 0) value.references = references;
  return value;
}

function MiniStat({ label, value, tone = "default" }: { label: string; value: string; tone?: "default" | "ai" }) {
  return (
    <Card className="p-3">
      <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">{label}</p>
      <p className={`mt-1 text-lg font-semibold tabular-nums ${tone === "ai" ? "text-accent" : "text-foreground"}`}>{value}</p>
    </Card>
  );
}

export function AssistantWorkspace({ conversationId, initialContext }: { conversationId?: string; initialContext?: AssistantContext }) {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const queryClient = useQueryClient();
  const { can } = useAuth();
  const canRead = can("assistant:read");
  const canConverse = can("assistant:converse");
  const canManage = can("assistant:manage");
  const canDiagnostics = can("assistant:diagnostics");
  const search = searchParams.toString();
  const view = parseAssistantView(searchParams.get("view"));

  const context = useMemo(() => {
    const fromUrl = parseContext(new URLSearchParams(search));
    const references = Array.from(new Set([...fromUrl.references, ...(initialContext?.references ?? [])])).filter(Boolean);
    const merged: AssistantContext = { ...fromUrl, ...initialContext, references };
    for (const field of CONTEXT_FIELDS) {
      if (!merged[field.key]) delete merged[field.key];
    }
    if (!merged.period_start) merged.period_start = undefined;
    if (!merged.period_end) merged.period_end = undefined;
    return merged;
  }, [search, initialContext]);

  const [searchTerm, setSearchTerm] = useState("");
  const [showArchived, setShowArchived] = useState(false);
  const [input, setInput] = useState("");
  const [strategy, setStrategy] = useState<NonNullable<AssistantMessageInput["strategy"]>>("auto");
  const [depth, setDepth] = useState<NonNullable<AssistantMessageInput["response_depth"]>>("auto");
  const [mode, setMode] = useState<"stream" | "send">("stream");
  const [streaming, setStreaming] = useState(false);
  const [streamStage, setStreamStage] = useState<string | null>(null);
  const [streamRequestId, setStreamRequestId] = useState<string | null>(null);
  const [selectedEvidenceMessageId, setSelectedEvidenceMessageId] = useState<string>("");
  const [mobilePanel, setMobilePanel] = useState<"none" | "conversations" | "details">("none");
  const abortRef = useRef<AbortController | null>(null);
  const formRef = useRef<HTMLFormElement | null>(null);
  const messageParams = useMemo(() => ({ limit: MESSAGE_LIMIT }), []);

  useEffect(() => () => abortRef.current?.abort(), []);

  const conversationsQuery = useAssistantConversations(
    { page: 1, page_size: 25, search: searchTerm || undefined, archived: showArchived },
    canRead,
  );
  const conversationQuery = useAssistantConversation(conversationId ?? "", canRead && Boolean(conversationId));
  const messagesQuery = useAssistantMessages(conversationId ?? "", messageParams, canRead && Boolean(conversationId));
  const summaryQuery = useAssistantSummary(canDiagnostics);
  const capabilitiesQuery = useAssistantCapabilities(canRead);
  const diagnosticsQuery = useAssistantDiagnostics(view === "diagnostics" && canDiagnostics);
  const activityQuery = useAssistantActivity({ page: 1, page_size: 50 }, view === "activity" && canRead);
  const savedQuery = useAssistantSavedResponses({ page: 1, page_size: 50 }, view === "saved" && canRead);
  const evidenceQuery = useAssistantMessageEvidence(selectedEvidenceMessageId, Boolean(selectedEvidenceMessageId) && canRead);

  const createConversation = useCreateAssistantConversation();
  const patchConversation = usePatchAssistantConversation();
  const deleteConversation = useDeleteAssistantConversation();
  const sendMessage = useAssistantFeedback();
  const saveResponse = useSaveAssistantResponse();
  const regenerateMessage = useRegenerateAssistantMessage();

  const messages = messagesQuery.data?.items ?? [];
  const latestAssistant = [...messages].reverse().find((message) => message.role === "assistant") ?? null;
  const activeConversation = conversationQuery.data;
  const busy = streaming || createConversation.isPending || sendMessage.isPending;

  const contextEntries = useMemo(() => {
    const entries: { label: string; value: string }[] = [];
    for (const [key, value] of Object.entries(context)) {
      if (typeof value === "string" && value.trim()) {
        entries.push({ label: CONTEXT_LABELS[key] ?? key, value });
      }
    }
    if (Array.isArray(context.references)) {
      for (const value of context.references) entries.push({ label: "Reference", value });
    }
    return entries;
  }, [context]);

  const invalidateAssistant = useCallback(() => {
    void queryClient.invalidateQueries({ queryKey: assistantKeys.all, refetchType: "active" });
  }, [queryClient]);

  const updateMessageCache = useCallback(
    (targetId: string, response: AssistantMessage) => {
      const key = assistantKeys.messages(targetId, messageParams);
      queryClient.setQueryData<{ notice: string; conversation_id: string; items: AssistantMessage[]; total: number; next_cursor: string | null }>(
        key,
        (old) => {
          if (!old) return old;
          const exists = old.items.some((item) => item.id === response.id);
          return {
            ...old,
            items: exists ? old.items.map((item) => (item.id === response.id ? response : item)) : [...old.items, response],
            total: exists ? old.total : old.total + 1,
          };
        },
      );
    },
    [messageParams, queryClient],
  );

  function changeView(nextView: AssistantViewId) {
    const params = new URLSearchParams(search);
    params.set("view", nextView);
    router.push(`${pathname}?${params.toString()}`);
  }

  async function startConversation() {
    if (!canConverse) return;
    try {
      const created = await createConversation.mutateAsync({ context });
      router.push(assistantViewHref("conversation", created.id));
    } catch (error) {
      toast.error("Conversation was not created", { description: describe(error) });
    }
  }

  function payloadContext(): AssistantContext {
    const data = formRef.current ? new FormData(formRef.current) : new FormData();
    const payload: AssistantContext = { references: [] };
    for (const field of CONTEXT_FIELDS) {
      const value = data.get(field.key);
      if (typeof value === "string" && value.trim()) payload[field.key] = value.trim();
    }
    const periodStart = data.get("period_start");
    const periodEnd = data.get("period_end");
    if (typeof periodStart === "string" && periodStart) payload.period_start = periodStart;
    if (typeof periodEnd === "string" && periodEnd) payload.period_end = periodEnd;
    const references = data.get("references");
    payload.references = typeof references === "string"
      ? references
          .split(",")
          .map((item) => item.trim())
          .filter(Boolean)
          .slice(0, 12)
      : [];
    return payload;
  }

  async function ensureConversation(): Promise<string> {
    if (conversationId) return conversationId;
    const created = await createConversation.mutateAsync({ context: payloadContext() });
    router.push(assistantViewHref("conversation", created.id));
    return created.id;
  }

  async function runStream(targetId: string, payload: AssistantMessageInput) {
    const controller = new AbortController();
    abortRef.current = controller;
    setStreaming(true);
    setStreamStage("started");
    setStreamRequestId(null);
    try {
      await streamAssistantMessage(
        targetId,
        payload,
        (event) => {
          if (event.event === "started") {
            setStreamRequestId(event.request_id);
            void queryClient.invalidateQueries({ queryKey: assistantKeys.messages(targetId, messageParams), refetchType: "active" });
          }
          if (event.event === "stage") setStreamStage(event.stage ?? "working");
          if ((event.event === "completed" || event.event === "cancelled") && event.response) {
            updateMessageCache(targetId, event.response);
            setStreamStage(event.event);
            if (event.event === "cancelled") toast.info("Assistant response cancelled");
          }
          if (event.event === "error") {
            setStreamStage(event.error_category ?? "error");
            toast.error("Assistant stream failed", { description: event.error_category ?? "Unknown stream error" });
            invalidateAssistant();
          }
        },
        controller.signal,
      );
    } catch (error) {
      if (!controller.signal.aborted) toast.error("Assistant stream failed", { description: describe(error) });
      invalidateAssistant();
    } finally {
      abortRef.current = null;
      setStreaming(false);
      setStreamStage(null);
    }
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    await submitContent(input);
  }

  async function submitContent(question: string) {
    const content = question.trim();
    if (!content || !canConverse || busy) return;
    setInput("");
    try {
      const targetId = await ensureConversation();
      const payload: AssistantMessageInput = {
        content,
        context: payloadContext(),
        client_request_id: createRequestId(),
        strategy,
        response_depth: depth,
      };
      if (mode === "stream") {
        await runStream(targetId, payload);
        return;
      }
      const result = await sendAssistantMessageRequest(targetId, payload);
      updateMessageCache(targetId, result);
      invalidateAssistant();
    } catch (error) {
      toast.error("Assistant request failed", { description: describe(error) });
    }
  }

  async function cancelStream() {
    if (streamRequestId) {
      try {
        await cancelAssistantRequest(streamRequestId);
      } catch (error) {
        toast.error("Cancellation could not be recorded", { description: describe(error) });
      }
    }
    abortRef.current?.abort();
    setStreamStage("cancelled");
  }

  async function handleDelete() {
    if (!conversationId || !canManage) return;
    try {
      await deleteConversation.mutateAsync(conversationId);
      router.push(assistantViewHref("conversation"));
    } catch (error) {
      toast.error("Conversation was not deleted", { description: describe(error) });
    }
  }

  function renderConversationList() {
    return (
      <div className="flex min-h-0 flex-1 flex-col">
        <div className="space-y-2 border-b border-border p-3">
          <Button className="w-full justify-start" size="sm" disabled={!canConverse || busy} onClick={() => void startConversation()}>
            <MessageSquarePlus className="h-4 w-4" /> New conversation
          </Button>
          <div className="relative">
            <Search className="absolute left-2.5 top-2.5 h-3.5 w-3.5 text-muted-foreground" />
            <Input
              className="h-8 pl-8 text-[11px]"
              placeholder="Search conversations"
              value={searchTerm}
              onChange={(event) => setSearchTerm(event.target.value)}
              aria-label="Search assistant conversations"
            />
          </div>
          <button
            type="button"
            className="text-[10px] font-medium text-primary hover:underline"
            onClick={() => setShowArchived((current) => !current)}
          >
            {showArchived ? "Show active conversations" : "Show archived conversations"}
          </button>
        </div>
        <div className="thin-scrollbar min-h-0 flex-1 overflow-y-auto p-2">
          {conversationsQuery.isLoading ? (
            <p className="p-3 text-[11px] text-muted-foreground">Loading conversationsâ€¦</p>
          ) : conversationsQuery.isError ? (
            <p className="p-3 text-[11px] text-destructive">Conversation history is unavailable.</p>
          ) : (conversationsQuery.data?.items ?? []).length === 0 ? (
            <p className="p-3 text-[11px] leading-relaxed text-muted-foreground">
              No {showArchived ? "archived" : "active"} conversations yet. Start one to persist evidence-grounded answers.
            </p>
          ) : (
            <div className="space-y-1">
              {conversationsQuery.data?.items.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => {
                    router.push(assistantViewHref("conversation", item.id));
                    setMobilePanel("none");
                  }}
                  className={`w-full rounded-lg border px-3 py-2 text-left transition-colors ${
                    item.id === conversationId ? "border-indigo-200 bg-ai-soft/60" : "border-transparent hover:border-border hover:bg-muted/40"
                  }`}
                  data-testid="assistant-conversation-item"
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="truncate text-[11px] font-medium text-foreground">{item.title}</p>
                    {item.pinned ? <Pin className="h-3 w-3 shrink-0 text-accent" /> : null}
                  </div>
                  <p className="mt-0.5 text-[10px] tabular-nums text-muted-foreground">
                    {item.message_count} messages Â· {item.last_message_at ? formatDateTimeIST(item.last_message_at) : "No activity"}
                  </p>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    );
  }

  function renderEvidence() {
    const evidence = evidenceQuery.data?.items ?? latestAssistant?.evidence ?? [];
    return (
      <div className="space-y-2">
        <p className="text-[11px] font-semibold text-foreground">Citation architecture</p>
        {evidence.length === 0 ? (
          <p className="rounded-lg border border-dashed border-border p-3 text-[10px] leading-relaxed text-muted-foreground">
            Select a response with evidence to inspect merchant-scoped citations. No answer is marked verified without evidence.
          </p>
        ) : (
          evidence.map((item) => (
            <div key={item.evidence_id} className="rounded-lg border border-border p-2.5">
              <p className="text-[11px] font-medium text-foreground">{item.title}</p>
              <p className="mt-1 line-clamp-3 text-[10px] leading-relaxed text-muted-foreground">{item.excerpt}</p>
              <div className="mt-1.5 flex flex-wrap items-center gap-2 text-[10px] text-muted-foreground">
                <Badge variant={item.verification_status === "verified" ? "success" : "warning"}>{item.verification_status}</Badge>
                <span>{item.source_type}</span>
                {item.citation.source_url?.startsWith("/") ? (
                  <a className="truncate text-primary hover:underline" href={item.citation.source_url}>
                    {item.source_ref}
                  </a>
                ) : (
                  <span className="truncate">{item.source_ref}</span>
                )}
              </div>
            </div>
          ))
        )}
      </div>
    );
  }

  function renderBreakdown() {
    const trace = latestAssistant?.structured_response?.calculation_trace;
    return (
      <div className="space-y-2">
        <p className="text-[11px] font-semibold text-foreground">Integer-paise calculation trace</p>
        {!trace ? (
          <p className="rounded-lg border border-dashed border-border p-3 text-[10px] leading-relaxed text-muted-foreground">
            No deterministic calculation trace has been produced in this conversation.
          </p>
        ) : (
          <div className="space-y-1.5 rounded-lg border border-indigo-200 bg-ai-soft/40 p-3">
            <p className="text-[10px] tabular-nums text-muted-foreground">{trace.calculation_version} Â· {trace.authority}</p>
            {trace.entries.map((entry, index) => (
              <div key={`${entry.label}-${index}`} className="flex items-start justify-between gap-2 border-b border-indigo-100 pb-1.5 last:border-0 last:pb-0">
                <div>
                  <p className="text-[10px] text-foreground">{entry.label}</p>
                  <p className="text-[10px] text-muted-foreground">{entry.calculation}</p>
                </div>
                <span className="financial-number text-[10px] font-medium tabular-nums text-foreground">
                  {formatPaise(entry.value_paise, { signed: true })}
                </span>
              </div>
            ))}
            {trace.residual_paise !== null ? (
              <div className="flex items-center justify-between border-t border-indigo-200 pt-2 text-[10px]">
                <span className="font-semibold">Residual</span>
                <span className="financial-number font-semibold tabular-nums">{formatPaise(trace.residual_paise, { signed: true })}</span>
              </div>
            ) : null}
          </div>
        )}
      </div>
    );
  }

  function renderDetails() {
    return (
      <Tabs defaultValue="evidence">
        <TabsList className="w-full">
          <TabsTrigger value="evidence" className="flex-1">Evidence</TabsTrigger>
          <TabsTrigger value="breakdown" className="flex-1">Math</TabsTrigger>
          <TabsTrigger value="charts" className="flex-1">Charts</TabsTrigger>
          <TabsTrigger value="context" className="flex-1">Context</TabsTrigger>
        </TabsList>
        <TabsContent value="evidence" className="mt-3">{renderEvidence()}</TabsContent>
        <TabsContent value="breakdown" className="mt-3">{renderBreakdown()}</TabsContent>
        <TabsContent value="charts" className="mt-3 space-y-3">
          {(latestAssistant?.structured_response?.charts ?? []).length === 0 ? (
            <p className="rounded-lg border border-dashed border-border p-3 text-[10px] leading-relaxed text-muted-foreground">
              No deterministic charts were attached to the latest response.
            </p>
          ) : (
            latestAssistant?.structured_response?.charts.map((chart) => <AssistantChartCard key={`${chart.kind}-${chart.title}`} chart={chart} />)
          )}
        </TabsContent>
        <TabsContent value="context" className="mt-3 space-y-3">
          <p className="text-[11px] font-semibold text-foreground">Active context</p>
          {contextEntries.length === 0 ? (
            <p className="text-[10px] leading-relaxed text-muted-foreground">No contextual record anchors are attached.</p>
          ) : (
            contextEntries.map((entry) => (
              <div key={`${entry.label}-${entry.value}`} className="rounded-lg border border-border p-2">
                <p className="text-[10px] text-muted-foreground">{entry.label}</p>
                <p className="mt-0.5 break-all font-mono text-[10px] text-foreground">{entry.value}</p>
              </div>
            ))
          )}
          <div className="rounded-lg bg-muted/40 p-2.5 text-[10px] leading-relaxed text-muted-foreground">
            <p>Version {capabilitiesQuery.data?.version ?? "â€”"}</p>
            <p>Provider model: {capabilitiesQuery.data?.provider_model ?? "backend controlled"}</p>
            <p>Mutation tools: {capabilitiesQuery.data?.mutation_tools === false ? "none" : "unknown"}</p>
            <p>Hidden reasoning stored: {capabilitiesQuery.data?.hidden_reasoning_stored === false ? "no" : "unknown"}</p>
          </div>
        </TabsContent>
      </Tabs>
    );
  }

  function renderActivityView() {
    return (
      <Card className="p-4">
        <p className="text-sm font-semibold text-foreground">Assistant audit activity</p>
        <p className="mt-1 text-[11px] text-muted-foreground">Merchant-scoped, append-only audit events for conversation and response lifecycle actions.</p>
        <div className="thin-scrollbar mt-4 overflow-auto">
          <table className="w-full text-left text-[11px]">
            <thead className="bg-muted/50 text-[10px] uppercase tracking-wide text-muted-foreground">
              <tr>
                <th className="px-2 py-2">Action</th>
                <th className="px-2 py-2">Conversation</th>
                <th className="px-2 py-2">Message</th>
                <th className="px-2 py-2">Recorded</th>
              </tr>
            </thead>
            <tbody>
              {(activityQuery.data?.items ?? []).map((item) => (
                <tr key={stringFrom(item, ["id"]) ?? String(item.id)} className="border-t border-border">
                  <td className="px-2 py-2 font-medium text-foreground">{stringFrom(item, ["action"]) ?? "â€”"}</td>
                  <td className="max-w-[180px] truncate px-2 py-2 font-mono text-[10px] text-muted-foreground">{stringFrom(item, ["conversation_id"]) ?? "â€”"}</td>
                  <td className="max-w-[180px] truncate px-2 py-2 font-mono text-[10px] text-muted-foreground">{stringFrom(item, ["message_id"]) ?? "â€”"}</td>
                  <td className="whitespace-nowrap px-2 py-2 tabular-nums text-muted-foreground">{formatDateTimeIST(stringFrom(item, ["created_at"]))}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {(activityQuery.data?.items ?? []).length === 0 ? (
            <p className="p-4 text-center text-[11px] text-muted-foreground">No assistant activity has been recorded yet.</p>
          ) : null}
        </div>
      </Card>
    );
  }

  function renderSavedView() {
    return (
      <Card className="p-4">
        <p className="text-sm font-semibold text-foreground">Saved responses</p>
        <p className="mt-1 text-[11px] text-muted-foreground">Review-only responses retained for follow-up. These records never alter financial data.</p>
        <div className="mt-4 space-y-2">
          {(savedQuery.data?.items ?? []).map((item) => (
            <div key={stringFrom(item, ["id"]) ?? String(item.id)} className="flex items-center justify-between gap-3 rounded-lg border border-border p-3">
              <div className="min-w-0">
                <p className="truncate text-[11px] font-medium text-foreground">{stringFrom(item, ["title"]) ?? "Saved response"}</p>
                <p className="mt-0.5 break-all font-mono text-[10px] text-muted-foreground">{stringFrom(item, ["message_id"])}</p>
              </div>
              <p className="shrink-0 text-[10px] tabular-nums text-muted-foreground">{formatDateTimeIST(stringFrom(item, ["created_at"]))}</p>
            </div>
          ))}
          {(savedQuery.data?.items ?? []).length === 0 ? (
            <p className="rounded-lg border border-dashed border-border p-4 text-center text-[11px] text-muted-foreground">No responses have been saved.</p>
          ) : null}
        </div>
      </Card>
    );
  }

  function renderDiagnosticsView() {
    const data = diagnosticsQuery.data;
    return (
      <div className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <MiniStat label="Conversations" value={String(data?.conversation_count ?? "â€”")} />
          <MiniStat label="Messages" value={String(data?.message_count ?? "â€”")} />
          <MiniStat label="Retrieval requests" value={String(data?.retrieval_request_count ?? "â€”")} />
          <MiniStat label="Tool executions" value={String(data?.tool_execution_count ?? "â€”")} tone="ai" />
          <MiniStat label="Avg retrieval" value={`${Math.round(data?.average_retrieval_ms ?? 0)} ms`} />
          <MiniStat label="Avg generation" value={`${Math.round(data?.average_generation_ms ?? 0)} ms`} />
          <MiniStat label="Avg validation" value={`${Math.round(data?.average_validation_ms ?? 0)} ms`} />
          <MiniStat label="Avg total" value={`${Math.round(data?.average_total_ms ?? 0)} ms`} tone="ai" />
        </div>
        <Card className="p-4">
          <p className="text-sm font-semibold text-foreground">Assistant runtime</p>
          <div className="mt-3 grid gap-2 text-[11px] sm:grid-cols-2">
            <div><span className="text-muted-foreground">Provider model: </span><span className="text-foreground">{data?.provider_model ?? "â€”"}</span></div>
            <div><span className="text-muted-foreground">Prompt version: </span><span className="text-foreground">{data?.prompt_version ?? "â€”"}</span></div>
            <div><span className="text-muted-foreground">Calculation version: </span><span className="text-foreground">{data?.calculation_version ?? "â€”"}</span></div>
            <div><span className="text-muted-foreground">Context limit: </span><span className="tabular-nums text-foreground">{data?.context_limit ?? "â€”"}</span></div>
            <div><span className="text-muted-foreground">Rate limit/min: </span><span className="tabular-nums text-foreground">{data?.request_limit_per_minute ?? "â€”"}</span></div>
            <div><span className="text-muted-foreground">Max input chars: </span><span className="tabular-nums text-foreground">{data?.max_input_chars ?? "â€”"}</span></div>
            <div><span className="text-muted-foreground">Timeouts: </span><span className="tabular-nums text-foreground">{data?.timeout_events ?? "â€”"}</span></div>
            <div><span className="text-muted-foreground">Cancellations: </span><span className="tabular-nums text-foreground">{data?.cancellation_events ?? "â€”"}</span></div>
          </div>
          <div className="mt-4 flex flex-wrap gap-1.5">
            {(capabilitiesQuery.data?.tools ?? []).map((tool) => (
              <Badge key={tool} variant="ai">{tool}</Badge>
            ))}
          </div>
          {(data?.limitations ?? []).length > 0 ? (
            <div className="mt-4 space-y-1 rounded-lg bg-muted/40 p-3">
              {data?.limitations.map((item) => (
                <p key={item} className="text-[10px] leading-relaxed text-muted-foreground">{item}</p>
              ))}
            </div>
          ) : null}
        </Card>
      </div>
    );
  }

  if (!canRead) {
    return (
      <Card className="p-6">
        <p className="text-sm font-semibold text-foreground">Assistant access is restricted</p>
        <p className="mt-2 text-[12px] leading-relaxed text-muted-foreground">
          Your role does not include assistant read access. No conversation, evidence, or response is shown.
        </p>
      </Card>
    );
  }

  return (
    <div className="space-y-4" data-testid="assistant-workspace">
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <MiniStat label="Conversations" value={String(summaryQuery.data?.conversation_count ?? "â€”")} />
        <MiniStat label="Assistant responses" value={String(summaryQuery.data?.assistant_message_count ?? "â€”")} />
        <MiniStat label="Supported" value={String(summaryQuery.data?.supported_responses ?? "â€”")} tone="ai" />
        <MiniStat label="Saved" value={String(summaryQuery.data?.saved_responses ?? "â€”")} />
      </div>

      <div className="flex flex-wrap items-center gap-2">
        {VIEWS.map((item) => (
          <Button
            key={item.id}
            variant={view === item.id ? "default" : "ghost"}
            size="sm"
            disabled={(item.id === "diagnostics" && !canDiagnostics) || (item.id === "activity" && !canRead) || (item.id === "saved" && !canRead)}
            onClick={() => changeView(item.id)}
          >
            {item.label}
          </Button>
        ))}
        <Button variant="outline" size="sm" className="lg:hidden" onClick={() => setMobilePanel("conversations")}>
          <Menu className="h-3.5 w-3.5" /> Conversations
        </Button>
        <Button variant="outline" size="sm" className="xl:hidden" onClick={() => setMobilePanel("details")}>
          <FileSearch className="h-3.5 w-3.5" /> Details
        </Button>
      </div>

      <div className="flex items-start gap-2 rounded-lg border border-indigo-200 bg-ai-soft/60 p-3 text-[11px] leading-relaxed text-foreground" role="note" data-testid="assistant-synthetic-notice">
        <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-accent" />
        <span>{ASSISTANT_SYNTHETIC_NOTICE}</span>
      </div>

      <div className="grid min-h-[640px] gap-4 lg:grid-cols-[240px_minmax(0,1fr)] xl:grid-cols-[240px_minmax(0,1fr)_320px]">
        <Card className="hidden min-h-0 flex-col lg:flex">{renderConversationList()}</Card>

        <Card className="flex min-h-0 min-w-0 flex-col">
          <div className="flex flex-wrap items-start justify-between gap-3 border-b border-border p-4">
            <div className="min-w-0">
              <p className="flex items-center gap-2 text-sm font-semibold text-foreground">
                <Bot className="h-4 w-4 text-accent" />
                {activeConversation?.title ?? "Financial assistant"}
              </p>
              <p className="mt-1 text-[11px] text-muted-foreground">
                {conversationId ? `${messages.length} persisted messages Â· versioned responses` : "Persistent, evidence-grounded financial Q&A"}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-1.5">
              {activeConversation?.pinned ? <Badge variant="ai"><Pin className="h-3 w-3" /> Pinned</Badge> : null}
              {activeConversation?.archived ? <Badge variant="neutral">Archived</Badge> : null}
              {conversationId && canManage ? (
                <>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => void patchConversation.mutateAsync({ conversationId, payload: { pinned: !activeConversation?.pinned } })}
                  >
                    <Pin className="h-3.5 w-3.5" /> Pin
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => void patchConversation.mutateAsync({ conversationId, payload: { archived: !activeConversation?.archived } })}
                  >
                    <Archive className="h-3.5 w-3.5" /> Archive
                  </Button>
                  <Button variant="ghost" size="sm" onClick={() => void handleDelete()}>
                    <Trash2 className="h-3.5 w-3.5" /> Delete
                  </Button>
                </>
              ) : null}
            </div>
          </div>

          {contextEntries.length > 0 ? (
            <div className="flex flex-wrap gap-1.5 border-b border-border p-3">
              {contextEntries.map((entry) => (
                <Badge key={`${entry.label}-${entry.value}`} variant="primary">
                  {entry.label}: <span className="max-w-[180px] truncate font-mono">{entry.value}</span>
                </Badge>
              ))}
            </div>
          ) : null}

          <div className="thin-scrollbar min-h-0 flex-1 overflow-y-auto p-4">
            {view === "activity" ? renderActivityView() : null}
            {view === "saved" ? renderSavedView() : null}
            {view === "diagnostics" ? renderDiagnosticsView() : null}
            {view === "conversation" ? (
              <div className="space-y-3">
                {messagesQuery.isError ? (
                  <div className="rounded-lg border border-destructive/30 bg-destructive/5 p-3 text-[11px] text-destructive">
                    Conversation messages could not be loaded. No local replacement data is shown.
                  </div>
                ) : null}
                {messages.length === 0 ? (
                  <div className="rounded-xl border border-dashed border-border p-6 text-center">
                    <Sparkles className="mx-auto h-5 w-5 text-accent" />
                    <p className="mt-2 text-sm font-semibold text-foreground">Start a financial investigation</p>
                    <p className="mx-auto mt-1 max-w-lg text-[11px] leading-relaxed text-muted-foreground">
                      Ask about settlement variance, payment failures, refund impacts, invoice aging or document evidence. Answers are grounded in merchant-scoped records and review-only.
                    </p>
                    <div className="mt-4 flex flex-wrap justify-center gap-1.5">
                      {[
                        "Why did today's payout differ from expected?",
                        "Which refunds affected this settlement?",
                        "Summarize overdue invoices with evidence.",
                      ].map((question) => (
                        <Button key={question} variant="outline" size="sm" disabled={!canConverse} onClick={() => setInput(question)}>
                          {question}
                        </Button>
                      ))}
                    </div>
                  </div>
                ) : (
                  messages.map((message) => (
                    <AssistantMessageCard
                      key={message.id}
                      message={message}
                      onFeedback={(target, helpful) => {
                        void sendMessage.mutateAsync({ messageId: target.id, payload: { helpful, note: null } });
                      }}
                      onSave={(target) => {
                        void saveResponse.mutateAsync({ messageId: target.id, saved: !target.saved });
                      }}
                      onRegenerate={(target) => {
                        void regenerateMessage.mutateAsync(target.id).then(() => invalidateAssistant());
                      }}
                      onFollowUp={(question) => { void submitContent(question); }}
                      onShowEvidence={(target) => {
                        setSelectedEvidenceMessageId(target.id);
                        setMobilePanel("details");
                      }}
                    />
                  ))
                )}
                {streaming ? (
                  <div className="mr-4 flex items-center gap-2 rounded-lg border border-indigo-200 bg-ai-soft/50 p-3 text-[11px] text-accent" data-testid="assistant-stream-status">
                    <WandSparkles className="h-3.5 w-3.5 animate-pulse" />
                    {streamStage ? streamStage.replaceAll("_", " ") : "Working"}
                    {streamRequestId ? <span className="break-all font-mono text-[10px] text-muted-foreground">{streamRequestId.slice(0, 12)}</span> : null}
                  </div>
                ) : null}
              </div>
            ) : null}
          </div>

          {view === "conversation" ? (
            <form ref={formRef} onSubmit={(event) => void submit(event)} className="border-t border-border p-4">
              <details className="mb-3 rounded-lg border border-border bg-muted/20 p-3">
                <summary className="cursor-pointer text-[11px] font-semibold text-foreground">Context &amp; attachments</summary>
                <div className="mt-3 grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
                  {CONTEXT_FIELDS.map((field) => (
                    <label key={`${field.key}-${search}`} className="space-y-1">
                      <span className="text-[10px] text-muted-foreground">{field.label}</span>
                      <Input
                        name={field.key}
                        className="h-8 text-[11px]"
                        placeholder={field.placeholder}
                        defaultValue={typeof context[field.key] === "string" ? String(context[field.key]) : ""}
                      />
                    </label>
                  ))}
                  <label className="space-y-1">
                    <span className="text-[10px] text-muted-foreground">Period start</span>
                    <Input
                      name="period_start"
                      type="date"
                      className="h-8 text-[11px]"
                      defaultValue={context.period_start ?? ""}
                    />
                  </label>
                  <label className="space-y-1">
                    <span className="text-[10px] text-muted-foreground">Period end</span>
                    <Input
                      name="period_end"
                      type="date"
                      className="h-8 text-[11px]"
                      defaultValue={context.period_end ?? ""}
                    />
                  </label>
                  <label className="space-y-1 sm:col-span-2 xl:col-span-3">
                    <span className="text-[10px] text-muted-foreground">Additional references (comma separated)</span>
                    <Input
                      name="references"
                      className="h-8 text-[11px]"
                      defaultValue={(context.references ?? []).join(", ")}
                    />
                  </label>
                </div>
              </details>

              <textarea
                aria-label="Ask the assistant"
                data-testid="assistant-input"
                value={input}
                disabled={!canConverse || busy}
                onChange={(event) => setInput(event.target.value)}
                placeholder={canConverse ? "Ask a financial question grounded in authoritative recordsâ€¦" : "Your role can read assistant responses but cannot generate new ones."}
                className="min-h-20 w-full resize-y rounded-lg border border-border bg-card p-3 text-[12px] leading-relaxed text-foreground outline-none placeholder:text-muted-foreground focus:ring-2 focus:ring-ring/30 disabled:cursor-not-allowed disabled:opacity-60"
              />
              <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <NativeSelect
                    aria-label="Retrieval strategy"
                    value={strategy}
                    onChange={(event) => setStrategy(event.target.value as NonNullable<AssistantMessageInput["strategy"]>)}
                    className="h-8 text-[11px]"
                  >
                    <option value="auto">Auto retrieval</option>
                    <option value="exact">Exact</option>
                    <option value="keyword">Keyword</option>
                    <option value="semantic">Semantic</option>
                    <option value="hybrid">Hybrid</option>
                  </NativeSelect>
                  <NativeSelect
                    aria-label="Response depth"
                    value={depth}
                    onChange={(event) => setDepth(event.target.value as typeof depth)}
                    className="h-8 text-[11px]"
                  >
                    <option value="auto">Auto depth</option>
                    <option value="concise">Concise</option>
                    <option value="detailed">Detailed</option>
                    <option value="deep_analysis">Deep analysis</option>
                  </NativeSelect>
                  <NativeSelect
                    aria-label="Response mode"
                    value={mode}
                    onChange={(event) => setMode(event.target.value as "stream" | "send")}
                    className="h-8 text-[11px]"
                  >
                    <option value="stream">Stream stages</option>
                    <option value="send">Single response</option>
                  </NativeSelect>
                </div>
                <div className="flex items-center gap-2">
                  {streaming ? (
                    <Button type="button" variant="outline" size="sm" onClick={() => void cancelStream()}>
                      <CircleStop className="h-3.5 w-3.5" /> Cancel
                    </Button>
                  ) : null}
                  <Button type="submit" size="sm" disabled={!canConverse || !input.trim() || busy} data-testid="assistant-submit">
                    <Send className="h-3.5 w-3.5" /> Ask assistant
                  </Button>
                </div>
              </div>
              <p className="mt-2 text-[10px] leading-relaxed text-muted-foreground">
                The assistant can read merchant-owned evidence through allowlisted tools only. It cannot execute payments, refunds, settlements, exports or configuration changes.
              </p>
            </form>
          ) : null}
        </Card>

        <Card className="hidden min-h-0 flex-col xl:flex">
          <div className="border-b border-border p-4">
            <p className="text-sm font-semibold text-foreground">Response evidence</p>
            <p className="mt-1 text-[11px] text-muted-foreground">Citations, calculations and deterministic charts</p>
          </div>
          <div className="thin-scrollbar min-h-0 flex-1 overflow-y-auto p-4">{renderDetails()}</div>
        </Card>
      </div>

      <Sheet open={mobilePanel === "conversations"} onOpenChange={(open) => setMobilePanel(open ? "conversations" : "none")}>
        <SheetContent side="left" className="p-0">
          <SheetHeader>
            <SheetTitle>Conversations</SheetTitle>
          </SheetHeader>
          <SheetBody className="p-2">{renderConversationList()}</SheetBody>
        </SheetContent>
      </Sheet>

      <Sheet open={mobilePanel === "details"} onOpenChange={(open) => setMobilePanel(open ? "details" : "none")}>
        <SheetContent side="right">
          <SheetHeader>
            <SheetTitle>Response evidence</SheetTitle>
          </SheetHeader>
          <SheetBody>{renderDetails()}</SheetBody>
        </SheetContent>
      </Sheet>
    </div>
  );
}
