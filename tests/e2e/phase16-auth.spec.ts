import path from "node:path";
import type { APIRequestContext, Response } from "@playwright/test";
import { expect, test } from "../fixtures";
import {
  ANALYST_STATE_FILE,
  API_ORIGIN,
  BROWSER_REQUEST_HEADERS,
  SCREENSHOT_DIR,
  VIEWER_STATE_FILE,
  authenticatedApiContext,
  demoCredential,
  loginWithApi,
} from "../auth/phase16-auth";

const API = `${API_ORIGIN}/api/v1`;
const MFA_NOTICE = "MFA is not implemented in this prototype. No MFA enrollment or verification controls are available.";

type Viewport = { width: number; height: number };
type StreamState = { state?: string; receivedEvents?: number };
type WindowWithStream = Window & { __finsightEventStream?: { getState: () => StreamState } };

type Diagnostics = {
  consoleErrors: string[];
  pageErrors: string[];
  failedRequests: string[];
  ignoreAll401: boolean;
};

type Overview = {
  deductions: { gross_sales_paise: number };
  recent_transactions: Array<{ id: string }>;
};

type RecentEvents = { items: Array<{ merchant_id: string }> };

function attachDiagnostics(page: import("@playwright/test").Page, allowExpectedDenials: boolean): Diagnostics {
  const diagnostics: Diagnostics = { consoleErrors: [], pageErrors: [], failedRequests: [], ignoreAll401: false };
  page.on("console", (message) => {
    if (message.type() !== "error") return;
    if (allowExpectedDenials && /401 \(Unauthorized\)|403 \(Forbidden\)/.test(message.text())) return;
    diagnostics.consoleErrors.push(message.text());
  });
  page.on("pageerror", (error) => diagnostics.pageErrors.push(error.message));
  page.on("requestfailed", (request) => {
    const failure = request.failure()?.errorText ?? "";
    if (failure.includes("ERR_ABORTED")) return;
    diagnostics.failedRequests.push(`${failure} ${request.url()}`);
  });
  page.on("response", (response: Response) => {
    if (response.status() < 400) return;
    if (response.url().includes("/favicon")) return;
    if (diagnostics.ignoreAll401 && response.status() === 401) return;
    if (/api\/v1\/auth\/(session|login)/.test(response.url()) && response.status() === 401) return;
    if (
      allowExpectedDenials
      && response.status() === 403
      && /api\/v1\/(security|team|simulation|settings)/.test(response.url())
    ) {
      return;
    }
    diagnostics.failedRequests.push(`${response.status()} ${response.url()}`);
  });
  return diagnostics;
}

function expectNoDiagnostics(diagnostics: Diagnostics): void {
  expect(diagnostics.pageErrors, "unexpected page errors").toEqual([]);
  expect(diagnostics.consoleErrors, "unexpected console errors").toEqual([]);
  expect(diagnostics.failedRequests, "unexpected failed requests").toEqual([]);
}

async function screenshot(page: import("@playwright/test").Page, name: string, project: string): Promise<void> {
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, `${name}-${project}.png`), fullPage: true });
}

async function tabletScreenshot(
  page: import("@playwright/test").Page,
  name: string,
  project: string,
  original: Viewport,
): Promise<void> {
  if (project !== "desktop") return;
  await page.setViewportSize({ width: 1024, height: 768 });
  await expect(page.locator("body")).toBeVisible();
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, `${name}-tablet.png`), fullPage: true });
  await page.setViewportSize(original);
}

async function getJson<T>(context: APIRequestContext, resource: string): Promise<T> {
  const response = await context.get(`${API}${resource}`, { timeout: 60_000 });
  expect(response.ok(), `GET ${resource} failed with ${response.status()}`).toBeTruthy();
  return (await response.json()) as T;
}

async function assertPermissionDenied(response: Response): Promise<void> {
  expect(response.status()).toBe(403);
  expect((await response.json()).error).toBe("permission_denied");
}

function viewportOf(testInfo: import("@playwright/test").TestInfo): Viewport {
  return testInfo.project.use.viewport as Viewport;
}

async function noSensitiveBrowserState(page: import("@playwright/test").Page): Promise<void> {
  const stored = await page.evaluate(() => JSON.stringify(localStorage));
  expect(stored).not.toMatch(/finsight_session|finsight_csrf|csrf_token|session_token/i);
  expect(page.url()).not.toMatch(/finsight_session|finsight_csrf|csrf_token|session_token/i);
}

