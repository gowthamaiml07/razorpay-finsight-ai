import { z } from "zod";
import { ApiError, ensureCsrfToken, requestBaseUrl, requestJson } from "@/lib/api/client";

export const AI_SYNTHETIC_NOTICE =
  "Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.";

const record = z.record(z.string(), z.unknown());

export const aiCapabilitiesSchema = z
  .object({
    synthetic_data_notice: z.string(),
    text: z.boolean(),
    structured_output: z.boolean(),
    streaming: z.boolean(),
    function_calling: z.boolean(),
    multimodal_documents: z.boolean(),
    embeddings: z.boolean(),
    full_rag: z.boolean(),
    official_tax_filing: z.boolean(),
    real_payment_execution: z.boolean(),
  })
  .passthrough();

export const aiStatusSchema = z
  .object({
    synthetic_data_notice: z.string(),
    configured: z.boolean(),
    state: z.string(),
    provider: z.string(),
    selected_model: z.string(),
    embedding_model: z.string(),
    sdk_version: z.string(),
    models_available: z.number().int(),
    streaming_enabled: z.boolean(),
    tool_calling_enabled: z.boolean(),
    mfa_available: z.boolean(),
    checked_at: z.string(),
  })
  .passthrough();

export const aiModelsSchema = z
  .object({
    synthetic_data_notice: z.string(),
    items: z.array(
      z.object({
        id: z.string(),
        display_name: z.string(),
        input_token_limit: z.number().int(),
        output_token_limit: z.number().int(),
        capabilities: z.array(z.string()),
        available: z.boolean(),
      }),
    ),
    selected_model: z.string(),
    available: z.boolean(),
  })
  .passthrough();

export const aiConfigurationSchema = z
  .object({
    synthetic_data_notice: z.string(),
    enabled: z.boolean(),
    model_id: z.string(),
    temperature: z.number(),
    max_output_tokens: z.number().int(),
    evidence_limit: z.number().int(),
    tools_enabled: z.boolean(),
    document_analysis_enabled: z.boolean(),
    streaming_enabled: z.boolean(),
    prompt_version: z.string(),
    updated_at: z.string().nullable(),
    effective_source: z.enum(["database", "environment"]),
  })
  .passthrough();

export const aiConfigurationPatchSchema = z
  .object({
    enabled: z.boolean().optional(),
    model_id: z.string().max(80).optional(),
    temperature: z.number().min(0).max(1).optional(),
    max_output_tokens: z.number().int().min(128).max(32768).optional(),
    evidence_limit: z.number().int().min(1).max(20).optional(),
    tools_enabled: z.boolean().optional(),
    document_analysis_enabled: z.boolean().optional(),
    streaming_enabled: z.boolean().optional(),
    prompt_version: z.string().max(40).optional(),
  })
  .strict();

export const aiConnectionSchema = z
  .object({
    synthetic_data_notice: z.string(),
    success: z.boolean(),
    model: z.string(),
    latency_ms: z.number().int(),
    structured_output_valid: z.boolean(),
    streaming_available: z.boolean(),
    capabilities: aiCapabilitiesSchema,
    limitations: z.array(z.string()),
    checked_at: z.string(),
  })
  .passthrough();

export const aiToolListSchema = z
  .object({
    synthetic_data_notice: z.string(),
    tools: z.array(
      z.object({
        name: z.string(),
        description: z.string(),
        permission: z.string(),
        mutates_financial_records: z.boolean(),
        accepts_merchant_id: z.boolean(),
      }),
    ),
    calculation_version: z.string(),
  })
  .passthrough();

export const aiGenerateSchema = z
  .object({
    prompt: z.string().min(3).max(12000),
    category: z.enum(["financial_question", "payout_explanation", "document_analysis", "general"]).nullable().optional(),
    document_id: z.string().max(36).nullable().optional(),
    requested_model: z.string().max(80).nullable().optional(),
  })
  .strict();

export const aiEvidenceSchema = z
  .object({
    ref: z.string(),
    kind: z.string(),
    label: z.string(),
    source_path: z.string(),
    record_id: z.string().nullable(),
    verified: z.boolean(),
    amount_paise: z.number().int().nullable(),
    description: z.string(),
  })
  .passthrough();

export const aiCalculationTraceSchema = z
  .object({
    calculation_version: z.string(),
    authority: z.literal("PostgreSQL"),
    entries: z.array(
      z.object({
        label: z.string(),
        value_paise: z.number().int(),
        calculation: z.string(),
        source_refs: z.array(z.string()),
      }),
    ),
    residual_paise: z.number().int().nullable(),
    limitations: z.array(z.string()),
  })
  .passthrough();

