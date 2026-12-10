import { z } from "zod";
import { requestJson } from "@/lib/api/client";

export const RAG_SYNTHETIC_NOTICE =
  "Synthetic financial data. RAG evidence and Gemini answers are review-only demonstrations, do not create official records or execute transactions, and must never replace authoritative financial calculations.";

const record = z.record(z.string(), z.unknown());

export const retrievalStrategySchema = z.enum(["auto", "exact", "keyword", "semantic", "hybrid"]);
export const verificationFilterSchema = z.enum(["verified", "unverified", "any"]);
export const providerModeSchema = z.enum(["mock", "live"]);

export const retrievalFiltersSchema = z.object({
  source_type: z.string().nullable().optional(),
  document_ref: z.string().nullable().optional(),
  financial_ref: z.string().nullable().optional(),
  verification_status: verificationFilterSchema.default("verified"),
  period_start: z.string().nullable().optional(),
  period_end: z.string().nullable().optional(),
  currency: z.string().default("INR"),
});

export const retrievalRequestSchema = z.object({
  question: z.string().min(3).max(4000),
  strategy: retrievalStrategySchema.default("auto"),
  top_k: z.number().int().min(1).max(25).default(8),
  filters: retrievalFiltersSchema.default({ verification_status: "verified", currency: "INR" }),
});

export const knowledgeIndexRunSchema = z.object({
  source_type: z.string().max(40).nullable().optional(),
  limit: z.number().int().min(1).max(200).default(80),
  force: z.boolean().default(false),
});

export const evaluationRunRequestSchema = z.object({
  strategy: retrievalStrategySchema.nullable().optional(),
  provider_mode: providerModeSchema.default("mock"),
  limit: z.number().int().min(1).max(50).nullable().optional(),
});

const knowledgeSummarySchema = z
  .object({
    notice: z.string(),
    source_count: z.number().int(),
    chunk_count: z.number().int(),
    embedding_count: z.number().int(),
    pending_jobs: z.number().int(),
    failed_jobs: z.number().int(),
    verified_coverage: z.number(),
    stale_chunks: z.number().int(),
    embedding_model: z.string(),
    vector_dimension: z.number().int(),
    vector_backend: z.string(),
    retrieval_requests: z.number().int(),
    average_retrieval_ms: z.number(),
    citation_validation_rate: z.number(),
    index_storage_bytes: z.number().int(),
    app_version: z.string(),
  })
  .passthrough();

const knowledgeSourceSchema = z
  .object({
    id: z.string(),
    source_type: z.string(),
    source_ref: z.string(),
    document_id: z.string().nullable(),
    title: z.string(),
    source_version: z.string(),
    period_start: z.string().nullable(),
    period_end: z.string().nullable(),
    currency: z.string(),
    content_checksum: z.string(),
    verification_status: z.string(),
    index_status: z.string(),
    availability: z.string(),
    chunk_count: z.number().int(),
    embedding_count: z.number().int(),
    last_indexed_at: z.string().nullable(),
    failure_code: z.string().nullable(),
    failure_message: z.string().nullable(),
    source_metadata: record,
    created_at: z.string(),
    updated_at: z.string(),
  })
  .passthrough();

const pagedSchema = <T extends z.ZodTypeAny>(item: T) =>
  z.object({
    notice: z.string(),
    items: z.array(item),
    total: z.number().int(),
    page: z.number().int(),
    page_size: z.number().int(),
  });

const knowledgeSourceListSchema = pagedSchema(knowledgeSourceSchema);

const knowledgeChunkSchema = z
  .object({
    id: z.string(),
    source_id: z.string(),
    chunk_index: z.number().int(),
    content: z.string(),
    content_checksum: z.string(),
    source_metadata: record,
    financial_refs: z.array(z.string()),
    period_start: z.string().nullable(),
    period_end: z.string().nullable(),
    currency: z.string(),
    verification_status: z.string(),
    source_authority: z.string(),
    untrusted: z.boolean(),
    chunk_size: z.number().int(),
    embedding_status: z.string(),
    embedding_model: z.string().nullable(),
    embedding_dimension: z.number().int().nullable(),
    created_at: z.string(),
  })
  .passthrough();

const knowledgeChunkListSchema = pagedSchema(knowledgeChunkSchema);

const knowledgeJobSchema = z
  .object({
    id: z.string(),
    source_id: z.string().nullable(),
    status: z.string(),
    stage: z.string(),
    action: z.string(),
    progress_current: z.number().int(),
    progress_total: z.number().int(),
    attempt_count: z.number().int(),
    max_attempts: z.number().int(),
    requested_by: z.string().nullable(),
    cancel_requested: z.boolean(),
    failure_code: z.string().nullable(),
    failure_message: z.string().nullable(),
    payload: record,
    started_at: z.string().nullable(),
    completed_at: z.string().nullable(),
    created_at: z.string(),
  })
  .passthrough();

