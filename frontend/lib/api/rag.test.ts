import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { API_BASE_URL, setCsrfToken } from "@/lib/api/client";
import {
  RAG_SYNTHETIC_NOTICE,
  evaluationRunRequestSchema,
  getKnowledgeSummary,
  getRAGCapabilities,
  getRAGDiagnostics,
  knowledgeSchemas,
  listKnowledgeSources,
  queryRAG,
  retrievalRequestSchema,
  retrieveRAG,
  runKnowledgeIndex,
  runRAGEvaluation,
} from "@/lib/api/rag";

const fetchMock = vi.fn();

function jsonResponse(data: unknown, ok = true, status = 200) {
  return { ok, status, json: async () => data };
}

function lastCall() {
  const call = fetchMock.mock.calls.at(-1);
  if (!call) throw new Error("fetch was not called");
  return { url: String(call[0]), init: call[1] as RequestInit };
}

const citation = {
  evidence_id: "ev_1",
  source_id: "src_1",
  source_type: "settlement",
  source_ref: "SET-2026-09-01",
  document_id: null,
  page: null,
  row: null,
  worksheet: null,
  source_url: null,
  assertion: "Net payout is 125000 paise.",
};

const retrievalPayload = {
  notice: RAG_SYNTHETIC_NOTICE,
  request_id: "req_1",
  question: "Explain SET-2026-09-01",
  normalized_query: "explain settlement SET-2026-09-01",
  intent: "settlement",
  strategy: "hybrid",
  filters: {},
  evidence: [],
  exact_matches: [],
  deterministic_tool_outputs: [],
  candidate_count: 0,
  exact_count: 0,
  keyword_count: 0,
  vector_count: 0,
  selected_count: 0,
  duplicates_removed: 0,
  context_chars: 0,
  retrieval_ms: 4,
  trace: {},
};

const queryPayload = {
  notice: RAG_SYNTHETIC_NOTICE,
  request_id: "req_1",
  answer_status: "supported",
  answer_summary: "Settlement payout is authoritative.",
  detailed_explanation: "The cited settlement record reports 125000 paise.",
  findings: [
    {
      claim: "Net payout is 125000 paise.",
      amount_paise: 125_000,
      financial_reference: "SET-2026-09-01",
      evidence_ids: ["ev_1"],
    },
  ],
  monetary_values: [],
  financial_period: {},
  evidence_ids: ["ev_1"],
  calculation_refs: [],
  citations: [citation],
  missing_evidence: [],
  conflicts: [],
  data_cutoff: "2026-11-29T00:00:00Z",
  retrieval_strategy: "hybrid",
  retrieval_ms: 4,
  generation_ms: 35,
  provider_model: "gemini-3.1-flash-lite",
  suggested_followups: [],
  limitations: [],
  validation: { citation_valid: true, unsupported_claims: 0 },
};

const summaryPayload = {
  notice: RAG_SYNTHETIC_NOTICE,
  source_count: 4,
  chunk_count: 40,
  embedding_count: 40,
  pending_jobs: 0,
  failed_jobs: 0,
  verified_coverage: 1,
  stale_chunks: 0,
  embedding_model: "gemini-embedding-001",
  vector_dimension: 768,
  vector_backend: "python_cosine_fallback",
  retrieval_requests: 3,
  average_retrieval_ms: 5,
  citation_validation_rate: 1,
  index_storage_bytes: 1024,
  app_version: "1.0.0-phase20",
};

const capabilitiesPayload = {
  notice: RAG_SYNTHETIC_NOTICE,
  retrieval_strategies: ["auto", "exact", "keyword", "semantic", "hybrid"],
  provider_mode: "live",
  embedding_model: "gemini-embedding-001",
  embedding_dimension: 768,
  vector_backend: "python_cosine_fallback",
  prompt_version: "phase20-rag-v1",
  calculation_version: "phase20-calculations-v1",
  read_only: true,
  mutations_enabled: false,
  limitations: ["Review-only evidence"],
};

const ragDiagnosticsPayload = {
  notice: RAG_SYNTHETIC_NOTICE,
  vector_backend: "python_cosine_fallback",
  pgvector_available: false,
  embedding_model: "gemini-embedding-001",
  vector_dimension: 768,
  chunking_version: "phase20-chunking-v1",
  prompt_version: "phase20-rag-v1",
  calculation_version: "phase20-calculations-v1",
  retrieval_requests: 3,
  average_retrieval_ms: 5,
  average_context_chars: 1200,
  citation_validation_rate: 1,
  failed_indexing_jobs: 0,
  provider_mode: "live",
  limitations: ["Review-only evidence"],
};

const actionPayload = {
  notice: RAG_SYNTHETIC_NOTICE,
  sources_created: 2,
  jobs_enqueued: 2,
};

const evaluationRunPayload = {
  notice: RAG_SYNTHETIC_NOTICE,
  id: "run_1",
  status: "completed",
  strategy: "hybrid",
  provider_mode: "mock",
  question_count: 24,
  metrics: { pass_rate: 1 },
  dataset_checksum: "c29a61d673423a892aca89ec645b4a3c54ec6d2fc6d1016673405e832fe3e4db",
  requested_by: null,
  failure_message: null,
  completed_at: "2026-11-29T08:00:00Z",
  created_at: "2026-11-29T07:59:00Z",
};

