import {
  ApiError,
  ensureCsrfToken,
  requestBaseUrl,
  requestJson,
} from "@/lib/api/client";
import { z } from "zod";

const record = z.record(z.string(), z.unknown());
const assistantDepthSchema = z.enum(["auto", "concise", "detailed", "deep_analysis"]);

export const ASSISTANT_SYNTHETIC_NOTICE =
  "Synthetic financial data. Assistant responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.";

export const ASSISTANT_STAGES = [
  "understanding_question",
  "retrieving_financial_records",
  "searching_supporting_documents",
  "calculating_financial_results",
  "validating_evidence",
  "preparing_response",
] as const;

const assistantContextSchema = z
  .object({
    settlement_id: z.string().nullable().optional(),
    transaction_id: z.string().nullable().optional(),
    payment_id: z.string().nullable().optional(),
    invoice_id: z.string().nullable().optional(),
    refund_id: z.string().nullable().optional(),
    document_id: z.string().nullable().optional(),
    report_id: z.string().nullable().optional(),
    period_start: z.string().nullable().optional(),
    period_end: z.string().nullable().optional(),
    references: z.array(z.string()).default([]),
  })
  .passthrough();

const assistantMessageInputSchema = z.object({
  content: z.string().min(3).max(12000),
  context: assistantContextSchema.optional(),
  client_request_id: z.string().max(80).optional(),
  strategy: z.enum(["auto", "exact", "keyword", "semantic", "hybrid"]).default("auto"),
  response_depth: assistantDepthSchema.optional(),
});

const assistantConversationInputSchema = z.object({
  title: z.string().max(200).nullable().optional(),
  context: assistantContextSchema.optional(),
});

const assistantConversationPatchSchema = z.object({
  title: z.string().max(200).nullable().optional(),
  pinned: z.boolean().optional(),
  archived: z.boolean().optional(),
  context: assistantContextSchema.nullable().optional(),
  response_depth: assistantDepthSchema.optional(),
  reset_context: z.boolean().optional(),
});

const citationSchema = z
  .object({
    evidence_id: z.string(),
    source_id: z.string(),
    source_type: z.string(),
    source_ref: z.string(),
    document_id: z.string().nullable(),
    page: z.number().int().nullable(),
    row: z.number().int().nullable(),
    worksheet: z.string().nullable(),
    source_url: z.string().nullable(),
    assertion: z.string().nullable(),
  })
  .passthrough();

const evidenceSchema = z
  .object({
    evidence_id: z.string(),
    chunk_id: z.string(),
    source_id: z.string(),
    source_type: z.string(),
    source_ref: z.string(),
    title: z.string(),
    excerpt: z.string(),
    financial_refs: z.array(z.string()),
    period_start: z.string().nullable(),
    period_end: z.string().nullable(),
    verification_status: z.string(),
    source_authority: z.string(),
    untrusted: z.boolean(),
    score: z.number(),
    rank: z.number().int(),
    signals: record,
    citation: citationSchema,
  })
  .passthrough();

const findingSchema = z
  .object({
    claim: z.string(),
    amount_paise: z.number().int().nullable(),
    financial_reference: z.string().nullable(),
    evidence_ids: z.array(z.string()),
  })
  .passthrough();

const calculationEntrySchema = z.object({
  label: z.string(),
  value_paise: z.number().int(),
  calculation: z.string(),
  source_refs: z.array(z.string()),
});

const calculationTraceSchema = z.object({
  calculation_version: z.string(),
  authority: z.literal("PostgreSQL"),
  entries: z.array(calculationEntrySchema),
  residual_paise: z.number().int().nullable(),
  limitations: z.array(z.string()),
});

const chartSchema = z
  .object({
    kind: z.enum([
      "payment_trend",
      "payout_comparison",
      "settlement_status",
      "payment_method",
      "refund_trend",
      "invoice_aging",
      "deduction_waterfall",
    ]),
    title: z.string(),
    labels: z.array(z.string()),
    series: z.array(record),
    table_headers: z.array(z.string()),
    table_rows: z.array(z.array(z.string())),
    limitations: z.array(z.string()),
  })
  .passthrough();

const structuredResponseSchema = z
  .object({
    answer_status: z.string(),
    answer_summary: z.string(),
    detailed_explanation: z.string(),
    findings: z.array(findingSchema),
    monetary_values: z.array(record),
    financial_period: record,
    evidence: z.array(evidenceSchema),
    citations: z.array(citationSchema),
    calculation_trace: calculationTraceSchema.nullable(),
    charts: z.array(chartSchema),
    missing_evidence: z.array(z.string()),
    conflicts: z.array(z.string()),
    suggested_followups: z.array(z.string()),
    limitations: z.array(z.string()),
    validation: record,
    retrieval_request_id: z.string().nullable(),
    rag_request_id: z.string().nullable(),
    provider_model: z.string().nullable(),
    data_cutoff: z.string().nullable(),
  })
  .passthrough();

