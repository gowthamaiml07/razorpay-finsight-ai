import { mkdirSync } from "node:fs";
import type { APIRequestContext, Page } from "@playwright/test";
import { expect, test } from "../fixtures";
import {
  API_ORIGIN,
  OWNER_STATE_FILE,
  VIEWER_STATE_FILE,
  authenticatedApiContext,
} from "../auth/phase16-auth";

const FRONTEND = "http://localhost:3000";
const API = `${API_ORIGIN}/api/v1`;
const SCREENSHOT_DIR = "storage/screenshots/phase20";
const NOTICE =
  "Synthetic financial data. RAG evidence and Gemini answers are review-only demonstrations, do not create official records or execute transactions, and must never replace authoritative financial calculations.";

type Diagnostics = {
  consoleErrors: string[];
  pageErrors: string[];
  failedRequests: string[];
};

type WindowWithStream = Window & {
  __finsightEventStream?: {
    getState?: () => { state?: string };
  };
};

function attachDiagnostics(page: Page): Diagnostics {
  const diagnostics: Diagnostics = { consoleErrors: [], pageErrors: [], failedRequests: [] };
  page.on("console", (message) => {
    if (message.type() === "error") diagnostics.consoleErrors.push(`${message.text()} @ ${message.location().url}`);
  });
  page.on("pageerror", (error) => diagnostics.pageErrors.push(error.message));
  page.on("requestfailed", (request) => {
    const failure = request.failure()?.errorText ?? "";
    if (!failure.includes("ERR_ABORTED")) diagnostics.failedRequests.push(`${failure} ${request.url()}`);
  });
  page.on("response", (response) => {
    if (response.status() >= 400 && !response.url().includes("/favicon")) {
      diagnostics.failedRequests.push(`${response.status()} ${response.url()}`);
    }
  });
  return diagnostics;
}

function assertDiagnostics(diagnostics: Diagnostics): void {
  expect(diagnostics.consoleErrors, "browser console errors").toEqual([]);
  expect(diagnostics.pageErrors, "browser page errors").toEqual([]);
  expect(diagnostics.failedRequests, "failed browser requests").toEqual([]);
}

async function shot(page: Page, name: string): Promise<void> {
  mkdirSync(SCREENSHOT_DIR, { recursive: true });
  await page.screenshot({ path: `${SCREENSHOT_DIR}/${name}`, fullPage: true });
}

async function noHorizontalOverflow(page: Page): Promise<void> {
  const overflow = await page.evaluate(
    () => Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth,
  );
  expect(overflow).toBeLessThanOrEqual(1);
}

async function getOk(request: APIRequestContext, path: string): Promise<Record<string, unknown>> {
  const response = await request.get(`${API}${path}`, { timeout: 30_000 });
  expect(response.status(), `GET ${path}`).toBe(200);
  return (await response.json()) as Record<string, unknown>;
}

async function openView(page: Page, view: string): Promise<void> {
  await page.goto(`${FRONTEND}/knowledge?view=${view}`, { waitUntil: "domcontentloaded" });
  await expect(page).toHaveURL(new RegExp(`view=${view}`));
  await expect(page.getByTestId("knowledge-workspace")).toBeVisible();
  await expect(page.getByTestId("rag-synthetic-notice")).toContainText(NOTICE);
}

