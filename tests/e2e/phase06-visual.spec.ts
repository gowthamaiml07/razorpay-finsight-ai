import { expect, test } from "../fixtures";

const ROUTES = [
  { path: "/dashboard", heading: "Dashboard" },
  { path: "/transactions", heading: "Transactions", table: true },
  { path: "/settlements", heading: "Settlement Explorer", table: true },
  { path: "/invoices", heading: "Invoices", table: true },
  { path: "/refunds", heading: "Refunds", table: true },
  { path: "/alerts?view=active", heading: "Alerts and Anomaly Intelligence", table: true },
  { path: "/settings", heading: "Settings" },
];

test("captures Phase 06 key routes", async ({ page }, testInfo) => {
  test.setTimeout(180_000);
  const pageErrors: string[] = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));

  for (const route of ROUTES) {
    await page.goto(route.path, { waitUntil: "domcontentloaded" });
    await expect(page.getByRole("heading", { name: route.heading, exact: true }).first()).toBeVisible({ timeout: 30_000 });
    if (route.table) {
      await expect(page.locator("tbody tr:visible").first()).toBeVisible({ timeout: 30_000 });
    }
    await page.waitForTimeout(600);

    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow).toBeLessThanOrEqual(1);

    const pathname = route.path.split("?")[0];
    const name = pathname === "/" ? "dashboard" : pathname.slice(1);
    await page.screenshot({ path: `storage/phase06-${name}-${testInfo.project.name}.png` });
  }

  expect(pageErrors).toEqual([]);
});
