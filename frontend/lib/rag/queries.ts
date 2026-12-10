import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  cancelKnowledgeJob,
  excludeKnowledgeSource,
  getEmbeddingStatus,
  getKnowledgeDiagnostics,
  getKnowledgeSource,
  getKnowledgeSummary,
  getKnowledgeWorkerStatus,
  getRAGCapabilities,
  getRAGDataset,
  getRAGDiagnostics,
  getRAGEvaluationRun,
  getRAGRequest,
  getRAGRequestAnswer,
  getRAGRequestEvidence,
  indexKnowledgeSource,
  listKnowledgeChunks,
  listKnowledgeJobs,
  listKnowledgeSources,
  listRAGEvaluationCases,
  listRAGEvaluationRuns,
  listRAGRequests,
  queryRAG,
  reindexKnowledgeSource,
  retryKnowledgeJob,
  retrieveRAG,
  runKnowledgeIndex,
  runRAGEvaluation,
  type EvaluationRunRequest,
  type RetrievalRequest,
} from "@/lib/api/rag";

export const ragKeys = {
  all: ["rag-intelligence"] as const,
  knowledgeSummary: () => [...ragKeys.all, "knowledge", "summary"] as const,
  sources: (params: Record<string, unknown>) => [...ragKeys.all, "knowledge", "sources", params] as const,
  source: (sourceId: string) => [...ragKeys.all, "knowledge", "source", sourceId] as const,
  chunks: (sourceId: string, params: Record<string, unknown>) =>
    [...ragKeys.all, "knowledge", "chunks", sourceId, params] as const,
  jobs: (params: Record<string, unknown>) => [...ragKeys.all, "knowledge", "jobs", params] as const,
  embeddingStatus: () => [...ragKeys.all, "knowledge", "embedding-status"] as const,
  workerStatus: () => [...ragKeys.all, "knowledge", "worker-status"] as const,
  knowledgeDiagnostics: () => [...ragKeys.all, "knowledge", "diagnostics"] as const,
  retrieval: (payload: RetrievalRequest) => [...ragKeys.all, "retrieval", payload] as const,
  requests: (params: Record<string, unknown>) => [...ragKeys.all, "requests", params] as const,
  request: (requestId: string) => [...ragKeys.all, "request", requestId] as const,
  evidence: (requestId: string) => [...ragKeys.all, "evidence", requestId] as const,
  answer: (requestId: string) => [...ragKeys.all, "answer", requestId] as const,
  capabilities: () => [...ragKeys.all, "capabilities"] as const,
  diagnostics: () => [...ragKeys.all, "diagnostics"] as const,
  dataset: () => [...ragKeys.all, "dataset"] as const,
  evaluationRuns: (params: Record<string, unknown>) => [...ragKeys.all, "evaluation", "runs", params] as const,
  evaluationRun: (runId: string) => [...ragKeys.all, "evaluation", "run", runId] as const,
  evaluationCases: (runId: string, params: Record<string, unknown>) =>
    [...ragKeys.all, "evaluation", "cases", runId, params] as const,
};

export const ragInvalidationKeys = {
  all: ragKeys.all,
  knowledge: [...ragKeys.all, "knowledge"],
  retrieval: [...ragKeys.all, "retrieval"],
  requests: [...ragKeys.all, "requests"],
  evaluation: [...ragKeys.all, "evaluation"],
};