test("phase 16 login page, unauthenticated redirect and owner access use real credentials", async ({ browser }, testInfo) => {
  const viewport = viewportOf(testInfo);
  const context = await browser.newContext({
    viewport,
    storageState: { cookies: [], origins: [] },
    extraHTTPHeaders: { ...BROWSER_REQUEST_HEADERS },
  });
  const page = await context.newPage();
  const diagnostics = attachDiagnostics(page, true);
  const original = viewport;

  try {
    await page.goto("/settings?view=security");
    await expect(page).toHaveURL(/\/login\?next=%2Fsettings%3Fview%3Dsecurity/);
    await expect(page.getByRole("heading", { name: "Sign in", exact: true })).toBeVisible();
    await expect(page.getByText("MFA is not enabled.", { exact: false })).toBeVisible();
    await screenshot(page, "phase16-unauthenticated-redirect", testInfo.project.name);
    await tabletScreenshot(page, "phase16-unauthenticated-redirect", testInfo.project.name, original);
    await screenshot(page, "phase16-login", testInfo.project.name);
    await tabletScreenshot(page, "phase16-login", testInfo.project.name, original);

    const credential = demoCredential("owner");
    await page.getByLabel("Work email").fill("nobody.demo@finsight-demo-merchant.finsight.local");
    await page.getByLabel("Password").fill("not-a-real-password");
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.locator('p[role="alert"]')).toContainText(/incorrect/i);

    await page.getByLabel("Work email").fill(credential.email);
    await page.getByLabel("Password").fill(credential.password);
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page).toHaveURL(/\/settings\?view=security/);
    await expect(page.getByText(MFA_NOTICE, { exact: true })).toBeVisible();
    await expect(page.getByText("Security activity", { exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "Merchant account menu" })).toContainText("owner");
    await noSensitiveBrowserState(page);

    await page.goto("/dashboard");
    await expect(page.getByRole("heading", { name: "Dashboard", exact: true })).toBeVisible();
    await screenshot(page, "phase16-owner-dashboard", testInfo.project.name);
    await tabletScreenshot(page, "phase16-owner-dashboard", testInfo.project.name, original);
    expectNoDiagnostics(diagnostics);
  } finally {
    await context.close();
  }
});

test("phase 16 owner opens security and team settings with MFA unavailable", async ({ page }, testInfo) => {
  const diagnostics = attachDiagnostics(page, false);
  await page.goto("/settings?view=security");
  await expect(page).toHaveURL(/\/settings\?view=security/);
  await expect(page.getByRole("tab", { name: "Security & sessions", exact: true })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByText(MFA_NOTICE, { exact: true })).toBeVisible();
  await expect(page.getByText("Current session", { exact: true })).toBeVisible();
  await expect(page.getByText("Security activity", { exact: true })).toBeVisible();
  await screenshot(page, "phase16-security", testInfo.project.name);
  await tabletScreenshot(page, "phase16-security", testInfo.project.name, viewportOf(testInfo));
  await page.screenshot({
    path: path.join(SCREENSHOT_DIR, "phase16-mfa-settings-unavailable.png"),
    fullPage: true,
  });

  await page.goto("/settings?view=team");
  await expect(page).toHaveURL(/\/settings\?view=team/);
  await expect(page.getByRole("tab", { name: "Team access", exact: true })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByText("Merchant-scoped workspace membership and local invitations.", { exact: false })).toBeVisible();
  await expect(page.getByRole("button", { name: "Create invitation" })).toBeVisible();
  await screenshot(page, "phase16-team", testInfo.project.name);
  await tabletScreenshot(page, "phase16-team", testInfo.project.name, viewportOf(testInfo));
  expectNoDiagnostics(diagnostics);
});

test("phase 16 viewer cannot mutate through the API or simulation UI", async ({ browser, playwright, request }, testInfo) => {
  const diagnosticsContext = await browser.newContext({
    viewport: viewportOf(testInfo),
    storageState: VIEWER_STATE_FILE,
    extraHTTPHeaders: { ...BROWSER_REQUEST_HEADERS },
  });
  const page = await diagnosticsContext.newPage();
  const diagnostics = attachDiagnostics(page, true);
  const viewerApi = await authenticatedApiContext(playwright.request, VIEWER_STATE_FILE);

  try {
    const baseline = await getJson<{ speed: number }>(request, "/simulation/config");
    const denied = await viewerApi.patch(`${API}/simulation/config`, { data: { speed: 2 } });
    await assertPermissionDenied(denied);
    const after = await getJson<{ speed: number }>(request, "/simulation/config");
    expect(after.speed).toBe(baseline.speed);

    await page.goto("/settings?view=simulation");
    await expect(page.getByRole("heading", { name: "Simulation control center" })).toBeVisible();
    const start = page.getByRole("button", { name: "Start" });
    await expect.poll(async () => start.isEnabled(), { timeout: 15_000 }).toBe(true);
    const responsePromise = page.waitForResponse(
      (response) => response.url().includes("/api/v1/simulation/start") && response.status() === 403,
      { timeout: 15_000 },
    );
    await start.click();
    await responsePromise;
    await expect
      .poll(async () => (await getJson<{ status: string }>(request, "/simulation/status")).status, { timeout: 15_000 })
      .toBe("stopped");
    await screenshot(page, "phase16-viewer-simulation-denied", testInfo.project.name);
    expectNoDiagnostics(diagnostics);
  } finally {
    await viewerApi.dispose();
    await diagnosticsContext.close();
  }
});

