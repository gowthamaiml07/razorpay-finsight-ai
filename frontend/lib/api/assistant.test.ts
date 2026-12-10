import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { API_BASE_URL, setCsrfToken } from "@/lib/api/client";
import {
  ASSISTANT_STAGES,
  ASSISTANT_SYNTHETIC_NOTICE,
  cancelAssistantRequest,
  createAssistantConversation,
  exportAssistantConversation,
  getAssistantCapabilities,
  getAssistantSummary,
  sendAssistantMessage,
  streamAssistantMessage,
} from "@/lib/api/assistant";

const fetchMock = vi.fn();

function jsonResponse(data: unknown, ok = true, status = 200) {
  return { ok, status, json: async () => data };
}

function lastCall() {
  const call = fetchMock.mock.calls.at(-1);
  if (!call) throw new Error("fetch was not called");
  return { url: String(call[0]), init: call[1] as RequestInit };
}

function sseResponse(frames: string[]) {
  const encoder = new TextEncoder();
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const frame of frames) controller.enqueue(encoder.encode(frame));
      controller.close();
    },
  });
  return { ok: true, status: 200, body: stream };
}

const messagePayload = {
  notice: ASSISTANT_SYNTHETIC_NOTICE,
  id: "msg_1",
  conversation_id: "conv_1",
  role: "assistant",
  content: "The recorded payout difference is explained by fees and refunds.",
  status: "supported",
  structured_response: {
    answer_status: "supported",
    answer_summary: "The payout reconciles.",
    detailed_explanation: "The payout difference is explained by fees and refunds.",
    findings: [],
    monetary_values: [],
    financial_period: {},
    evidence: [],
    citations: [],
    calculation_trace: null,
    charts: [],
    missing_evidence: [],
    conflicts: [],
    suggested_followups: [],
    limitations: [ASSISTANT_SYNTHETIC_NOTICE],
    validation: { deterministic_tool_count: 1 },
    retrieval_request_id: "req_1",
    rag_request_id: "rag_1",
    provider_model: "test-model",
    data_cutoff: null,
  },
  evidence: [],
  retrieval_request_id: "req_1",
  financial_period: {},
  data_cutoff: null,
  model_id: "test-model",
  usage: {},
  latency: {},
  response_version: 1,
  parent_message_id: null,
  saved: false,
  created_at: "2026-11-30T00:00:00Z",
};

const conversationPayload = {
  notice: ASSISTANT_SYNTHETIC_NOTICE,
  id: "conv_1",
  title: "Settlement review",
  pinned: false,
  archived: false,
  context: {},
  preferences: {},
  message_count: 1,
  last_message_at: "2026-11-30T00:00:00Z",
  data_cutoff: "2026-11-30T00:00:00Z",
  created_at: "2026-11-30T00:00:00Z",
  updated_at: "2026-11-30T00:00:00Z",
};

const summaryPayload = {
  notice: ASSISTANT_SYNTHETIC_NOTICE,
  conversation_count: 1,
  message_count: 2,
  assistant_message_count: 1,
  supported_responses: 1,
  insufficient_evidence_responses: 0,
  failed_responses: 0,
  cancelled_responses: 0,
  saved_responses: 0,
  latest_conversation_at: "2026-11-30T00:00:00Z",
  data_cutoff: "2026-11-30T00:00:00Z",
  version: "1.0.0-phase21",
};

const cancelPayload = {
  notice: ASSISTANT_SYNTHETIC_NOTICE,
  request_id: "req 1",
  status: "cancelled" as const,
  checked_at: "2026-11-30T00:00:00Z",
};

const capabilitiesPayload = {
  notice: ASSISTANT_SYNTHETIC_NOTICE,
  version: "1.0.0-phase21",
  provider_model: null,
  calculation_version: "ai-calculation-v1",
  tools: ["get_dashboard_summary"],
  tool_count: 1,
  conversation_persistence: true,
  bounded_memory: true,
  streaming: true,
  cancellable: true,
  regeneration: true,
  saved_responses: true,
  feedback: true,
  export_formats: ["markdown", "json"],
  mutation_tools: false,
  hidden_reasoning_stored: false,
  limitations: [],
};

