import { mkdirSync } from "node:fs";
import { expect, test } from "../fixtures";
import type { Page } from "@playwright/test";

const SCREENSHOT_DIR = "storage/screenshots/phase12";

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
    if (failure.includes("ERR_ABORTED")) return;
    diagnostics.failedRequests.push(`${failure} ${request.url()}`);
  });
  page.on("response", (response) => {
    if (response.status() < 400) return;
    if (response.url().includes("/favicon")) return;
    diagnostics.failedRequests.push(`${response.status()} ${response.url()}`);
  });
  return diagnostics;
}

function assertDiagnostics(diagnostics: Diagnostics): void {
  expect(diagnostics.pageErrors).toEqual([]);
  expect(diagnostics.consoleErrors).toEqual([]);
  expect(diagnostics.failedRequests).toEqual([]);
}

async function shot(page: Page, name: string): Promise<void> {
  mkdirSync(SCREENSHOT_DIR, { recursive: true });
  await page.screenshot({ path: `${SCREENSHOT_DIR}/${name}.png`, fullPage: true });
}

async function openView(page: Page, path: string, testId: string): Promise<void> {
  await page.goto(path, { waitUntil: "domcontentloaded", timeout: 60_000 });
  await expect(page.getByTestId("tax-page")).toBeVisible({ timeout: 45_000 });
  await expect(page.getByTestId(testId)).toBeVisible({ timeout: 45_000 });
}

