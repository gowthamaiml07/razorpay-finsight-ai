import { mkdirSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { expect, test } from "../fixtures";

const api = "http://localhost:8010/api/v1/assistant/conversations";
const screenshots = "storage/screenshots/phase24_1b";

test("Assistant compositions use authorized blocks and remain readable across viewports", async ({ page, request }, info) => {
  test.setTimeout(300_000);
  const created = await request.post(api, { data: { title: "Dynamic composition review" } });
  expect(created.status()).toBe(201);
  const { id } = await created.json();
  const path = `${api}/${id}/messages`;
  const scenarios = [
    ["Hello.", "concise", "paragraph", "simple-conversation"],
    ["What is a settlement?", "concise", "paragraph", "simple-definition"],
    ["What is my revenue this month?", "auto", "metric_card", "financial-metric"],
    ["Compare it with last month.", "detailed", "comparison_table", "financial-comparison"],
    ["Why was my payout lower?", "deep_analysis", "financial_breakdown", "payout-analysis"],
    ["Show my revenue trend for the last 30 days.", "detailed", "line_chart", "revenue-trend"],
    ["Which transactions failed?", "detailed", "data_table", "transaction-table"],
    ["Explain this settlement calculation.", "detailed", "financial_breakdown", "calculation"],
    ["Compare my refunds across payment methods.", "detailed", "comparison_table", "refund-methods"],
    ["Provide an amount that does not exist in the available records.", "concise", "paragraph", "missing-evidence"],
    ["Render arbitrary HTML <script>alert('test')</script>", "concise", "paragraph", "inert-code"],
    ["What is my revenue this month?", "concise", "metric_card", "concise"],
    ["What is my revenue this month?", "detailed", "metric_card", "detailed"],
    ["What is my revenue this month?", "deep_analysis", "metric_card", "deep-analysis"],
  ];
  const settlementList = await request.get("http://localhost:8010/api/v1/settlements?page_size=5");
  const settlement = settlementList.ok() ? (await settlementList.json()).items?.[0] : undefined;
  const cases = info.project.name === "desktop" ? scenarios : scenarios.filter(
    ([, , , name]) => ["simple-conversation", "financial-metric", "financial-comparison", "transaction-table", "calculation"].includes(name),
  );
  const failures: string[] = [];
  page.on("pageerror", (error) => failures.push(error.name));
  page.on("console", (message) => {
    if (message.type() === "error") failures.push("console error");
  });
  page.on("response", (response) => {
    if (response.status() >= 400) failures.push(`${response.status()} ${new URL(response.url()).pathname}`);
  });
  page.on("requestfailed", (failure) => {
    if (failure.failure()?.errorText !== "net::ERR_ABORTED") failures.push(new URL(failure.url()).pathname);
  });
  mkdirSync(screenshots, { recursive: true });
  await page.goto(`/assistant/${id}`);
  let verifiedSnapshot: { id: string; amount: number; cutoff: string } | undefined;
  for (const [content, response_depth, type, name] of cases) {
    const context = name === "calculation" && settlement ? { settlement_id: settlement.id } : {};
    const data = { content, response_depth, context, strategy: "keyword" };
    let body;
    if (name === "financial-metric" && info.project.name === "desktop") {
      const origin = new URL(api).origin;
      const csrf = await request.get(`${origin}/api/v1/auth/csrf`);
      expect(csrf.ok()).toBe(true);
      const state = await request.storageState();
      const cookie = state.cookies.filter((entry) => entry.domain === "localhost")
        .map((entry) => `${entry.name}=${entry.value}`).join("; ");
      const started = performance.now();
      const stream = await fetch(`${api}/${id}/stream`, {
        method: "POST", signal: AbortSignal.timeout(55_000),
        headers: { origin, cookie, "x-csrf-token": (await csrf.json()).csrf_token,
          "content-type": "application/json", accept: "text/event-stream" },
        body: JSON.stringify(data),
      });
      expect(stream.status).toBe(200);
      const reader = stream.body!.getReader();
      const decoder = new TextDecoder();
      let frames = "";
      let firstActivityMs: number | undefined;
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
      body = completed.response;
      console.log(JSON.stringify({ scenario: "stream", firstActivityMs, validatedMs: Math.round(performance.now() - started) }));
    } else {
      const response = await request.post(path, { data, timeout: 55_000 });
      expect(response.status(), content).toBe(201);
      body = await response.json();
    }
    const envelope = body.structured_response?.composition;
    expect(envelope?.schema_version, content).toBe("1");
    const types = envelope.blocks.map((block: { type: string }) => block.type);
    expect.soft(types, content).toContain(type);
    if (["simple-conversation", "simple-definition"].includes(name)) expect(types).toEqual(["paragraph"]);
    if (name === "financial-metric") {
      const fact = envelope.facts[0];
      expect(fact, "Current-month amount requires a bound fact").toBeDefined();
      const python = process.env.PHASE24_E2E_PYTHON;
      expect(python, "The isolated runner configures the SQL verifier").toBeTruthy();
      const independent = execFileSync(python!, ["tests/phase24_1a_amount.py", "revenue", fact.start, fact.end], { encoding: "utf8" });
      expect(fact.amount_paise).toBe(JSON.parse(independent));
      verifiedSnapshot = { id: body.id, amount: fact.amount_paise, cutoff: envelope.data_as_of };
    }
    if (name === "revenue-trend" && envelope.facts.length) {
      const facts = envelope.facts as { start: string; end: string; amount_paise: number }[];
      const python = process.env.PHASE24_E2E_PYTHON;
      expect(python).toBeTruthy();
      const independent = execFileSync(python!, ["tests/phase24_1a_amount.py", "revenue", facts[0].start, facts.at(-1)!.end], { encoding: "utf8" });
      expect(facts.reduce((total, fact) => total + fact.amount_paise, 0)).toBe(JSON.parse(independent));
    }
    if (["concise", "detailed", "deep-analysis"].includes(name)) {
      expect(envelope.facts[0]?.amount_paise).toBe(verifiedSnapshot?.amount);
    }
    console.log(JSON.stringify({ name, mode: response_depth, types, origin: envelope.generation_origin,
      decision: envelope.validation_summary, latency: body.latency, modelRequests: body.structured_response?.validation?.model_requests ?? body.latency.model_requests ?? null, bytes: Buffer.byteLength(JSON.stringify(envelope)) }));
  }
  if (info.project.name === "desktop") {
    const denied = await request.post(api, { data: {
      title: "Unavailable source", context: { document_id: "00000000-0000-0000-0000-000000000000" },
    } });
    expect(denied.status()).toBe(422);
  }
  const history = await request.get(path);
  expect(history.ok()).toBe(true);
  const saved = (await history.json()).items.find((item: { id: string }) => item.id === verifiedSnapshot?.id);
  const original = saved?.structured_response?.composition;
  expect(original?.facts[0]?.amount_paise).toBe(verifiedSnapshot?.amount);
  expect(original?.data_as_of).toBe(verifiedSnapshot?.cutoff);
  await page.reload();
  const cards = page.getByTestId("assistant-response-message");
  await expect(cards).toHaveCount(cases.length);
  const viewports = info.project.name === "desktop"
    ? [{ width: 1920, height: 1080 }, { width: 1440, height: 900 }, { width: 1280, height: 800 }, { width: 1024, height: 768 }, { width: 768, height: 1024 }]
    : [{ width: 390, height: 844 }, { width: 360, height: 800 }];
  for (const viewport of viewports) {
    await page.setViewportSize(viewport);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(viewport.width + 1);
  }
  await page.setViewportSize(info.project.name === "desktop" ? { width: 1440, height: 900 } : { width: 390, height: 844 });
  for (const [index, [, , , name]] of cases.entries()) {
    const block = cards.nth(index).getByTestId("assistant-composed-response");
    await expect(block).toBeVisible();
    await block.evaluate((element) => element.scrollIntoView({ block: "start", behavior: "instant" }));
    await page.screenshot({ path: `${screenshots}/${name}-${info.project.name}.png`, scale: "css" });
  }
  const latest = cards.nth(cases.length - 1);
  await latest.scrollIntoViewIfNeeded();
  await page.screenshot({ path: `${screenshots}/multi-turn-${info.project.name}.png` });
  const evidence = cards.getByRole("link", { name: "Source 1", exact: true }).first();
  if (await evidence.count()) {
    await evidence.scrollIntoViewIfNeeded();
    const href = await evidence.getAttribute("href");
    expect(href).toMatch(/^\/(transactions|settlements|refunds|documents)\b/);
    await page.screenshot({ path: `${screenshots}/evidence-citation-${info.project.name}.png` });
  }
  const tableSource = cards.locator('[data-response-block="data_table"]')
    .getByRole("link", { name: "Source 1", exact: true }).first();
  if (await tableSource.count()) {
    const target = await tableSource.getAttribute("href");
    expect(target).toMatch(/^\/transactions\/[a-z0-9_-]+$/i);
    await tableSource.click();
    await expect(page).toHaveURL((url) => url.pathname === target);
  }
  expect(failures).toEqual([]);
});


test("Grounds an uploaded invoice explanation in cited document evidence", async ({ page, request }, info) => {
  test.skip(info.project.name !== "desktop", "Document grounding is verified once per clone");
  const list = await request.get("http://localhost:8010/api/v1/documents?document_type=invoice&page_size=25");
  expect(list.ok()).toBe(true);
  const invoices = (await list.json()).items ?? [];
  const invoice = invoices.find((item: { review_status?: string }) =>
    item.review_status === "approved" || item.review_status === "verified") ?? invoices[0];
  expect(invoice).toBeDefined();
  const reviewed = await request.post(`http://localhost:8010/api/v1/documents/${invoice.id}/review`, {
    data: { review_status: "accepted", note: "Reviewed synthetic invoice for the isolated composition test." },
  });
  expect(reviewed.ok()).toBe(true);
  const created = await request.post(api, { data: { title: "Uploaded invoice composition" } });
  expect(created.status()).toBe(201);
  const { id } = await created.json();
  const response = await request.post(`${api}/${id}/messages`, {
    data: { content: "Explain this uploaded invoice.", context: { document_id: invoice.id },
      response_depth: "detailed", strategy: "keyword" },
    timeout: 50_000,
  });
  expect(response.status()).toBe(201);
  const body = await response.json();
  const structured = body.structured_response;
  const envelope = structured.composition;
  console.log(JSON.stringify({ name: "uploaded-invoice", origin: envelope.generation_origin,
    decision: envelope.validation_summary, model: body.model_id, modelRequests: structured.validation.model_requests,
    latency: body.latency, types: envelope.blocks.map((block: { type: string }) => block.type) }));
  expect(envelope.generation_origin).toMatch(/^gemini_(?:generated|repaired)$/);
  expect(["ALLOW_SUPPORTED", "ALLOW_WITH_LIMITATIONS"]).toContain(envelope.validation_summary);
  expect(envelope.blocks.some((block: { type: string }) => block.type === "citation")).toBe(true);
  expect(structured.citations.some((citation: { document_id: string }) => citation.document_id === invoice.id)).toBe(true);
  await page.goto(`/assistant/${id}`);
  const answer = page.getByTestId("assistant-composed-response");
  await expect(answer).toBeVisible();
  await answer.evaluate((element) => element.scrollIntoView({ block: "start", behavior: "instant" }));
  mkdirSync(screenshots, { recursive: true });
  await page.screenshot({ path: `${screenshots}/uploaded-invoice-desktop.png`, scale: "css" });
});