const assistantMessageSchema = z
  .object({
    notice: z.string(),
    id: z.string(),
    conversation_id: z.string(),
    role: z.enum(["user", "assistant"]),
    content: z.string(),
    status: z.string(),
    structured_response: structuredResponseSchema.nullable(),
    evidence: z.array(evidenceSchema),
    retrieval_request_id: z.string().nullable(),
    financial_period: record,
    data_cutoff: z.string().nullable(),
    model_id: z.string().nullable(),
    usage: record,
    latency: record,
    response_version: z.number().int(),
    parent_message_id: z.string().nullable(),
    saved: z.boolean(),
    created_at: z.string(),
  })
  .passthrough();

const assistantConversationSchema = z
  .object({
    notice: z.string(),
    id: z.string(),
    title: z.string(),
    pinned: z.boolean(),
    archived: z.boolean(),
    context: record,
    preferences: record,
    message_count: z.number().int(),
    last_message_at: z.string().nullable(),
    data_cutoff: z.string().nullable(),
    created_at: z.string(),
    updated_at: z.string(),
  })
  .passthrough();

const assistantConversationListSchema = z.object({
  notice: z.string(),
  items: z.array(assistantConversationSchema),
  total: z.number().int(),
  page: z.number().int(),
  page_size: z.number().int(),
});

const assistantMessageListSchema = z.object({
  notice: z.string(),
  conversation_id: z.string(),
  items: z.array(assistantMessageSchema),
  total: z.number().int(),
  next_cursor: z.string().nullable(),
});

const assistantSummarySchema = z
  .object({
    notice: z.string(),
    conversation_count: z.number().int(),
    message_count: z.number().int(),
    assistant_message_count: z.number().int(),
    supported_responses: z.number().int(),
    insufficient_evidence_responses: z.number().int(),
    failed_responses: z.number().int(),
    cancelled_responses: z.number().int(),
    saved_responses: z.number().int(),
    latest_conversation_at: z.string().nullable(),
    data_cutoff: z.string().nullable(),
    version: z.string(),
  })
  .passthrough();

const assistantCapabilitiesSchema = z
  .object({
    notice: z.string(),
    version: z.string(),
    provider_model: z.string().nullable(),
    calculation_version: z.string(),
    tools: z.array(z.string()),
    tool_count: z.number().int(),
    conversation_persistence: z.boolean(),
    bounded_memory: z.boolean(),
    streaming: z.boolean(),
    cancellable: z.boolean(),
    regeneration: z.boolean(),
    saved_responses: z.boolean(),
    feedback: z.boolean(),
    export_formats: z.array(z.string()),
    mutation_tools: z.boolean(),
    hidden_reasoning_stored: z.boolean(),
    limitations: z.array(z.string()),
  })
  .passthrough();

const assistantDiagnosticsSchema = z
  .object({
    notice: z.string(),
    provider_model: z.string().nullable(),
    prompt_version: z.string(),
    calculation_version: z.string(),
    context_limit: z.number().int(),
    request_limit_per_minute: z.number().int(),
    max_input_chars: z.number().int(),
    conversation_count: z.number().int(),
    message_count: z.number().int(),
    retrieval_request_count: z.number().int(),
    tool_execution_count: z.number().int(),
    average_retrieval_ms: z.number(),
    average_generation_ms: z.number(),
    average_validation_ms: z.number(),
    average_total_ms: z.number(),
    timeout_events: z.number().int(),
    rate_limit_events: z.number().int(),
    cancellation_events: z.number().int(),
    limitations: z.array(z.string()),
  })
  .passthrough();

const assistantActivitySchema = z
  .object({
    notice: z.string(),
    items: z.array(record),
    total: z.number().int(),
    page: z.number().int(),
    page_size: z.number().int(),
  })
  .passthrough();

const assistantSavedSchema = z
  .object({
    notice: z.string(),
    items: z.array(record),
    total: z.number().int(),
    page: z.number().int(),
    page_size: z.number().int(),
  })
  .passthrough();

const assistantStreamEventSchema = z
  .object({
    notice: z.string(),
    event: z.enum(["started", "stage", "completed", "cancelled", "error"]),
    request_id: z.string(),
    message_id: z.string(),
    stage: z.enum(ASSISTANT_STAGES).nullable(),
    response: assistantMessageSchema.nullable(),
    error_category: z.string().nullable(),
  })
  .passthrough();

