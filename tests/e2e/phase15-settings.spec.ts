import { mkdirSync } from "node:fs";
import { expect, test } from "../fixtures";
import type { APIRequestContext, Page } from "@playwright/test";

const API = "http://localhost:8010/api/v1";
const SCREENSHOT_DIR = "storage/screenshots/phase15";
const SYNTHETIC_NOTICE =
  "Synthetic financial data. Settings and simulation controls are local demonstrations and do not create real payments, refunds, settlements, tax filings or external notifications.";
const DARK_THEME_REASON = "Dark theme is not enabled because not all financial modules have verified dark tokens.";
const DETECTION_INDEPENDENT_NOTICE =
  "Notification preferences affect display only; financial anomaly detection and alert creation remain active.";

type Diagnostics = {
  consoleErrors: string[];
  pageErrors: string[];
  failedRequests: string[];
};

type SimulationStatus = { status: string; speed: number };
type ScenarioExecutionSummary = { id: string; status: string };
type ScenarioExecutionList = { items: ScenarioExecutionSummary[] };

type AutomationStreamState = { state?: string; receivedEvents?: number };
type WindowWithStream = Window & { __finsightEventStream?: { getState: () => AutomationStreamState } };

type NotificationSettings = {
  in_app_enabled: boolean;
  categories: Record<string, boolean>;
  minimum_severity: string;
  group_similar: boolean;
  unread_only: boolean;
  quiet_hours: { enabled: boolean; start: string; end: string };
  configuration_version: number;
};

const VIEW_SCREENSHOTS: Record<string, string> = {
  overview: "settings-overview",
  merchant: "settings-merchant-profile",
  general: "settings-general-preferences",
  appearance: "settings-appearance",
  financial: "settings-financial-preferences",
  simulation: "settings-simulation-control",
  transactions: "simulation-transaction-config",
  "payment-methods": "simulation-payment-distribution",
  settlement: "simulation-settlement-config",
  refund: "simulation-refund-config",
  invoice: "simulation-invoice-config",
  scenarios: "simulation-scenario-library",
  sessions: "simulation-session-history",
  "live-monitor": "simulation-live-monitor",
  notifications: "settings-notifications",
  "anomaly-detection": "settings-anomaly-detection",
  "model-management": "settings-model-management",
  reports: "settings-report-preferences",
  system: "settings-system-health",
  data: "settings-data-management",
  activity: "settings-activity-log",
  "restore-defaults": "settings-restore-defaults",
  diagnostics: "settings-performance-diagnostics",
};

function attachDiagnostics(page: Page): Diagnostics {
  const diagnostics: Diagnostics = { consoleErrors: [], pageErrors: [], failedRequests: [] };
  page.on("console", (message) => {
    if (message.type() === "error") diagnostics.consoleErrors.push(message.text());
  });
  page.on("pageerror", (error) => diagnostics.pageErrors.push(error.message));
  page.on("requestfailed", (request) => {
    const failure = request.failure()?.errorText ?? "";
    if (failure.includes("ERR_ABORTED")) return;
    diagnostics.failedRequests.push(`${failure} ${request.url()}`);
  });
  page.on("response", (response) => {
    if (response.status() < 400) return;
    if (response.url().includes("/favicon")) return;
    diagnostics.failedRequests.push(`${response.status()} ${response.url()}`);
  });
  return diagnostics;
}

function expectNoDiagnostics(diagnostics: Diagnostics): void {
  expect(diagnostics.pageErrors).toEqual([]);
  expect(diagnostics.consoleErrors).toEqual([]);
  expect(diagnostics.failedRequests).toEqual([]);
}

async function screenshot(page: Page, name: string): Promise<void> {
  mkdirSync(SCREENSHOT_DIR, { recursive: true });
  await page.screenshot({ path: `${SCREENSHOT_DIR}/${name}.png`, fullPage: true });
}

async function getJson<T>(request: APIRequestContext, path: string): Promise<T> {
  const response = await request.get(`${API}${path}`, { timeout: 60_000 });
  expect(response.ok(), `GET ${path} failed with ${response.status()}`).toBeTruthy();
  return (await response.json()) as T;
}

async function postJson<T>(request: APIRequestContext, path: string, data: unknown = {}): Promise<T> {
  const response = await request.post(`${API}${path}`, { data, timeout: 60_000 });
  expect(response.ok(), `POST ${path} failed with ${response.status()}`).toBeTruthy();
  return (await response.json()) as T;
}

async function stopSimulation(request: APIRequestContext): Promise<void> {
  const status = await getJson<SimulationStatus>(request, "/simulation/status");
  if (status.status !== "stopped") {
    await postJson<SimulationStatus>(request, "/simulation/stop");
  }
  await expect.poll(async () => (await getJson<SimulationStatus>(request, "/simulation/status")).status, { timeout: 15_000 }).toBe("stopped");
}