const knowledgeJobListSchema = pagedSchema(knowledgeJobSchema);

const actionResultSchema = z
  .object({
    notice: z.string(),
    sources_created: z.number().int().optional(),
    forced_jobs: z.number().int().optional(),
    jobs_enqueued: z.number().int().optional(),
    job_id: z.string().optional(),
    status: z.string().optional(),
    source_id: z.string().optional(),
    availability: z.string().optional(),
    cancel_requested: z.boolean().optional(),
  })
  .passthrough();

const embeddingStatusSchema = z
  .object({
    notice: z.string(),
    model: z.string(),
    version: z.string(),
    dimension: z.number().int(),
    vector_backend: z.string(),
    pgvector_available: z.boolean(),
    completed: z.number().int(),
    pending: z.number().int(),
    failed: z.number().int(),
    cache_entries: z.number().int(),
    cache_hits: z.number().int(),
    cache_misses: z.number().int(),
    last_embedding_at: z.string().nullable(),
    provider_mode: z.string(),
  })
  .passthrough();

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

const retrievalSchema = z
  .object({
    notice: z.string(),
    request_id: z.string(),
    question: z.string(),
    normalized_query: z.string(),
    intent: z.string(),
    strategy: z.string(),
    filters: record,
    evidence: z.array(evidenceSchema),
    exact_matches: z.array(
      z
        .object({
          entity_type: z.string(),
          entity_id: z.string(),
          reference: z.string(),
          merchant_id: z.string(),
          fields: record,
        })
        .passthrough(),
    ),
    deterministic_tool_outputs: z.array(record),
    candidate_count: z.number().int(),
    exact_count: z.number().int(),
    keyword_count: z.number().int(),
    vector_count: z.number().int(),
    selected_count: z.number().int(),
    duplicates_removed: z.number().int(),
    context_chars: z.number().int(),
    retrieval_ms: z.number().int(),
    trace: record,
  })
  .passthrough();

const ragFindingSchema = z
  .object({
    claim: z.string(),
    amount_paise: z.number().int().nullable(),
    financial_reference: z.string().nullable(),
    evidence_ids: z.array(z.string()),
  })
  .passthrough();

const ragQuerySchema = z
  .object({
    notice: z.string(),
    request_id: z.string(),
    answer_status: z.string(),
    answer_summary: z.string(),
    detailed_explanation: z.string(),
    findings: z.array(ragFindingSchema),
    monetary_values: z.array(record),
    financial_period: record,
    evidence_ids: z.array(z.string()),
    calculation_refs: z.array(z.string()),
    citations: z.array(citationSchema),
    missing_evidence: z.array(z.string()),
    conflicts: z.array(z.string()),
    data_cutoff: z.string(),
    retrieval_strategy: z.string(),
    retrieval_ms: z.number().int(),
    generation_ms: z.number().int(),
    provider_model: z.string().nullable(),
    suggested_followups: z.array(z.string()),
    limitations: z.array(z.string()),
    validation: record,
  })
  .passthrough();

const ragRequestSchema = z
  .object({
    id: z.string(),
    question: z.string(),
    normalized_query: z.string(),
    intent: z.string(),
    strategy: z.string(),
    status: z.string(),
    filters: record,
    candidate_count: z.number().int(),
    selected_count: z.number().int(),
    duplicate_count: z.number().int(),
    context_chars: z.number().int(),
    retrieval_ms: z.number().int(),
    trace: record,
    created_at: z.string(),
  })
  .passthrough();

const ragRequestListSchema = pagedSchema(ragRequestSchema);

const ragEvidenceListSchema = z
  .object({
    notice: z.string(),
    request_id: z.string(),
    items: z.array(evidenceSchema),
    total: z.number().int(),
  })
  .passthrough();

const ragAnswerSchema = z
  .object({
    id: z.string(),
    request_id: z.string(),
    status: z.string(),
    provider_model: z.string().nullable(),
    prompt_version: z.string(),
    answer: record,
    validation: record,
    context_chars: z.number().int(),
    generation_ms: z.number().int(),
    token_usage: record,
    created_at: z.string(),
  })
  .passthrough();

const ragAnswerLookupSchema = z
  .object({
    notice: z.string(),
    request_id: z.string(),
    available: z.boolean(),
    answer: ragAnswerSchema.nullable(),
  })
  .passthrough();

const ragCapabilitiesSchema = z
  .object({
    notice: z.string(),
    retrieval_strategies: z.array(z.string()),
    provider_mode: z.string(),
    embedding_model: z.string(),
    embedding_dimension: z.number().int(),
    vector_backend: z.string(),
    prompt_version: z.string(),
    calculation_version: z.string(),
    read_only: z.boolean(),
    mutations_enabled: z.boolean(),
    limitations: z.array(z.string()),
  })
  .passthrough();

