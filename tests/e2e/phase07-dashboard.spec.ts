import { expect, test } from "../fixtures";

const SCREENSHOT_DIR = "storage/screenshots/phase07";

async function openOverview(page: import("@playwright/test").Page) {
  await Promise.all([
    page.waitForResponse((response) => response.url().includes("/api/v1/dashboard/overview") && response.status() === 200),
    page.goto("/dashboard"),
  ]);
  await expect(page.getByRole("heading", { name: "Dashboard", exact: true })).toBeVisible();
  await expect(page.getByText("Total sales", { exact: true })).toBeVisible();
}

test("overview loads six KPI comparisons, trend controls, and deterministic sections", async ({ page }) => {
  const pageErrors: string[] = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));

  await openOverview(page);

  const kpis = page.getByRole("region", { name: "Key performance indicators" });
  await expect(kpis).toBeVisible();
  await expect(kpis.getByText("Total sales", { exact: true })).toBeVisible();
  await expect(kpis.getByText("Net payout", { exact: true })).toBeVisible();
  await expect(kpis.getByText("Processing fees", { exact: true })).toBeVisible();
  await expect(kpis.getByText("Refunds", { exact: true })).toBeVisible();
  await expect(kpis.getByText("Settlement success rate", { exact: true })).toBeVisible();
  await expect(kpis.getByText("Average order value", { exact: true })).toBeVisible();

  await expect(page.getByRole("heading", { name: "Financial trend" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Payment method distribution" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Settlement breakdown" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Upcoming settlements" })).toBeVisible();
  await expect(page.getByText("Deterministic rules · not AI-generated")).toBeVisible();
  await expect(page.getByText("FinSight Assistant", { exact: true }).first()).toBeVisible();

  expect(pageErrors).toEqual([]);
});

test("trend granularity, series, and insight filters persist in the URL", async ({ page }) => {
  await openOverview(page);

  await page.getByRole("group", { name: "Trend granularity" }).getByRole("button", { name: "Day" }).click();
  await expect(page).toHaveURL(/granularity=day/);

  await page.getByRole("group", { name: "Trend series" }).getByRole("button", { name: "Refunds" }).click();
  await expect(page).toHaveURL(/series=/);

  await page.getByLabel("Filter insights by category").selectOption({ label: "Settlements" });
  await expect(page).toHaveURL(/insight_category=Settlements/);
});

test("live activity display can be paused without stopping the stream", async ({ page }) => {
  await openOverview(page);

  await page.getByRole("button", { name: "Pause live activity display" }).click();
  await expect(page.getByText("Display paused. The event stream and authoritative totals keep updating.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Resume live activity display" })).toBeVisible();
  await page.getByRole("button", { name: "Resume live activity display" }).click();
  await expect(page.getByRole("button", { name: "Pause live activity display" })).toBeVisible();
});

test("custom range rejects an inverted date window", async ({ page }) => {
  await openOverview(page);

  await page.getByLabel("Select date range").selectOption("custom");
  await page.getByLabel("Custom range start").fill("2026-02-10");
  await page.getByLabel("Custom range end").fill("2026-02-01");
  await page.getByRole("button", { name: "Apply" }).click();

  await expect(page.locator("p[role='alert']")).toContainText("Start date must be on or before end date.");
  await expect(page.getByText("Choose a custom range")).toBeVisible();
});

test("custom range requests authoritative parameters from the URL", async ({ page }) => {
  const start = new Date(Date.now() - 6 * 86_400_000).toISOString().slice(0, 10);
  const end = new Date().toISOString().slice(0, 10);
  const query = `range=custom&start_date=${start}&end_date=${end}`;

  await Promise.all([
    page.waitForResponse(
      (response) =>
        response.url().includes("/api/v1/dashboard/overview")
        && response.url().includes("range=custom")
        && response.url().includes("start_date=")
        && response.status() === 200,
    ),
    page.goto(`/dashboard?${query}`),
  ]);

  await expect(page.getByLabel("Select date range")).toHaveValue("custom");
  await expect(page.getByLabel("Custom range start")).toHaveValue(start);
  await expect(page.getByLabel("Custom range end")).toHaveValue(end);
});

test("phase 07 dashboard screenshots are captured at desktop and mobile widths", async ({ page }, testInfo) => {
  await openOverview(page);

  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);

  await page.screenshot({ path: `${SCREENSHOT_DIR}/dashboard-${testInfo.project.name}.png`, fullPage: true });
});