test("phase 16 analyst role is denied restricted settings and simulation control", async ({ browser, playwright }, testInfo) => {
  const analystApi = await authenticatedApiContext(playwright.request, ANALYST_STATE_FILE);
  const context = await browser.newContext({
    viewport: viewportOf(testInfo),
    storageState: ANALYST_STATE_FILE,
    extraHTTPHeaders: { ...BROWSER_REQUEST_HEADERS },
  });
  const page = await context.newPage();
  const diagnostics = attachDiagnostics(page, true);

  try {
    await assertPermissionDenied(await analystApi.get(`${API}/security/events`));
    await assertPermissionDenied(await analystApi.get(`${API}/team`));
    const settingsRead = await analystApi.get(`${API}/settings`);
    expect(settingsRead.status(), "contract allows analysts to read settings").toBe(200);
    await assertPermissionDenied(
      await analystApi.patch(`${API}/settings/general`, { data: { landing_page: "/dashboard" } }),
    );
    await assertPermissionDenied(await analystApi.patch(`${API}/simulation/config`, { data: { speed: 1 } }));

    await page.goto("/settings?view=security");
    await expect(page.getByText("Access restricted", { exact: true })).toBeVisible();
    await expect(page.getByRole("tab", { name: "Security & sessions", exact: true })).toHaveCount(0);
    await expect(page.getByRole("tab", { name: "Team access", exact: true })).toHaveCount(0);
    await screenshot(page, "phase16-analyst-security-restricted", testInfo.project.name);
    await screenshot(page, "phase16-rbac", testInfo.project.name);
    await tabletScreenshot(page, "phase16-rbac", testInfo.project.name, viewportOf(testInfo));

    await page.goto("/settings?view=team");
    await expect(page.getByText("Access restricted", { exact: true })).toBeVisible();
    await expect(page.getByRole("button", { name: "Create invitation" })).toHaveCount(0);
    await screenshot(page, "phase16-analyst-team-restricted", testInfo.project.name);
    expectNoDiagnostics(diagnostics);
  } finally {
    await analystApi.dispose();
    await context.close();
  }
});

