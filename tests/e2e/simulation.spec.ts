import { expect, test } from "../fixtures";

test("simulation controls start, pause and stop from PostgreSQL-backed UI", async ({ page }, testInfo) => {
  const pageErrors: string[] = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));

  await Promise.all([
    page.waitForResponse((response) => response.url().includes("/api/v1/simulation/status") && response.status() === 200),
    page.goto("/settings"),
  ]);

  await expect(page.getByRole("heading", { name: "Settings", exact: true })).toBeVisible();
  await expect(page.getByText("Real-time engine", { exact: true })).toBeVisible();
  await expect(page.getByText("Simulated", { exact: true }).first()).toBeVisible();

  await page.getByLabel("Simulation speed").selectOption("5");
  await Promise.all([
    page.waitForResponse((response) => response.url().includes("/api/v1/simulation/start") && response.status() === 200),
    page.getByRole("button", { name: "Start" }).click(),
  ]);

  await expect(page.getByText("running", { exact: true })).toBeVisible({ timeout: 15_000 });
  await expect(page.locator("tbody tr").first()).toBeVisible({ timeout: 20_000 });
  await expect(page.getByText("Live", { exact: true })).toBeVisible();

  const overflowRunning = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflowRunning).toBeLessThanOrEqual(1);
  await page.screenshot({ path: `storage/simulation-running-${testInfo.project.name}.png` });

  await Promise.all([
    page.waitForResponse((response) => response.url().includes("/api/v1/simulation/pause") && response.status() === 200),
    page.getByRole("button", { name: "Pause" }).click(),
  ]);
  await expect(page.getByText("paused", { exact: true })).toBeVisible({ timeout: 10_000 });
  await page.screenshot({ path: `storage/simulation-paused-${testInfo.project.name}.png` });

  await Promise.all([
    page.waitForResponse((response) => response.url().includes("/api/v1/simulation/stop") && response.status() === 200),
    page.getByRole("button", { name: "Stop" }).click(),
  ]);
  await expect(page.getByText("stopped", { exact: true })).toBeVisible({ timeout: 10_000 });

  expect(pageErrors).toEqual([]);
});