export const aiResponseSchema = z
  .object({
    synthetic_data_notice: z.string(),
    request_id: z.string(),
    status: z.string(),
    category: z.string(),
    model_id: z.string(),
    generated_explanation: z.string(),
    generated_explanation_authoritative: z.boolean(),
    financial_claims: z.array(record),
    calculation_trace: aiCalculationTraceSchema,
    evidence: z.array(aiEvidenceSchema),
    evidence_status: z.enum(["verified", "insufficient", "unverified"]),
    limitations: z.array(z.string()),
    unsupported_claims_removed: z.array(z.string()),
    usage: z.object({
      input_tokens: z.number().int().nullable(),
      output_tokens: z.number().int().nullable(),
      total_tokens: z.number().int().nullable(),
      tokens_estimated: z.boolean(),
    }),
    prompt_version: z.string(),
    latency_ms: z.number().int(),
    checked_at: z.string(),
  })
  .passthrough();

export const aiStreamEventSchema = z
  .object({
    synthetic_data_notice: z.string(),
    event: z.enum(["started", "delta", "completed", "error"]),
    request_id: z.string(),
    text: z.string().default(""),
    status: z.string().nullable().optional(),
    error_category: z.string().nullable().optional(),
  })
  .passthrough();

export const aiCancelSchema = z
  .object({
    synthetic_data_notice: z.string(),
    request_id: z.string(),
    status: z.enum(["cancelled", "not_running"]),
    checked_at: z.string(),
  })
  .passthrough();

export const aiRequestSchema = z
  .object({
    id: z.string(),
    category: z.string(),
    status: z.string(),
    model_id: z.string(),
    input_chars: z.number().int(),
    output_chars: z.number().int(),
    input_tokens: z.number().int(),
    output_tokens: z.number().int(),
    total_tokens: z.number().int(),
    duration_ms: z.number().int(),
    tool_calls: z.number().int(),
    retries: z.number().int(),
    error_category: z.string().nullable(),
    created_at: z.string(),
    completed_at: z.string().nullable(),
  })
  .passthrough();

export const aiRequestListSchema = z
  .object({
    synthetic_data_notice: z.string(),
    items: z.array(aiRequestSchema),
    total: z.number().int(),
    page: z.number().int(),
    page_size: z.number().int(),
  })
  .passthrough();

export const aiUsageSchema = z
  .object({
    synthetic_data_notice: z.string(),
    summary: z.object({
      request_count: z.number().int(),
      input_tokens: z.number().int(),
      output_tokens: z.number().int(),
      total_tokens: z.number().int(),
      average_latency_ms: z.number().int(),
      tool_calls: z.number().int(),
      failed_requests: z.number().int(),
    }),
    trend: z.array(record),
    by_model: z.array(record),
    by_category: z.array(record),
    cost_estimate: record,
    checked_at: z.string(),
  })
  .passthrough();

export const aiUsageTrendsSchema = z
  .object({
    synthetic_data_notice: z.string(),
    trend: z.array(record),
    by_model: z.array(record),
    by_category: z.array(record),
    checked_at: z.string(),
  })
  .passthrough();

export const aiDiagnosticsSchema = z
  .object({
    synthetic_data_notice: z.string(),
    provider: z.string(),
    configured: z.boolean(),
    sdk_version: z.string(),
    selected_model: z.string(),
    request_limits: record,
    rate_limits: record,
    cache: record,
    concurrency: record,
    error_counts: z.record(z.string(), z.number().int()),
    privacy: record,
    checked_at: z.string(),
  })
  .passthrough();

export const aiDocumentAnalysisSchema = z
  .object({
    synthetic_data_notice: z.string(),
    request_id: z.string(),
    document_id: z.string(),
    candidates: z.array(
      z.object({
        id: z.string(),
        document_id: z.string(),
        field_name: z.string(),
        candidate_value: z.string(),
        original_ocr: z.string(),
        confidence: z.string(),
        page_number: z.number().int().nullable(),
        source_reference: z.string(),
        model_id: z.string(),
        validation_status: z.string(),
        review_status: z.string(),
        created_at: z.string(),
      }),
    ),
    validation_findings: z.array(z.string()),
    evidence: z.array(aiEvidenceSchema),
    review_required: z.boolean(),
    model_id: z.string(),
    checked_at: z.string(),
  })
  .passthrough();