const assistantCancelSchema = z.object({
  notice: z.string(),
  request_id: z.string(),
  status: z.enum(["cancelled", "not_running"]),
  checked_at: z.string(),
});

const assistantFeedbackInputSchema = z.object({
  helpful: z.boolean(),
  note: z.string().max(1000).nullable().optional(),
});

const assistantFeedbackSchema = z.object({
  notice: z.string(),
  message_id: z.string(),
  helpful: z.boolean(),
  created_at: z.string(),
});

const assistantSaveSchema = z.object({
  notice: z.string(),
  message_id: z.string(),
  saved: z.boolean(),
});

const assistantEvidenceSchema = z.object({
  notice: z.string(),
  message_id: z.string(),
  items: z.array(evidenceSchema),
  total: z.number().int(),
});

const assistantExportSchema = z.object({
  notice: z.string(),
  conversation_id: z.string(),
  format: z.enum(["markdown", "json"]),
  filename: z.string(),
  content: z.string(),
});

export type AssistantContext = z.infer<typeof assistantContextSchema>;
export type AssistantMessageInput = z.infer<typeof assistantMessageInputSchema>;
export type AssistantConversationInput = z.infer<typeof assistantConversationInputSchema>;
export type AssistantConversationPatch = z.infer<typeof assistantConversationPatchSchema>;
export type AssistantCitation = z.infer<typeof citationSchema>;
export type AssistantEvidence = z.infer<typeof evidenceSchema>;
export type AssistantFinding = z.infer<typeof findingSchema>;
export type AssistantCalculationTrace = z.infer<typeof calculationTraceSchema>;
export type AssistantChart = z.infer<typeof chartSchema>;
export type AssistantStructuredResponse = z.infer<typeof structuredResponseSchema>;
export type AssistantMessage = z.infer<typeof assistantMessageSchema>;
export type AssistantConversation = z.infer<typeof assistantConversationSchema>;
export type AssistantConversationList = z.infer<typeof assistantConversationListSchema>;
export type AssistantMessageList = z.infer<typeof assistantMessageListSchema>;
export type AssistantSummary = z.infer<typeof assistantSummarySchema>;
export type AssistantCapabilities = z.infer<typeof assistantCapabilitiesSchema>;
export type AssistantDiagnostics = z.infer<typeof assistantDiagnosticsSchema>;
export type AssistantActivity = z.infer<typeof assistantActivitySchema>;
export type AssistantSavedResponses = z.infer<typeof assistantSavedSchema>;
export type AssistantStreamEvent = z.infer<typeof assistantStreamEventSchema>;
export type AssistantCancel = z.infer<typeof assistantCancelSchema>;
export type AssistantFeedbackInput = z.infer<typeof assistantFeedbackInputSchema>;
export type AssistantFeedback = z.infer<typeof assistantFeedbackSchema>;
export type AssistantSave = z.infer<typeof assistantSaveSchema>;
export type AssistantMessageEvidence = z.infer<typeof assistantEvidenceSchema>;
export type AssistantExport = z.infer<typeof assistantExportSchema>;

