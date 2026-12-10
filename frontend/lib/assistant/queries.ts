import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  createAssistantConversation,
  deleteAssistantConversation,
  exportAssistantConversation,
  getAssistantActivity,
  getAssistantCapabilities,
  getAssistantConversation,
  getAssistantDiagnostics,
  getAssistantMessageEvidence,
  getAssistantSavedResponses,
  getAssistantSummary,
  listAssistantConversations,
  listAssistantMessages,
  patchAssistantConversation,
  regenerateAssistantMessage,
  saveAssistantResponse,
  sendAssistantMessage,
  submitAssistantFeedback,
  type AssistantConversationInput,
  type AssistantConversationPatch,
  type AssistantFeedbackInput,
} from "@/lib/api/assistant";

export const assistantKeys = {
  all: ["assistant-intelligence"] as const,
  summary: () => [...assistantKeys.all, "summary"] as const,
  capabilities: () => [...assistantKeys.all, "capabilities"] as const,
  diagnostics: () => [...assistantKeys.all, "diagnostics"] as const,
  activity: (params: Record<string, unknown>) => [...assistantKeys.all, "activity", params] as const,
  saved: (params: Record<string, unknown>) => [...assistantKeys.all, "saved", params] as const,
  conversations: (params: Record<string, unknown>) => [...assistantKeys.all, "conversations", params] as const,
  conversation: (conversationId: string) => [...assistantKeys.all, "conversation", conversationId] as const,
  messages: (conversationId: string, params: Record<string, unknown>) =>
    [...assistantKeys.all, "messages", conversationId, params] as const,
  evidence: (messageId: string) => [...assistantKeys.all, "evidence", messageId] as const,
};

export const assistantInvalidationKeys = {
  all: assistantKeys.all,
  conversations: [...assistantKeys.all, "conversations"],
  conversation: [...assistantKeys.all, "conversation"],
  messages: [...assistantKeys.all, "messages"],
  evidence: [...assistantKeys.all, "evidence"],
  summary: [...assistantKeys.all, "summary"],
  diagnostics: [...assistantKeys.all, "diagnostics"],
  activity: [...assistantKeys.all, "activity"],
  saved: [...assistantKeys.all, "saved"],
};

export const assistantQueries = {
  summary: () => ({ queryKey: assistantKeys.summary(), queryFn: getAssistantSummary, staleTime: 15_000 }),
  capabilities: () => ({
    queryKey: assistantKeys.capabilities(),
    queryFn: getAssistantCapabilities,
    staleTime: 60_000,
  }),
  diagnostics: () => ({ queryKey: assistantKeys.diagnostics(), queryFn: getAssistantDiagnostics, staleTime: 15_000 }),
  activity: (params: { page: number; page_size: number; action?: string }) => ({
    queryKey: assistantKeys.activity(params),
    queryFn: () => getAssistantActivity(params),
    staleTime: 10_000,
  }),
  saved: (params: { page: number; page_size: number }) => ({
    queryKey: assistantKeys.saved(params),
    queryFn: () => getAssistantSavedResponses(params),
    staleTime: 10_000,
  }),
  conversations: (params: { page: number; page_size: number; search?: string; archived?: boolean }) => ({
    queryKey: assistantKeys.conversations(params),
    queryFn: () => listAssistantConversations(params),
    staleTime: 10_000,
  }),
  conversation: (conversationId: string) => ({
    queryKey: assistantKeys.conversation(conversationId),
    queryFn: () => getAssistantConversation(conversationId),
    enabled: Boolean(conversationId),
  }),
  messages: (conversationId: string, params: { limit: number; cursor?: string }) => ({
    queryKey: assistantKeys.messages(conversationId, params),
    queryFn: () => listAssistantMessages(conversationId, params),
    enabled: Boolean(conversationId),
  }),
  evidence: (messageId: string) => ({
    queryKey: assistantKeys.evidence(messageId),
    queryFn: () => getAssistantMessageEvidence(messageId),
    enabled: Boolean(messageId),
  }),
};

export function useAssistantSummary(enabled = true) {
  return useQuery({ ...assistantQueries.summary(), enabled });
}

export function useAssistantCapabilities(enabled = true) {
  return useQuery({ ...assistantQueries.capabilities(), enabled });
}