test("phase 16 forged merchant identifiers cannot expose another tenant", async ({ browser, playwright, page, request }, testInfo) => {
  const foreign = await loginWithApi(playwright.request, "owner", "harbor-foods");
  const foreignMerchantId = foreign.session.merchant_id;
  const baseline = await getJson<Overview>(request, "/dashboard/overview?range=30d");
  const forgedResponse = await request.get(
    `${API}/dashboard/overview?range=30d&merchant_id=${encodeURIComponent(foreignMerchantId)}`,
    { headers: { "X-Merchant-ID": foreignMerchantId }, timeout: 60_000 },
  );
  expect(forgedResponse.ok()).toBeTruthy();
  const forged = (await forgedResponse.json()) as Overview;
  expect(forged.deductions).toEqual(baseline.deductions);
  expect(forged.recent_transactions.map((item) => item.id)).toEqual(baseline.recent_transactions.map((item) => item.id));

  const foreignApi = await authenticatedApiContext(playwright.request, foreign.storageState);
  try {
    const foreignOverview = await getJson<Overview>(foreignApi, "/dashboard/overview?range=30d");
    expect(foreignOverview.deductions.gross_sales_paise).not.toBe(baseline.deductions.gross_sales_paise);
  } finally {
    await foreignApi.dispose();
  }

  const diagnostics = attachDiagnostics(page, false);
  await page.goto(`/dashboard?range=30d&merchant_id=${encodeURIComponent(foreignMerchantId)}`);
  await expect(page.getByRole("heading", { name: "Dashboard", exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Merchant account menu" })).not.toContainText("Harbor Foods");
  await screenshot(page, "phase16-cross-merchant-forgery", testInfo.project.name);
  await screenshot(page, "phase16-tenant-isolation", testInfo.project.name);
  await tabletScreenshot(page, "phase16-tenant-isolation", testInfo.project.name, viewportOf(testInfo));
  expectNoDiagnostics(diagnostics);
});

test("phase 16 session logout invalidates the authenticated session", async ({ browser, playwright }, testInfo) => {
  const fresh = await loginWithApi(playwright.request, "owner");
  const context = await browser.newContext({
    viewport: viewportOf(testInfo),
    storageState: fresh.storageState,
    extraHTTPHeaders: { ...BROWSER_REQUEST_HEADERS },
  });
  const page = await context.newPage();
  const diagnostics = attachDiagnostics(page, true);
  const original = viewportOf(testInfo);

  try {
    await page.goto("/dashboard");
    await expect(page.getByRole("heading", { name: "Dashboard", exact: true })).toBeVisible();
    await page.getByRole("button", { name: "Merchant account menu" }).click();
    await page.getByRole("menuitem", { name: "Sign out" }).click();
    diagnostics.ignoreAll401 = true;
    await expect(page).toHaveURL(/\/login(?:\?|$)/);
    await expect(page.getByRole("heading", { name: "Sign in", exact: true })).toBeVisible();
    await noSensitiveBrowserState(page);

    const afterLogout = await playwright.request.newContext({ storageState: fresh.storageState });
    try {
      const sessionResponse = await afterLogout.get(`${API}/auth/session`);
      expect(sessionResponse.status()).toBe(401);
      expect((await sessionResponse.json()).error).toBe("authentication_required");
    } finally {
      await afterLogout.dispose();
    }

    await screenshot(page, "phase16-logout", testInfo.project.name);
    await tabletScreenshot(page, "phase16-logout", testInfo.project.name, original);
    await screenshot(page, "phase16-session-management", testInfo.project.name);
    await tabletScreenshot(page, "phase16-session-management", testInfo.project.name, original);
    expectNoDiagnostics(diagnostics);
  } finally {
    await context.close();
  }
});

test("phase 16 SSE requires cookies and stays scoped to the signed-in merchant", async ({ page, playwright, request }, testInfo) => {
  const streamUrls: string[] = [];
  page.on("request", (outgoing) => {
    if (outgoing.url().includes("/api/v1/events/stream")) streamUrls.push(outgoing.url());
  });
  const diagnostics = attachDiagnostics(page, false);
  await page.goto("/dashboard");
  await expect.poll(
    () => page.evaluate(() => (window as WindowWithStream).__finsightEventStream?.getState?.()?.state ?? null),
    { timeout: 15_000 },
  ).toBe("CONNECTED");
  expect(streamUrls.length).toBeGreaterThan(0);
  for (const url of streamUrls) {
    expect(url).not.toMatch(/finsight_session|finsight_csrf|csrf_token|session_token|merchant_id|merchantId/i);
  }
  await expect
    .poll(
      () => page.evaluate(() => (window as WindowWithStream).__finsightEventStream?.getState?.()?.receivedEvents ?? -1),
      { timeout: 10_000 },
    )
    .toBeGreaterThanOrEqual(0);
  await noSensitiveBrowserState(page);

  const unauthenticated = await playwright.request.newContext({
    storageState: { cookies: [], origins: [] },
  });
  try {
    const denied = await unauthenticated.get(`${API}/events/stream`, { timeout: 15_000 });
    expect(denied.status()).toBe(401);
  } finally {
    await unauthenticated.dispose();
  }

  const me = await getJson<{ merchant_id: string }>(request, "/auth/me");
  const recent = await getJson<RecentEvents>(request, "/events/recent?limit=5");
  expect(recent.items.every((item) => item.merchant_id === me.merchant_id)).toBeTruthy();
  const foreign = await loginWithApi(playwright.request, "owner", "harbor-foods");
  const forged = await getJson<RecentEvents>(
    request,
    `/events/recent?limit=5&merchant_id=${encodeURIComponent(foreign.session.merchant_id)}`,
  );
  expect(forged.items.every((item) => item.merchant_id === me.merchant_id)).toBeTruthy();
  expect(forged.items.map((item) => item.merchant_id)).toEqual(recent.items.map((item) => item.merchant_id));

  await screenshot(page, "phase16-sse-authenticated", testInfo.project.name);
  await tabletScreenshot(page, "phase16-sse-authenticated", testInfo.project.name, viewportOf(testInfo));
  expectNoDiagnostics(diagnostics);
});

test("phase 16 assistant keeps Gemini constraints explicit", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== "desktop", "assistant constraint screenshot is desktop-only");
  const diagnostics = attachDiagnostics(page, false);
  await page.goto("/assistant");
  await expect(page.getByRole("heading", { name: "Financial Q&A", exact: true })).toBeVisible();
  await expect(page.getByTestId("ai-synthetic-notice")).toContainText(
    "Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.",
  );
  await expect(page.getByText(/Gemini configured|Gemini not configured/i)).toBeVisible();
  await page.getByRole("tab", { name: "Status", exact: true }).click();
  await expect(page.getByText(/Backend only/i)).toBeVisible();
  await page.screenshot({
    path: path.join(SCREENSHOT_DIR, "phase16-assistant-constraints-desktop.png"),
    fullPage: true,
  });
  expectNoDiagnostics(diagnostics);
});