function suffix(params: Record<string, string | number | boolean | null | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    search.set(key, String(value));
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

export function getAssistantSummary() {
  return requestJson("/api/v1/assistant/summary", assistantSummarySchema);
}

export function getAssistantCapabilities() {
  return requestJson("/api/v1/assistant/capabilities", assistantCapabilitiesSchema);
}

export function getAssistantDiagnostics() {
  return requestJson("/api/v1/assistant/diagnostics", assistantDiagnosticsSchema);
}

export function getAssistantActivity(params: { page?: number; page_size?: number; action?: string } = {}) {
  return requestJson(`/api/v1/assistant/activity${suffix(params)}`, assistantActivitySchema);
}

export function getAssistantSavedResponses(params: { page?: number; page_size?: number } = {}) {
  return requestJson(`/api/v1/assistant/saved${suffix(params)}`, assistantSavedSchema);
}

export function listAssistantConversations(params: {
  page?: number;
  page_size?: number;
  search?: string;
  archived?: boolean;
} = {}) {
  return requestJson(`/api/v1/assistant/conversations${suffix(params)}`, assistantConversationListSchema);
}

export function createAssistantConversation(payload: AssistantConversationInput = {}) {
  return requestJson("/api/v1/assistant/conversations", assistantConversationSchema, {
    method: "POST",
    body: assistantConversationInputSchema.parse(payload),
  });
}

export function getAssistantConversation(conversationId: string) {
  return requestJson(
    `/api/v1/assistant/conversations/${encodeURIComponent(conversationId)}`,
    assistantConversationSchema,
  );
}

export function patchAssistantConversation(conversationId: string, payload: AssistantConversationPatch) {
  return requestJson(
    `/api/v1/assistant/conversations/${encodeURIComponent(conversationId)}`,
    assistantConversationSchema,
    { method: "PATCH", body: assistantConversationPatchSchema.parse(payload) },
  );
}

export function deleteAssistantConversation(conversationId: string) {
  return requestJson(
    `/api/v1/assistant/conversations/${encodeURIComponent(conversationId)}`,
    z.object({ notice: z.string() }).passthrough(),
    { method: "DELETE" },
  );
}

export function listAssistantMessages(conversationId: string, params: { limit?: number; cursor?: string } = {}) {
  return requestJson(
    `/api/v1/assistant/conversations/${encodeURIComponent(conversationId)}/messages${suffix(params)}`,
    assistantMessageListSchema,
  );
}

export function sendAssistantMessage(conversationId: string, payload: AssistantMessageInput) {
  return requestJson(
    `/api/v1/assistant/conversations/${encodeURIComponent(conversationId)}/messages`,
    assistantMessageSchema,
    { method: "POST", body: assistantMessageInputSchema.parse(payload) },
  );
}

export function cancelAssistantRequest(requestId: string) {
  return requestJson(
    `/api/v1/assistant/requests/${encodeURIComponent(requestId)}/cancel`,
    assistantCancelSchema,
    { method: "POST" },
  );
}

export function submitAssistantFeedback(messageId: string, payload: AssistantFeedbackInput) {
  return requestJson(
    `/api/v1/assistant/messages/${encodeURIComponent(messageId)}/feedback`,
    assistantFeedbackSchema,
    { method: "POST", body: assistantFeedbackInputSchema.parse(payload) },
  );
}

export function saveAssistantResponse(messageId: string, saved = true) {
  return requestJson(
    `/api/v1/assistant/messages/${encodeURIComponent(messageId)}/save?saved=${saved}`,
    assistantSaveSchema,
    { method: "POST" },
  );
}

export function regenerateAssistantMessage(messageId: string) {
  return requestJson(
    `/api/v1/assistant/messages/${encodeURIComponent(messageId)}/regenerate`,
    assistantMessageSchema,
    { method: "POST" },
  );
}

export function getAssistantMessageEvidence(messageId: string) {
  return requestJson(
    `/api/v1/assistant/messages/${encodeURIComponent(messageId)}/evidence`,
    assistantEvidenceSchema,
  );
}

export function exportAssistantConversation(conversationId: string, format: "markdown" | "json" = "markdown") {
  return requestJson(
    `/api/v1/assistant/conversations/${encodeURIComponent(conversationId)}/export?export_format=${format}`,
    assistantExportSchema,
  );
}

export async function streamAssistantMessage(
  conversationId: string,
  payload: AssistantMessageInput,
  onEvent: (event: AssistantStreamEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const path = `/api/v1/assistant/conversations/${encodeURIComponent(conversationId)}/stream`;
  const headers: Record<string, string> = {
    Accept: "text/event-stream",
    "Content-Type": "application/json",
    "X-Requested-With": "XMLHttpRequest",
  };
  try {
    headers["X-CSRF-Token"] = await ensureCsrfToken();
  } catch {
    throw new ApiError("A secure session could not be established. Please reload and try again.", 0, path);
  }

  let response: Response;
  try {
    response = await fetch(`${requestBaseUrl()}${path}`, {
      method: "POST",
      credentials: "include",
      cache: "no-store",
      headers,
      body: JSON.stringify(assistantMessageInputSchema.parse(payload)),
      signal,
    });
  } catch {
    throw new ApiError("Backend is unreachable. Check that the FastAPI service is running.", 0, path);
  }

  if (!response.ok) {
    let code: string | null = null;
    let message = "The assistant stream could not be started.";
    try {
      const raw = (await response.json()) as { code?: unknown; message?: unknown };
      if (typeof raw.code === "string") code = raw.code;
      if (typeof raw.message === "string") message = raw.message;
    } catch {
      message = `Assistant stream request failed with status ${response.status}.`;
    }
    throw new ApiError(message, response.status, path, code);
  }

  const reader = response.body?.getReader();
  if (!reader) throw new ApiError("The assistant stream did not provide a readable response.", response.status, path);
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const frames = buffer.split("\n\n");
    buffer = frames.pop() ?? "";
    for (const frame of frames) {
      const dataLine = frame.split("\n").find((line) => line.startsWith("data:"));
      if (!dataLine) continue;
      const raw = dataLine.slice(5).trim();
      if (!raw) continue;
      let parsed: unknown;
      try {
        parsed = JSON.parse(raw);
      } catch {
        continue;
      }
      const event = assistantStreamEventSchema.safeParse(parsed);
      if (event.success) onEvent(event.data);
    }
  }
}
