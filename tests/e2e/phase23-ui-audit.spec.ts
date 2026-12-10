import fs from "node:fs";
import { expect, test } from "../fixtures";

const STAGE = process.env.PHASE23_SHOT_STAGE === "before" ? "before" : "after";
const SCREENSHOT_DIR = `storage/screenshots/phase23/${STAGE}`;

const VIEWPORTS = [
  { name: "1920x1080", width: 1920, height: 1080 },
  { name: "1440x900", width: 1440, height: 900 },
  { name: "1280x800", width: 1280, height: 800 },
  { name: "1024x768", width: 1024, height: 768 },
  { name: "768x1024", width: 768, height: 1024 },
  { name: "390x844", width: 390, height: 844 },
  { name: "360x800", width: 360, height: 800 },
];

const ROUTES = [
  { name: "dashboard", path: "/dashboard" },
  { name: "transactions", path: "/transactions" },
  { name: "settlements", path: "/settlements" },
  { name: "refunds", path: "/refunds" },
  { name: "invoices", path: "/invoices" },
  { name: "tax", path: "/tax/overview" },
  { name: "reports", path: "/reports?view=history" },
  { name: "alerts", path: "/alerts?view=overview" },
  { name: "reconciliation", path: "/reconciliation?view=overview" },
  { name: "documents", path: "/documents?view=library" },
  { name: "knowledge", path: "/knowledge?view=overview" },
  { name: "assistant", path: "/assistant?view=conversation" },
  { name: "guard", path: "/guard?view=overview" },
  { name: "settings", path: "/settings?view=overview" },
];

const EXACT_NOTICES: Record<string, string> = {
  "/tax/overview":
    "Synthetic financial data. Tax summaries are informational and intended for accountant review. They are not official GST returns or tax advice.",
  "/reports?view=history":
    "Synthetic financial data. Reports are informational demonstrations and are not official financial statements, tax returns or accounting advice.",
  "/alerts?view=overview":
    "Synthetic financial data. Alerts and anomaly detections are deterministic demonstrations for review and are not confirmed fraud, financial loss or compliance findings.",
  "/reconciliation?view=overview":
    "Synthetic financial data. Reconciliation results are deterministic demonstrations for review and do not represent confirmed financial loss, fraud, official filings or real financial corrections.",
  "/documents?view=library":
    "Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.",
  "/knowledge?view=overview":
    "Synthetic financial data. RAG evidence and Gemini answers are review-only demonstrations, do not create official records or execute transactions, and must never replace authoritative financial calculations.",
  "/assistant?view=conversation":
    "Synthetic financial data. Assistant responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.",
  "/guard?view=overview":
    "Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.",
  "/settings?view=overview":
    "Synthetic financial data. Settings and simulation controls are local demonstrations and do not create real payments, refunds, settlements, tax filings or external notifications.",
};

test("captures Phase 23 routes across required viewports", async ({ page }) => {
  test.setTimeout(600_000);
  const project = test.info().project.name;
  fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
  const pageErrors: string[] = [];
  const consoleErrors: string[] = [];
  const failedRequests: string[] = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") consoleErrors.push(message.text());
  });
  page.on("requestfailed", (request) => {
    const failure = request.failure()?.errorText ?? "";
    if (!failure.includes("ERR_ABORTED")) failedRequests.push(`${request.method()} ${request.url()} ${failure}`);
  });

  for (const viewport of VIEWPORTS) {
    await page.setViewportSize({ width: viewport.width, height: viewport.height });
    for (const route of ROUTES) {
      await page.goto(route.path, { waitUntil: "domcontentloaded" });
      await expect(page.locator("h1").first()).toBeVisible({ timeout: 30_000 });
      const notice = EXACT_NOTICES[route.path];
      if (notice) {
        await expect(page.getByText(notice, { exact: true }).first()).toBeVisible({ timeout: 30_000 });
      }
      await page.waitForTimeout(500);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
      expect(overflow, `${route.name} overflowed at ${viewport.name}`).toBeLessThanOrEqual(1);
      await page.screenshot({
        path: `${SCREENSHOT_DIR}/${project}-${route.name}-${viewport.name}.png`,
      });
    }
  }

  expect(pageErrors).toEqual([]);
  expect(consoleErrors).toEqual([]);
  expect(failedRequests).toEqual([]);
});

test("captures Phase 23 login at required viewports", async ({ browser }) => {
  test.setTimeout(180_000);
  const project = test.info().project.name;
  fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
  const context = await browser.newContext();
  const page = await context.newPage();
  const pageErrors: string[] = [];
  const consoleErrors: string[] = [];
  const failedRequests: string[] = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") consoleErrors.push(message.text());
  });
  page.on("requestfailed", (request) => {
    const failure = request.failure()?.errorText ?? "";
    if (!failure.includes("ERR_ABORTED")) failedRequests.push(`${request.method()} ${request.url()} ${failure}`);
  });
  for (const viewport of VIEWPORTS) {
    await page.setViewportSize({ width: viewport.width, height: viewport.height });
    await page.goto("/login", { waitUntil: "domcontentloaded" });
    await expect(
      page.getByText(
        "Synthetic financial data. This prototype uses local demo accounts; no real payments, bank links or merchant credentials are involved. MFA is not enabled.",
      ),
    ).toBeVisible({ timeout: 30_000 });
    await page.waitForTimeout(300);
    await page.screenshot({ path: `${SCREENSHOT_DIR}/${project}-login-${viewport.name}.png` });
  }
  expect(pageErrors).toEqual([]);
  expect(consoleErrors).toEqual([]);
  expect(failedRequests).toEqual([]);
  await context.close();
});