export const ragQueries = {
  summary: () => ({ queryKey: ragKeys.knowledgeSummary(), queryFn: getKnowledgeSummary, staleTime: 15_000 }),
  sources: (params: { search?: string; source_type?: string; status?: string; page: number; page_size: number }) => ({
    queryKey: ragKeys.sources(params),
    queryFn: () => listKnowledgeSources(params),
    staleTime: 10_000,
  }),
  source: (sourceId: string) => ({
    queryKey: ragKeys.source(sourceId),
    queryFn: () => getKnowledgeSource(sourceId),
    enabled: Boolean(sourceId),
  }),
  chunks: (sourceId: string, params: { page: number; page_size: number }) => ({
    queryKey: ragKeys.chunks(sourceId, params),
    queryFn: () => listKnowledgeChunks(sourceId, params),
    enabled: Boolean(sourceId),
  }),
  jobs: (params: { status?: string; page: number; page_size: number }) => ({
    queryKey: ragKeys.jobs(params),
    queryFn: () => listKnowledgeJobs(params),
    refetchInterval: 8_000,
  }),
  embeddingStatus: () => ({ queryKey: ragKeys.embeddingStatus(), queryFn: getEmbeddingStatus, staleTime: 15_000 }),
  workerStatus: () => ({ queryKey: ragKeys.workerStatus(), queryFn: getKnowledgeWorkerStatus, staleTime: 10_000 }),
  knowledgeDiagnostics: () => ({
    queryKey: ragKeys.knowledgeDiagnostics(),
    queryFn: getKnowledgeDiagnostics,
    staleTime: 15_000,
  }),
  requests: (params: { page: number; page_size: number }) => ({
    queryKey: ragKeys.requests(params),
    queryFn: () => listRAGRequests(params),
    refetchInterval: 15_000,
  }),
  request: (requestId: string) => ({
    queryKey: ragKeys.request(requestId),
    queryFn: () => getRAGRequest(requestId),
    enabled: Boolean(requestId),
  }),
  evidence: (requestId: string) => ({
    queryKey: ragKeys.evidence(requestId),
    queryFn: () => getRAGRequestEvidence(requestId),
    enabled: Boolean(requestId),
  }),
  answer: (requestId: string) => ({
    queryKey: ragKeys.answer(requestId),
    queryFn: () => getRAGRequestAnswer(requestId),
    enabled: Boolean(requestId),
  }),
  capabilities: () => ({ queryKey: ragKeys.capabilities(), queryFn: getRAGCapabilities, staleTime: 60_000 }),
  diagnostics: () => ({ queryKey: ragKeys.diagnostics(), queryFn: getRAGDiagnostics, staleTime: 15_000 }),
  dataset: () => ({ queryKey: ragKeys.dataset(), queryFn: getRAGDataset, staleTime: 60_000 }),
  evaluationRuns: (params: { page: number; page_size: number }) => ({
    queryKey: ragKeys.evaluationRuns(params),
    queryFn: () => listRAGEvaluationRuns(params),
    refetchInterval: 15_000,
  }),
  evaluationRun: (runId: string) => ({
    queryKey: ragKeys.evaluationRun(runId),
    queryFn: () => getRAGEvaluationRun(runId),
    enabled: Boolean(runId),
  }),
  evaluationCases: (runId: string, params: { page: number; page_size: number }) => ({
    queryKey: ragKeys.evaluationCases(runId, params),
    queryFn: () => listRAGEvaluationCases(runId, params),
    enabled: Boolean(runId),
  }),
};

export function useKnowledgeSummary() {
  return useQuery(ragQueries.summary());
}

export function useKnowledgeSources(params: {
  search?: string;
  source_type?: string;
  status?: string;
  page: number;
  page_size: number;
}) {
  return useQuery(ragQueries.sources(params));
}

export function useKnowledgeSource(sourceId: string) {
  return useQuery(ragQueries.source(sourceId));
}

export function useKnowledgeChunks(sourceId: string, params: { page: number; page_size: number }) {
  return useQuery(ragQueries.chunks(sourceId, params));
}

export function useKnowledgeJobs(params: { status?: string; page: number; page_size: number }) {
  return useQuery(ragQueries.jobs(params));
}

export function useEmbeddingStatus() {
  return useQuery(ragQueries.embeddingStatus());
}

export function useKnowledgeWorkerStatus() {
  return useQuery(ragQueries.workerStatus());
}

export function useKnowledgeDiagnostics() {
  return useQuery(ragQueries.knowledgeDiagnostics());
}

export function useRAGRequests(params: { page: number; page_size: number }) {
  return useQuery(ragQueries.requests(params));
}

export function useRAGRequest(requestId: string) {
  return useQuery(ragQueries.request(requestId));
}

export function useRAGRequestEvidence(requestId: string) {
  return useQuery(ragQueries.evidence(requestId));
}

export function useRAGRequestAnswer(requestId: string) {
  return useQuery(ragQueries.answer(requestId));
}

export function useRAGCapabilities() {
  return useQuery(ragQueries.capabilities());
}

export function useRAGDiagnostics() {
  return useQuery(ragQueries.diagnostics());
}

export function useRAGDataset() {
  return useQuery(ragQueries.dataset());
}

export function useRAGEvaluationRuns(params: { page: number; page_size: number }) {
  return useQuery(ragQueries.evaluationRuns(params));
}

