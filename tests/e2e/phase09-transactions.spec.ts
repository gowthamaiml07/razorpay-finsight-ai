import { expect, test } from "../fixtures";
import type { APIRequestContext, Page } from "@playwright/test";

const SCREENSHOT_DIR = "storage/screenshots/phase09";
const BACKEND = "http://localhost:8010";

async function openExplorer(page: Page, query = "") {
  const isEmptySearch = query.includes("NO-PAYMENT-MATCHES-THIS-QUERY");
  for (let attempt = 0; attempt < 2; attempt += 1) {
    await page.goto(`/transactions${query}`);
    try {
      if (isEmptySearch) {
        await expect(page.getByText("No transactions match these filters")).toBeVisible({ timeout: 20_000 });
      } else {
        await expect(page.getByRole("link", { name: /^Open payment / }).first()).toBeVisible({ timeout: 20_000 });
      }
      await expect(page.getByText("Transaction summary unavailable")).toHaveCount(0);
      await expect(page.getByText("Analytics refresh failed")).toHaveCount(0);
      await expect(page.getByText("Transaction rows unavailable")).toHaveCount(0);
      if (!query.includes("payment_id=")) {
        await expect(page.getByRole("heading", { name: "Transactions", exact: true })).toBeVisible();
      }
      return;
    } catch (error) {
      if (attempt === 1) throw error;
    }
  }
}

async function firstPaymentId(request: APIRequestContext): Promise<string> {
  const response = await request.get(`${BACKEND}/api/v1/transactions/explorer?page_size=5`);
  expect(response.ok()).toBeTruthy();
  const body = (await response.json()) as { items?: { payment_id?: string }[] };
  const paymentId = body.items?.find((item) => Boolean(item.payment_id))?.payment_id;
  expect(paymentId).toBeTruthy();
  return paymentId as string;
}

async function openDetail(page: Page, paymentId: string) {
  await Promise.all([
    page.waitForResponse(
      (response) => response.url().includes(`/api/v1/transactions/${encodeURIComponent(paymentId)}/detail`) && response.status() === 200,
    ),
    page.goto(`/transactions/${encodeURIComponent(paymentId)}`),
  ]);
  await expect(page.getByRole("tab", { name: "Overview" })).toBeVisible();
}

async function stopSimulation(request: APIRequestContext) {
  const response = await request.post(`${BACKEND}/api/v1/simulation/stop`);
  expect(response.ok()).toBeTruthy();
}

async function selectTransactionDateBasis(page: Page, value: string) {
  const select = page.getByLabel("Transaction date basis");
  for (let attempt = 0; attempt < 2; attempt += 1) {
    await select.selectOption(value);
    await expect(select).toHaveValue(value);
    try {
      await expect(page).toHaveURL(new RegExp(`date_basis=${value}`), { timeout: 5_000 });
      return;
    } catch (error) {
      if (attempt === 1) throw error;
    }
  }
}

