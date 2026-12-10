import { expect, test } from "../fixtures";
import type { APIRequestContext, Page } from "@playwright/test";

const SCREENSHOT_DIR = "storage/screenshots/phase08";
const BACKEND = "http://localhost:8010";

async function openExplorer(page: Page, query = "") {
  await Promise.all([
    page.waitForResponse((response) => response.url().includes("/api/v1/settlements/summary") && response.status() === 200),
    page.waitForResponse((response) => response.url().includes("/api/v1/settlements/trends") && response.status() === 200),
    page.waitForResponse((response) => response.url().includes("/api/v1/settlements/explorer") && response.status() === 200),
    page.goto(`/settlements${query}`),
  ]);
  await expect(page.getByRole("heading", { name: "Settlement Explorer", exact: true })).toBeVisible();
}

async function firstSettlementId(request: APIRequestContext): Promise<string> {
  const response = await request.get(`${BACKEND}/api/v1/settlements/explorer?page_size=5`);
  expect(response.ok()).toBeTruthy();
  const body = await response.json();
  expect(body.items.length).toBeGreaterThan(0);
  return body.items[0].id as string;
}

async function openDetail(page: Page, settlementId: string) {
  await Promise.all([
    page.waitForResponse((response) => response.url().includes(`/settlements/${settlementId}/detail`) && response.status() === 200),
    page.goto(`/settlements/${encodeURIComponent(settlementId)}`),
  ]);
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.getByRole("tab", { name: "Overview" })).toBeVisible();
}

test("explorer loads authoritative KPIs, analytics and settlement rows", async ({ page }, testInfo) => {
  if (testInfo.project.name !== "desktop") test.skip();

  const pageErrors: string[] = [];
  const apiErrors: string[] = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));
  page.on("response", (response) => {
    if (response.url().includes("/api/v1/settlements") && response.status() >= 400) {
      apiErrors.push(`${response.status()} ${response.url()}`);
    }
  });

  await openExplorer(page);

  const kpis = page.getByRole("region", { name: "Settlement key performance indicators" });
  await expect(kpis.getByText("Completed payouts", { exact: true })).toBeVisible();
  await expect(kpis.getByText("Pending settlements", { exact: true })).toBeVisible();
  await expect(kpis.getByText("Discrepancies", { exact: true })).toBeVisible();
  await expect(kpis.getByText("Next settlement", { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Expected vs actual payout" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Reconciliation distribution" })).toBeVisible();
  await expect(page.getByText("Server-side pagination and sorting")).toBeVisible();
  await expect(page.getByRole("row", { name: /GENSET|SIMSET/ }).first()).toBeVisible();
  await expect(page.getByText(/Stream connected/)).toBeVisible();

  const streamRequests = await page.evaluate(
    () => performance.getEntriesByType("resource").filter((entry) => entry.name.includes("/api/v1/events/stream")).length,
  );
  expect(streamRequests).toBeLessThanOrEqual(1);
  expect(pageErrors).toEqual([]);
  expect(apiErrors).toEqual([]);
});

test("filters, custom range and persistence survive URL round trips", async ({ page }, testInfo) => {
  if (testInfo.project.name !== "desktop") test.skip();
  await openExplorer(page);

  await page.getByLabel("Filter by settlement status").selectOption("completed");
  await expect(page).toHaveURL(/status=completed/);
  await page.getByLabel("Filter by reconciliation status").selectOption("matched");
  await expect(page).toHaveURL(/reconciliation=matched/);
  await page.getByLabel("Filter by discrepancy").selectOption("shortfall");
  await expect(page).toHaveURL(/discrepancy=shortfall/);
  await page.getByLabel("Filter by scheduled status").selectOption("not_upcoming");
  await expect(page).toHaveURL(/scheduled=not_upcoming/);
  await page.getByLabel("Minimum payout amount in rupees").fill("100.50");
  await page.getByLabel("Maximum payout amount in rupees").fill("9000");
  await page.getByPlaceholder("Search settlement ID, reference or UTR").fill("SETTLE");

  await page.getByLabel("Settlement date range").selectOption("custom");
  const start = new Date(Date.now() - 7 * 86_400_000).toISOString().slice(0, 10);
  const end = new Date().toISOString().slice(0, 10);
  await page.getByLabel("Custom settlement range start").fill(start);
  await page.getByLabel("Custom settlement range end").fill(end);
  await page.getByRole("button", { name: "Apply" }).first().click();

  await expect(page).toHaveURL(/range=custom/);
  await expect(page).toHaveURL(/start_date=/);
  await expect(page).toHaveURL(/end_date=/);
  await expect(page.getByLabel("Custom settlement range start")).toHaveValue(start);
  await expect(page.getByLabel("Custom settlement range end")).toHaveValue(end);

  await page.reload();
  await expect(page.getByLabel("Settlement date range")).toHaveValue("custom");
  await expect(page.getByLabel("Filter by settlement status")).toHaveValue("completed");
  await expect(page.getByLabel("Minimum payout amount in rupees")).toHaveValue("100.50");
});