test.describe("Phase 20 advanced RAG", () => {
  test("authoritative knowledge and RAG endpoints expose the exact notice", async ({ request }) => {
    const endpoints = [
      "/knowledge/summary",
      "/knowledge/sources",
      "/knowledge/jobs",
      "/knowledge/embeddings/status",
      "/knowledge/diagnostics",
      "/knowledge/worker/status",
      "/rag/capabilities",
      "/rag/diagnostics",
      "/rag/dataset",
      "/rag/requests",
      "/rag/evaluation/runs",
    ];
    for (const path of endpoints) {
      const payload = await getOk(request, path);
      expect(payload.notice, `${path} notice`).toBe(NOTICE);
    }
    const capabilities = await getOk(request, "/rag/capabilities");
    expect(capabilities).toMatchObject({
      read_only: true,
      mutations_enabled: false,
      vector_backend: "python_cosine_fallback",
    });
    expect(Array.isArray(capabilities.retrieval_strategies)).toBe(true);
  });

  test("desktop views render citations, evidence and responsive layouts", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop");
    test.setTimeout(240_000);
    const diagnostics = attachDiagnostics(page);
    const views: Array<[string, string]> = [
      ["overview", "knowledge-overview-desktop.png"],
      ["sources", "knowledge-sources-desktop.png"],
      ["answers", "knowledge-answers-desktop.png"],
      ["evaluation", "knowledge-evaluation-desktop.png"],
      ["diagnostics", "knowledge-diagnostics-desktop.png"],
    ];
    for (const [view, filename] of views) {
      await openView(page, view);
      await noHorizontalOverflow(page);
      await shot(page, filename);
    }
    assertDiagnostics(diagnostics);
  });

  test("retrieval playground returns exact evidence and a grounded answer", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop");
    test.setTimeout(240_000);
    const diagnostics = attachDiagnostics(page);
    await openView(page, "retrieval");
    await page.getByLabel("RAG question").fill("Explain the settlement payout and processing fees for SET-2026-09-01.");
    await page.getByLabel("Retrieval strategy").selectOption("exact");
    await page.getByLabel("Financial reference filter").fill("SET-2026-09-01");
    await Promise.all([
      page.waitForResponse(
        (response) => response.url().includes("/api/v1/rag/retrieve") && response.status() === 200,
        { timeout: 60_000 },
      ),
      page.getByRole("button", { name: "Retrieve evidence" }).click(),
    ]);
    await expect(page.getByTestId("rag-retrieval-result")).toBeVisible();
    await noHorizontalOverflow(page);
    await shot(page, "rag-exact-evidence.png");

    const [generation] = await Promise.all([
      page.waitForResponse(
        (response) => response.url().includes("/api/v1/rag/query") && response.request().method() === "POST",
        { timeout: 120_000 },
      ),
      page.getByRole("button", { name: "Generate RAG answer" }).click(),
    ]);
    expect(generation.status(), "POST /api/v1/rag/query").toBe(200);
    await expect(page.getByTestId("rag-answer-result")).toBeVisible();
    await expect(page.getByText("Citations", { exact: true })).toBeVisible();
    await expect(page.getByText("Unsupported claims", { exact: true })).toBeVisible();
    await noHorizontalOverflow(page);
    await shot(page, "rag-grounded-answer.png");
    assertDiagnostics(diagnostics);
  });

  test("SSE invalidation preserves the active knowledge view", async ({ page, request }) => {
    test.setTimeout(180_000);
    const diagnostics = attachDiagnostics(page);
    await openView(page, "evaluation");
    await expect.poll(
      async () =>
        page.evaluate(
          () => (window as WindowWithStream).__finsightEventStream?.getState?.()?.state ?? null,
        ),
      { timeout: 15_000 },
    ).toBe("CONNECTED");

    let refetchCount = 0;
    page.on("request", (candidate) => {
      if (candidate.url().includes("/api/v1/rag/evaluation/runs") && candidate.method() === "GET") refetchCount += 1;
    });
    const initialRefetchCount = refetchCount;
    const evaluation = await request.post(`${API}/rag/evaluation/run`, {
      data: { provider_mode: "mock", limit: 1 },
    });
    expect(evaluation.status(), "POST /rag/evaluation/run").toBe(200);
    await expect.poll(() => refetchCount, { timeout: 20_000 }).toBeGreaterThan(initialRefetchCount);
    await expect(page).toHaveURL(/\/knowledge\?view=evaluation/);
    await expect(page.getByRole("tab", { name: "Evaluation", exact: true })).toHaveAttribute("aria-selected", "true");
    await shot(page, "knowledge-evaluation-sse.png");
    assertDiagnostics(diagnostics);
  });

  test("mobile and tablet knowledge views remain bounded", async ({ page }, testInfo) => {
    test.setTimeout(180_000);
    if (testInfo.project.name === "desktop") await page.setViewportSize({ width: 1024, height: 768 });
    const diagnostics = attachDiagnostics(page);
    await openView(page, "overview");
    await noHorizontalOverflow(page);
    await shot(page, testInfo.project.name === "mobile" ? "knowledge-overview-mobile.png" : "knowledge-overview-tablet.png");
    await openView(page, "retrieval");
    await noHorizontalOverflow(page);
    assertDiagnostics(diagnostics);
  });

  test("unauthenticated, viewer and forged context controls behave as authorized", async ({ playwright }) => {
    const viewer = await authenticatedApiContext(playwright.request, VIEWER_STATE_FILE);
    try {
      const viewerRead = await viewer.get(`${API}/knowledge/summary`);
      expect(viewerRead.status()).toBe(200);
      const viewerRetrieve = await viewer.post(`${API}/rag/retrieve`, {
        data: { question: "Explain the latest settlement payout." },
      });
      expect(viewerRetrieve.status()).toBe(200);
      const viewerIndexDenied = await viewer.post(`${API}/knowledge/index/run`, { data: { limit: 1 } });
      expect(viewerIndexDenied.status()).toBe(403);
      const viewerEvaluationDenied = await viewer.post(`${API}/rag/evaluation/run`, {
        data: { provider_mode: "mock", limit: 1 },
      });
      expect(viewerEvaluationDenied.status()).toBe(403);
      const viewerDiagnosticsDenied = await viewer.get(`${API}/rag/diagnostics`);
      expect(viewerDiagnosticsDenied.status()).toBe(403);
    } finally {
      await viewer.dispose();
    }

    const anonymous = await playwright.request.newContext({
      baseURL: API_ORIGIN,
      storageState: { cookies: [], origins: [] },
    });
    const owner = await playwright.request.newContext({
      baseURL: API_ORIGIN,
      storageState: OWNER_STATE_FILE,
      extraHTTPHeaders: { Origin: API_ORIGIN },
    });
    try {
      const unauthorized = await anonymous.get(`${API}/knowledge/summary`);
      expect(unauthorized.status()).toBe(401);
      const csrfDenied = await owner.post(`${API}/rag/retrieve`, {
        data: { question: "Explain the latest settlement payout." },
        headers: { "X-CSRF-Token": "invalid" },
      });
      expect([403, 409]).toContain(csrfDenied.status());
      const originDenied = await owner.post(`${API}/rag/retrieve`, {
        data: { question: "Explain the latest settlement payout." },
        headers: { Origin: "https://evil.example" },
      });
      expect(originDenied.status()).toBe(403);
      const csrfResponse = await owner.get(`${API}/auth/csrf`);
      expect(csrfResponse.status()).toBe(200);
      const csrfToken = ((await csrfResponse.json()) as { csrf_token: string }).csrf_token;
      const forged = await owner.post(`${API}/rag/retrieve`, {
        data: {
          question: "Explain settlement SET-2026-09-01.",
          strategy: "exact",
          filters: { financial_ref: "SET-2026-09-01" },
          merchant_id: "other-merchant",
        },
        headers: { "X-CSRF-Token": csrfToken },
      });
      expect(forged.status(), "tenant forgery must not change merchant context").toBe(200);
      const payload = (await forged.json()) as {
        exact_matches?: Array<{ merchant_id?: string }>;
      };
      for (const item of payload.exact_matches ?? []) expect(item.merchant_id).not.toBe("other-merchant");
    } finally {
      await anonymous.dispose();
      await owner.dispose();
    }
  });
});
