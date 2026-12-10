import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { API_BASE_URL, setCsrfToken } from "@/lib/api/client";
import {
  AI_SYNTHETIC_NOTICE,
  aiGenerateSchema,
  aiResponseSchema,
  aiStreamEventSchema,
  generateAI,
  listAIRequests,
  patchAIConfiguration,
  streamAI,
} from "@/lib/api/ai";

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

const responsePayload = {
  synthetic_data_notice: AI_SYNTHETIC_NOTICE,
  request_id: "req_1",
  status: "completed",
  category: "financial_question",
  model_id: "gemini-3.8-flash",
  generated_explanation: "The payout difference is explained by refunds and fees.",
  generated_explanation_authoritative: false,
  financial_claims: [],
  calculation_trace: {
    calculation_version: "ai-trace-v1",
    authority: "PostgreSQL",
    entries: [{ label: "Net payout", value_paise: 125_000, calculation: "gross - refunds - fees", source_refs: ["settle_1"] }],
    residual_paise: null,
    limitations: ["Informational only"],
  },
  evidence: [
    {
      ref: "E1",
      kind: "settlement",
      label: "Settlement",
      source_path: "/settlements/settle_1",
      record_id: "settle_1",
      verified: true,
      amount_paise: 125_000,
      description: "Authoritative payout record",
    },
  ],
  evidence_status: "verified",
  limitations: ["Not tax advice"],
  unsupported_claims_removed: ["[12] fake total"],
  usage: { input_tokens: 20, output_tokens: 12, total_tokens: 32, tokens_estimated: false },
  prompt_version: "ai-financial-v1",
  latency_ms: 120,
  checked_at: "2026-11-29T08:00:00Z",
};

describe("AI intelligence API client", () => {
  beforeEach(() => {
    fetchMock.mockReset();
    setCsrfToken("node-test-csrf");
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("validates the exact synthetic notice and structured response contract", () => {
    expect(responsePayload.synthetic_data_notice).toBe(
      "Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.",
    );
    expect(aiResponseSchema.safeParse(responsePayload).success).toBe(true);
    expect(
      aiGenerateSchema.safeParse({ prompt: "Explain this payout", category: "payout_explanation" }).success,
    ).toBe(true);
    expect(aiGenerateSchema.safeParse({ prompt: "ab", merchant_id: "other" }).success).toBe(false);
  });

  it("uses authoritative AI paths and sends CSRF-protected mutation bodies", async () => {
    fetchMock.mockResolvedValue(jsonResponse(responsePayload));
    await generateAI({ prompt: "Explain this payout" });
    expect(lastCall()).toMatchObject({
      url: `${API_BASE_URL}/api/v1/ai/generate`,
      init: { method: "POST" },
    });
    expect((lastCall().init.headers as Record<string, string>)["X-CSRF-Token"]).toBe("node-test-csrf");
    expect(JSON.parse(String(lastCall().init.body))).toEqual({ prompt: "Explain this payout" });

    const configPayload = {
      synthetic_data_notice: AI_SYNTHETIC_NOTICE,
      enabled: true,
      model_id: "gemini-3.8-flash",
      temperature: 0.1,
      max_output_tokens: 1024,
      evidence_limit: 5,
      tools_enabled: true,
      document_analysis_enabled: true,
      streaming_enabled: true,
      prompt_version: "ai-financial-v1",
      updated_at: null,
      effective_source: "database",
    };
    fetchMock.mockResolvedValue(jsonResponse(configPayload));
    await patchAIConfiguration({ enabled: false });
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/ai/config`);
    expect(lastCall().init.method).toBe("PATCH");
    expect(JSON.parse(String(lastCall().init.body))).toEqual({ enabled: false });
  });

  it("maps request filters to backend snake_case query names", async () => {
    fetchMock.mockResolvedValue(
      jsonResponse({ synthetic_data_notice: AI_SYNTHETIC_NOTICE, items: [], total: 0, page: 2, page_size: 10 }),
    );
    await listAIRequests({ page: 2, page_size: 10, status: "completed", category: "financial_question" });
    const url = new URL(lastCall().url);
    expect(url.pathname).toBe("/api/v1/ai/requests");
    expect(Object.fromEntries(url.searchParams)).toEqual({
      page: "2",
      page_size: "10",
      status: "completed",
      category: "financial_question",
    });
  });

  it("parses SSE frames and ignores malformed events", async () => {
    const started = {
      synthetic_data_notice: AI_SYNTHETIC_NOTICE,
      event: "started",
      request_id: "req_stream",
      text: "started",
    };
    const delta = { ...started, event: "delta", text: "Authoritative figures stay separate." };
    const completed = { ...started, event: "completed", status: "completed", text: "done" };
    fetchMock.mockResolvedValue(
      sseResponse([
        `event: started\ndata: ${JSON.stringify(started)}\n\n`,
        `event: delta\ndata: ${JSON.stringify(delta)}\n\n`,
        "data: {broken}\n\n",
        `event: completed\ndata: ${JSON.stringify(completed)}\n\n`,
      ]),
    );
    const events: string[] = [];
    await streamAI({ prompt: "Stream a payout explanation" }, (event) => {
      expect(aiStreamEventSchema.safeParse(event).success).toBe(true);
      events.push(event.event);
    });
    expect(events).toEqual(["started", "delta", "completed"]);
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/ai/stream`);
  });
});
