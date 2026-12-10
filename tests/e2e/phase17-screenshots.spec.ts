import { mkdirSync } from "node:fs";
import { expect, test } from "../fixtures";
import {
  BROWSER_REQUEST_HEADERS,
  VIEWER_STATE_FILE,
} from "../auth/phase16-auth";
import type { APIRequestContext, Page } from "@playwright/test";

const FRONTEND = "http://localhost:3000";
const API = "http://localhost:8010/api/v1";
const SCREENSHOT_DIR = "storage/screenshots/phase17";
const NOTICE =
  "Synthetic financial data. Reconciliation results are deterministic demonstrations for review and do not represent confirmed financial loss, fraud, official filings or real financial corrections.";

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
  return `phase17-screenshots-${prefix}-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

async function ensureRun(request: APIRequestContext): Promise<void> {
  const existing = await request.get(`${API}/reconciliation/executions?page=1&page_size=1`);
  if (existing.ok()) {
    const payload = (await existing.json()) as { total?: number; items?: unknown[] };
    if ((payload.total ?? 0) > 0 || payload.items?.length) return;
  }
  const response = await request.post(`${API}/reconciliation/run`, {
    data: { trigger_type: "manual", range_key: "30d", idempotency_key: uniqueKey("run") },
  });
  expect(response.status(), "bootstrap reconciliation run").toBe(200);
}

async function ensureDiscrepancy(request: APIRequestContext): Promise<string> {
  const path = "/reconciliation/discrepancies?range_key=30d&page=1&page_size=10";
  let response = await request.get(`${API}${path}`);
  expect(response.status(), "reconciliation discrepancies").toBe(200);
  let payload = (await response.json()) as { items?: Array<{ id?: string }>; total?: number };
  if (!payload.items?.length) {
    await ensureRun(request);
    response = await request.get(`${API}${path}`);
    expect(response.status(), "reconciliation discrepancies after run").toBe(200);
    payload = (await response.json()) as { items?: Array<{ id?: string }>; total?: number };
  }
  const id = payload.items?.find((item) => Boolean(item.id))?.id;
  expect(id, "persisted reconciliation result id").toBeTruthy();
  return id as string;
}

async function openWorkspace(page: Page, query = ""): Promise<void> {
  const responsePromises = [
    page.waitForResponse(
      (response) => response.url().includes("/api/v1/reconciliation/summary") && response.status() < 400,
    ),
  ];
  if (query.includes("view=discrepancies")) {
    responsePromises.push(
      page.waitForResponse(
        (response) => response.url().includes("/api/v1/reconciliation/discrepancies") && response.status() < 400,
      ),
    );
  }
  await page.goto(`${FRONTEND}/reconciliation${query}`, { waitUntil: "domcontentloaded" });
  await Promise.all(responsePromises);
  await expect(page.getByTestId("reconciliation-notice")).toContainText(NOTICE);
  await expect(page.getByTestId("reconciliation-period-select")).toBeVisible();
}

async function expectDiscrepanciesPopulated(page: Page): Promise<void> {
  await expect(page.getByTestId("discrepancy-table").locator("tbody tr").first()).toBeVisible({ timeout: 30_000 });
  await expect(page.getByTestId("reconciliation-empty-state")).toHaveCount(0);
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

test.describe("Phase 17 reconciliation screenshots", () => {
  test("desktop workspace, analytics, filtered states and lifecycle screenshots", async ({ page, request }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop");
    test.setTimeout(300_000);
    const diagnostics = attachDiagnostics(page, "desktop workspace");
    await ensureRun(request);
    const resultId = await ensureDiscrepancy(request);

    await openWorkspace(page, "?view=overview&range=30d");
    await expect(page.getByTestId("reconciliation-kpi-grid")).toBeVisible();
    await shot(page, "reconciliation-desktop.png");
    await shot(page, "reconciliation-overview.png");
    await elementShot(page, "reconciliation-kpi-grid", "reconciliation-kpi-cards.png");
    await elementShot(page, "reconciliation-match-rate-chart", "reconciliation-match-rate.png");
    await elementShot(page, "expected-vs-actual-payout", "expected-vs-actual-payout.png");
    await elementShot(page, "payout-waterfall", "payout-waterfall.png");
    await elementShot(page, "discrepancy-filters", "discrepancy-filters.png");
    await elementShot(page, "discrepancy-table", "discrepancy-table.png");

    await page.getByTestId("reconciliation-view-payout-analysis").click();
    await expect(page.getByTestId("reconciliation-view-payout-analysis")).toHaveAttribute("aria-selected", "true");
    await expect(page.getByTestId("payout-explanation")).toBeVisible();
    await shot(page, "payout-period-comparison.png");
    await elementShot(page, "payout-explanation", "payout-explanation.png");

    await openWorkspace(page, "?view=discrepancies&range=30d&category=settlement_shortfall");
    await expect(page.getByTestId("discrepancy-table")).toBeVisible();
    await shot(page, "discrepancy-shortfall.png");
    await openWorkspace(page, "?view=discrepancies&range=30d&category=settlement_excess");
    await expect(page.getByLabel("Filter by discrepancy category")).toHaveValue("settlement_excess");
    await expectDiscrepanciesPopulated(page);
    await shot(page, "discrepancy-excess.png");
    await openWorkspace(page, "?view=discrepancies&range=30d&evidence_status=missing_evidence");
    await expect(page.getByLabel("Filter by evidence status")).toHaveValue("missing_evidence");
    await expectDiscrepanciesPopulated(page);
    await shot(page, "missing-evidence.png");
    await openWorkspace(page, "?view=discrepancies&range=30d&search=NO-SUCH-RECONCILIATION-REFERENCE");
    await expect(page.getByTestId("reconciliation-empty-state")).toBeVisible({ timeout: 30_000 });
    await shot(page, "reconciliation-empty-state.png");

    const sourceViews: Array<[string, string]> = [
      ["settlements", "settlement-reconciliation.png"],
      ["transactions", "transaction-reconciliation.png"],
      ["refunds", "refund-reconciliation.png"],
      ["invoices", "invoice-reconciliation.png"],
      ["fees", "fee-reconciliation.png"],
      ["tax", "tax-reconciliation.png"],
    ];
    for (const [view, filename] of sourceViews) {
      await openWorkspace(page, `?view=${view}&range=30d`);
      await expect(page.getByTestId("reconciliation-source-table")).toBeVisible();
      await shot(page, filename);
    }

    await openWorkspace(page, "?view=history&range=30d");
    await expect(page.getByTestId("reconciliation-history")).toBeVisible();
    await expect(page.getByTestId("reconciliation-execution")).toBeVisible();
    await elementShot(page, "reconciliation-history", "reconciliation-history.png");
    await elementShot(page, "reconciliation-execution", "reconciliation-execution.png");

    await openWorkspace(page, "?view=overview&range=30d");
    const downloadPromise = page.waitForEvent("download");
    await page.getByTestId("reconciliation-export-button").click();
    const download = await downloadPromise;
    expect(download.suggestedFilename(), "reconciliation export filename").toMatch(/reconciliation|\.csv/i);
    await shot(page, "reconciliation-export.png");

    await openWorkspace(page, "?view=overview&range=30d");
    const started = Date.now();
    const reviewResponse = await request.post(`${API}/reconciliation/results/${resultId}/review`, {
      data: {
        review_status: "in_review",
        note: `Phase 17 screenshot live update ${uniqueKey("review")}`,
        actor_label: "phase17-screenshots",
      },
    });
    expect(reviewResponse.status(), "review write for live update").toBe(200);
    await expect(page.getByTestId("reconciliation-live-update")).toContainText("reconciliation.", { timeout: 30_000 });
    process.stdout.write(`${JSON.stringify({ measurement: "review-to-dom", domUpdateMs: Date.now() - started })}\n`);
    await elementShot(page, "reconciliation-live-update", "reconciliation-live-update.png");

    diagnostics.ignoredResponsePatterns.push("/api/v1/reconciliation/summary");
    diagnostics.ignoredConsolePatterns.push("Failed to load resource", "503");
    await page.route("**/api/v1/reconciliation/summary*", (route) =>
      route.fulfill({
        status: 503,
        contentType: "application/json",
        body: JSON.stringify({ error: "service_unavailable", message: "Synthetic failure for screenshot verification." }),
      }),
    );
    await page.goto(`${FRONTEND}/reconciliation?view=overview&range=30d`, { waitUntil: "domcontentloaded" });
    await expect(page.getByTestId("reconciliation-error-state")).toBeVisible();
    await shot(page, "reconciliation-error-state.png");
    await page.unroute("**/api/v1/reconciliation/summary*");

    assertDiagnostics(diagnostics);
  });

  test("detail evidence, calculation trace and review lifecycle screenshots", async ({ page, request }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop");
    test.setTimeout(300_000);
    const diagnostics = attachDiagnostics(page, "reconciliation detail");
    await ensureRun(request);
    const resultId = await ensureDiscrepancy(request);
    const responsePromise = page.waitForResponse(
      (response) => response.url().includes(`/api/v1/reconciliation/results/${resultId}`) && response.status() < 400,
    );
    await page.goto(`${FRONTEND}/reconciliation/${resultId}`, { waitUntil: "domcontentloaded" });
    await responsePromise;
    await expect(page.getByTestId("reconciliation-notice")).toContainText(NOTICE);
    await expect(page.getByTestId("reconciliation-header")).toBeVisible();
    await shot(page, "reconciliation-detail.png");
    await elementShot(page, "financial-evidence-graph", "financial-evidence-graph.png");
    await elementShot(page, "calculation-trace", "calculation-trace.png");

    const note = `Phase 17 screenshot review ${uniqueKey("note")}`;
    await page.getByLabel("Review status").selectOption("in_review");
    await page.getByLabel("Review note").fill(note);
    const reviewResponsePromise = page.waitForResponse(
      (response) => response.url().includes(`/api/v1/reconciliation/results/${resultId}/review`) && response.status() < 400,
    );
    await page.getByRole("button", { name: "Record review" }).click();
    await reviewResponsePromise;
    await expect(page.getByTestId("reconciliation-review-notes")).toContainText(note);
    await elementShot(page, "reconciliation-review", "reconciliation-review.png");
    await elementShot(page, "reconciliation-review-notes", "reconciliation-review-notes.png");

    await expect(page.getByText(/Alerts:/)).toBeVisible();
    await shot(page, "reconciliation-alert-integration.png");
    assertDiagnostics(diagnostics);
  });

  test("viewer access-denied screenshot", async ({ browser, request }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop");
    test.setTimeout(300_000);
    await ensureRun(request);
    const context = await browser.newContext({
      storageState: VIEWER_STATE_FILE,
      extraHTTPHeaders: BROWSER_REQUEST_HEADERS,
      viewport: { width: 1440, height: 900 },
    });
    try {
      const page = await context.newPage();
      const diagnostics = attachDiagnostics(page, "viewer access denied");
      diagnostics.ignoredResponsePatterns.push("/api/v1/reconciliation/summary");
      diagnostics.ignoredConsolePatterns.push("Failed to load resource", "403");
      await page.route("**/api/v1/reconciliation/summary*", (route) =>
        route.fulfill({
          status: 403,
          contentType: "application/json",
          body: JSON.stringify({ error: "permission_denied", message: "Your role does not allow this operation." }),
        }),
      );
      await page.goto(`${FRONTEND}/reconciliation?view=overview&range=30d`, { waitUntil: "domcontentloaded" });
      await expect(page.getByTestId("reconciliation-access-denied")).toBeVisible();
      await expect(page.getByTestId("reconciliation-run-button")).toHaveCount(0);
      await expect(page.getByTestId("reconciliation-export-button")).toHaveCount(0);
      await shot(page, "reconciliation-access-denied.png");
      assertDiagnostics(diagnostics);
    } finally {
      await context.close();
    }
  });

  test("mobile and tablet responsive reconciliation screenshots", async ({ page }, testInfo) => {
    test.setTimeout(300_000);
    const diagnostics = attachDiagnostics(page, `responsive ${testInfo.project.name}`);
    await openWorkspace(page, "?view=overview&range=30d");
    if (testInfo.project.name === "mobile") {
      await expectNoHorizontalOverflow(page);
      await shot(page, "reconciliation-mobile.png");
    } else if (testInfo.project.name === "desktop") {
      await page.setViewportSize({ width: 1024, height: 768 });
      await expect(page.getByTestId("reconciliation-kpi-grid")).toBeVisible();
      await expectNoHorizontalOverflow(page);
      await shot(page, "reconciliation-tablet.png");
    }
    assertDiagnostics(diagnostics);
  });
});