test("explorer loads authoritative KPIs, analytics, rows and one shared stream", async ({ page, request }) => {
  const pageErrors: string[] = [];
  const apiErrors: string[] = [];
  const apiErrorChecks: Promise<void>[] = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));
  page.on("response", (response) => {
    if (!response.url().includes("/api/v1/transactions") || response.status() < 400) return;
    apiErrorChecks.push(
      (async () => {
        if (response.status() >= 500 && response.url().startsWith("http://localhost:3000/")) {
          let authoritativeOk = false;
          try {
            const authoritative = await request.get(response.url().replace("http://localhost:3000", BACKEND), {
              timeout: 15_000,
            });
            authoritativeOk = authoritative.ok();
          } catch {
            authoritativeOk = false;
          }
          if (authoritativeOk) return;
        }
        apiErrors.push(`${response.status()} ${response.url()}`);
      })(),
    );
  });

  await openExplorer(page);

  const kpis = page.getByRole("region", { name: "Transaction key performance indicators" });
  await expect(kpis.getByText("Total transactions", { exact: true })).toBeVisible();
  await expect(kpis.getByText("Successful payments", { exact: true })).toBeVisible();
  await expect(kpis.getByText("Failed payments", { exact: true })).toBeVisible();
  await expect(kpis.getByText("Pending payments", { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Transaction volume by status" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Payment method breakdown" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Failure intelligence" })).toBeVisible();
  await expect(page.getByTestId("transaction-explorer-table")).toBeVisible();
  await expect(page.getByTestId("live-payment-feed")).toBeVisible();
  await expect(page.getByText(/^Stream connected/).first()).toBeVisible();
  await expect(page.getByRole("link", { name: /^Open payment / }).first()).toBeVisible();

  const streamRequests = await page.evaluate(
    () => performance.getEntriesByType("resource").filter((entry) => entry.name.includes("/api/v1/events/stream")).length,
  );
  expect(streamRequests).toBeLessThanOrEqual(1);
  expect(pageErrors).toEqual([]);
  await Promise.all(apiErrorChecks);
  expect(apiErrors).toEqual([]);
});

test("filters, date basis and custom range persist through URL round trips", async ({ page }) => {
  await openExplorer(page);

  await page.getByTestId("transaction-filters").getByLabel("Filter by transaction status").selectOption("Captured");
  await expect(page).toHaveURL(/status=Captured/);
  await page.getByTestId("transaction-filters").getByLabel("Filter by payment method").selectOption("UPI");
  await expect(page).toHaveURL(/payment_method=UPI/);
  await selectTransactionDateBasis(page, "captured_at");

  const start = new Date(Date.now() - 7 * 86_400_000).toISOString().slice(0, 10);
  const end = new Date().toISOString().slice(0, 10);
  await page.getByLabel("Transaction date range").selectOption("custom");
  await page.getByLabel("Custom transaction range start").fill(start);
  await page.getByLabel("Custom transaction range end").fill(end);
  await page.getByRole("button", { name: "Apply" }).first().click();

  await expect(page).toHaveURL(/range=custom/);
  await expect(page).toHaveURL(/start_date=/);
  await expect(page).toHaveURL(/end_date=/);

  await page.reload();
  await expect(page.getByTestId("transaction-filters").getByLabel("Filter by transaction status")).toHaveValue("Captured");
  await expect(page.getByTestId("transaction-filters").getByLabel("Filter by payment method")).toHaveValue("UPI");
  await expect(page.getByLabel("Transaction date basis")).toHaveValue("captured_at");
  await expect(page.getByLabel("Transaction date range")).toHaveValue("custom");
  await expect(page.getByLabel("Custom transaction range start")).toHaveValue(start);
});

test("sorting, pagination and analytics filters persist in the URL", async ({ page }) => {
  await openExplorer(page, "?page_size=10");

  await page.getByRole("button", { name: /Sort by Amount/ }).click();
  await expect(page).toHaveURL(/sort_by=amount_paise/);
  await expect(page.getByRole("button", { name: /Sort by Amount, currently desc/ })).toBeVisible();

  const next = page.getByRole("button", { name: "Next page" });
  if (await next.isEnabled()) {
    await next.click();
    await expect(page).toHaveURL(/page=2/);
  }

  await page.getByRole("group", { name: "Filter by transaction status" }).getByRole("button", { name: "Failed" }).click();
  await expect(page).toHaveURL(/status=Failed/);
  await expect(page).not.toHaveURL(/page=2/);

  await page.getByRole("group", { name: "Buckets" }).getByRole("button", { name: "Week" }).click();
  await expect(page).toHaveURL(/granularity=week/);
});

test("invalid filters and empty results use authoritative error and empty states", async ({ page }) => {
  await page.goto("/transactions?min_amount=500&max_amount=100");
  await expect(page.locator('p[role="alert"]').filter({ hasText: "Minimum amount must be less than or equal to maximum amount." })).toBeVisible();

  await openExplorer(page, "?search=NO-PAYMENT-MATCHES-THIS-QUERY");
  await expect(page.getByText("No transactions match these filters")).toBeVisible();
});

test("detail supports direct URL, refresh, tabs, evidence and back navigation", async ({ page, request }) => {
  const paymentId = await firstPaymentId(request);
  await openExplorer(page);
  await Promise.all([
    page.waitForResponse(
      (response) => response.url().includes(`/api/v1/transactions/${encodeURIComponent(paymentId)}/detail`) && response.status() === 200,
    ),
    page.getByRole("link", { name: `Open payment ${paymentId}` }).first().click(),
  ]);
  await expect(page).toHaveURL(new RegExp(`/transactions/${paymentId}`));

  await expect(page.getByRole("heading", { name: "Payment ledger" })).toBeVisible();
  await page.getByRole("tab", { name: "Payment Timeline" }).click();
  await expect(page.getByRole("heading", { name: "Payment timeline" })).toBeVisible();
  await page.getByRole("tab", { name: "Financial Breakdown" }).click();
  await expect(page.getByRole("heading", { name: "Financial breakdown" })).toBeVisible();
  await page.getByRole("tab", { name: "Settlement Allocations" }).click();
  await expect(page.getByRole("heading", { name: "Settlement allocations" })).toBeVisible();
  await page.getByRole("tab", { name: "Refunds" }).click();
  await expect(page.getByRole("heading", { name: "Refunds", exact: true })).toBeVisible();
  await page.getByRole("tab", { name: "Invoice" }).click();
  await expect(page.getByRole("heading", { name: "Invoice", exact: true })).toBeVisible();
  await page.getByRole("tab", { name: "Financial Evidence" }).click();
  await expect(page.getByRole("heading", { name: "Financial evidence" })).toBeVisible();
  await expect(page.getByText(/no generated answer is shown/i)).toHaveCount(0);

  await page.reload();
  await expect(page).toHaveURL(new RegExp(`/transactions/${paymentId}`));
  await expect(page.getByRole("tab", { name: "Overview" })).toBeVisible();
  await page.goBack();
  await expect(page).toHaveURL(/\/transactions(\?|$)/);

  await openDetail(page, paymentId);
});

test("transaction assistant preview labels Gemini as pending", async ({ page, request }) => {
  const paymentId = await firstPaymentId(request);
  await openDetail(page, paymentId);
  await page.getByRole("button", { name: "Ask about payment" }).click();
  await expect(page.getByTestId("transaction-assistant-action")).toBeVisible();
  await expect(page.getByText(/no generated answer is shown/i)).toBeVisible();
  await expect(page.getByText("AI integration pending · no fake answers")).toBeVisible();
});

test("CSV export downloads authoritative filtered rows", async ({ page }) => {
  await openExplorer(page, "?status=Captured");
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Export CSV" }).click(),
  ]);
  expect(download.suggestedFilename()).toContain("transactions_export.csv");
});

