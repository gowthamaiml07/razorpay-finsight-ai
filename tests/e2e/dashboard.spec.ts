import { expect, test } from "../fixtures";

const DB_BACKED_ROUTES = [
  { path: "/transactions", heading: "Transactions", api: "/api/v1/transactions", screenshot: "transactions" },
  { path: "/settlements", heading: "Settlement Explorer", api: "/api/v1/settlements", screenshot: "settlements" },
];

test("dashboard renders at responsive widths without horizontal overflow", async ({ page }, testInfo) => {
  const pageErrors: string[] = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));

  await page.goto("/dashboard");
  await expect(page.getByRole("heading", { name: "Dashboard", exact: true })).toBeVisible();
  await expect(page.getByText("Total sales", { exact: true })).toBeVisible({ timeout: 20_000 });
  await expect(page.getByText("FinSight Assistant", { exact: true }).first()).toBeVisible();

  const backendStatus = page.locator('button[aria-label^="Backend status"]');
  await expect(backendStatus).toHaveAttribute("aria-label", /Backend connected/);

  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);

  if (testInfo.project.name === "desktop") {
    await expect(page.getByRole("navigation", { name: "Main navigation" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Open navigation" })).toBeHidden();
    await page.screenshot({ path: "storage/dashboard-desktop.png" });
  } else {
    await expect(page.getByRole("button", { name: "Open navigation" })).toBeVisible();
    await page.screenshot({ path: "storage/dashboard-mobile.png" });
  }

  expect(pageErrors).toEqual([]);
});

test("database-backed routes render seeded rows without overflow", async ({ page }, testInfo) => {
  test.setTimeout(150_000);
  const pageErrors: string[] = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));

  for (const route of DB_BACKED_ROUTES) {
    await Promise.all([
      page.waitForResponse(
        (response) => response.url().includes(route.api) && response.status() === 200,
        { timeout: 90_000 },
      ),
      page.goto(route.path, { waitUntil: "domcontentloaded" }),
    ]);
    await expect(page.getByRole("heading", { name: route.heading, exact: true })).toBeVisible({ timeout: 30_000 });
    await expect(page.locator("tbody tr:visible").first()).toBeVisible({ timeout: 30_000 });

    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow).toBeLessThanOrEqual(1);

    await page.screenshot({ path: `storage/${route.screenshot}-${testInfo.project.name}.png` });
  }

  expect(pageErrors).toEqual([]);
});

test("date ranges and server pagination drive authoritative queries", async ({ page }) => {
  test.setTimeout(150_000);
  await Promise.all([
    page.waitForResponse(
      (response) => response.url().includes("/api/v1/transactions") && response.status() === 200,
      { timeout: 90_000 },
    ),
    page.goto("/transactions", { waitUntil: "domcontentloaded" }),
  ]);

  await expect(page.getByRole("heading", { name: "Transactions", exact: true })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText("Synthetic data", { exact: true })).toBeVisible();
  await expect(page.getByTestId("pagination-summary")).toBeVisible({ timeout: 30_000 });

  await Promise.all([
    page.waitForResponse(
      (response) =>
        response.url().includes("/api/v1/transactions")
        && response.url().includes("range=7d")
        && response.status() === 200,
      { timeout: 90_000 },
    ),
    page.getByLabel("Transaction date range").selectOption("7d"),
  ]);
  await expect(page).toHaveURL(/range=7d/);

  await Promise.all([
    page.waitForResponse(
      (response) => response.url().includes("/api/v1/transactions") && response.url().includes("page=2"),
      { timeout: 90_000 },
    ),
    page.getByRole("button", { name: "Next page" }).click(),
  ]);

  await expect(page.getByTestId("pagination-summary")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByTestId("pagination-summary")).toContainText("Page 2 of", { timeout: 30_000 });
});

test("dashboard date selector requests a named overview range", async ({ page }) => {
  await Promise.all([
    page.waitForResponse((response) => response.url().includes("/api/v1/dashboard/overview") && response.status() === 200),
    page.goto("/dashboard"),
  ]);

  await Promise.all([
    page.waitForResponse(
      (response) => response.url().includes("/api/v1/dashboard/overview") && response.url().includes("range=90d"),
    ),
    page.getByLabel("Select date range").selectOption("90d"),
  ]);

  await expect(page.getByLabel("Select date range")).toHaveValue("90d");
  await expect(page).toHaveURL(/range=90d/);
});

test("mobile navigation opens and links to settlements", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== "mobile");
  await page.goto("/dashboard");
  await page.getByRole("button", { name: "Open navigation" }).click();
  await expect(page.getByRole("navigation", { name: "Main navigation" })).toBeVisible();
  await page.getByRole("link", { name: "Settlement Explorer" }).click();
  await expect(page).toHaveURL(/\/settlements$/);
  await expect(page.getByRole("heading", { name: "Settlement Explorer", exact: true })).toBeVisible();
});
