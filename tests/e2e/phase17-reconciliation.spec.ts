import { mkdirSync } from "node:fs";
import { expect, test } from "../fixtures";
import {
  ANALYST_STATE_FILE,
  BROWSER_REQUEST_HEADERS,
  VIEWER_STATE_FILE,
  authenticatedApiContext,
} from "../auth/phase16-auth";
import type { APIRequestContext, Page } from "@playwright/test";

const BACKEND = "http://localhost:8010";
const API = `${BACKEND}/api/v1`;
const SCREENSHOT_DIR = "storage/screenshots/phase17";
const NOTICE =
  "Synthetic financial data. Reconciliation results are deterministic demonstrations for review and do not represent confirmed financial loss, fraud, official filings or real financial corrections.";
const CALCULATION_VERSION = "phase17-reconciliation-v1";

type Diagnostics = {
  consoleErrors: string[];
  pageErrors: string[];
  failedRequests: string[];
  ignoredConsolePatterns: string[];
  ignoredResponsePatterns: string[];
};

type Summary = {
  synthetic_data_notice: string;
  calculation_version: string;
  engine_status: string;
  kpis: Record<string, number | null>;
  waterfall: Record<string, number>;
};

type Discrepancy = {
  id: string;
  reconciliation_reference: string;
  reconciliation_status: string;
  evidence_status: string;
  review_priority: string;
  signed_difference_paise: number;
};

type Discrepancies = {
  synthetic_data_notice: string;
  items: Discrepancy[];
  total: number;
  page: number;
  page_size: number;
};

type Execution = {
  id: string;
  execution_reference: string;
  execution_status: string;
  records_evaluated: number;
  discrepancies_found: number;
  calculation_version: string;
};

const diagnosticsByTest = new Map<string, Diagnostics>();

function attachDiagnostics(page: Page): Diagnostics {
  const diagnostics: Diagnostics = {
    consoleErrors: [],
    pageErrors: [],
    failedRequests: [],
    ignoredConsolePatterns: [],
    ignoredResponsePatterns: [],
  };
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
  expect(diagnostics?.pageErrors ?? [], JSON.stringify(diagnostics?.pageErrors ?? [])).toEqual([]);
  expect(diagnostics?.failedRequests ?? [], JSON.stringify(diagnostics?.failedRequests ?? [])).toEqual([]);
  expect(diagnostics?.consoleErrors ?? [], JSON.stringify(diagnostics?.consoleErrors ?? [])).toEqual([]);
}

async function shot(page: Page, name: string): Promise<void> {
  mkdirSync(SCREENSHOT_DIR, { recursive: true });
  await page.screenshot({ path: `${SCREENSHOT_DIR}/${name}.png`, fullPage: true });
}

async function getJson<T>(request: APIRequestContext, path: string): Promise<T> {
  const response = await request.get(`${API}${path}`, { timeout: 60_000 });
  expect(response.ok(), `GET ${path} failed with ${response.status()}`).toBeTruthy();
  return (await response.json()) as T;
}

async function postJson<T>(request: APIRequestContext, path: string, data: unknown): Promise<T> {
  const response = await request.post(`${API}${path}`, { data, timeout: 120_000 });
  expect(response.ok(), `POST ${path} failed with ${response.status()}`).toBeTruthy();
  return (await response.json()) as T;
}

async function noHorizontalOverflow(page: Page): Promise<void> {
  const overflow = await page.evaluate(
    () => Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth,
  );
  expect(overflow).toBeLessThanOrEqual(1);
}

async function openWorkspace(page: Page, query = ""): Promise<void> {
  await Promise.all([
    page.waitForResponse((response) => response.url().includes("/api/v1/reconciliation/summary") && response.status() === 200),
    page.goto(`/reconciliation${query}`),
  ]);
  await expect(page.getByRole("heading", { name: "Reconciliation", exact: true })).toBeVisible({ timeout: 20_000 });
  await expect(page.getByTestId("reconciliation-notice")).toHaveText(NOTICE);
}