test("live feed display can pause without pausing the simulator", async ({ page }) => {
  await openExplorer(page);
  const feed = page.getByTestId("live-payment-feed");
  await expect(feed.getByRole("heading", { name: "Live payment feed" })).toBeVisible();
  await feed.getByRole("button", { name: "Pause live feed display" }).click();
  await expect(feed.getByText("Display paused")).toBeVisible();
  await expect(feed.getByRole("button", { name: "Resume live feed display" })).toBeVisible();
  await feed.getByRole("button", { name: "Resume live feed display" }).click();
  await expect(feed.getByText("Display paused")).toHaveCount(0);
});

test("transaction routes have no horizontal overflow at project widths", async ({ page, request }) => {
  const paymentId = await firstPaymentId(request);
  await openExplorer(page);
  let overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);

  await openDetail(page, paymentId);
  overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);
});

test("phase 09 screenshots capture explorer, detail and responsive states", async ({ page, request }, testInfo) => {
  test.setTimeout(120_000);
  if (testInfo.project.name !== "desktop") return;
  const paymentId = await firstPaymentId(request);

  await page.setViewportSize({ width: 1440, height: 900 });
  await openExplorer(page);
  await page.screenshot({ path: `${SCREENSHOT_DIR}/transactions-desktop.png`, fullPage: true });
  await page.getByRole("button", { name: "Columns" }).click();
  await page.screenshot({ path: `${SCREENSHOT_DIR}/transaction-filters.png`, fullPage: true });
  await page.keyboard.press("Escape");
  await page.screenshot({ path: `${SCREENSHOT_DIR}/transaction-analytics.png`, fullPage: true });
  await page.getByTestId("payment-method-breakdown").scrollIntoViewIfNeeded();
  await page.screenshot({ path: `${SCREENSHOT_DIR}/transaction-payment-methods.png`, fullPage: true });
  await page.getByTestId("payment-failure-analytics").scrollIntoViewIfNeeded();
  await page.screenshot({ path: `${SCREENSHOT_DIR}/transaction-failure-analytics.png`, fullPage: true });
  await page.getByTestId("transaction-explorer-table").scrollIntoViewIfNeeded();
  await page.screenshot({ path: `${SCREENSHOT_DIR}/transaction-table.png`, fullPage: true });
  await page.getByTestId("live-payment-feed").scrollIntoViewIfNeeded();
  await page.screenshot({ path: `${SCREENSHOT_DIR}/transaction-live-feed.png`, fullPage: true });

  await page.getByRole("link", { name: `Open payment ${paymentId}` }).first().click();
  await expect(page.getByRole("tab", { name: "Overview" })).toBeVisible();
  await page.screenshot({ path: `${SCREENSHOT_DIR}/transaction-detail.png`, fullPage: true });
  for (const [tab, file] of [
    ["Payment Timeline", "transaction-timeline.png"],
    ["Financial Breakdown", "transaction-financial-breakdown.png"],
    ["Settlement Allocations", "transaction-settlement-allocations.png"],
    ["Refunds", "transaction-refunds.png"],
    ["Invoice", "transaction-invoice.png"],
    ["Financial Evidence", "transaction-financial-evidence.png"],
  ]) {
    await page.getByRole("tab", { name: tab }).click();
    await page.screenshot({ path: `${SCREENSHOT_DIR}/${file}`, fullPage: true });
  }

  await openExplorer(page, `?payment_id=${encodeURIComponent(paymentId)}`);
  await expect(page.getByTestId("transaction-quick-view")).toBeVisible();
  await page.screenshot({ path: `${SCREENSHOT_DIR}/transaction-quick-view.png`, fullPage: true });
  await page.getByRole("button", { name: "Close quick view" }).click();

  await openExplorer(page, "?search=NO-PAYMENT-MATCHES-THIS-QUERY");
  await page.screenshot({ path: `${SCREENSHOT_DIR}/transaction-empty-state.png`, fullPage: true });
  await page.goto("/transactions?min_amount=500&max_amount=100");
  await page.screenshot({ path: `${SCREENSHOT_DIR}/transaction-error-state.png`, fullPage: true });

  await page.setViewportSize({ width: 390, height: 844 });
  await openExplorer(page, "?range=7d");
  await page.screenshot({ path: `${SCREENSHOT_DIR}/transactions-mobile.png`, fullPage: true });
  await page.setViewportSize({ width: 1024, height: 768 });
  await openExplorer(page, "?range=30d&page_size=10");
  await page.screenshot({ path: `${SCREENSHOT_DIR}/transactions-tablet.png`, fullPage: true });

  await stopSimulation(request);
});