async function cancelActiveScenarios(request: APIRequestContext): Promise<void> {
  const executions = await getJson<ScenarioExecutionList>(request, "/simulation/scenarios/executions?page=1&page_size=50");
  for (const execution of executions.items) {
    if (execution.status === "pending" || execution.status === "running") {
      await postJson(request, `/simulation/scenarios/${execution.id}/cancel`);
    }
  }
  await expect
    .poll(async () => {
      const current = await getJson<ScenarioExecutionList>(request, "/simulation/scenarios/executions?page=1&page_size=50");
      return current.items.some((item) => item.status === "pending" || item.status === "running");
    }, { timeout: 15_000 })
    .toBe(false);
}

async function setSimulationSpeed(request: APIRequestContext, speed: number): Promise<void> {
  const response = await request.patch(`${API}/simulation/config`, { data: { speed }, timeout: 60_000 });
  expect(response.ok(), `PATCH /simulation/config failed with ${response.status()}`).toBeTruthy();
  await expect.poll(async () => (await getJson<{ speed: number }>(request, "/simulation/config")).speed, { timeout: 15_000 }).toBe(speed);
}

async function openView(page: Page, view: string): Promise<void> {
  await page.goto(`/settings?view=${view}`);
  await expect(page.getByRole("tab", { name: VIEW_TAB_LABELS[view], exact: true })).toHaveAttribute("aria-selected", "true");
}

const VIEW_TAB_LABELS: Record<string, string> = {
  overview: "Overview",
  merchant: "Merchant profile",
  general: "General preferences",
  appearance: "Appearance",
  financial: "Financial preferences",
  simulation: "Engine controls",
  transactions: "Transactions",
  "payment-methods": "Payment methods",
  settlement: "Settlement",
  refund: "Refund",
  invoice: "Invoice",
  scenarios: "Scenario library",
  sessions: "Sessions",
  "live-monitor": "Live monitor",
  notifications: "Notifications",
  "anomaly-detection": "Anomaly detection",
  "model-management": "Model management",
  reports: "Reports",
  system: "System health",
  data: "Data management",
  activity: "Activity log",
  about: "About",
  "restore-defaults": "Restore defaults",
  diagnostics: "Diagnostics",
};

test.beforeEach(async ({ request }) => {
  await cancelActiveScenarios(request);
  await stopSimulation(request);
  await setSimulationSpeed(request, 1);
});

test.afterEach(async ({ request }) => {
  await cancelActiveScenarios(request);
  await stopSimulation(request);
});

test("settings shell keeps authoritative selectors and responsive layouts", async ({ page, request }, testInfo) => {
  const diagnostics = attachDiagnostics(page);
  await request.get(`${API}/settings`);
  await page.goto("/settings");

  await expect(page.getByRole("heading", { name: "Settings", exact: true })).toBeVisible();
  await expect(page.getByText("Real-time engine", { exact: true })).toBeVisible();
  await expect(page.getByText("Simulated", { exact: true }).first()).toBeVisible();
  await expect(page.getByLabel("Simulation speed")).toHaveValue("1");
  await expect(page.getByRole("button", { name: "Start" })).toBeEnabled();
  await expect(page.getByText(SYNTHETIC_NOTICE, { exact: true }).first()).toBeVisible();
  await expect(page.getByText("Settings and Control Center", { exact: false })).toBeVisible();

  if (testInfo.project.name === "desktop") {
    await screenshot(page, "settings-desktop");
    await page.setViewportSize({ width: 1024, height: 768 });
    await expect(page.getByRole("heading", { name: "Settings", exact: true })).toBeVisible();
    await screenshot(page, "settings-tablet");
  } else {
    await screenshot(page, "settings-mobile");
  }

  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);
  expectNoDiagnostics(diagnostics);
});

test("all settings views are deep-linkable, keyboard accessible and preserve URL state", async ({ page, request }) => {
  const diagnostics = attachDiagnostics(page);
  await request.get(`${API}/settings`);
  await page.goto("/settings?view=appearance");
  await expect(page.getByRole("tab", { name: "Appearance", exact: true })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByText(DARK_THEME_REASON, { exact: true })).toBeVisible();

  await page.getByRole("tab", { name: "Financial preferences", exact: true }).click();
  await expect(page).toHaveURL(/\/settings\?view=financial/);
  await page.goBack();
  await expect(page).toHaveURL(/\/settings\?view=appearance/);
  await expect(page.getByRole("tab", { name: "Appearance", exact: true })).toHaveAttribute("aria-selected", "true");
  await page.reload();
  await expect(page).toHaveURL(/\/settings\?view=appearance/);

  await page.getByRole("tab", { name: "Notifications", exact: true }).focus();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/settings\?view=notifications/);
  await expect(page.getByText(DETECTION_INDEPENDENT_NOTICE, { exact: true })).toBeVisible();

  for (const [view, image] of Object.entries(VIEW_SCREENSHOTS)) {
    await page.goto(`/settings?view=${view}`);
    await expect(page.getByRole("tab", { name: VIEW_TAB_LABELS[view], exact: true })).toHaveAttribute("aria-selected", "true");
    await expect(page.getByText(SYNTHETIC_NOTICE, { exact: true }).first()).toBeVisible();
    await expect(page.getByRole("heading", { name: "Settings", exact: true })).toBeVisible();
    await screenshot(page, image);
  }

  expectNoDiagnostics(diagnostics);
});

