import { expect, test } from "../fixtures";
import type { APIRequestContext, Page } from "@playwright/test";

const SCREENSHOT_DIR = "storage/screenshots/phase10";
const BACKEND = "http://localhost:8010";

async function openExplorer(page: Page, query = "") {
  await Promise.all([
    page.waitForResponse((response) => response.url().includes("/api/v1/invoices/summary") && response.status() === 200),
    page.waitForResponse((response) => response.url().includes("/api/v1/invoices/trends") && response.status() === 200),
    page.waitForResponse((response) => response.url().includes("/api/v1/invoices/aging") && response.status() === 200),
    page.waitForResponse((response) => response.url().includes("/api/v1/invoices/customers") && response.status() === 200),
    page.waitForResponse((response) => response.url().includes("/api/v1/invoices/explorer") && response.status() === 200),
    page.goto(`/invoices${query}`),
  ]);
  await expect(page.getByRole("heading", { name: "Invoices", exact: true })).toBeVisible();
}

async function firstInvoiceId(request: APIRequestContext): Promise<string> {
  const response = await request.get(`${BACKEND}/api/v1/invoices/explorer?page_size=5`);
  expect(response.ok()).toBeTruthy();
  const body = (await response.json()) as { items?: { id?: string }[] };
  const invoiceId = body.items?.find((item) => Boolean(item.id))?.id;
  expect(invoiceId).toBeTruthy();
  return invoiceId as string;
}

async function openDetail(page: Page, invoiceId: string) {
  await Promise.all([
    page.waitForResponse(
      (response) => response.url().includes(`/api/v1/invoices/${encodeURIComponent(invoiceId)}/detail`) && response.status() === 200,
    ),
    page.goto(`/invoices/${encodeURIComponent(invoiceId)}`),
  ]);
  await expect(page.getByTestId("invoice-detail")).toBeVisible();
}

test.afterAll(async ({ request }) => {
  await request.post(`${BACKEND}/api/v1/simulation/stop`);
});

test("workspace loads authoritative KPIs, analytics and rows with one shared stream", async ({ page }) => {
  const pageErrors: string[] = [];
  const apiErrors: string[] = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));
  page.on("response", (response) => {
    if (response.url().includes("/api/v1/invoices") && response.status() >= 400) {
      apiErrors.push(`${response.status()} ${response.url()}`);
    }
  });

  await openExplorer(page);

  await expect(page.getByTestId("invoice-summary")).toBeVisible();
  await expect(page.getByTestId("invoice-trends")).toBeVisible();
  await expect(page.getByTestId("invoice-aging")).toBeVisible();
  await expect(page.getByTestId("invoice-customers")).toBeVisible();
  await expect(page.getByTestId("invoice-explorer")).toBeVisible();
  await expect(page.getByTestId("invoice-row").first()).toBeVisible();
  await expect(page.getByTestId("invoice-export-link")).toBeVisible();

  const streamRequests = await page.evaluate(
    () => performance.getEntriesByType("resource").filter((entry) => entry.name.includes("/api/v1/events/stream")).length,
  );
  expect(streamRequests).toBeLessThanOrEqual(1);
  expect(pageErrors).toEqual([]);
  expect(apiErrors).toEqual([]);
});

test("filters, custom range and sorting persist through URL round trips", async ({ page }) => {
  await openExplorer(page);

  await page.getByTestId("invoice-status-filter").selectOption("overdue");
  await expect(page).toHaveURL(/status=overdue/);
  await page.getByLabel("Invoice date basis").selectOption("due_at");
  await expect(page).toHaveURL(/date_basis=due_at/);
  await page.getByTestId("invoice-search").fill("ACME");
  await expect(page).toHaveURL(/search=ACME/);

  await page.getByLabel("Invoice date range").selectOption("custom");
  await page.getByLabel("Invoice start date").fill("2026-10-01");
  await page.getByLabel("Invoice end date").fill("2026-11-24");
  await expect(page).toHaveURL(/range=custom/);
  await expect(page).toHaveURL(/start_date=2026-10-01/);
  await expect(page).toHaveURL(/end_date=2026-11-24/);

  await page.getByLabel("Invoice sort field").selectOption("total_amount_paise");
  await expect(page).toHaveURL(/sort_by=total_amount_paise/);
  await page.getByLabel("Invoice sort order").selectOption("asc");
  await expect(page).toHaveURL(/sort_order=asc/);

  await page.reload();
  await expect(page.getByTestId("invoice-status-filter")).toBeVisible();
  await expect(page.getByTestId("invoice-status-filter")).toHaveValue("overdue");
  await expect(page.getByLabel("Invoice date basis")).toHaveValue("due_at");
  await expect(page.getByLabel("Invoice sort field")).toBeVisible();
  await expect(page.getByLabel("Invoice sort field")).toHaveValue("total_amount_paise");
});

test("invalid filters and empty results use authoritative error and empty states", async ({ page }) => {
  await page.goto("/invoices?min_amount=500&max_amount=100");
  await expect(page.getByText("Minimum amount must be less than or equal to maximum amount.")).toBeVisible();

  await openExplorer(page, "?invoice_number=NO-INVOICE-MATCHES-THIS-QUERY");
  await expect(page.getByText("No invoices match these filters")).toBeVisible();
});