const ragDiagnosticsSchema = z
  .object({
    notice: z.string(),
    vector_backend: z.string(),
    pgvector_available: z.boolean(),
    embedding_model: z.string(),
    vector_dimension: z.number().int(),
    chunking_version: z.string(),
    prompt_version: z.string(),
    calculation_version: z.string(),
    retrieval_requests: z.number().int(),
    average_retrieval_ms: z.number(),
    average_context_chars: z.number().int(),
    citation_validation_rate: z.number(),
    failed_indexing_jobs: z.number().int(),
    provider_mode: z.string(),
    limitations: z.array(z.string()),
  })
  .passthrough();

const evaluationRunSchema = z
  .object({
    id: z.string(),
    status: z.string(),
    strategy: z.string(),
    provider_mode: z.string(),
    question_count: z.number().int(),
    metrics: record,
    dataset_checksum: z.string(),
    requested_by: z.string().nullable(),
    failure_message: z.string().nullable(),
    completed_at: z.string().nullable(),
    created_at: z.string(),
  })
  .passthrough();

const evaluationRunListSchema = pagedSchema(evaluationRunSchema);

const evaluationCaseSchema = z
  .object({
    id: z.string(),
    run_id: z.string(),
    question: z.string(),
    category: z.string(),
    expected: record,
    actual: record,
    metrics: record,
    passed: z.boolean(),
    created_at: z.string(),
  })
  .passthrough();

const evaluationCaseListSchema = pagedSchema(evaluationCaseSchema);

const datasetSchema = z
  .object({
    notice: z.string(),
    version: z.string().nullable(),
    checksum: z.string(),
    case_count: z.number().int(),
    cases: z.array(record),
  })
  .passthrough();

const diagnosticsSchema = z.object({ notice: z.string() }).passthrough();

export const knowledgeSchemas = {
  summary: knowledgeSummarySchema,
  sources: knowledgeSourceListSchema,
  chunks: knowledgeChunkListSchema,
  jobs: knowledgeJobListSchema,
  embeddingStatus: embeddingStatusSchema,
  diagnostics: diagnosticsSchema,
  retrieval: retrievalSchema,
  query: ragQuerySchema,
  requests: ragRequestListSchema,
  evidence: ragEvidenceListSchema,
  answer: ragAnswerSchema,
  capabilities: ragCapabilitiesSchema,
  ragDiagnostics: ragDiagnosticsSchema,
  dataset: datasetSchema,
  evaluationRuns: evaluationRunListSchema,
  evaluationRun: evaluationRunSchema,
  evaluationCases: evaluationCaseListSchema,
  action: actionResultSchema,
};

export type RetrievalRequest = z.infer<typeof retrievalRequestSchema>;
export type RetrievalFilters = z.infer<typeof retrievalFiltersSchema>;
export type EvaluationRunRequest = z.infer<typeof evaluationRunRequestSchema>;
export type KnowledgeSummary = z.infer<typeof knowledgeSummarySchema>;
export type KnowledgeSource = z.infer<typeof knowledgeSourceSchema>;
export type KnowledgeChunk = z.infer<typeof knowledgeChunkSchema>;
export type KnowledgeJob = z.infer<typeof knowledgeJobSchema>;
export type RetrievalResult = z.infer<typeof retrievalSchema>;
export type RAGQueryResult = z.infer<typeof ragQuerySchema>;
export type RAGRequest = z.infer<typeof ragRequestSchema>;
export type RAGEvidence = z.infer<typeof evidenceSchema>;
export type RAGAnswer = z.infer<typeof ragAnswerSchema>;
export type RAGCapabilities = z.infer<typeof ragCapabilitiesSchema>;
export type RAGDiagnostics = z.infer<typeof ragDiagnosticsSchema>;
export type EvaluationRun = z.infer<typeof evaluationRunSchema>;
export type EvaluationCase = z.infer<typeof evaluationCaseSchema>;
export type RAGDataset = z.infer<typeof datasetSchema>;