async function ensureDiscrepancy(request: APIRequestContext): Promise<Discrepancy> {
  const initial = await getJson<Discrepancies>(request, "/reconciliation/discrepancies?page=1&page_size=10");
  for (const item of initial.items) {
    const detail = await request.get(`${API}/reconciliation/results/${encodeURIComponent(item.id)}`, {
      timeout: 30_000,
    });
    if (detail.ok()) return item;
  }
  await postJson<Execution>(request, "/reconciliation/run", {
    trigger_type: "manual",
    range_key: "30d",
    idempotency_key: "e2e-phase17-reconciliation-seed",
  });
  const refreshed = await getJson<Discrepancies>(request, "/reconciliation/discrepancies?page=1&page_size=10");
  expect(refreshed.items.length).toBeGreaterThan(0);
  const detail = await request.get(`${API}/reconciliation/results/${encodeURIComponent(refreshed.items[0].id)}`, {
    timeout: 30_000,
  });
  expect(detail.ok(), `GET result detail failed with ${detail.status()}`).toBeTruthy();
  return refreshed.items[0];
}

test.describe("Phase 17 reconstructed reconciliation", () => {
  test.beforeEach(async ({ page }, testInfo) => {
    test.setTimeout(180_000);
    diagnosticsByTest.set(testInfo.title, attachDiagnostics(page));
  });

  test.afterEach(async ({ request }, testInfo) => {
    await request.post(`${BACKEND}/api/v1/simulation/stop`);
    assertDiagnostics(diagnosticsByTest.get(testInfo.title));
    diagnosticsByTest.delete(testInfo.title);
  });

  test("workspace renders authoritative reconstruction with exact notice", async ({ page, request }, testInfo) => {
    const summary = await getJson<Summary>(request, "/reconciliation/summary?range_key=30d");
    expect(summary.synthetic_data_notice).toBe(NOTICE);
    expect(summary.calculation_version).toBe(CALCULATION_VERSION);
    expect(summary.engine_status).toBe("operational");
    expect(Object.keys(summary.kpis).length).toBeGreaterThanOrEqual(14);
    expect(Object.keys(summary.waterfall).length).toBeGreaterThanOrEqual(8);

    const endpoints = [
      "/reconciliation/trends?range_key=30d",
      "/reconciliation/settlements?range_key=30d",
      "/reconciliation/transactions?range_key=30d",
      "/reconciliation/refunds?range_key=30d",
      "/reconciliation/invoices?range_key=30d",
      "/reconciliation/fees?range_key=30d",
      "/reconciliation/tax?range_key=30d",
      "/reconciliation/discrepancies?range_key=30d",
      "/reconciliation/payout-analysis?range_key=30d",
      "/reconciliation/payout-explanation?range_key=30d",
      "/reconciliation/executions?page=1&page_size=10",
    ];
    for (const endpoint of endpoints) {
      const response = await request.get(`${API}${endpoint}`, { timeout: 60_000 });
      expect(response.ok(), `GET ${endpoint} failed with ${response.status()}`).toBeTruthy();
      const payload = (await response.json()) as { synthetic_data_notice?: string };
      expect(payload.synthetic_data_notice, endpoint).toBe(NOTICE);
    }

    await openWorkspace(page, "?view=overview&range=30d&page=1&page_size=25&sort_by=evaluated_at&sort_order=desc");
    await expect(page.getByTestId("reconciliation-header")).toBeVisible();
    await expect(page.getByTestId("reconciliation-period-select")).toHaveValue("30d");
    await expect(page.getByTestId("reconciliation-kpi-grid")).toBeVisible();
    for (const testId of [
      "reconciliation-kpi-expected-payout",
      "reconciliation-kpi-actual-payout",
      "reconciliation-kpi-unreconciled-difference",
      "reconciliation-kpi-match-rate",
      "reconciliation-match-rate-chart",
      "expected-vs-actual-payout",
      "payout-waterfall",
      "payout-explanation",
      "discrepancy-filters",
      "discrepancy-table",
      "reconciliation-ai-panel",
      "reconciliation-live-update",
    ]) {
      await expect(page.getByTestId(testId)).toBeVisible();
    }
    await noHorizontalOverflow(page);
    await shot(page, `reconciliation-overview-${testInfo.project.name}`);

    if (testInfo.project.name === "desktop") {
      await page.setViewportSize({ width: 1024, height: 768 });
      await shot(page, "reconciliation-overview-tablet");
    }
  });

  test("discrepancy filters persist in the URL and drive authoritative queries", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name === "mobile");
    const query =
      "?view=discrepancies&range=30d&status=partially_matched&category=settlement_shortfall&evidence_status=missing_evidence&priority=high&min_amount=1000&max_amount=50000&page=1&page_size=10&sort_by=signed_difference_paise&sort_order=asc";
    const calls: string[] = [];
    page.on("request", (request) => {
      if (request.url().includes("/api/v1/reconciliation/discrepancies")) calls.push(request.url());
    });
    await openWorkspace(page, query);
    await expect(page.getByTestId("discrepancy-filters")).toBeVisible();
    await expect(page.getByTestId("discrepancy-table")).toBeVisible();
    await expect(page.getByLabel("Filter by reconciliation status")).toHaveValue("partially_matched");
    await expect(page.getByLabel("Filter by discrepancy category")).toHaveValue("settlement_shortfall");
    await expect(page.getByLabel("Filter by evidence status")).toHaveValue("missing_evidence");
    await expect(page.getByLabel("Filter by review priority")).toHaveValue("high");
    await expect(page.getByLabel("Minimum absolute difference in rupees")).toHaveValue("1000");
    await expect(page.getByLabel("Maximum absolute difference in rupees")).toHaveValue("50000");
    expect(calls.some((url) => url.includes("min_amount_paise=100000") && url.includes("max_amount_paise=5000000"))).toBeTruthy();
    expect(calls.some((url) => url.includes("sort_by=signed_difference_paise") && url.includes("sort_order=asc"))).toBeTruthy();

    await page.getByLabel("Filter by reconciliation status").selectOption("unmatched");
    await expect(page).toHaveURL(/status=unmatched/);
    const persistedUrl = page.url();
    await page.goto("about:blank");
    await page.goto(persistedUrl);
    await expect(page.getByLabel("Filter by reconciliation status")).toHaveValue("unmatched", { timeout: 20_000 });
    expect(page.url()).toContain("view=discrepancies");
    expect(page.url()).toContain("page_size=10");
  });

  test("run workflow creates one execution detail and preserves history view", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name === "mobile");
    await openWorkspace(page, "?view=overview&range=today&page=1&page_size=25");
    const runResponse = page.waitForResponse(
      (response) =>
        response.url().includes("/api/v1/reconciliation/run") &&
        response.request().method() === "POST" &&
        response.status() === 200,
    );
    await page.getByTestId("reconciliation-run-button").click();
    const execution = (await (await runResponse).json()) as Execution;
    await expect(page).toHaveURL(/view=history/, { timeout: 60_000 });
    await expect(page.getByTestId("reconciliation-history")).toBeVisible();
    await expect(page.getByTestId("reconciliation-history")).toContainText(
      execution.execution_reference ?? execution.id,
      { timeout: 30_000 },
    );
    await expect(page.getByTestId("reconciliation-execution")).toHaveCount(1);
    await expect(page.getByTestId("reconciliation-execution")).toContainText(execution.id);
    await shot(page, "reconciliation-run-history");
  });

  test("detail renders evidence, calculation trace and recorded review", async ({ page, request }, testInfo) => {
    test.skip(testInfo.project.name === "mobile");
    const result = await ensureDiscrepancy(request);
    await Promise.all([
      page.waitForResponse((response) => response.url().includes(`/results/${encodeURIComponent(result.id)}`) && response.status() === 200),
      page.goto(`/reconciliation/${encodeURIComponent(result.id)}`),
    ]);
    await expect(page.getByTestId("reconciliation-notice")).toHaveText(NOTICE);
    for (const testId of [
      "financial-evidence-graph",
      "calculation-trace",
      "reconciliation-review",
      "reconciliation-review-notes",
      "reconciliation-ai-panel",
      "reconciliation-live-update",
    ]) {
      await expect(page.getByTestId(testId)).toBeVisible();
    }
    await page.getByLabel("Review status").selectOption("resolved");
    await page.getByLabel("Review note").fill("Phase 17 E2E reviewed the deterministic evidence chain.");
    const reviewResponse = page.waitForResponse(
      (response) => response.url().includes(`/results/${encodeURIComponent(result.id)}/review`) && response.status() === 200,
    );
    await page.getByRole("button", { name: "Record review" }).click();
    await reviewResponse;
    await expect(page.getByTestId("reconciliation-review-notes")).toContainText(
      "Phase 17 E2E reviewed the deterministic evidence chain.",
    );
    await shot(page, "reconciliation-detail");
  });

  test("export endpoints enforce role permissions", async ({ request, playwright }) => {
    const owner = request;
    for (const scope of ["summary", "discrepancies", "evidence"]) {
      const response = await owner.get(`${API}/reconciliation/export?format=csv&scope=${scope}&range_key=30d`, {
        timeout: 60_000,
      });
      expect(response.ok(), `owner export ${scope} failed with ${response.status()}`).toBeTruthy();
      expect(response.headers()["content-type"]).toContain("text/csv");
      expect(response.headers()["content-disposition"]).toContain("attachment");
    }

    const viewerApi = await authenticatedApiContext(playwright.request, VIEWER_STATE_FILE);
    try {
      const denied = await viewerApi.get(`${API}/reconciliation/export?format=csv&scope=summary&range_key=30d`);
      expect(denied.status()).toBe(403);
    } finally {
      await viewerApi.dispose();
    }

    const analystApi = await authenticatedApiContext(playwright.request, ANALYST_STATE_FILE);
    try {
      const allowed = await analystApi.get(`${API}/reconciliation/export?format=csv&scope=summary&range_key=30d`);
      expect(allowed.ok()).toBeTruthy();
      expect(allowed.headers()["content-disposition"]).toContain("attachment");
    } finally {
      await analystApi.dispose();
    }
  });

  test("run and review permissions are enforced by role and reflected in the shell", async ({ browser, playwright }) => {
    const viewerApi = await authenticatedApiContext(playwright.request, VIEWER_STATE_FILE);
    const analystApi = await authenticatedApiContext(playwright.request, ANALYST_STATE_FILE);
    try {
      const viewerRun = await viewerApi.post(`${API}/reconciliation/run`, {
        data: {
          trigger_type: "manual",
          range_key: "today",
          idempotency_key: `e2e-viewer-${Date.now()}`,
        },
      });
      expect(viewerRun.status()).toBe(403);

      const analystRun = await analystApi.post(`${API}/reconciliation/run`, {
        data: {
          trigger_type: "manual",
          range_key: "today",
          idempotency_key: `e2e-analyst-${Date.now()}`,
        },
      });
      expect(analystRun.ok()).toBeTruthy();

      const viewerContext = await browser.newContext({
        baseURL: "http://localhost:3000",
        storageState: VIEWER_STATE_FILE,
        extraHTTPHeaders: BROWSER_REQUEST_HEADERS,
      });
      const viewerPage = await viewerContext.newPage();
      await viewerPage.goto("/reconciliation");
      await expect(viewerPage.getByTestId("reconciliation-notice")).toHaveText(NOTICE);
      await expect(viewerPage.getByTestId("reconciliation-run-button")).toHaveCount(0);
      await expect(viewerPage.getByTestId("reconciliation-export-button")).toHaveCount(0);
      await viewerContext.close();
    } finally {
      await viewerApi.dispose();
      await analystApi.dispose();
    }
  });

  test("committed reconciliation events invalidate filtered views without losing URL state", async ({ page, request }, testInfo) => {
    test.skip(testInfo.project.name === "mobile");
    const result = await ensureDiscrepancy(request);
    const query =
      "?view=discrepancies&range=30d&status=partially_matched&category=settlement_shortfall&page=1&page_size=10&sort_by=evaluated_at&sort_order=desc";
    await openWorkspace(page, query);
    const refetch = page.waitForResponse(
      (response) => response.url().includes("/api/v1/reconciliation/discrepancies") && response.status() === 200,
      { timeout: 30_000 },
    );
    await postJson(request, `/reconciliation/results/${encodeURIComponent(result.id)}/review`, {
      review_status: "in_review",
      note: "Phase 17 E2E SSE invalidation check.",
      actor_label: "Phase 17 E2E",
    });
    await refetch;
    expect(page.url()).toContain("view=discrepancies");
    expect(page.url()).toContain("status=partially_matched");
    expect(page.url()).toContain("page_size=10");
  });
});