export function useRAGEvaluationRun(runId: string) {
  return useQuery(ragQueries.evaluationRun(runId));
}

export function useRAGEvaluationCases(runId: string, params: { page: number; page_size: number }) {
  return useQuery(ragQueries.evaluationCases(runId, params));
}

function describe(error: unknown): string {
  return error instanceof Error ? error.message : "The request failed.";
}

function useInvalidateRAG() {
  const queryClient = useQueryClient();
  return async () => {
    await queryClient.invalidateQueries({ queryKey: ragKeys.all });
  };
}

export function useRunKnowledgeIndex() {
  const invalidate = useInvalidateRAG();
  return useMutation({
    mutationFn: (payload: Partial<Parameters<typeof runKnowledgeIndex>[0]>) => runKnowledgeIndex(payload),
    onSuccess: async (result) => {
      await invalidate();
      toast.success("Knowledge indexing queued", {
        description: `${result.sources_created ?? 0} sources discovered · ${result.jobs_enqueued ?? 0} jobs enqueued`,
      });
    },
    onError: (error: unknown) => toast.error("Knowledge indexing could not start", { description: describe(error) }),
  });
}

export function useIndexKnowledgeSource() {
  const invalidate = useInvalidateRAG();
  return useMutation({
    mutationFn: (sourceId: string) => indexKnowledgeSource(sourceId),
    onSuccess: async () => {
      await invalidate();
      toast.success("Source indexing queued");
    },
    onError: (error: unknown) => toast.error("Source indexing failed", { description: describe(error) }),
  });
}

export function useReindexKnowledgeSource() {
  const invalidate = useInvalidateRAG();
  return useMutation({
    mutationFn: (sourceId: string) => reindexKnowledgeSource(sourceId),
    onSuccess: async () => {
      await invalidate();
      toast.success("Source reindexing queued");
    },
    onError: (error: unknown) => toast.error("Source reindexing failed", { description: describe(error) }),
  });
}

export function useExcludeKnowledgeSource() {
  const invalidate = useInvalidateRAG();
  return useMutation({
    mutationFn: (sourceId: string) => excludeKnowledgeSource(sourceId),
    onSuccess: async () => {
      await invalidate();
      toast.success("Source excluded from retrieval");
    },
    onError: (error: unknown) => toast.error("Source could not be excluded", { description: describe(error) }),
  });
}

export function useRetryKnowledgeJob() {
  const invalidate = useInvalidateRAG();
  return useMutation({
    mutationFn: (jobId: string) => retryKnowledgeJob(jobId),
    onSuccess: async () => {
      await invalidate();
      toast.success("Indexing job retried");
    },
    onError: (error: unknown) => toast.error("Job could not be retried", { description: describe(error) }),
  });
}

export function useCancelKnowledgeJob() {
  const invalidate = useInvalidateRAG();
  return useMutation({
    mutationFn: (jobId: string) => cancelKnowledgeJob(jobId),
    onSuccess: async () => {
      await invalidate();
      toast.success("Indexing job cancellation requested");
    },
    onError: (error: unknown) => toast.error("Job could not be cancelled", { description: describe(error) }),
  });
}

export function useRAGRetrieve() {
  const invalidate = useInvalidateRAG();
  return useMutation({
    mutationFn: (payload: RetrievalRequest) => retrieveRAG(payload),
    onSuccess: async () => invalidate(),
    onError: (error: unknown) => toast.error("Retrieval failed", { description: describe(error) }),
  });
}

export function useRAGQuery() {
  const invalidate = useInvalidateRAG();
  return useMutation({
    mutationFn: (payload: RetrievalRequest) => queryRAG(payload),
    onSuccess: async () => invalidate(),
    onError: (error: unknown) => toast.error("RAG answer failed", { description: describe(error) }),
  });
}

export function useRunRAGEvaluation() {
  const invalidate = useInvalidateRAG();
  return useMutation({
    mutationFn: (payload: Partial<EvaluationRunRequest>) => runRAGEvaluation(payload),
    onSuccess: async (result) => {
      await invalidate();
      toast.success(`Evaluation completed · ${result.id.slice(0, 8)}`, {
        description: `${result.question_count} cases · ${result.provider_mode} provider`,
      });
    },
    onError: (error: unknown) => toast.error("Evaluation failed", { description: describe(error) }),
  });
}