export function useAssistantDiagnostics(enabled = true) {
  return useQuery({ ...assistantQueries.diagnostics(), enabled });
}

export function useAssistantActivity(params: { page: number; page_size: number; action?: string }, enabled = true) {
  return useQuery({ ...assistantQueries.activity(params), enabled });
}

export function useAssistantSavedResponses(params: { page: number; page_size: number }, enabled = true) {
  return useQuery({ ...assistantQueries.saved(params), enabled });
}

export function useAssistantConversations(
  params: {
    page: number;
    page_size: number;
    search?: string;
    archived?: boolean;
  },
  enabled = true,
) {
  return useQuery({ ...assistantQueries.conversations(params), enabled });
}

export function useAssistantConversation(conversationId: string, enabled = true) {
  return useQuery({ ...assistantQueries.conversation(conversationId), enabled });
}

export function useAssistantMessages(conversationId: string, params: { limit: number; cursor?: string }, enabled = true) {
  return useQuery({ ...assistantQueries.messages(conversationId, params), enabled });
}

export function useAssistantMessageEvidence(messageId: string, enabled = true) {
  return useQuery({ ...assistantQueries.evidence(messageId), enabled });
}

function invalidateAssistant(queryClient: ReturnType<typeof useQueryClient>): void {
  void queryClient.invalidateQueries({ queryKey: assistantKeys.all, refetchType: "active" });
}

export function useCreateAssistantConversation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: AssistantConversationInput) => createAssistantConversation(payload),
    onSuccess: () => invalidateAssistant(queryClient),
    onError: (error) => toast.error("Could not create conversation", { description: String(error) }),
  });
}

export function usePatchAssistantConversation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ conversationId, payload }: { conversationId: string; payload: AssistantConversationPatch }) =>
      patchAssistantConversation(conversationId, payload),
    onSuccess: () => invalidateAssistant(queryClient),
    onError: (error) => toast.error("Could not update conversation", { description: String(error) }),
  });
}

export function useDeleteAssistantConversation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (conversationId: string) => deleteAssistantConversation(conversationId),
    onSuccess: () => {
      invalidateAssistant(queryClient);
      toast.success("Conversation deleted");
    },
    onError: (error) => toast.error("Could not delete conversation", { description: String(error) }),
  });
}

export function useSendAssistantMessage() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      conversationId,
      payload,
    }: {
      conversationId: string;
      payload: Parameters<typeof sendAssistantMessage>[1];
    }) => sendAssistantMessage(conversationId, payload),
    onSuccess: () => invalidateAssistant(queryClient),
    onError: (error) => toast.error("Could not send message", { description: String(error) }),
  });
}

export function useAssistantFeedback() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ messageId, payload }: { messageId: string; payload: AssistantFeedbackInput }) =>
      submitAssistantFeedback(messageId, payload),
    onSuccess: () => {
      invalidateAssistant(queryClient);
      toast.success("Feedback recorded");
    },
    onError: (error) => toast.error("Could not record feedback", { description: String(error) }),
  });
}

export function useSaveAssistantResponse() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ messageId, saved }: { messageId: string; saved: boolean }) => saveAssistantResponse(messageId, saved),
    onSuccess: (result) => {
      invalidateAssistant(queryClient);
      toast.success(result.saved ? "Response saved" : "Response removed from saved");
    },
    onError: (error) => toast.error("Could not update saved response", { description: String(error) }),
  });
}

export function useRegenerateAssistantMessage() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (messageId: string) => regenerateAssistantMessage(messageId),
    onSuccess: () => {
      invalidateAssistant(queryClient);
      toast.success("Response regenerated");
    },
    onError: (error) => toast.error("Could not regenerate response", { description: String(error) }),
  });
}

export function useExportAssistantConversation() {
  return useMutation({
    mutationFn: ({ conversationId, format }: { conversationId: string; format: "markdown" | "json" }) =>
      exportAssistantConversation(conversationId, format),
    onSuccess: (result) => {
      const blob = new Blob([result.content], { type: formatMime(result.format) });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = result.filename;
      anchor.click();
      URL.revokeObjectURL(url);
    },
    onError: (error) => toast.error("Could not export conversation", { description: String(error) }),
  });
}

function formatMime(format: "markdown" | "json"): string {
  return format === "json" ? "application/json" : "text/markdown";
}
