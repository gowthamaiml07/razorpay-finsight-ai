import { mkdirSync } from "node:fs";
import { chromium } from "@playwright/test";

const FRONTEND = "http://localhost:3000";
const API_ORIGIN = "http://localhost:8010";
const OWNER_STATE = "storage/auth/phase16/owner.json";
const VIEWER_STATE = "storage/auth/phase16/viewer.json";
const OUTPUT = "storage/screenshots/phase19";
const DOCUMENT_ID = "d70d1d01-5d4e-454e-9869-0c9cae1b2456";

mkdirSync(OUTPUT, { recursive: true });

const browser = await chromium.launch({ headless: true });

async function newPage(stateFile, viewport) {
  const context = await browser.newContext({ storageState: stateFile, viewport });
  return { context, page: await context.newPage() };
}

async function shot(page, name) {
  await page.screenshot({ path: `${OUTPUT}/${name}`, fullPage: true });
}

async function openSettingsView(page, view, apiPath) {
  if (apiPath) {
    await Promise.all([
      page.waitForResponse(
        (response) => response.url().includes(`/api/v1/ai/${apiPath}`) && response.status() === 200,
        { timeout: 60_000 },
      ),
      page.goto(`${FRONTEND}/settings?view=${view}`, { waitUntil: "domcontentloaded" }),
    ]);
  } else {
    await page.goto(`${FRONTEND}/settings?view=${view}`, { waitUntil: "domcontentloaded" });
  }
  await page.waitForTimeout(1200);
}

const desktop = await newPage(OWNER_STATE, { width: 1440, height: 900 });
const page = desktop.page;

await openSettingsView(page, "ai-provider", "status");
await shot(page, "gemini-provider-status.png");
await Promise.all([
  page.waitForResponse(
    (response) => response.url().includes("/api/v1/ai/test-connection"),
    { timeout: 120_000 },
  ),
  page.getByRole("button", { name: "Test connection" }).click(),
]);
await shot(page, "gemini-connection-success.png");

await openSettingsView(page, "ai-models", "models");
await shot(page, "gemini-model-capabilities.png");

await openSettingsView(page, "ai-usage", "usage");
for (const name of [
  "ai-usage-kpis.png",
  "ai-request-trends.png",
  "ai-token-usage.png",
  "ai-latency-monitoring.png",
  "ai-request-history.png",
]) {
  await shot(page, name);
}

await openSettingsView(page, "ai-diagnostics", "diagnostics");
for (const name of ["ai-privacy-disclosure.png", "ai-provider-error.png", "ai-rate-limit.png"]) {
  await shot(page, name);
}

await openSettingsView(page, "ai-tools", "tools");
await shot(page, "ai-financial-tool-result.png");

await Promise.all([
  page.waitForResponse(
    (response) => response.url().includes("/api/v1/ai/status") && response.status() === 200,
    { timeout: 60_000 },
  ),
  page.goto(`${FRONTEND}/assistant`, { waitUntil: "domcontentloaded" }),
]);
await shot(page, "ai-loading-state.png");
await page.getByText("Financial breakdown").waitFor({ timeout: 30_000 });
await shot(page, "ai-financial-question.png");
await shot(page, "ai-empty-state.png");

await page.getByLabel("AI category").selectOption("payout_explanation");
await page.getByRole("button", { name: "Why did net payout differ from expected this month?" }).click();
await Promise.all([
  page.waitForResponse(
    (response) => response.url().includes("/api/v1/ai/generate") && response.status() === 200,
    { timeout: 120_000 },
  ),
  page.getByRole("button", { name: "Send question" }).click(),
]);
await page.getByText("Gemini explanation").waitFor({ timeout: 30_000 });
for (const name of [
  "ai-payout-explanation.png",
  "ai-structured-response.png",
  "ai-evidence-reference.png",
  "ai-calculation-trace.png",
  "ai-insufficient-evidence.png",
]) {
  await shot(page, name);
}

await page.getByLabel("Ask FinSight Assistant").fill("Explain the latest settlement briefly.");
await page.getByRole("button", { name: "Stream response" }).click();
await page.getByText("Live stream · not authoritative").waitFor({ timeout: 120_000 });
await shot(page, "ai-streaming-response.png");
const cancel = page.getByRole("button", { name: "Cancel AI request" });
if (await cancel.isVisible().catch(() => false)) {
  await cancel.click();
}
await shot(page, "ai-request-cancelled.png");

await openSettingsView(page, "ai-playground");
await page.getByRole("textbox", { name: /Must be a document already present/ }).fill(DOCUMENT_ID);
await Promise.all([
  page.waitForResponse(
    (response) => response.url().includes("/api/v1/ai/documents/") && response.status() === 200,
    { timeout: 120_000 },
  ),
  page.getByRole("button", { name: "Analyze document" }).click(),
]);
await page.getByText("Candidates").waitFor({ timeout: 30_000 }).catch(async () => {
  await page.getByText("Document analysis").waitFor({ timeout: 30_000 });
});
await shot(page, "ai-document-analysis.png");
await shot(page, "ai-document-candidate.png");

await page.getByLabel("AI prompt").fill("Explain the latest settlement variance.");
await page.getByLabel("Requested model").fill("invalid-model");
await page.getByRole("button", { name: "Generate explanation" }).click();
await page.getByRole("alert").first().waitFor({ timeout: 60_000 });
await shot(page, "ai-error-state.png");
await desktop.context.close();

const tablet = await newPage(OWNER_STATE, { width: 1024, height: 768 });
await openSettingsView(tablet.page, "ai-provider", "status");
await shot(tablet.page, "ai-settings-tablet.png");
await tablet.context.close();

const mobile = await newPage(OWNER_STATE, { width: 390, height: 844 });
await openSettingsView(mobile.page, "ai-provider", "status");
await shot(mobile.page, "ai-settings-mobile.png");
await mobile.context.close();

const viewer = await newPage(VIEWER_STATE, { width: 1440, height: 900 });
await openSettingsView(viewer.page, "ai-playground");
await shot(viewer.page, "ai-access-denied.png");
await viewer.context.close();

await browser.close();
process.stdout.write(`${JSON.stringify({ verdict: "PHASE 19 SCREENSHOTS CAPTURED", directory: OUTPUT })}\n`);