test("sorting, pagination and trend bucket clicks persist in the URL", async ({ page }, testInfo) => {
  if (testInfo.project.name !== "desktop") test.skip();
  await openExplorer(page, "?page_size=10");

  await page.getByRole("button", { name: /Sort by Expected payout/ }).click();
  await expect(page).toHaveURL(/sort_by=expected_payout_paise/);

  const next = page.getByRole("button", { name: "Next page" });
  if (await next.isEnabled()) {
    await next.click();
    await expect(page).toHaveURL(/page=2/);
  }

  await page.getByRole("group", { name: "Filter by date bucket" }).getByRole("button").first().click();
  await expect(page).toHaveURL(/range=custom/);
  await expect(page).toHaveURL(/start_date=/);
});

test("invalid filters and empty results use authoritative error and empty states", async ({ page }, testInfo) => {
  if (testInfo.project.name !== "desktop") test.skip();
  await page.goto("/settlements?min_amount=500&max_amount=100");
  await expect(page.locator('p[role="alert"]').filter({ hasText: "Minimum amount must be less than or equal to maximum amount." })).toBeVisible();

  await openExplorer(page, "?search=NO-SETTLEMENT-MATCHES-THIS-QUERY");
  await expect(page.getByText("No settlements match these filters")).toBeVisible();
});

test("detail supports direct URL, refresh, tabs and back navigation", async ({ page, request }, testInfo) => {
  if (testInfo.project.name !== "desktop") test.skip();
  const settlementId = await firstSettlementId(request);
  await openExplorer(page);
  await Promise.all([
    page.waitForResponse((response) => response.url().includes(`/settlements/${settlementId}/detail`) && response.status() === 200),
    page.getByRole("link", { name: /Open settlement/ }).first().click(),
  ]);
  await expect(page).toHaveURL(new RegExp(`/settlements/${settlementId}`));

  await expect(page.getByRole("heading", { name: "Payout waterfall" })).toBeVisible();
  await page.getByRole("tab", { name: "Transactions" }).click();
  await expect(page.getByRole("heading", { name: "Allocated transactions" })).toBeVisible();
  await page.getByRole("tab", { name: "Refunds" }).click();
  await expect(page.getByRole("heading", { name: "Refunds", exact: true })).toBeVisible();
  await page.getByRole("tab", { name: "Fees & Taxes" }).click();
  await expect(page.getByRole("heading", { name: "Fees, taxes and adjustments" })).toBeVisible();
  await page.getByRole("tab", { name: "Adjustments" }).click();
  await expect(page.getByRole("heading", { name: "Adjustments", exact: true })).toBeVisible();
  await page.getByRole("tab", { name: "Timeline" }).click();
  await expect(page.getByRole("heading", { name: "Settlement timeline" })).toBeVisible();
  await page.getByRole("tab", { name: "Financial Evidence" }).click();
  await expect(page.getByRole("heading", { name: "Discrepancy analysis" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Financial evidence" })).toBeVisible();

  await page.reload();
  await expect(page).toHaveURL(new RegExp(`/settlements/${settlementId}`));
  await expect(page.getByRole("tab", { name: "Overview" })).toBeVisible();
  await page.goBack();
  await expect(page).toHaveURL(/\/settlements(\?|$)/);

  await openDetail(page, settlementId);
  await expect(page).toHaveURL(new RegExp(`/settlements/${settlementId}`));
});

test("CSV exports download from explorer and detail", async ({ page, request }, testInfo) => {
  if (testInfo.project.name !== "desktop") test.skip();
  await openExplorer(page);

  const [explorerDownload] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Export CSV" }).click(),
  ]);
  expect(explorerDownload.suggestedFilename()).toContain("settlements_export.csv");

  const settlementId = await firstSettlementId(request);
  await openDetail(page, settlementId);
  await page.getByRole("tab", { name: "Fees & Taxes" }).click();

  const [breakdownDownload] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Breakdown CSV" }).click(),
  ]);
  expect(breakdownDownload.suggestedFilename()).toContain("breakdown.csv");

  const [transactionsDownload] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Transactions CSV" }).click(),
  ]);
  expect(transactionsDownload.suggestedFilename()).toContain("transactions.csv");
});

