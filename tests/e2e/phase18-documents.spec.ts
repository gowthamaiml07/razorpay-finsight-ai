import { mkdirSync } from "node:fs";
import { expect, test } from "../fixtures";
import { VIEWER_STATE_FILE, BROWSER_REQUEST_HEADERS } from "../auth/phase16-auth";
import type { APIRequestContext, Page } from "@playwright/test";

const FRONTEND = "http://localhost:3000";
const API = "http://localhost:8010/api/v1";
const SCREENSHOT_DIR = "storage/screenshots/phase18";
const NOTICE =
  "Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.";

type Diagnostics = {
  consoleErrors: string[];
  pageErrors: string[];
  failedRequests: string[];
  ignoredConsolePatterns: string[];
  ignoredResponsePatterns: string[];
  testName: string;
};

const diagnosticsByPage = new WeakMap<Page, Diagnostics>();

function attachDiagnostics(page: Page, testName: string): Diagnostics {
  const diagnostics: Diagnostics = {
    consoleErrors: [],
    pageErrors: [],
    failedRequests: [],
    ignoredConsolePatterns: [],
    ignoredResponsePatterns: [],
    testName,
  };
  diagnosticsByPage.set(page, diagnostics);
  page.on("console", (message) => {
    if (message.type() !== "error") return;
    if (diagnostics.ignoredConsolePatterns.some((pattern) => message.text().includes(pattern))) return;
    diagnostics.consoleErrors.push(message.text());
  });
  page.on("pageerror", (error) => diagnostics.pageErrors.push(error.message));
  page.on("requestfailed", (request) => {
    const failure = request.failure()?.errorText ?? "";
    if (failure.includes("ERR_ABORTED")) return;
    diagnostics.failedRequests.push(`${failure} ${request.url()}`);
  });
  page.on("response", (response) => {
    if (response.status() < 400) return;
    if (response.url().includes("/favicon")) return;
    if (diagnostics.ignoredResponsePatterns.some((pattern) => response.url().includes(pattern))) return;
    diagnostics.failedRequests.push(`${response.status()} ${response.url()}`);
  });
  return diagnostics;
}

function assertDiagnostics(diagnostics: Diagnostics | undefined): void {
  if (!diagnostics) throw new Error("Diagnostics were not attached to the page.");
  expect(diagnostics.consoleErrors, `${diagnostics.testName} console errors`).toEqual([]);
  expect(diagnostics.pageErrors, `${diagnostics.testName} page errors`).toEqual([]);
  expect(diagnostics.failedRequests, `${diagnostics.testName} failed requests`).toEqual([]);
  process.stdout.write(
    `${JSON.stringify({
      test: diagnostics.testName,
      consoleErrors: diagnostics.consoleErrors.length,
      pageErrors: diagnostics.pageErrors.length,
      failedRequests: diagnostics.failedRequests.length,
    })}\n`,
  );
}