test("detail supports direct URL, tabs, evidence and back navigation", async ({ page, request }) => {
  const invoiceId = await firstInvoiceId(request);
  await page.goto("/invoices");
  await openDetail(page, invoiceId);
  await expect(page.getByTestId("invoice-line-items")).toBeVisible();
  await page.getByRole("tab", { name: "Payments" }).click();
  await expect(page.getByTestId("invoice-payments")).toBeVisible();
  await page.getByRole("tab", { name: "Timeline" }).click();
  await expect(page.getByTestId("invoice-timeline")).toBeVisible();
  await page.getByRole("tab", { name: "Evidence" }).click();
  await expect(page.getByTestId("invoice-evidence")).toBeVisible();
  await page.getByRole("tab", { name: "Reminders" }).click();
  await expect(page.getByTestId("invoice-reminders")).toBeVisible();
  await expect(page.getByTestId("invoice-pdf-link")).toBeVisible();

  await page.reload();
  await expect(page).toHaveURL(new RegExp(`/invoices/${invoiceId}`));
  await page.goBack();
  await expect(page).toHaveURL(/\/invoices(\?|$)/);
});

test("create form previews deterministic totals and opens the authoritative detail", async ({ page }) => {
  const invoiceNumber = `E2E-INV-${Date.now().toString().slice(-8)}`;
  await page.goto("/invoices/new");
  await expect(page.getByTestId("invoice-new-form")).toBeVisible();

  await page.getByLabel("Invoice number").fill(invoiceNumber);
  await page.getByLabel("Customer reference").fill("E2E Customer");
  await page.getByLabel("Description 1").fill("Implementation services");
  await page.getByLabel("Quantity 1").fill("2");
  await page.getByLabel("Unit price 1").fill("1000");
  await page.getByLabel("Tax rate 1").fill("18");

  const preview = page.getByTestId("invoice-preview");
  await expect(preview.getByText("₹2,360")).toBeVisible();

  await Promise.all([
    page.waitForResponse((response) => new URL(response.url()).pathname === "/api/v1/invoices" && response.request().method() === "POST" && response.status() === 201),
    page.getByRole("button", { name: "Create draft" }).click(),
  ]);
  await expect(page).toHaveURL(/\/invoices\/[^/]+$/);
  await expect(page.getByTestId("invoice-detail")).toBeVisible();
  await expect(page.getByTestId("invoice-detail").getByText(invoiceNumber)).toBeVisible();
});

test("draft edit, reminder and simulated payment remain authoritative", async ({ page }) => {
  const invoiceId = await page
    .request.get(`${BACKEND}/api/v1/invoices/explorer?status=draft&page_size=5`)
    .then((response) => response.json() as Promise<{ items?: { id?: string }[] }>)
    .then((body) => body.items?.find((item) => Boolean(item.id))?.id);

  if (!invoiceId) {
    test.skip(true, "No draft invoice is available in the seeded dataset.");
    return;
  }

  await openDetail(page, invoiceId);
  await page.getByRole("link", { name: "Edit draft" }).click();
  await expect(page.getByLabel("Customer reference")).toBeVisible();
  await page.getByLabel("Customer reference").fill("Edited E2E Customer");
  await Promise.all([
    page.waitForResponse(
      (response) => response.url().includes(`/api/v1/invoices/${invoiceId}`) && response.request().method() === "PATCH" && response.status() === 200,
    ),
    page.getByRole("button", { name: "Save changes" }).click(),
  ]);
  await expect(page).toHaveURL(new RegExp(`/invoices/${invoiceId}$`));

  await page.getByTestId("invoice-reminder-button").click();
  await page.getByLabel("Reminder message").fill("E2E reminder after edit");
  await Promise.all([
    page.waitForResponse((response) => response.url().includes(`/api/v1/invoices/${invoiceId}/reminders`) && response.request().method() === "POST" && response.status() === 201),
    page.getByRole("button", { name: "Record reminder" }).click(),
  ]);

  await page.getByTestId("invoice-simulate-payment").click();
  await Promise.all([
    page.waitForResponse((response) => response.url().includes(`/api/v1/invoices/${invoiceId}/simulate-payment`) && response.status() === 200),
    page.getByRole("button", { name: "Record simulated payment" }).click(),
  ]);
  await expect(page.getByText(/Simulated payment recorded/)).toBeVisible();
});

test("filtered SSE invalidation preserves invoice URL state", async ({ page, request }) => {
  await openExplorer(page, "?status=overdue&sort_order=asc");
  const invoiceId = await firstInvoiceId(request);
  const response = await request.post(`${BACKEND}/api/v1/invoices/${invoiceId}/reminders`, {
    data: { channel: "manual", message: "E2E SSE invalidation check" },
  });
  expect(response.ok()).toBeTruthy();
  await expect(page).toHaveURL(/status=overdue/);
  await expect(page).toHaveURL(/sort_order=asc/);
  await expect(page.getByTestId("invoice-explorer")).toBeVisible();
});

test("invoice routes have no horizontal overflow at project widths", async ({ page, request }) => {
  const invoiceId = await firstInvoiceId(request);
  await openExplorer(page);
  let overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);

  await openDetail(page, invoiceId);
  overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);

  await page.setViewportSize({ width: 390, height: 844 });
  overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);
});

test("phase 10 screenshots capture workspace, detail and responsive states", async ({ page, request }, testInfo) => {
  test.setTimeout(120_000);
  if (testInfo.project.name !== "desktop") return;
  const invoiceId = await firstInvoiceId(request);

  await page.setViewportSize({ width: 1440, height: 900 });
  await openExplorer(page);
  await page.screenshot({ path: `${SCREENSHOT_DIR}/invoices-desktop.png`, fullPage: true });

  await openDetail(page, invoiceId);
  await page.screenshot({ path: `${SCREENSHOT_DIR}/invoice-detail-desktop.png`, fullPage: true });

  await page.setViewportSize({ width: 390, height: 844 });
  await openExplorer(page);
  await page.screenshot({ path: `${SCREENSHOT_DIR}/invoices-mobile.png`, fullPage: true });

  await openDetail(page, invoiceId);
  await page.screenshot({ path: `${SCREENSHOT_DIR}/invoice-detail-mobile.png`, fullPage: true });
});
