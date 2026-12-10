import { mkdirSync } from "node:fs";
import { chromium } from "@playwright/test";

const FRONTEND = "http://localhost:3000";
const OWNER_STATE = "storage/auth/phase16/owner.json";
const OUTPUT = "storage/screenshots/phase20";

mkdirSync(OUTPUT, { recursive: true });

const browser = await chromium.launch({ headless: true });

async function newPage(viewport) {
  const context = await browser.newContext({ storageState: OWNER_STATE, viewport });
  return { context, page: await context.newPage() };
}

async function shot(page, name) {
  await page.screenshot({ path: `${OUTPUT}/${name}`, fullPage: true });
}

async function openView(page, view, apiPath) {
  if (apiPath) {
    await Promise.all([
      page.waitForResponse(
        (response) => response.url().includes(`/api/v1/${apiPath}`) && response.status() === 200,
        { timeout: 60_000 },
      ),
      page.goto(`${FRONTEND}/knowledge?view=${view}`, { waitUntil: "domcontentloaded" }),
    ]);
  } else {
    await page.goto(`${FRONTEND}/knowledge?view=${view}`, { waitUntil: "domcontentloaded" });
  }
  await page.getByTestId("rag-synthetic-notice").waitFor({ timeout: 30_000 });
  await page.waitForTimeout(900);
}

const desktop = await newPage({ width: 1440, height: 900 });
const page = desktop.page;

const views = [
  ["overview", "knowledge/summary", "knowledge-overview-desktop.png"],
  ["sources", "knowledge/sources", "knowledge-sources-desktop.png"],
  ["answers", "rag/requests", "knowledge-answers-desktop.png"],
  ["evaluation", "rag/evaluation/runs", "knowledge-evaluation-desktop.png"],
  ["diagnostics", "rag/diagnostics", "knowledge-diagnostics-desktop.png"],
];

for (const [view, apiPath, filename] of views) {
  await openView(page, view, apiPath);
  await shot(page, filename);
}

await openView(page, "retrieval", "rag/capabilities");
await page.getByLabel("RAG question").fill("Explain the settlement payout and processing fees for SET-2026-09-01.");
await page.getByLabel("Retrieval strategy").selectOption("exact");
await page.getByLabel("Financial reference filter").fill("SET-2026-09-01");
await Promise.all([
  page.waitForResponse((response) => response.url().includes("/api/v1/rag/retrieve") && response.status() === 200, {
    timeout: 60_000,
  }),
  page.getByRole("button", { name: "Retrieve evidence" }).click(),
]);
await page.getByTestId("rag-retrieval-result").waitFor({ timeout: 30_000 });
await shot(page, "rag-exact-evidence.png");
await Promise.all([
  page.waitForResponse((response) => response.url().includes("/api/v1/rag/query") && response.status() === 200, {
    timeout: 180_000,
  }),
  page.getByRole("button", { name: "Generate RAG answer" }).click(),
]);
await page.getByTestId("rag-answer-result").waitFor({ timeout: 30_000 });
await shot(page, "rag-grounded-answer.png");
await desktop.context.close();

const tablet = await newPage({ width: 1024, height: 768 });
await openView(tablet.page, "overview", "knowledge/summary");
await shot(tablet.page, "knowledge-overview-tablet.png");
await tablet.context.close();

const mobile = await newPage({ width: 390, height: 844 });
await openView(mobile.page, "overview", "knowledge/summary");
await shot(mobile.page, "knowledge-overview-mobile.png");
await mobile.context.close();

await browser.close();
process.stdout.write(`${JSON.stringify({ verdict: "PHASE 20 SCREENSHOTS CAPTURED", directory: OUTPUT })}\n`);