function uniqueKey(prefix: string): string {
  return `phase18-e2e-${prefix}-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

async function shot(page: Page, name: string): Promise<void> {
  mkdirSync(SCREENSHOT_DIR, { recursive: true });
  await page.screenshot({ path: `${SCREENSHOT_DIR}/${name}`, fullPage: true });
}

async function elementShot(page: Page, testId: string, name: string): Promise<void> {
  mkdirSync(SCREENSHOT_DIR, { recursive: true });
  const locator = page.getByTestId(testId);
  await expect(locator, `${testId} before ${name}`).toBeVisible();
  await locator.screenshot({ path: `${SCREENSHOT_DIR}/${name}` });
}

async function expectNoHorizontalOverflow(page: Page): Promise<void> {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow, "horizontal overflow").toBeLessThanOrEqual(1);
}

async function firstDocumentId(request: APIRequestContext): Promise<string> {
  const response = await request.get(`${API}/documents?view=library&page=1&page_size=5`);
  expect(response.status(), "document library").toBe(200);
  const payload = (await response.json()) as { items?: Array<{ id?: string }> };
  const id = payload.items?.find((item) => Boolean(item.id))?.id;
  expect(id, "persisted document identifier").toBeTruthy();
  return id as string;
}

async function openWorkspace(page: Page, query = ""): Promise<void> {
  const responsePromise = page.waitForResponse(
    (response) => response.url().includes("/api/v1/documents?") && response.status() < 400,
  );
  await page.goto(`${FRONTEND}/documents${query}`, { waitUntil: "domcontentloaded" });
  await responsePromise;
  await expect(page.getByTestId("document-notice")).toContainText(NOTICE);
  await expect(page.getByTestId("document-view-library")).toBeVisible();
}

test.describe("Phase 18 document intelligence", () => {
  test("desktop workspace views, export and SSE view-preserving invalidation", async ({ page, request }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop");
    test.setTimeout(300_000);
    const diagnostics = attachDiagnostics(page, "desktop workspace");
    await firstDocumentId(request);

    await openWorkspace(page, "?view=library&page=1&page_size=25");
    await expect(page.getByTestId("document-library")).toBeVisible();
    await expectNoHorizontalOverflow(page);
    await shot(page, "documents-desktop.png");
    await elementShot(page, "document-library", "document-library.png");

    const views: Array<[string, string]> = [
      ["upload", "document-upload"],
      ["processing", "document-processing"],
      ["review", "document-review"],
      ["templates", "document-templates"],
      ["evidence", "document-evidence-list"],
      ["history", "document-library"],
    ];
    for (const [view, testId] of views) {
      await openWorkspace(page, `?view=${view}&page=1`);
      await expect(page.getByTestId(testId)).toBeVisible();
      await shot(page, `documents-${view}.png`);
    }

    await openWorkspace(page, "?view=library&page=1");
    const downloadPromise = page.waitForEvent("download");
    await page.getByRole("button", { name: "Export CSV" }).click();
    const download = await downloadPromise;
    expect(download.suggestedFilename(), "document export filename").toMatch(/document|\.csv/i);
    await shot(page, "documents-export.png");

    await openWorkspace(page, "?view=library&page=1&sort_by=uploaded_at&sort_order=desc");
    await page.waitForTimeout(1500);
    const generation = await request.post(`${API}/documents/samples/generate`, {
      data: { template: "settlement_report", count: 1, scanned: false },
    });
    expect(generation.status(), "sample generation for live update").toBe(200);
    await expect(page.getByTestId("document-live-update")).toContainText("document.", { timeout: 30_000 });
    expect(page.url(), "URL state preserved after SSE invalidation").toContain("view=library");
    expect(page.url(), "page state preserved after SSE invalidation").toContain("page=1");
    await elementShot(page, "document-live-update", "documents-live-update.png");

    assertDiagnostics(diagnostics);
  });

  test("detail tabs, evidence and review screenshots", async ({ page, request }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop");
    test.setTimeout(300_000);
    const diagnostics = attachDiagnostics(page, "detail");
    const documentId = await firstDocumentId(request);
    const responsePromise = page.waitForResponse(
      (response) => response.url().includes(`/api/v1/documents/${documentId}`) && response.status() < 400,
    );
    await page.goto(`${FRONTEND}/documents/${documentId}?tab=overview`, { waitUntil: "domcontentloaded" });
    await responsePromise;
    await expect(page.getByTestId("document-notice")).toContainText(NOTICE);
    await expect(page.getByTestId("document-tab-overview")).toBeVisible({ timeout: 30_000 });
    await shot(page, "document-detail.png");
    await elementShot(page, "document-assistant-context", "document-assistant-context.png");

    for (const tab of ["text", "tables", "fields", "validations", "evidence", "matches", "audit"]) {
      await page.getByTestId(`document-tab-${tab}`).click();
      await expect(page).toHaveURL(new RegExp(`tab=${tab}`));
      await shot(page, `document-detail-${tab}.png`);
    }

    await page.getByTestId("document-tab-overview").click();
    await expect(page).toHaveURL(/tab=overview/);
    const refetchPromise = page.waitForResponse(
      (response) => response.url().includes(`/api/v1/documents/${documentId}`)
        && !response.url().includes("/assistant-context")
        && response.status() === 200,
      { timeout: 30_000 },
    );
    const review = await request.post(`${API}/documents/${documentId}/review`, {
      data: {
        review_status: "in_review",
        note: `Phase 18 E2E review ${uniqueKey("review")}`,
        actor_label: "phase18-e2e",
      },
    });
    expect(review.status(), "detail review write").toBe(200);
    await refetchPromise;
    await expect(page.locator("main").getByText("In Review", { exact: true }).first()).toBeVisible({ timeout: 10_000 });
    expect(page.url(), "detail tab state preserved after SSE invalidation").toContain("tab=overview");
    await shot(page, "document-detail-review.png");
    assertDiagnostics(diagnostics);
  });

  test("mobile and tablet responsive document screenshots", async ({ page }, testInfo) => {
    test.setTimeout(300_000);
    const diagnostics = attachDiagnostics(page, `responsive ${testInfo.project.name}`);
    await openWorkspace(page, "?view=library&page=1");
    await expectNoHorizontalOverflow(page);
    if (testInfo.project.name === "mobile") {
      await shot(page, "documents-mobile.png");
    } else {
      await page.setViewportSize({ width: 1024, height: 768 });
      await expect(page.getByTestId("document-library")).toBeVisible();
      await expectNoHorizontalOverflow(page);
      await shot(page, "documents-tablet.png");
    }
    assertDiagnostics(diagnostics);
  });

  test("viewer document access is read-only", async ({ browser }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop");
    test.setTimeout(300_000);
    const context = await browser.newContext({
      storageState: VIEWER_STATE_FILE,
      extraHTTPHeaders: BROWSER_REQUEST_HEADERS,
      viewport: { width: 1440, height: 900 },
    });
    try {
      const page = await context.newPage();
      const diagnostics = attachDiagnostics(page, "viewer read-only");
      await openWorkspace(page, "?view=library&page=1");
      await expect(page.getByTestId("document-view-upload")).toBeVisible();
      await expect(page.getByRole("button", { name: "Generate sample" })).toHaveCount(0);
      await shot(page, "documents-viewer-read-only.png");
      assertDiagnostics(diagnostics);
    } finally {
      await context.close();
    }
  });
});