test("settlement explorer has no horizontal overflow at project and tablet widths", async ({ page }, testInfo) => {
  await openExplorer(page);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);
  await page.screenshot({ path: `${SCREENSHOT_DIR}/settlements-${testInfo.project.name}.png`, fullPage: true });

  if (testInfo.project.name === "desktop") {
    await page.setViewportSize({ width: 1024, height: 768 });
    const tabletOverflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(tabletOverflow).toBeLessThanOrEqual(1);
    await page.screenshot({ path: `${SCREENSHOT_DIR}/settlements-tablet.png`, fullPage: true });
  }
});

test("phase 08 settlement screenshots capture filters, analytics and detail sections", async ({ page, request }, testInfo) => {
  if (testInfo.project.name !== "desktop") test.skip();
  await openExplorer(page);

  await page.getByRole("button", { name: "Columns" }).click();
  await page.screenshot({ path: `${SCREENSHOT_DIR}/settlement-filters.png`, fullPage: true });
  await page.keyboard.press("Escape");
  await page.screenshot({ path: `${SCREENSHOT_DIR}/settlement-analytics.png`, fullPage: true });
  await page.screenshot({ path: `${SCREENSHOT_DIR}/settlement-live-update.png`, fullPage: true });

  await page.goto("/settlements?search=NO-SETTLEMENT-MATCHES-THIS-QUERY");
  await expect(page.getByText("No settlements match these filters")).toBeVisible();
  await page.screenshot({ path: `${SCREENSHOT_DIR}/settlement-empty-state.png`, fullPage: true });

  await page.goto("/settlements?min_amount=500&max_amount=100");
  await expect(page.locator('p[role="alert"]').filter({ hasText: "Minimum amount must be less than or equal to maximum amount." })).toBeVisible();
  await page.screenshot({ path: `${SCREENSHOT_DIR}/settlement-error-state.png`, fullPage: true });

  const settlementId = await firstSettlementId(request);
  await openDetail(page, settlementId);
  await page.screenshot({ path: `${SCREENSHOT_DIR}/settlement-detail.png`, fullPage: true });

  await page.getByRole("tab", { name: "Fees & Taxes" }).click();
  await page.screenshot({ path: `${SCREENSHOT_DIR}/settlement-payout-breakdown.png`, fullPage: true });
  await page.getByRole("tab", { name: "Transactions" }).click();
  await page.screenshot({ path: `${SCREENSHOT_DIR}/settlement-transactions.png`, fullPage: true });
  await page.getByRole("tab", { name: "Refunds" }).click();
  await page.screenshot({ path: `${SCREENSHOT_DIR}/settlement-refunds.png`, fullPage: true });
  await page.getByRole("tab", { name: "Fees & Taxes" }).click();
  await page.screenshot({ path: `${SCREENSHOT_DIR}/settlement-fees-gst.png`, fullPage: true });
  await page.getByRole("tab", { name: "Adjustments" }).click();
  await page.screenshot({ path: `${SCREENSHOT_DIR}/settlement-adjustments.png`, fullPage: true });
  await page.getByRole("tab", { name: "Timeline" }).click();
  await page.screenshot({ path: `${SCREENSHOT_DIR}/settlement-timeline.png`, fullPage: true });
  await page.getByRole("tab", { name: "Financial Evidence" }).click();
  await page.screenshot({ path: `${SCREENSHOT_DIR}/settlement-discrepancy.png`, fullPage: true });
  await page.screenshot({ path: `${SCREENSHOT_DIR}/settlement-evidence.png`, fullPage: true });
});
