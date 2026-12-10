import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  analyzeAIDocument,
  cancelAIRequest,
  getAICapabilities,
  getAIConfiguration,
  getAIDiagnostics,
  getAIModels,
  getAIRequestDetail,
  getAIStatus,
  getAITools,
  getAIUsage,
  getAIUsageTrends,
  listAIRequests,
  patchAIConfiguration,
  testAIConnection,
  type AIConfigurationPatch,
} from "@/lib/api/ai";

export const aiKeys = {
  all: ["ai-intelligence"] as const,
  status: () => [...aiKeys.all, "status"] as const,
  capabilities: () => [...aiKeys.all, "capabilities"] as const,
  models: () => [...aiKeys.all, "models"] as const,
  configuration: () => [...aiKeys.all, "configuration"] as const,
  tools: () => [...aiKeys.all, "tools"] as const,
  requests: (params: Record<string, unknown>) => [...aiKeys.all, "requests", params] as const,
  request: (requestId: string) => [...aiKeys.all, "request", requestId] as const,
  usage: (days: number) => [...aiKeys.all, "usage", days] as const,
  usageTrends: (days: number) => [...aiKeys.all, "usage-trends", days] as const,
  diagnostics: () => [...aiKeys.all, "diagnostics"] as const,
  documentAnalysis: (documentId: string) => [...aiKeys.all, "document-analysis", documentId] as const,
};

export const aiInvalidationKeys = {
  status: aiKeys.status(),
  configuration: aiKeys.configuration(),
  models: aiKeys.models(),
  usage: aiKeys.all.slice(0, 1),
  requests: [...aiKeys.all, "requests"],
  diagnostics: aiKeys.diagnostics(),
};

export const aiQueries = {
  status: () => ({ queryKey: aiKeys.status(), queryFn: getAIStatus, staleTime: 30_000 }),
  capabilities: () => ({ queryKey: aiKeys.capabilities(), queryFn: getAICapabilities, staleTime: 60_000 }),
  models: () => ({ queryKey: aiKeys.models(), queryFn: getAIModels, staleTime: 60_000 }),
  configuration: () => ({ queryKey: aiKeys.configuration(), queryFn: getAIConfiguration, staleTime: 15_000 }),
  tools: () => ({ queryKey: aiKeys.tools(), queryFn: getAITools, staleTime: 60_000 }),
  requests: (params: { page: number; page_size: number; status?: string; category?: string }) => ({
    queryKey: aiKeys.requests(params),
    queryFn: () => listAIRequests(params),
    refetchInterval: 10_000,
  }),
  request: (requestId: string) => ({
    queryKey: aiKeys.request(requestId),
    queryFn: () => getAIRequestDetail(requestId),
    enabled: Boolean(requestId),
  }),
  usage: (days: number) => ({ queryKey: aiKeys.usage(days), queryFn: () => getAIUsage(days), staleTime: 30_000 }),
  usageTrends: (days: number) => ({
    queryKey: aiKeys.usageTrends(days),
    queryFn: () => getAIUsageTrends(days),
    staleTime: 30_000,
  }),
  diagnostics: () => ({ queryKey: aiKeys.diagnostics(), queryFn: getAIDiagnostics, staleTime: 30_000 }),
};

export function useAIStatus() {
  return useQuery(aiQueries.status());
}

export function useAICapabilities() {
  return useQuery(aiQueries.capabilities());
}

export function useAIModels() {
  return useQuery(aiQueries.models());
}

export function useAIConfiguration() {
  return useQuery(aiQueries.configuration());
}

export function useAITools() {
  return useQuery(aiQueries.tools());
}

export function useAIRequests(params: { page: number; page_size: number; status?: string; category?: string }) {
  return useQuery(aiQueries.requests(params));
}

export function useAIUsage(days: number) {
  return useQuery(aiQueries.usage(days));
}

export function useAIUsageTrends(days: number) {
  return useQuery(aiQueries.usageTrends(days));
}

export function useAIDiagnostics() {
  return useQuery(aiQueries.diagnostics());
}

export function usePatchAIConfiguration() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: AIConfigurationPatch) => patchAIConfiguration(payload),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: aiKeys.configuration() }),
        queryClient.invalidateQueries({ queryKey: aiKeys.status() }),
        queryClient.invalidateQueries({ queryKey: aiKeys.diagnostics() }),
      ]);
      toast.success("AI configuration saved", {
        description: "Changes apply to this merchant only. No real payment activity was created.",
      });
    },
    onError: (error: Error) => toast.error("AI configuration was not saved", { description: error.message }),
  });
}

export function useTestAIConnection() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (model?: string) => testAIConnection(model),
    onSuccess: async (result) => {
      await queryClient.invalidateQueries({ queryKey: aiKeys.status() });
      toast[result.success ? "success" : "error"](
        result.success ? "Gemini connection verified" : "Gemini connection check failed",
        { description: `${result.model} · ${result.latency_ms} ms` },
      );
    },
    onError: (error: Error) => toast.error("Gemini connection check failed", { description: error.message }),
  });
}

export function useCancelAIRequest() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (requestId: string) => cancelAIRequest(requestId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: aiKeys.all });
      toast.success("AI request cancellation recorded");
    },
    onError: (error: Error) => toast.error("AI request could not be cancelled", { description: error.message }),
  });
}

export function useAnalyzeAIDocument() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (documentId: string) => analyzeAIDocument(documentId),
    onSuccess: async (result) => {
      await queryClient.invalidateQueries({ queryKey: aiKeys.documentAnalysis(result.document_id) });
      await queryClient.invalidateQueries({ queryKey: aiKeys.all });
    },
    onError: (error: Error) => toast.error("Document analysis failed", { description: error.message }),
  });
}
