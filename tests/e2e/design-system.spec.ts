import { expect, test } from "../fixtures";

test("global search is keyboard accessible", async ({ page }) => {
  await page.goto("/dashboard");
  await expect(page.getByRole("button", { name: "Open global search" })).toBeVisible();

  await page.keyboard.press("Control+k");
  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();
  await expect(page.getByRole("heading", { name: "Global search" })).toBeVisible();

  const search = page.getByRole("textbox", { name: "Search modules" });
  await search.fill("settlement");
  await expect(page.getByRole("option", { name: /Settlement Explorer/ })).toBeVisible();

  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/settlements$/);
  await expect(page.getByRole("heading", { name: "Settlement Explorer", exact: true })).toBeVisible();
});

test("sidebar collapse state persists", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== "desktop");
  await page.goto("/dashboard");

  const collapse = page.getByRole("button", { name: "Collapse sidebar" });
  await expect(collapse).toBeVisible();
  await collapse.click();

  const expand = page.getByRole("button", { name: "Expand sidebar" });
  await expect(expand).toBeVisible();
  await page.reload();
  await expect(page.getByRole("button", { name: "Expand sidebar" })).toBeVisible();

  await page.getByRole("button", { name: "Expand sidebar" }).click();
  await expect(page.getByRole("button", { name: "Collapse sidebar" })).toBeVisible();
});

test("key routes expose the shared status system", async ({ page }) => {
  for (const route of ["/dashboard", "/transactions", "/settings"]) {
    await page.goto(route);
    await expect(page.locator('button[aria-label^="Backend status"]')).toBeVisible();
    await expect(page.getByLabel("Open global search")).toBeVisible();
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow).toBeLessThanOrEqual(1);
  }
});
