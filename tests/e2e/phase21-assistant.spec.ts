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
const SCREENSHOT_DIR = "storage/screenshots/phase21";
const NOTICE =
  "Synthetic financial data. Assistant responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.";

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

async function csrfToken(request: APIRequestContext): Promise<string> {
  const response = await request.get(`${API}/auth/csrf`, { timeout: 30_000 });
  expect(response.status(), "GET /auth/csrf").toBe(200);
  return ((await response.json()) as { csrf_token: string }).csrf_token;
}

async function openView(page: Page, view: string): Promise<void> {
  await page.goto(`${FRONTEND}/assistant?view=${view}`, { waitUntil: "domcontentloaded" });
  await expect(page).toHaveURL(new RegExp(`view=${view}`));
  await expect(page.getByTestId("assistant-workspace")).toBeVisible();
  await expect(page.getByTestId("assistant-synthetic-notice")).toContainText(NOTICE);
}

test.describe("Phase 21 advanced assistant", () => {
  test("authoritative assistant endpoints expose the exact notice and safe capabilities", async ({ request }) => {
    const endpoints = [
      "/assistant/summary",
      "/assistant/capabilities",
      "/assistant/diagnostics",
      "/assistant/activity",
      "/assistant/saved",
      "/assistant/conversations",
    ];
    for (const path of endpoints) {
      const payload = await getOk(request, path);
      expect(payload.notice, `${path} notice`).toBe(NOTICE);
    }
    const capabilities = await getOk(request, "/assistant/capabilities");
    expect(capabilities).toMatchObject({
      version: "1.0.0-phase22",
      conversation_persistence: true,
      bounded_memory: true,
      streaming: true,
      cancellable: true,
      regeneration: true,
      saved_responses: true,
      feedback: true,
      mutation_tools: false,
      hidden_reasoning_stored: false,
    });
    expect(capabilities.export_formats).toEqual(["markdown", "json"]);
    expect(Array.isArray(capabilities.tools)).toBe(true);
  });

  test("workspace views render the exact notice and responsive desktop layout", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop");
    test.setTimeout(240_000);
    const diagnostics = attachDiagnostics(page);
    const views: Array<[string, string]> = [
      ["conversation", "assistant-conversation-desktop.png"],
      ["activity", "assistant-activity-desktop.png"],
      ["saved", "assistant-saved-desktop.png"],
      ["diagnostics", "assistant-diagnostics-desktop.png"],
    ];
    for (const [view, filename] of views) {
      await openView(page, view);
      await noHorizontalOverflow(page);
      await shot(page, filename);
    }
    assertDiagnostics(diagnostics);
  });

  test("persistent conversation streams an evidence-grounded response with review controls", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop");
    test.setTimeout(300_000);
    const diagnostics = attachDiagnostics(page);
    await openView(page, "conversation");
    await page.getByRole("button", { name: "New conversation" }).click();
    await page.waitForURL(/\/assistant\/[^/?]+\?view=conversation/, { timeout: 30_000 });
    await expect(page.getByTestId("assistant-input")).toBeEnabled();

    await page.getByTestId("assistant-input").fill("Why did today's payout differ from expected?");
    await page.getByLabel("Retrieval strategy").selectOption("auto");
    await Promise.all([
      page.waitForResponse(
        (response) => response.url().includes("/api/v1/assistant/conversations/") && response.url().includes("/stream") && response.status() === 200,
        { timeout: 240_000 },
      ),
      page.getByTestId("assistant-submit").click(),
    ]);
    await expect(page.getByTestId("assistant-response-message").first()).toBeVisible({ timeout: 60_000 });
    await expect(page.getByTestId("assistant-stream-status")).toHaveCount(0, { timeout: 60_000 });

    const responseCard = page.getByTestId("assistant-response-message").first();
    await responseCard.getByRole("button", { name: "Helpful", exact: true }).click();
    await responseCard.getByRole("button", { name: "Save", exact: true }).click();
    await responseCard.getByRole("button", { name: "Evidence", exact: true }).click();
    await expect(page.getByText("Citation architecture", { exact: true }).first()).toBeVisible();
    await noHorizontalOverflow(page);
    await shot(page, "assistant-response-evidence.png");
    await page.keyboard.press("Escape");
    await expect(page.getByRole("dialog")).toHaveCount(0);

    await page.getByRole("button", { name: "Saved", exact: true }).click();
    await expect(page).toHaveURL(/view=saved/);
    await expect(page.getByText("Saved responses", { exact: true })).toBeVisible();
    assertDiagnostics(diagnostics);
  });

  test("SSE invalidation preserves the active assistant diagnostics view", async ({ page, request }) => {
    test.setTimeout(240_000);
    const diagnostics = attachDiagnostics(page);
    await openView(page, "diagnostics");
    await expect.poll(
      async () =>
        page.evaluate(
          () => (window as WindowWithStream).__finsightEventStream?.getState?.()?.state ?? null,
        ),
      { timeout: 15_000 },
    ).toBe("CONNECTED");

    let refetchCount = 0;
    page.on("request", (candidate) => {
      if (candidate.url().includes("/api/v1/assistant/diagnostics") && candidate.method() === "GET") refetchCount += 1;
    });
    const initialRefetchCount = refetchCount;
    const created = await request.post(`${API}/assistant/conversations`, {
      data: { title: "Phase 21 SSE validation" },
      headers: { "X-CSRF-Token": await csrfToken(request), Origin: API_ORIGIN },
    });
    expect(created.status(), "POST /assistant/conversations").toBe(201);
    await expect.poll(() => refetchCount, { timeout: 20_000 }).toBeGreaterThan(initialRefetchCount);
    await expect(page).toHaveURL(/\/assistant\?view=diagnostics/);
    await noHorizontalOverflow(page);
    await shot(page, "assistant-diagnostics-sse.png");
    assertDiagnostics(diagnostics);
  });

  test("mobile and tablet assistant views remain bounded", async ({ page }, testInfo) => {
    test.setTimeout(240_000);
    if (testInfo.project.name === "desktop") await page.setViewportSize({ width: 1024, height: 768 });
    const diagnostics = attachDiagnostics(page);
    await openView(page, "conversation");
    await noHorizontalOverflow(page);
    await shot(page, testInfo.project.name === "mobile" ? "assistant-conversation-mobile.png" : "assistant-conversation-tablet.png");
    await openView(page, "activity");
    await noHorizontalOverflow(page);
    await openView(page, "diagnostics");
    await noHorizontalOverflow(page);
    assertDiagnostics(diagnostics);
  });

  test("unauthenticated, viewer, CSRF, origin and forged merchant controls behave as authorized", async ({ playwright }) => {
    const viewer = await authenticatedApiContext(playwright.request, VIEWER_STATE_FILE);
    try {
      expect((await viewer.get(`${API}/assistant/summary`)).status(), "viewer summary denial").toBe(403);
      expect((await viewer.get(`${API}/assistant/conversations`)).status(), "viewer conversation read").toBe(200);
      expect((await viewer.get(`${API}/assistant/diagnostics`)).status(), "viewer diagnostics").toBe(403);
      expect(
        (
          await viewer.post(`${API}/assistant/conversations`, {
            data: { title: "viewer denied" },
            headers: { "X-CSRF-Token": await csrfToken(viewer) },
          })
        ).status(),
        "viewer conversation creation",
      ).toBe(403);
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
      expect((await anonymous.get(`${API}/assistant/summary`)).status(), "unauthenticated assistant read").toBe(401);
      const csrfDenied = await owner.post(`${API}/assistant/conversations`, {
        data: { title: "csrf denied" },
        headers: { "X-CSRF-Token": "invalid" },
      });
      expect([403, 409]).toContain(csrfDenied.status());
      const originDenied = await owner.post(`${API}/assistant/conversations`, {
        data: { title: "origin denied" },
        headers: { Origin: "https://evil.example" },
      });
      expect(originDenied.status(), "cross-origin denial").toBe(403);

      const forged = await owner.post(`${API}/assistant/conversations`, {
        data: { title: "tenant forgery", merchant_id: "other-merchant" },
        headers: { "X-CSRF-Token": await csrfToken(owner), Origin: API_ORIGIN },
      });
      expect(forged.status(), "tenant forgery must not change merchant context").toBe(201);
      const payload = (await forged.json()) as { merchant_id?: string };
      expect(payload.merchant_id).not.toBe("other-merchant");
    } finally {
      await anonymous.dispose();
      await owner.dispose();
    }
  });
});