test("financial preferences persist and invalid server responses surface real errors", async ({ page, request }) => {
  const diagnostics = attachDiagnostics(page);
  await openView(page, "financial");
  await page.getByLabel("Amount format").selectOption("compact");
  await Promise.all([
    page.waitForResponse((response) => response.url().includes("/api/v1/settings/financial") && response.status() === 200),
    page.getByRole("button", { name: "Save financial preferences" }).click(),
  ]);
  await page.reload();
  await expect(page.getByLabel("Amount format")).toHaveValue("compact");

  await page.route("**/api/v1/settings/financial", async (route) => {
    if (route.request().method() === "PATCH") {
      await route.fulfill({ status: 422, contentType: "application/json", body: JSON.stringify({ detail: "Invalid financial preferences" }) });
      return;
    }
    await route.continue();
  });
  await page.getByLabel("Percentage precision").fill("9");
  await page.getByRole("button", { name: "Save financial preferences" }).click();
  await expect(page.getByRole("alert").filter({ hasText: /invalid|422|failed/i }).first()).toBeVisible({ timeout: 10_000 });
  await screenshot(page, "settings-validation-error");
  await page.unroute("**/api/v1/settings/financial");
  await request.patch(`${API}/settings/financial`, { data: { amount_format: "full", percentage_precision: 1 } });
  expect(diagnostics.pageErrors).toEqual([]);
});

test("simulation lifecycle runs 1x, 2x and 5x then stops", async ({ page, request }) => {
  const diagnostics = attachDiagnostics(page);
  await page.goto("/settings");
  const speed = page.getByLabel("Simulation speed");

  for (const value of ["2", "5", "1"]) {
    await speed.selectOption(value);
    await Promise.all([
      page.waitForResponse((response) => response.url().includes("/api/v1/simulation/config") && ["PATCH", "PUT"].includes(response.request().method()) && response.status() === 200),
      page.getByRole("button", { name: "Apply" }).click(),
    ]);
    await expect(speed).toHaveValue(value);
  }
  await screenshot(page, "simulation-speed-control");

  await Promise.all([
    page.waitForResponse((response) => response.url().includes("/api/v1/simulation/start") && response.status() === 200),
    page.getByRole("button", { name: "Start" }).click(),
  ]);
  await expect(page.getByText("Live", { exact: true }).first()).toBeVisible({ timeout: 15_000 });
  await expect(page.locator("tbody tr").first()).toBeVisible({ timeout: 20_000 });
  await screenshot(page, "simulation-running");

  await Promise.all([
    page.waitForResponse((response) => response.url().includes("/api/v1/simulation/pause") && response.status() === 200),
    page.getByRole("button", { name: "Pause" }).click(),
  ]);
  await expect(page.getByText("paused", { exact: true })).toBeVisible({ timeout: 10_000 });
  await screenshot(page, "simulation-paused");

  await Promise.all([
    page.waitForResponse((response) => response.url().includes("/api/v1/simulation/resume") && response.status() === 200),
    page.getByRole("button", { name: "Resume" }).click(),
  ]);
  await expect(page.getByText("Live", { exact: true }).first()).toBeVisible({ timeout: 10_000 });

  await Promise.all([
    page.waitForResponse((response) => response.url().includes("/api/v1/simulation/stop") && response.status() === 200),
    page.getByRole("button", { name: "Stop" }).click(),
  ]);
  await expect(page.getByText("stopped", { exact: true })).toBeVisible({ timeout: 10_000 });
  await screenshot(page, "simulation-stopped");
  await stopSimulation(request);
  expectNoDiagnostics(diagnostics);
});