describe("assistant API client", () => {
  beforeEach(() => {
    fetchMock.mockReset();
    setCsrfToken("node-test-csrf");
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("uses the exact Phase 21 notice and bounded stage list", () => {
    expect(ASSISTANT_SYNTHETIC_NOTICE).toBe(
      "Synthetic financial data. Assistant responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.",
    );
    expect(ASSISTANT_STAGES).toEqual([
      "understanding_question",
      "retrieving_financial_records",
      "searching_supporting_documents",
      "calculating_financial_results",
      "validating_evidence",
      "preparing_response",
    ]);
  });

  it("validates authoritative assistant response contracts", async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(messagePayload));
    const message = await sendAssistantMessage("conv 1", { content: "Explain this payout", strategy: "auto" });
    expect(message.notice).toBe(ASSISTANT_SYNTHETIC_NOTICE);
    expect(message.structured_response?.calculation_trace).toBeNull();

    fetchMock.mockResolvedValueOnce(jsonResponse(conversationPayload));
    const conversation = await createAssistantConversation({ title: "Settlement review" });
    expect(conversation.notice).toBe(ASSISTANT_SYNTHETIC_NOTICE);

    fetchMock.mockResolvedValueOnce(jsonResponse(capabilitiesPayload));
    const capabilities = await getAssistantCapabilities();
    expect(capabilities.version).toBe("1.0.0-phase21");
    expect(capabilities.mutation_tools).toBe(false);
  });

  it("uses authoritative paths, CSRF headers and the correct export parameter", async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(summaryPayload));
    await getAssistantSummary();
    expect(lastCall()).toMatchObject({
      url: `${API_BASE_URL}/api/v1/assistant/summary`,
      init: { method: "GET" },
    });

    fetchMock.mockResolvedValueOnce(jsonResponse(conversationPayload));
    await createAssistantConversation({ title: "Settlement review", context: { references: ["SET-1"] } });
    expect(lastCall()).toMatchObject({
      url: `${API_BASE_URL}/api/v1/assistant/conversations`,
      init: { method: "POST" },
    });
    expect((lastCall().init.headers as Record<string, string>)["X-CSRF-Token"]).toBe("node-test-csrf");
    expect(JSON.parse(String(lastCall().init.body))).toEqual({
      title: "Settlement review",
      context: { references: ["SET-1"] },
    });

    fetchMock.mockResolvedValueOnce(jsonResponse(cancelPayload));
    await cancelAssistantRequest("req 1");
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/assistant/requests/req%201/cancel`);

    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        notice: ASSISTANT_SYNTHETIC_NOTICE,
        conversation_id: "conv_1",
        format: "json",
        filename: "conversation.json",
        content: "{}",
      }),
    );
    await exportAssistantConversation("conv_1", "json");
    expect(lastCall().url).toBe(
      `${API_BASE_URL}/api/v1/assistant/conversations/conv_1/export?export_format=json`,
    );
  });

  it("rejects short assistant prompts before making a request", () => {
    expect(() => sendAssistantMessage("conv_1", { content: "ab", strategy: "auto" })).toThrow();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("parses assistant SSE stages and completion events", async () => {
    const stageEvent = {
      notice: ASSISTANT_SYNTHETIC_NOTICE,
      event: "stage",
      request_id: "req_1",
      message_id: "msg_1",
      stage: "understanding_question",
      response: null,
      error_category: null,
    };
    const completedEvent = { ...stageEvent, event: "completed", stage: null, response: messagePayload };
    fetchMock.mockResolvedValue(
      sseResponse([
        `event: started\ndata: ${JSON.stringify({ ...stageEvent, event: "started", stage: null })}\n\n`,
        `event: stage\ndata: ${JSON.stringify(stageEvent)}\n\n`,
        `event: completed\ndata: ${JSON.stringify(completedEvent)}\n\n`,
      ]),
    );
    const events: string[] = [];
    await streamAssistantMessage(
      "conv_1",
      { content: "Explain this payout", strategy: "auto" },
      (event) => events.push(event.event),
    );
    expect(events).toEqual(["started", "stage", "completed"]);
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/assistant/conversations/conv_1/stream`);
    expect((lastCall().init.headers as Record<string, string>)["X-CSRF-Token"]).toBe("node-test-csrf");
  });
});