function querySuffix(params: Record<string, string | number | null | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") search.set(key, String(value));
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

export function getKnowledgeSummary() {
  return requestJson("/api/v1/knowledge/summary", knowledgeSummarySchema);
}

export function listKnowledgeSources(params: {
  search?: string;
  source_type?: string;
  status?: string;
  page?: number;
  page_size?: number;
}) {
  return requestJson(`/api/v1/knowledge/sources${querySuffix(params)}`, knowledgeSourceListSchema);
}

export function getKnowledgeSource(sourceId: string) {
  return requestJson(`/api/v1/knowledge/sources/${encodeURIComponent(sourceId)}`, knowledgeSourceSchema);
}

export function listKnowledgeChunks(sourceId: string, params: { page?: number; page_size?: number }) {
  return requestJson(
    `/api/v1/knowledge/sources/${encodeURIComponent(sourceId)}/chunks${querySuffix(params)}`,
    knowledgeChunkListSchema,
  );
}

export function runKnowledgeIndex(payload: Partial<z.infer<typeof knowledgeIndexRunSchema>>) {
  return requestJson("/api/v1/knowledge/index/run", actionResultSchema, {
    method: "POST",
    body: knowledgeIndexRunSchema.parse(payload),
  });
}

export function indexKnowledgeSource(sourceId: string) {
  return requestJson(`/api/v1/knowledge/sources/${encodeURIComponent(sourceId)}/index`, actionResultSchema, {
    method: "POST",
  });
}

export function reindexKnowledgeSource(sourceId: string) {
  return requestJson(`/api/v1/knowledge/sources/${encodeURIComponent(sourceId)}/reindex`, actionResultSchema, {
    method: "POST",
  });
}

export function excludeKnowledgeSource(sourceId: string) {
  return requestJson(`/api/v1/knowledge/sources/${encodeURIComponent(sourceId)}/exclude`, actionResultSchema, {
    method: "POST",
  });
}

export function listKnowledgeJobs(params: { status?: string; page?: number; page_size?: number }) {
  return requestJson(`/api/v1/knowledge/jobs${querySuffix(params)}`, knowledgeJobListSchema);
}

export function retryKnowledgeJob(jobId: string) {
  return requestJson(`/api/v1/knowledge/jobs/${encodeURIComponent(jobId)}/retry`, actionResultSchema, { method: "POST" });
}

export function cancelKnowledgeJob(jobId: string) {
  return requestJson(`/api/v1/knowledge/jobs/${encodeURIComponent(jobId)}/cancel`, actionResultSchema, { method: "POST" });
}

export function getEmbeddingStatus() {
  return requestJson("/api/v1/knowledge/embeddings/status", embeddingStatusSchema);
}

export function getKnowledgeDiagnostics() {
  return requestJson("/api/v1/knowledge/diagnostics", diagnosticsSchema);
}

export function getKnowledgeWorkerStatus() {
  return requestJson("/api/v1/knowledge/worker/status", diagnosticsSchema);
}

export function retrieveRAG(payload: RetrievalRequest) {
  return requestJson("/api/v1/rag/retrieve", retrievalSchema, {
    method: "POST",
    body: retrievalRequestSchema.parse(payload),
  });
}

export function queryRAG(payload: RetrievalRequest) {
  return requestJson("/api/v1/rag/query", ragQuerySchema, {
    method: "POST",
    body: retrievalRequestSchema.parse(payload),
  });
}

export function listRAGRequests(params: { page?: number; page_size?: number }) {
  return requestJson(`/api/v1/rag/requests${querySuffix(params)}`, ragRequestListSchema);
}

export function getRAGRequest(requestId: string) {
  return requestJson(`/api/v1/rag/requests/${encodeURIComponent(requestId)}`, ragRequestSchema);
}

export function getRAGRequestEvidence(requestId: string) {
  return requestJson(`/api/v1/rag/requests/${encodeURIComponent(requestId)}/evidence`, ragEvidenceListSchema);
}

export async function getRAGRequestAnswer(requestId: string) {
  const payload = await requestJson(
    `/api/v1/rag/requests/${encodeURIComponent(requestId)}/answer`,
    ragAnswerLookupSchema,
  );
  return payload.answer;
}

export function getRAGCapabilities() {
  return requestJson("/api/v1/rag/capabilities", ragCapabilitiesSchema);
}

export function getRAGDiagnostics() {
  return requestJson("/api/v1/rag/diagnostics", ragDiagnosticsSchema);
}

export function getRAGDataset() {
  return requestJson("/api/v1/rag/dataset", datasetSchema);
}

export function listRAGEvaluationRuns(params: { page?: number; page_size?: number }) {
  return requestJson(`/api/v1/rag/evaluation/runs${querySuffix(params)}`, evaluationRunListSchema);
}

export function runRAGEvaluation(payload: Partial<EvaluationRunRequest>) {
  return requestJson("/api/v1/rag/evaluation/run", evaluationRunSchema, {
    method: "POST",
    body: evaluationRunRequestSchema.parse(payload),
  });
}

export function getRAGEvaluationRun(runId: string) {
  return requestJson(`/api/v1/rag/evaluation/runs/${encodeURIComponent(runId)}`, evaluationRunSchema);
}

export function listRAGEvaluationCases(runId: string, params: { page?: number; page_size?: number }) {
  return requestJson(
    `/api/v1/rag/evaluation/runs/${encodeURIComponent(runId)}/cases${querySuffix(params)}`,
    evaluationCaseListSchema,
  );
}