describe("phase 20 RAG API client", () => {
  beforeEach(() => {
    fetchMock.mockReset();
    setCsrfToken("node-test-csrf");
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("exposes the exact synthetic notice and validates request contracts", () => {
    expect(RAG_SYNTHETIC_NOTICE).toBe(
      "Synthetic financial data. RAG evidence and Gemini answers are review-only demonstrations, do not create official records or execute transactions, and must never replace authoritative financial calculations.",
    );
    const retrieval = retrievalRequestSchema.parse({ question: "Explain SET-2026-09-01" });
    expect(retrieval).toMatchObject({
      strategy: "auto",
      top_k: 8,
      filters: { verification_status: "verified", currency: "INR" },
    });
    expect(retrievalRequestSchema.safeParse({ question: "ab" }).success).toBe(false);
    expect(retrievalRequestSchema.safeParse({ question: "Explain", strategy: "graph" }).success).toBe(false);
    expect(evaluationRunRequestSchema.parse({}).provider_mode).toBe("mock");
    expect(evaluationRunRequestSchema.safeParse({ limit: 51 }).success).toBe(false);
  });

  it("validates authoritative RAG response schemas including notices", () => {
    expect(knowledgeSchemas.summary.safeParse(summaryPayload).success).toBe(true);
    expect(knowledgeSchemas.retrieval.safeParse(retrievalPayload).success).toBe(true);
    expect(knowledgeSchemas.query.safeParse(queryPayload).success).toBe(true);
    expect(knowledgeSchemas.capabilities.safeParse(capabilitiesPayload).success).toBe(true);
    expect(knowledgeSchemas.action.safeParse(actionPayload).success).toBe(true);
    expect(knowledgeSchemas.evaluationRun.safeParse(evaluationRunPayload).success).toBe(true);
    expect(knowledgeSchemas.ragDiagnostics.safeParse(ragDiagnosticsPayload).success).toBe(true);
    expect(knowledgeSchemas.diagnostics.safeParse({}).success).toBe(false);
    expect(knowledgeSchemas.retrieval.safeParse({ ...retrievalPayload, notice: undefined }).success).toBe(false);
  });

  it("uses authoritative knowledge paths and omits empty query filters", async () => {
    fetchMock.mockResolvedValue(jsonResponse({
      notice: RAG_SYNTHETIC_NOTICE,
      items: [],
      total: 0,
      page: 2,
      page_size: 20,
    }));
    await listKnowledgeSources({ search: "", status: "indexed", page: 2, page_size: 20 });
    expect(lastCall()).toMatchObject({
      url: `${API_BASE_URL}/api/v1/knowledge/sources?status=indexed&page=2&page_size=20`,
      init: { method: "GET" },
    });

    fetchMock.mockResolvedValue(jsonResponse(summaryPayload));
    await getKnowledgeSummary();
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/knowledge/summary`);

    fetchMock.mockResolvedValue(jsonResponse(ragDiagnosticsPayload));
    const diagnostics = await getRAGDiagnostics();
    expect(diagnostics.vector_backend).toBe("python_cosine_fallback");
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/rag/diagnostics`);
  });

  it("sends CSRF-protected RAG and indexing mutation bodies", async () => {
    fetchMock.mockResolvedValue(jsonResponse(retrievalPayload));
    await retrieveRAG({
      question: "Explain SET-2026-09-01",
      strategy: "auto",
      top_k: 8,
      filters: { verification_status: "verified", currency: "INR" },
    });
    expect(lastCall()).toMatchObject({
      url: `${API_BASE_URL}/api/v1/rag/retrieve`,
      init: { method: "POST" },
    });
    expect((lastCall().init.headers as Record<string, string>)["X-CSRF-Token"]).toBe("node-test-csrf");
    expect(JSON.parse(String(lastCall().init.body))).toMatchObject({
      question: "Explain SET-2026-09-01",
      strategy: "auto",
      top_k: 8,
    });

    fetchMock.mockResolvedValue(jsonResponse(queryPayload));
    await queryRAG({
      question: "Explain SET-2026-09-01",
      strategy: "exact",
      top_k: 3,
      filters: { verification_status: "verified", currency: "INR" },
    });
    expect(lastCall()).toMatchObject({ url: `${API_BASE_URL}/api/v1/rag/query`, init: { method: "POST" } });
    expect(JSON.parse(String(lastCall().init.body))).toMatchObject({ strategy: "exact", top_k: 3 });

    fetchMock.mockResolvedValue(jsonResponse(actionPayload));
    await runKnowledgeIndex({ source_type: "settlement", limit: 5, force: true });
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/knowledge/index/run`);
    expect(JSON.parse(String(lastCall().init.body))).toEqual({ source_type: "settlement", limit: 5, force: true });

    fetchMock.mockResolvedValue(jsonResponse(evaluationRunPayload));
    await runRAGEvaluation({ provider_mode: "mock", limit: 24 });
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/rag/evaluation/run`);
    expect(JSON.parse(String(lastCall().init.body))).toMatchObject({ provider_mode: "mock", limit: 24 });
  });

  it("reads capabilities through the authoritative endpoint", async () => {
    fetchMock.mockResolvedValue(jsonResponse(capabilitiesPayload));
    const result = await getRAGCapabilities();
    expect(result.vector_backend).toBe("python_cosine_fallback");
    expect(lastCall()).toMatchObject({
      url: `${API_BASE_URL}/api/v1/rag/capabilities`,
      init: { method: "GET" },
    });
  });
});