test.describe("Phase 12 tax compliance workspace", () => {
  test.beforeEach(({}, testInfo) => {
    test.skip(testInfo.project.name !== "desktop");
  });

  test.afterEach(async ({ request }) => {
    await request.post("http://localhost:8010/api/v1/simulation/stop");
  });

  test("captures desktop, tablet and mobile workspace routes", async ({ page }) => {
    test.setTimeout(360_000);
    const diagnostics = attachDiagnostics(page);
    const routes = [
      { path: "/tax/overview", testId: "tax-kpi-grid", desktop: "tax-desk-overview", mobile: "tax-mob-overview" },
      { path: "/tax/processing-fees", testId: "tax-processing-fees-panel", desktop: "tax-desk-processing-fees", mobile: "tax-mob-processing-fees" },
      { path: "/tax/invoice-gst", testId: "tax-invoice-gst-panel", desktop: "tax-desk-invoice-gst", mobile: "tax-mob-invoice-gst" },
      { path: "/tax/adjustments", testId: "tax-settlement-deductions-panel", desktop: "tax-desk-adjustments", mobile: "tax-mob-adjustments" },
      { path: "/tax/reconciliation", testId: "tax-reconciliation-panel", desktop: "tax-desk-reconciliation", mobile: "tax-mob-reconciliation" },
      { path: "/tax/compliance", testId: "tax-review-workspace", desktop: "tax-desk-compliance", mobile: "tax-mob-compliance" },
      { path: "/tax/reports", testId: "tax-report-downloads", desktop: "tax-desk-reports", mobile: "tax-mob-reports" },
      { path: "/tax/evidence", testId: "tax-evidence-panel", desktop: "tax-desk-evidence", mobile: "tax-mob-evidence" },
    ];

    for (const route of routes) {
      await page.setViewportSize({ width: 1440, height: 900 });
      await openView(page, route.path, route.testId);
      await shot(page, route.desktop);
      await expect(page.getByTestId("tax-cohort-note")).toBeVisible();
      await expect(page.getByTestId("tax-view-tabs")).toBeVisible();
      await expect(page.getByTestId("tax-ai-panel")).toBeVisible();
      await expect(page.getByText("Gemini not configured").first()).toBeVisible();
    }

    for (const route of [
      { path: "/tax/overview", name: "tax-tab-overview" },
      { path: "/tax/reconciliation", name: "tax-tab-reconciliation" },
      { path: "/tax/compliance", name: "tax-tab-compliance" },
    ]) {
      await page.setViewportSize({ width: 1024, height: 768 });
      await openView(page, route.path, route.path.includes("reconciliation") ? "tax-reconciliation-panel" : route.path.includes("compliance") ? "tax-review-workspace" : "tax-kpi-grid");
      await shot(page, route.name);
    }

    for (const route of routes) {
      await page.setViewportSize({ width: 390, height: 844 });
      await openView(page, route.path, route.testId);
      await shot(page, route.mobile);
    }

    assertDiagnostics(diagnostics);
  });

  test("preserves legacy overview and exposes detailed tax sections", async ({ page }) => {
    const diagnostics = attachDiagnostics(page);
    await openView(page, "/tax", "tax-kpi-grid");
    await expect(page.getByTestId("tax-analytics")).toBeVisible();
    await expect(page.getByTestId("tax-reconciliation")).toBeVisible();
    await expect(page.getByTestId("tax-explorer")).toBeVisible();
    await shot(page, "tax-desk-legacy-overview");

    await openView(page, "/tax/reconciliation", "tax-reconciliation-panel");
    await expect(page.getByTestId("tax-all-anomalies")).toBeVisible();
    await expect(page.getByTestId("tax-all-insights")).toBeVisible();
    for (const status of ["Matched", "Difference detected", "Missing evidence", "Not applicable", "Requires review"]) {
      await expect(page.getByTestId("tax-reconciliation-status-legend")).toContainText(status);
    }
    await shot(page, "tax-desk-all-anomalies");
    await shot(page, "tax-desk-all-insights");
    await openView(page, "/tax/compliance", "tax-data-quality-panel");
    await shot(page, "tax-desk-missing-evidence");

    assertDiagnostics(diagnostics);
  });

  test("persists financial year, quarter and compliance filters through reload and SSE invalidation", async ({ page, request }) => {
    const diagnostics = attachDiagnostics(page);
    await openView(page, "/tax/overview", "tax-kpi-grid");
    const fySelect = page.getByTestId("tax-fy-select");
    const options = await fySelect.locator("option").evaluateAll((nodes) =>
      nodes.map((node) => (node as HTMLOptionElement).value).filter(Boolean),
    );
    expect(options.length).toBeGreaterThan(0);
    const financialYear = options[0];
    await fySelect.selectOption(financialYear);
    await page.getByTestId("tax-quarter-select").selectOption("Q1");
    await expect(page).toHaveURL(new RegExp(`financial_year=${financialYear.replace("-", "-")}`));
    await expect(page).toHaveURL(/quarter=Q1/);
    await expect(page.getByTestId("tax-cohort-note")).toBeVisible({ timeout: 20_000 });
    await expect(page.getByTestId("tax-cohort-note")).toContainText(`Financial year: ${financialYear}`, { timeout: 20_000 });
    await expect(page.getByTestId("tax-cohort-note")).toContainText("Quarter: Q1", { timeout: 20_000 });
    await shot(page, "tax-desk-quarterly-filter");

    const url = page.url();
    await openView(page, url, "tax-kpi-grid");
    await expect(page.getByTestId("tax-fy-select")).toHaveValue(financialYear);
    await expect(page.getByTestId("tax-quarter-select")).toHaveValue("Q1");

    const before = await request.get(`http://localhost:8010/api/v1/tax/intelligence/reconciliation-v2?financial_year=${financialYear}&quarter=Q1`);
    expect(before.ok()).toBeTruthy();
    await openView(page, "/tax/reconciliation?financial_year=" + financialYear + "&quarter=Q1", "tax-reconciliation-panel");
    await request.post("http://localhost:8010/api/v1/simulation/stop");
    const started = await request.post("http://localhost:8010/api/v1/simulation/start", {
      data: { speed: 5, max_transactions: 5 },
    });
    expect(started.ok()).toBeTruthy();
    try {
      await expect(page.getByTestId("tax-new-activity")).toBeVisible({ timeout: 20_000 });
    } finally {
      await request.post("http://localhost:8010/api/v1/simulation/stop");
    }
    await expect(page).toHaveURL(/financial_year=/);
    await expect(page).toHaveURL(/quarter=Q1/);
    await expect(page.getByTestId("tax-reconciliation-panel")).toBeVisible();

    assertDiagnostics(diagnostics);
  });

  test("links tax rows to authoritative invoice, settlement and refund records", async ({ page }) => {
    const diagnostics = attachDiagnostics(page);
    await openView(page, "/tax/invoice-gst", "tax-invoice-gst-panel");
    await expect(page.getByTestId("tax-source-link").first()).toHaveAttribute("href", /^\/invoices\//);
    await openView(page, "/tax/adjustments", "tax-settlement-deductions-panel");
    const hrefs = await page.getByTestId("tax-source-link").evaluateAll((nodes) =>
      nodes.map((node) => node.getAttribute("href") ?? ""),
    );
    expect(hrefs.some((href) => href.startsWith("/settlements/"))).toBeTruthy();
    expect(hrefs.some((href) => href.startsWith("/refunds/"))).toBeTruthy();
    assertDiagnostics(diagnostics);
  });

  test("saves an accountant review note and manages a follow-up reminder", async ({ page }) => {
    const diagnostics = attachDiagnostics(page);
    await openView(page, "/tax/compliance", "tax-review-workspace");
    await page.getByTestId("tax-review-status").selectOption("under_review");
    await page.getByTestId("tax-review-note").fill("Verified invoice GST components against source records.");
    await page.getByTestId("tax-review-save").click();
    await expect(page.getByTestId("tax-review-save-status")).toContainText("saved");

    const title = `Request evidence ${Date.now().toString(36)}`;
    await page.getByTestId("tax-reminder-title").fill(title);
    await page.getByTestId("tax-reminder-due-date").fill("2026-12-15");
    await page.getByTestId("tax-reminder-add").click();
    const row = page.getByTestId("tax-reminder-row").filter({ hasText: title });
    await expect(row).toBeVisible();
    await row.getByTestId("tax-reminder-complete").click();
    await expect(row).toContainText("Completed");
    assertDiagnostics(diagnostics);
  });

  test("downloads all CSV reports and the PDF period summary", async ({ page }) => {
    const diagnostics = attachDiagnostics(page);
    await openView(page, "/tax/reports", "tax-report-downloads");
    const reports = [
      "invoice_gst",
      "processing_fees",
      "settlement_deductions",
      "refund_adjustments",
      "credit_adjustments",
      "reconciliation",
      "missing_evidence",
      "period_summary",
      "accountant_review",
    ];
    for (const report of reports) {
      const downloadPromise = page.waitForEvent("download");
      await page.getByTestId(`tax-report-${report}-csv`).click();
      const download = await downloadPromise;
      expect(download.suggestedFilename()).toMatch(/\.csv$/);
    }
    const pdfPromise = page.waitForEvent("download");
    await page.getByTestId("tax-report-pdf-summary").click();
    const pdf = await pdfPromise;
    expect(pdf.suggestedFilename()).toMatch(/\.pdf$/);
    await shot(page, "tax-desk-csv-exports");
    await shot(page, "tax-desk-pdf-summary");
    await shot(page, "tax-desk-finsight-panel");
    assertDiagnostics(diagnostics);
  });
});
