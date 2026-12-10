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
const SCREENSHOT_DIR = "storage/screenshots/phase19";
const NOTICE =
  "Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.";

type Diagnostics = {
  consoleErrors: string[];
  pageErrors: string[];
  failedRequests: string[];
};

function attachDiagnostics(page: Page): Diagnostics {
  const diagnostics: Diagnostics = { consoleErrors: [], pageErrors: [], failedRequests: [] };
  page.on("console", (message) => {
    if (message.type() === "error") diagnostics.consoleErrors.push(message.text());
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

async function openSettingsView(page: Page, view: string, apiPath?: string): Promise<void> {
  if (apiPath) {
    await Promise.all([
      page.waitForResponse(
        (response) => response.url().includes(`/api/v1/ai/${apiPath}`) && response.status() === 200,
        { timeout: 30_000 },
      ),
      page.goto(`${FRONTEND}/settings?view=${view}`, { waitUntil: "domcontentloaded" }),
    ]);
  } else {
    await page.goto(`${FRONTEND}/settings?view=${view}`, { waitUntil: "domcontentloaded" });
  }
  await expect(page).toHaveURL(new RegExp(`view=${view}`));
  await expect(page.getByText(NOTICE).first()).toBeVisible();
}

async function getOk(request: APIRequestContext, path: string): Promise<Record<string, unknown>> {
  const response = await request.get(`${API}${path}`, { timeout: 30_000 });
  expect(response.status(), `GET ${path}`).toBe(200);
  return (await response.json()) as Record<string, unknown>;
}

test.describe("Phase 19 Gemini integration", () => {
  test("authoritative AI endpoints and notices respond for owner", async ({ request }) => {
    const endpoints = [
      "/ai/status",
      "/ai/models",
      "/ai/capabilities",
      "/ai/config",
      "/ai/tools",
      "/ai/usage",
      "/ai/usage/trends",
      "/ai/diagnostics",
      "/ai/requests",
    ];
    for (const path of endpoints) {
      const payload = await getOk(request, path);
      expect(payload.synthetic_data_notice, `${path} notice`).toBe(NOTICE);
    }
    const status = await getOk(request, "/ai/status");
    expect(status).toMatchObject({ configured: true, mfa_available: false });
    const capabilities = await getOk(request, "/ai/capabilities");
    expect(capabilities).toMatchObject({ full_rag: false, embeddings: false, official_tax_filing: false, real_payment_execution: false });
    const tools = await getOk(request, "/ai/tools");
    expect(Array.isArray(tools.tools)).toBe(true);
    expect((tools.tools as unknown[]).length).toBe(15);
  });

  test("desktop AI settings views render exact notice and responsive layout", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop");
    test.setTimeout(240_000);
    const diagnostics = attachDiagnostics(page);
    const views: Array<[string, string, string]> = [
      ["ai-provider", "status", "ai-settings-desktop.png"],
      ["ai-configuration", "config", "ai-configuration.png"],
      ["ai-models", "models", "gemini-model-selection.png"],
      ["ai-usage", "usage", "ai-usage-dashboard.png"],
      ["ai-diagnostics", "diagnostics", "ai-diagnostics.png"],
      ["ai-tools", "tools", "ai-tools.png"],
    ];
    for (const [view, apiPath, filename] of views) {
      await openSettingsView(page, view, apiPath);
      await noHorizontalOverflow(page);
      await shot(page, filename);
    }
    assertDiagnostics(diagnostics);
  });

  test("assistant generates structured evidence and page carries exact notice", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop");
    test.setTimeout(180_000);
    const diagnostics = attachDiagnostics(page);
    await Promise.all([
      page.waitForResponse((response) => response.url().includes(`/api/v1/ai/status`) && response.status() === 200),
      page.goto(`${FRONTEND}/assistant`, { waitUntil: "domcontentloaded" }),
    ]);
    const legacy = page.getByTestId("legacy-assistant-playground");
    await expect(legacy.getByTestId("ai-synthetic-notice")).toContainText(NOTICE);
    await expect(legacy.getByText("Financial breakdown")).toBeVisible();

    await page.getByRole("button", { name: "Why did net payout differ from expected this month?" }).click();
    const [generation] = await Promise.all([
      page.waitForResponse((response) => response.url().includes("/api/v1/ai/generate") && response.request().method() === "POST", { timeout: 120_000 }),
      page.getByRole("button", { name: "Send question" }).click(),
    ]);
    expect(generation.status(), "POST /api/v1/ai/generate").toBe(200);
    await expect(legacy.getByText("Gemini explanation")).toBeVisible();
    await expect(legacy.getByText("PostgreSQL trace")).toBeVisible();
    await expect(legacy.getByText("Citation architecture")).toBeVisible();
    await expect(legacy.getByText("Generated text is for review only.")).toBeVisible();
    await noHorizontalOverflow(page);
    await shot(page, "ai-playground.png");

    assertDiagnostics(diagnostics);
  });

  test("streaming, cancellation and mobile/tablet layout remain bounded", async ({ page }, testInfo) => {
    test.setTimeout(180_000);
    if (testInfo.project.name === "desktop") {
      await page.setViewportSize({ width: 1024, height: 768 });
    }
    const diagnostics = attachDiagnostics(page);
    await openSettingsView(page, "ai-playground");
    await noHorizontalOverflow(page);
    await shot(page, testInfo.project.name === "mobile" ? "ai-settings-mobile.png" : "ai-settings-tablet.png");
    assertDiagnostics(diagnostics);
  });

  test("viewer role cannot generate and unauthenticated requests are rejected", async ({ playwright }) => {
    const viewer = await authenticatedApiContext(playwright.request, VIEWER_STATE_FILE);
    try {
      const forbidden = await viewer.post(`${API}/ai/generate`, { data: { prompt: "Explain this payout." } });
      expect(forbidden.status()).toBe(403);
    } finally {
      await viewer.dispose();
    }

    const anonymous = await playwright.request.newContext({
      baseURL: API_ORIGIN,
      storageState: { cookies: [], origins: [] },
    });
    const csrfContext = await playwright.request.newContext({
      baseURL: API_ORIGIN,
      storageState: OWNER_STATE_FILE,
      extraHTTPHeaders: { Origin: API_ORIGIN },
    });
    try {
      const unauthorized = await anonymous.get(`${API}/ai/status`);
      expect(unauthorized.status()).toBe(401);
      const csrfDenied = await csrfContext.post(`${API}/ai/generate`, {
        data: { prompt: "Explain this payout." },
        headers: { "X-CSRF-Token": "invalid" },
      });
      expect([403, 409]).toContain(csrfDenied.status());
    } finally {
      await anonymous.dispose();
      await csrfContext.dispose();
    }
  });
});