test("scenario preview, bounded execution and cancellation use real records", async ({ page, request }) => {
  const diagnostics = attachDiagnostics(page);
  await openView(page, "scenarios");
  await page.getByRole("button", { name: "Preview" }).first().click();
  await expect(page.getByRole("dialog")).toContainText("Preview:");
  await page.getByRole("button", { name: "Close preview" }).click();
  await screenshot(page, "simulation-scenario-library");

  const settlementDelay = page.getByText("Settlement delay", { exact: true }).locator("xpath=../..");
  await settlementDelay.getByRole("button", { name: "Run scenario" }).click();
  await page.getByRole("button", { name: "Confirm and run" }).click();
  await expect(page.getByRole("heading", { name: "Execution detail", exact: true })).toBeVisible({ timeout: 15_000 });
  const cancel = page.getByRole("button", { name: "Cancel scenario" });
  await expect(cancel).toBeVisible({ timeout: 10_000 });
  await Promise.all([
    page.waitForResponse((response) => response.url().includes("/cancel") && response.status() === 200),
    cancel.click(),
  ]);
  await screenshot(page, "simulation-scenario-execution");
  await stopSimulation(request);
  expectNoDiagnostics(diagnostics);
});

test("model management never trains on load and restore defaults requires confirmation", async ({ page, request }) => {
  const diagnostics = attachDiagnostics(page);
  const trainingRequests: string[] = [];
  page.on("request", (request) => {
    if (request.url().includes("/api/v1/settings/model-management/train")) trainingRequests.push(request.url());
  });
  const modelResponse = page.waitForResponse((response) => response.url().includes("/api/v1/settings/model-management") && response.status() === 200);
  await openView(page, "model-management");
  await modelResponse;
  await page.waitForTimeout(600);
  expect(trainingRequests).toEqual([]);
  await expect(page.getByText("Anomaly scores are not fraud probabilities.", { exact: true })).toBeVisible();

  await openView(page, "restore-defaults");
  await page.getByRole("checkbox", { name: "general", exact: true }).check();
  await page.getByRole("button", { name: "Restore selected defaults" }).click();
  await expect(page.getByRole("dialog")).toContainText("Restore selected defaults?");
  await page.keyboard.press("Escape");
  await screenshot(page, "settings-restore-defaults");
  await request.get(`${API}/settings`);
  expectNoDiagnostics(diagnostics);
});

test("SSE invalidation preserves the active settings view", async ({ page, request }) => {
  const diagnostics = attachDiagnostics(page);
  await openView(page, "notifications");
  await expect(page.getByRole("checkbox", { name: "In-app notifications" })).toBeVisible();
  await expect.poll(async () => page.evaluate(() => (window as WindowWithStream).__finsightEventStream?.getState?.()?.state ?? null), { timeout: 15_000 }).toBe("CONNECTED");

  let refetchCount = 0;
  page.on("request", (request) => {
    if (request.url().includes("/api/v1/settings/notifications") && request.method() === "GET") refetchCount += 1;
  });

  const original = await getJson<NotificationSettings>(request, "/settings/notifications");
  const toggled = { ...original, in_app_enabled: !original.in_app_enabled };
  const initialRefetchCount = refetchCount;
  try {
    const response = await request.patch(`${API}/settings/notifications`, {
      data: {
        expected_version: original.configuration_version,
        in_app_enabled: toggled.in_app_enabled,
        categories: original.categories,
        minimum_severity: original.minimum_severity,
        group_similar: original.group_similar,
        unread_only: original.unread_only,
        quiet_hours: original.quiet_hours,
      },
    });
    expect(response.ok()).toBeTruthy();
    await expect.poll(() => refetchCount, { timeout: 15_000 }).toBeGreaterThan(initialRefetchCount);
    await expect(page).toHaveURL(/\/settings\?view=notifications/);
    await expect(page.getByRole("tab", { name: "Notifications", exact: true })).toHaveAttribute("aria-selected", "true");
  } finally {
    await request.patch(`${API}/settings/notifications`, {
      data: {
        expected_version: toggled ? original.configuration_version + 1 : original.configuration_version,
        in_app_enabled: original.in_app_enabled,
        categories: original.categories,
        minimum_severity: original.minimum_severity,
        group_similar: original.group_similar,
        unread_only: original.unread_only,
        quiet_hours: original.quiet_hours,
      },
    });
  }
  expectNoDiagnostics(diagnostics);
});

test("loading and aggregate error states are visible without fabricated success", async ({ page }) => {
  let release: (() => void) | undefined;
  await page.route("**/api/v1/settings", async (route) => {
    await new Promise<void>((resolve) => {
      release = resolve;
    });
    await route.continue();
  });
  const pending = page.goto("/settings");
  await expect(page.getByText("Loading settings workspace", { exact: true }).first()).toBeVisible({ timeout: 10_000 });
  await screenshot(page, "settings-loading-state");
  release?.();
  await pending;

  await page.unroute("**/api/v1/settings");
  await page.route("**/api/v1/settings", (route) => route.fulfill({ status: 503, contentType: "application/json", body: JSON.stringify({ detail: "Unavailable" }) }));
  await page.goto("/settings?view=overview");
  await expect(page.getByRole("alert").filter({ hasText: /unavailable/i }).first()).toBeVisible({ timeout: 10_000 });
  await screenshot(page, "settings-error-state");
});
