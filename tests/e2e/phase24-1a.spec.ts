import { mkdirSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { expect, test } from "../fixtures";

const api = "http://localhost:8010/api/v1/assistant/conversations";
const screenshotDir = "storage/screenshots/phase24_1a";
const backend = "http://localhost:8010/api/v1";

type Period = { start: string; end: string };

function independentValue<T>(metric: string, period: Period, method?: string): T {
  const python = process.env.PHASE24_E2E_PYTHON;
  if (!python || !process.env.PHASE24_E2E_ID) throw new Error("The isolated runner is required");
  const args = ["tests/phase24_1a_amount.py", metric, period.start, period.end];
  if (method) args.push(method);
  return JSON.parse(execFileSync(python, args, { encoding: "utf8", timeout: 15_000 }).trim());
}

test("retains conversation periods, adapts depth and clarifies a missing reference", async ({ page, request }, info) => {
  test.setTimeout(150_000);
  const created = await request.post(api, { data: { title: "Revenue period comparison" } });
  expect(created.status()).toBe(201);
  const { id } = await created.json() as { id: string };
  const clarify = await request.post(`${api}/${id}/messages`, {
    data: { content: "What about that settlement?" },
  });
  expect(clarify.status()).toBe(201);
  expect((await clarify.json()).status).toBe("clarification_required");

  for (const [content, response_depth] of [
    ["Show my revenue last 30 days", "concise"],
    ["Compare it with last month", "detailed"],
  ]) {
    const payload = { content, response_depth, strategy: "keyword" };
    let firstActivityMs: number | undefined;
    let message;
    if (response_depth === "detailed") {
      const origin = new URL(api).origin;
      const csrf = await request.get(`${origin}/api/v1/auth/csrf`);
      expect(csrf.ok()).toBe(true);
      const state = await request.storageState();
      const cookie = state.cookies.filter((entry) => entry.domain === "localhost").map((entry) => `${entry.name}=${entry.value}`).join("; ");
      const started = performance.now();
      const stream = await fetch(`${api}/${id}/stream`, {
        method: "POST",
        signal: AbortSignal.timeout(55_000),
        headers: {
          origin, cookie, "x-csrf-token": (await csrf.json()).csrf_token,
          "content-type": "application/json", accept: "text/event-stream",
        },
        body: JSON.stringify(payload),
      });
      expect(stream.status).toBe(200);
      const reader = stream.body!.getReader();
      const decoder = new TextDecoder();
      let frames = "";
      for (;;) {
        const chunk = await reader.read();
        if (chunk.done) break;
        frames += decoder.decode(chunk.value, { stream: true });
        if (firstActivityMs === undefined && frames.includes("event: started")) {
          firstActivityMs = Math.round(performance.now() - started);
        }
      }
      expect(firstActivityMs).toBeDefined();
      const completed = frames.split("\n").filter((line) => line.startsWith("data: "))
        .map((line) => JSON.parse(line.slice(6))).find((event) => event.event === "completed");
      expect(completed).toBeDefined();
      message = completed.response;
    } else {
      const response = await request.post(`${api}/${id}/messages`, { data: payload, timeout: 55_000 });
      expect(response.status()).toBe(201);
      message = await response.json();
    }
    expect(message.structured_response.validation.conversation_intelligence.depth).toBe(response_depth);
    expect(message.structured_response.validation.conversation_intelligence.intent).toBe("revenue");
    expect(message.structured_response.calculation_trace?.authority).toBe("PostgreSQL");
    expect(message.structured_response.validation.guard?.final_decision).toBe("ALLOW_SUPPORTED");
    expect(["gemini_generated", "gemini_repaired"]).toContain(message.structured_response.validation.answer_origin);
    const validation = message.structured_response.validation;
    const guardId = validation.guard?.validation_id;
    if (guardId) {
      const audit = await request.get(`${new URL(api).origin}/api/v1/guard/validations/${guardId}/claims?page_size=100`);
      expect(audit.ok()).toBe(true);
      const { items } = await audit.json();
      console.log(JSON.stringify({
        phase: "24.1A", diagnostic: "guard-claims", project: info.project.name, depth: response_depth,
        decision: validation.guard.final_decision, issues: items.filter((item: { reason_code?: string }) => item.reason_code).map(
          (item: { claim_type: string; status: string; reason_code: string; value_paise: number | null; expected_paise: number | null; evidence_refs: string[] }) => ({
            type: item.claim_type, status: item.status, reason: item.reason_code,
            actualPaise: item.value_paise, expectedPaise: item.expected_paise, references: item.evidence_refs?.length ?? 0,
          }),
        ),
      }));
    }
    console.log(JSON.stringify({ phase: "24.1A", project: info.project.name, status: message.status, depth: response_depth, model: message.model_id, firstActivityMs, latency: message.latency, usage: message.usage }));
  }
  const state = (await (await request.get(`${api}/${id}`)).json()).context.conversation_state;
  expect(state.period.label).toBe("rolling_30");
  expect(state.comparison.label).toBe("last_month");
  const browserFailures: string[] = [];
  page.on("pageerror", (error) => browserFailures.push(error.name));
  page.on("console", (message) => {
    if (message.type() === "error") browserFailures.push("console error");
  });
  page.on("requestfailed", (failed) => {
    if (failed.failure()?.errorText !== "net::ERR_ABORTED") {
      browserFailures.push(new URL(failed.url()).pathname);
    }
  });
  page.on("response", (response) => {
    if (response.status() >= 400) browserFailures.push(`${response.status()} ${new URL(response.url()).pathname}`);
  });
  await page.goto(`/assistant/${id}`);
  await expect(page.getByLabel("Response depth")).toBeVisible();
  const comparison = page.getByText("Compare it with last month", { exact: true });
  await expect(comparison).toBeVisible();
  const status = page.getByText(/^Guard-approved (Gemini|correction)$/).last();
  await expect(status).toBeVisible();
  await status.scrollIntoViewIfNeeded();
  expect(browserFailures).toEqual([]);
  mkdirSync(screenshotDir, { recursive: true });
  await page.screenshot({ path: `${screenshotDir}/revenue-comparison-${info.project.name}.png`, scale: "css" });
});

test("live financial answers cite independent authoritative facts at all depths", async ({ request }, info) => {
  test.skip(info.project.name !== "desktop", "Run the bounded provider scenario matrix once");
  test.setTimeout(480_000);
  const conversation = await request.post(api, { data: { title: "Live financial answer acceptance" } });
  expect(conversation.status()).toBe(201);
  const id = (await conversation.json()).id;
  const questions = [
    ["What is my revenue this month?", "auto", "revenue"],
    ["Compare it with last month.", "detailed", "revenue"],
    ["Why did it increase or decrease?", "deep_analysis", "revenue"],
    ["Which payment method contributed most?", "detailed", "revenue"],
    ["Show only UPI.", "concise", "revenue"],
    ["What was my payout last week?", "auto", "payout"],
    ["Explain the settlement deductions.", "detailed", "settlement"],
    ["Show my total refunds.", "auto", "refund"],
    ["What is my revenue this month?", "concise", "revenue"],
    ["What is my revenue this month?", "detailed", "revenue"],
    ["What is my revenue this month?", "deep_analysis", "revenue"],
  ];
  for (const [content, depth, metric] of questions) {
    const response = await request.post(`${api}/${id}/messages`, {
      data: { content, response_depth: depth, strategy: "keyword" }, timeout: 50_000,
    });
    expect(response.status(), content).toBe(201);
    const message = await response.json();
    const answer = message.structured_response;
    expect(answer, content).toBeTruthy();
    const context = (await (await request.get(`${api}/${id}`)).json()).context.conversation_state;
    const origin = answer.validation.answer_origin;
    const decision = answer.validation.guard?.final_decision;
    expect.soft(answer.validation.guard?.has_critical_failure, content).toBe(false);
    console.log(JSON.stringify({ phase: "24.1A", metric, question: content, depth, status: message.status, origin, decision, attempts: answer.validation.draft_diagnostics, model: message.model_id, latencyMs: message.latency?.total_ms, citationCount: answer.citations.length }));
    expect.soft(["gemini_generated", "gemini_repaired"], content).toContain(origin);
    expect.soft(decision, content).toBe("ALLOW_SUPPORTED");
    expect.soft(answer.citations.length, content).toBeGreaterThan(0);
    if (metric !== "settlement") {
      const expected = independentValue<number | null>(metric, context.period, context.payment_method ?? undefined);
      const current = answer.evidence.find((item: { evidence_id: string }) => item.evidence_id.endsWith(":fact-current"));
      const currentCitation = current && answer.citations.find((item: { evidence_id: string }) => item.evidence_id === current.evidence_id);
      expect.soft(current?.signals.amount_paise, content).toBe(expected);
      console.log(JSON.stringify({ phase: "24.1A", question: content, depth, expectedPaise: expected, actualPaise: current?.signals.amount_paise }));
      if (content.startsWith("What") || content.startsWith("Show")) expect.soft(currentCitation, content).toBeDefined();
      if (context.comparison && metric === "revenue") {
        const previous = answer.evidence.find((item: { evidence_id: string }) => item.evidence_id.endsWith(":fact-comparison"));
        const expectedPrevious = independentValue<number | null>(metric, context.comparison, context.payment_method ?? undefined);
        expect.soft(previous?.signals.amount_paise, content).toBe(expectedPrevious);
        if (expected !== null && expectedPrevious !== null) {
          const change = answer.evidence.find((item: { evidence_id: string }) => item.evidence_id.endsWith(":fact-change"));
          expect.soft(change?.signals.amount_paise, content).toBe(expected - expectedPrevious);
          if (/^Why|contributed most/i.test(content)) {
            const currentMethods = independentValue<Record<string, number>>("revenue_by_method", context.period);
            const previousMethods = independentValue<Record<string, number>>("revenue_by_method", context.comparison);
            const methods = [...new Set([...Object.keys(currentMethods), ...Object.keys(previousMethods)])];
            const changes = methods.map((method) => (currentMethods[method] ?? 0) - (previousMethods[method] ?? 0));
            const expectedContribution = expected < expectedPrevious ? Math.min(...changes) : Math.max(...changes);
            const contributor = answer.evidence.find((item: { evidence_id: string }) => item.evidence_id.endsWith(":fact-method-contribution"));
            expect.soft(contributor?.signals.amount_paise, content).toBe(expectedContribution);
            for (const method of methods.filter((_, index) => changes[index] === expectedContribution)) {
              expect.soft(contributor?.title, content).toContain(method);
            }
          }
        }
      }
    } else {
      const trace = answer.calculation_trace?.entries ?? [];
      const reference = answer.citations[0]?.source_url?.match(/^\/settlements\/([^/]+)(?:\/breakdown)?$/)?.[1];
      expect(reference, content).toBeTruthy();
      const expected = independentValue<number[]>("settlement", context.period, reference);
      const actual = trace.map((entry: { value_paise: number }) => entry.value_paise);
      expect.soft(actual, content).toEqual(expected);
      console.log(JSON.stringify({ phase: "24.1A", question: content, depth, expectedComponents: expected, actualComponents: actual }));
      for (const finding of answer.findings) expect.soft(trace.some((entry: { value_paise: number }) => entry.value_paise === finding.amount_paise)).toBe(true);
    }
  }
});

test("isolated simulator changes the next authoritative follow-up calculation", async ({ request }, info) => {
  test.skip(info.project.name !== "desktop", "Run the isolated simulator demonstration once");
  test.setTimeout(150_000);
  const conversation = await request.post(api, { data: { title: "Isolated simulator freshness" } });
  expect(conversation.status()).toBe(201);
  const id = (await conversation.json()).id;
  const ask = async (content: string) => {
    const response = await request.post(`${api}/${id}/messages`, {
      data: { content, response_depth: "concise", strategy: "keyword" }, timeout: 45_000,
    });
    expect(response.status()).toBe(201);
    return response.json();
  };
  const initial = await ask("Show my revenue this month.");
  const initialAnswer = initial.structured_response;
  const period = initialAnswer.financial_period;
  const before = independentValue<number | null>("revenue", period);
  expect(initialAnswer.calculation_trace.entries[0].value_paise).toBe(before);
  const baseline = (await (await request.get(`${backend}/events/status`)).json()).last_published_sequence;
  try {
    const started = await request.post(`${backend}/simulation/start`, { data: { speed: 5, max_transactions: 20 } });
    expect(started.ok()).toBe(true);
    let captureSequence: number | undefined;
    await expect.poll(async () => {
      const recent = await request.get(`${backend}/events/recent?event_type=payment.captured`);
      expect(recent.ok()).toBe(true);
      const events = (await recent.json()).items as { event_sequence: number }[];
      captureSequence = events.find((event) => event.event_sequence > baseline)?.event_sequence;
      return captureSequence ?? 0;
    }, { timeout: 25_000 }).toBeGreaterThan(baseline);
    expect((await request.post(`${backend}/simulation/pause`)).ok()).toBe(true);
    const after = independentValue<number | null>("revenue", period);
    expect(after).not.toBe(before);
    const updated = await ask("Show this amount again.");
    const answer = updated.structured_response;
    expect(answer.calculation_trace.entries[0].value_paise).toBe(after);
    expect(answer.validation.guard.final_decision).toBe("ALLOW_SUPPORTED");
    expect(answer.limitations.join(" ")).toContain("Previous answer snapshot:");
    expect(answer.citations).not.toHaveLength(0);
    expect(Date.parse(updated.data_cutoff)).toBeGreaterThan(Date.parse(initial.data_cutoff));
    const history = await request.get(`${api}/${id}/messages`);
    const messages = (await history.json()).items;
    const snapshot = messages.find((message: { id: string }) => message.id === initial.id);
    expect(snapshot.structured_response.calculation_trace.entries[0].value_paise).toBe(before);
    console.log(JSON.stringify({ phase: "24.1A", scenario: "simulator-freshness", captureSequence, before, after, initialAt: initial.data_cutoff, updatedAt: updated.data_cutoff, origin: answer.validation.answer_origin, guard: answer.validation.guard.final_decision }));
  } finally {
    await request.post(`${backend}/simulation/stop`);
    const status = await request.get(`${backend}/simulation/status`);
    expect((await status.json()).status).toBe("stopped");
  }
});