export type AIStatus = z.infer<typeof aiStatusSchema>;
export type AICapabilities = z.infer<typeof aiCapabilitiesSchema>;
export type AIModels = z.infer<typeof aiModelsSchema>;
export type AIConfiguration = z.infer<typeof aiConfigurationSchema>;
export type AIConfigurationPatch = z.infer<typeof aiConfigurationPatchSchema>;
export type AIConnection = z.infer<typeof aiConnectionSchema>;
export type AIToolList = z.infer<typeof aiToolListSchema>;
export type AIGenerateInput = z.infer<typeof aiGenerateSchema>;
export type AIEvidence = z.infer<typeof aiEvidenceSchema>;
export type AICalculationTrace = z.infer<typeof aiCalculationTraceSchema>;
export type AIResponse = z.infer<typeof aiResponseSchema>;
export type AIStreamEvent = z.infer<typeof aiStreamEventSchema>;
export type AICancel = z.infer<typeof aiCancelSchema>;
export type AIRequestList = z.infer<typeof aiRequestListSchema>;
export type AIUsage = z.infer<typeof aiUsageSchema>;
export type AIUsageTrends = z.infer<typeof aiUsageTrendsSchema>;
export type AIDiagnostics = z.infer<typeof aiDiagnosticsSchema>;
export type AIDocumentAnalysis = z.infer<typeof aiDocumentAnalysisSchema>;

export function getAIStatus() {
  return requestJson("/api/v1/ai/status", aiStatusSchema);
}

export function getAIModels() {
  return requestJson("/api/v1/ai/models", aiModelsSchema);
}

export function getAICapabilities() {
  return requestJson("/api/v1/ai/capabilities", aiCapabilitiesSchema);
}

export function getAIConfiguration() {
  return requestJson("/api/v1/ai/config", aiConfigurationSchema);
}

export function patchAIConfiguration(payload: AIConfigurationPatch) {
  return requestJson("/api/v1/ai/config", aiConfigurationSchema, { method: "PATCH", body: payload });
}

export function testAIConnection(model?: string) {
  const suffix = model ? `?model=${encodeURIComponent(model)}` : "";
  return requestJson(`/api/v1/ai/test-connection${suffix}`, aiConnectionSchema, { method: "POST" });
}

export function getAITools() {
  return requestJson("/api/v1/ai/tools", aiToolListSchema);
}

export function generateAI(payload: AIGenerateInput) {
  return requestJson("/api/v1/ai/generate", aiResponseSchema, { method: "POST", body: payload });
}

export function cancelAIRequest(requestId: string) {
  return requestJson(`/api/v1/ai/requests/${encodeURIComponent(requestId)}/cancel`, aiCancelSchema, {
    method: "POST",
  });
}

export function listAIRequests(params: { page: number; page_size: number; status?: string; category?: string }) {
  const search = new URLSearchParams({ page: String(params.page), page_size: String(params.page_size) });
  if (params.status) search.set("status", params.status);
  if (params.category) search.set("category", params.category);
  return requestJson(`/api/v1/ai/requests?${search.toString()}`, aiRequestListSchema);
}

export function getAIRequestDetail(requestId: string) {
  return requestJson(`/api/v1/ai/requests/${encodeURIComponent(requestId)}`, record);
}

export function getAIUsage(days = 30) {
  return requestJson(`/api/v1/ai/usage?days=${days}`, aiUsageSchema);
}

export function getAIUsageTrends(days = 30) {
  return requestJson(`/api/v1/ai/usage/trends?days=${days}`, aiUsageTrendsSchema);
}

export function getAIDiagnostics() {
  return requestJson("/api/v1/ai/diagnostics", aiDiagnosticsSchema);
}

export function analyzeAIDocument(documentId: string) {
  return requestJson(`/api/v1/ai/documents/${encodeURIComponent(documentId)}/analyze`, aiDocumentAnalysisSchema, {
    method: "POST",
  });
}

export async function streamAI(
  payload: AIGenerateInput,
  onEvent: (event: AIStreamEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const path = "/api/v1/ai/stream";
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
      body: JSON.stringify(payload),
      signal,
    });
  } catch {
    throw new ApiError("Backend is unreachable. Check that the FastAPI service is running.", 0, path);
  }

  if (!response.ok) {
    let code: string | null = null;
    let message = "The AI stream could not be started.";
    try {
      const raw = (await response.json()) as { code?: unknown; message?: unknown };
      if (typeof raw.code === "string") code = raw.code;
      if (typeof raw.message === "string") message = raw.message;
    } catch {
      message = `AI stream request failed with status ${response.status}.`;
    }
    throw new ApiError(message, response.status, path, code);
  }

  const reader = response.body?.getReader();
  if (!reader) throw new ApiError("The AI stream did not provide a readable response.", response.status, path);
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
      const event = aiStreamEventSchema.safeParse(parsed);
      if (event.success) onEvent(event.data);
    }
  }
}
