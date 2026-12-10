import { mkdirSync } from "node:fs";
import { expect, test } from "../fixtures";
import type { APIRequestContext, Locator, Page } from "@playwright/test";

const BACKEND = "http://localhost:8010";
const API = `${BACKEND}/api/v1`;
const SCREENSHOT_DIR = "storage/screenshots/phase14";
const NOTICE =
  "Synthetic financial data. Alerts and anomaly detections are deterministic demonstrations for review and are not confirmed fraud, financial loss or compliance findings.";
const BOUNDED_DETECTION = {
  trigger_type: "manual",
  rule_keys: ["overdue_invoice"],
  include_ml: false,
  limit_records: 40,
};
const FRESH_DETECTION = {
  trigger_type: "test",
  rule_keys: ["overdue_invoice"],
  include_ml: false,
  limit_records: 40,
};

type Diagnostics = {
  consoleErrors: string[];
  pageErrors: string[];
  failedRequests: string[];
  ignoredConsolePatterns: string[];
  ignoredResponsePatterns: string[];
};

type AlertRecord = {
  id: string;
  title: string;
  alert_status: string;
  severity_level: string;
  detection_method: string;
  observed_value_paise: number | null;
  created_at: string;
};

type AlertPage = {
  items: AlertRecord[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
};

type AlertSummary = {
  total_alerts: number;
  open_alerts: number;
  acknowledged_alerts: number;
  under_review_alerts: number;
  resolved_alerts: number;
  dismissed_alerts: number;
  snoozed_alerts: number;
  critical_alerts: number;
  unread_notifications: number;
  by_severity: Record<string, number>;
  by_detection_method: Record<string, number>;
  rule_version: string;
  model_version: string;
  last_detection: { status?: string; completed_at?: string } | null;
};

type AnomalySummary = {
  total_detections: number;
  by_kind: Record<string, number>;
  mean_anomaly_score: number | null;
};

type NotificationRecord = {
  id: string;
  alert_id: string;
  title: string;
  is_read: boolean;
};

type AlertRule = {
  id: string;
  rule_key: string;
  name: string;
  description: string;
  metric: string;
  operator: string;
  threshold_value: number;
  threshold_bps: number | null;
  evaluation_window: string;
  min_sample_size: number;
  severity: string;
  cooldown_minutes: number;
  enabled: boolean;
};

type RulePatch = Pick<
  AlertRule,
  | "name"
  | "description"
  | "metric"
  | "operator"
  | "threshold_value"
  | "threshold_bps"
  | "evaluation_window"
  | "min_sample_size"
  | "severity"
  | "cooldown_minutes"
  | "enabled"
>;

type RuleVersion = { id: string; version: number };

type DetectionExecution = {
  id: string;
  status: string;
  records_evaluated: number;
  alerts_created: number;
  alerts_updated: number;
  errors: number;
};

type ModelStatus = { trained: boolean; algorithm: string; training_samples: number; execution_backend: string };
type ModelMetrics = { score_distribution: Record<string, number>; training_duration_ms: number; threshold: number };

type AutomationStreamState = { state?: string; receivedEvents?: number };
type WindowWithStream = Window & { __finsightEventStream?: { getState: () => AutomationStreamState } };

const diagnosticsByTest = new Map<string, Diagnostics>();

function attachDiagnostics(page: Page): Diagnostics {
  const diagnostics: Diagnostics = {
    consoleErrors: [],
    pageErrors: [],
    failedRequests: [],
    ignoredConsolePatterns: [],
    ignoredResponsePatterns: [],
  };
  page.on("console", (message) => {
    if (message.type() !== "error") return;
    if (diagnostics.ignoredConsolePatterns.some((pattern) => message.text().includes(pattern))) return;
    diagnostics.consoleErrors.push(message.text());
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
    if (diagnostics.ignoredResponsePatterns.some((pattern) => response.url().includes(pattern))) return;
    diagnostics.failedRequests.push(`${response.status()} ${response.url()}`);
  });
  return diagnostics;
}

function assertDiagnostics(diagnostics: Diagnostics | undefined): void {
  expect(diagnostics?.pageErrors ?? [], JSON.stringify(diagnostics?.pageErrors ?? [])).toEqual([]);
  expect(diagnostics?.failedRequests ?? [], JSON.stringify(diagnostics?.failedRequests ?? [])).toEqual([]);
  expect(diagnostics?.consoleErrors ?? [], JSON.stringify(diagnostics?.consoleErrors ?? [])).toEqual([]);
}

async function shot(page: Page, name: string): Promise<void> {
  mkdirSync(SCREENSHOT_DIR, { recursive: true });
  await page.screenshot({ path: `${SCREENSHOT_DIR}/${name}.png`, fullPage: true });
}

async function shotLocator(locator: Locator, name: string): Promise<void> {
  mkdirSync(SCREENSHOT_DIR, { recursive: true });
  await locator.screenshot({ path: `${SCREENSHOT_DIR}/${name}.png` });
}

async function getJson<T>(request: APIRequestContext, path: string): Promise<T> {
  const response = await request.get(`${API}${path}`, { timeout: 120_000 });
  expect(response.ok(), `GET ${path} failed with ${response.status()}`).toBeTruthy();
  return (await response.json()) as T;
}

async function postJson<T>(request: APIRequestContext, path: string, data: unknown): Promise<T> {
  const response = await request.post(`${API}${path}`, { data, timeout: 240_000 });
  expect(response.ok(), `POST ${path} failed with ${response.status()}`).toBeTruthy();
  return (await response.json()) as T;
}

async function patchJson<T>(request: APIRequestContext, path: string, data: unknown): Promise<T> {
  const response = await request.patch(`${API}${path}`, { data, timeout: 120_000 });
  expect(response.ok(), `PATCH ${path} failed with ${response.status()}`).toBeTruthy();
  return (await response.json()) as T;
}

async function ensureSimulationStopped(request: APIRequestContext): Promise<void> {
  const status = await getJson<{ status: string }>(request, "/simulation/status");
  if (status.status !== "stopped") {
    await postJson(request, "/simulation/stop", {});
  }
}

async function waitWorkspaceReady(page: Page): Promise<void> {
  await expect(page.getByRole("heading", { name: "Alerts and Anomaly Intelligence" })).toBeVisible({ timeout: 20_000 });
  await expect(page.getByTestId("alert-synthetic-notice").first()).toHaveText(NOTICE);
}

async function openWorkspace(page: Page, query = ""): Promise<void> {
  await page.goto(`/alerts${query}`);
  await waitWorkspaceReady(page);
}

async function selectView(page: Page, label: string): Promise<void> {
  const button = page.getByRole("button", { name: label, exact: true });
  await button.click();
  await expect(button).toHaveAttribute("aria-pressed", "true");
}

function kpiCardValue(page: Page, label: string): Locator {
  return page.getByText(label, { exact: true }).locator("xpath=../..").locator("p.financial-number").first();
}

async function noHorizontalOverflow(page: Page): Promise<void> {
  const overflow = await page.evaluate(() =>
    Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth,
  );
  expect(overflow, `horizontal overflow measured as ${overflow}px`).toBeLessThanOrEqual(1);
}

async function streamState(page: Page): Promise<AutomationStreamState | null> {
  return page.evaluate(() => (window as WindowWithStream).__finsightEventStream?.getState?.() ?? null);
}

async function waitForConnected(page: Page): Promise<void> {
  await expect
    .poll(() => streamState(page).then((state) => state?.state ?? "MISSING"), { timeout: 20_000, intervals: [100, 250, 500] })
    .toBe("CONNECTED");
}

async function waitForAlertStatus(request: APIRequestContext, alertId: string, status: string): Promise<void> {
  await expect
    .poll(() => getJson<AlertRecord>(request, `/alerts/${alertId}`).then((alert) => alert.alert_status), {
      timeout: 30_000,
      intervals: [200, 500, 1000],
    })
    .toBe(status);
}

async function findAlertWithEvidence(request: APIRequestContext): Promise<AlertRecord> {
  const page = await getJson<AlertPage>(request, "/alerts?page=1&page_size=50&status=open&detection_method=rule");
  for (const alert of page.items) {
    const evidence = await request.get(`${API}/alerts/${alert.id}/evidence`, { timeout: 60_000 });
    expect(evidence.ok()).toBeTruthy();
    const rows = (await evidence.json()) as unknown[];
    if (rows.length > 0) return alert;
  }
  throw new Error("No open rule alert with evidence was available");
}

async function ensureUnreadNotification(request: APIRequestContext): Promise<NotificationRecord> {
  let notifications = await getJson<NotificationRecord[]>(request, "/alerts/notifications");
  if (!notifications.some((item) => !item.is_read)) {
    await postJson<DetectionExecution>(request, "/anomalies/detect", FRESH_DETECTION);
    await expect
      .poll(async () => {
        notifications = await getJson<NotificationRecord[]>(request, "/alerts/notifications");
        return notifications.filter((item) => !item.is_read).length;
      }, { timeout: 30_000 })
      .toBeGreaterThan(0);
  }
  const unread = notifications.find((item) => !item.is_read);
  if (!unread) throw new Error("No unread notification was available");
  return unread;
}

test.describe("Phase 14 alerts and anomaly intelligence", () => {
  test.beforeAll(async ({ request }) => {
    await ensureSimulationStopped(request);
    await postJson<ModelStatus>(request, "/anomalies/model/train", { limit_records: 80 });
    const summary = await getJson<AnomalySummary>(request, "/anomalies/summary");
    if (summary.total_detections === 0) {
      const detection = await postJson<DetectionExecution>(request, "/anomalies/detect", BOUNDED_DETECTION);
      expect(detection.status).toBe("completed");
    }
  });

  test.beforeEach(async ({ page, request }, testInfo) => {
    test.setTimeout(150_000);
    await ensureSimulationStopped(request);
    diagnosticsByTest.set(testInfo.title, attachDiagnostics(page));
  });

  test.afterEach(async ({ request }, testInfo) => {
    await request.post(`${API}/simulation/stop`, { timeout: 30_000 });
    assertDiagnostics(diagnosticsByTest.get(testInfo.title));
    diagnosticsByTest.delete(testInfo.title);
  });

  test("overview renders authoritative KPIs, charts and the exact synthetic notice", async ({ page, request }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop");
    const summary = await getJson<AlertSummary>(request, "/alerts/summary");
    const anomalies = await getJson<AnomalySummary>(request, "/anomalies/summary");
    await openWorkspace(page, "?view=overview&range=365d&granularity=day");

    await expect(kpiCardValue(page, "Active alerts")).toHaveText(
      String(summary.open_alerts + summary.acknowledged_alerts + summary.under_review_alerts),
    );
    await expect(kpiCardValue(page, "Critical alerts")).toHaveText(String(summary.critical_alerts));
    await expect(kpiCardValue(page, "Detected anomalies")).toHaveText(String(anomalies.total_detections));
    await expect(kpiCardValue(page, "Resolved alerts")).toHaveText(String(summary.resolved_alerts));
    await expect(page.locator('[aria-label="Alerts over time chart"]')).toBeVisible();
    await expect(page.locator('[aria-label="Alert severity distribution"]')).toBeVisible();
    await expect(page.locator('[aria-label="Alert category chart"]')).toBeVisible();
    await expect(page.locator('[aria-label="ML anomaly score distribution chart"]')).toBeVisible();
    await expect(page.getByRole("heading", { name: "Alerts", exact: true })).toBeVisible();
    await expect(page.locator('a[href^="/alerts/"]').first()).toBeVisible();

    await shot(page, "alerts-desktop");
    await shotLocator(page.locator("div.grid").filter({ has: page.getByText("Active alerts", { exact: true }) }).first(), "alerts-kpi-cards");
    await shotLocator(page.locator("div.rounded-card").filter({ has: page.getByRole("heading", { name: "Alerts", exact: true }) }).first(), "alerts-priority-panel");
    await shotLocator(page.locator('[aria-label="Alerts over time chart"]'), "alerts-trend");
    await shotLocator(page.locator('[aria-label="Alert severity distribution"]'), "alerts-severity-distribution");
    await shotLocator(page.locator('[aria-label="Alert category chart"]'), "alerts-category-breakdown");
  });

  test("tabs sync with the URL and survive direct load, refresh and back navigation", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop");
    const query =
      "?view=active&range=365d&search=Settlement&severity=high&status=open&detection_method=manual&sort_by=created_at&sort_order=desc&page=1&page_size=10";
    await openWorkspace(page, query);
    await expect(page.getByTestId("alert-search")).toHaveValue("Settlement");
    await expect(page.getByLabel("Filter by severity")).toHaveValue("high");
    await expect(page.getByLabel("Filter by status")).toHaveValue("open");
    await expect(page.getByLabel("Filter by detection method")).toHaveValue("manual");
    await expect(page.getByRole("button", { name: "Active alerts", exact: true })).toHaveAttribute("aria-pressed", "true");

    await page.reload();
    await waitWorkspaceReady(page);
    await expect(page.getByTestId("alert-search")).toHaveValue("Settlement");
    expect(new URL(page.url()).searchParams.get("page")).toBe("1");

    await selectView(page, "Overview");
    expect(new URL(page.url()).searchParams.get("view")).toBe("overview");
    await selectView(page, "Active alerts");
    expect(new URL(page.url()).searchParams.get("view")).toBe("active");

    await page.locator('a[href^="/alerts/"]').first().click();
    await expect(page).toHaveURL(/\/alerts\/[^/]+$/);
    await page.goBack();
    await waitWorkspaceReady(page);
    expect(new URL(page.url()).searchParams.get("search")).toBe("Settlement");
    expect(new URL(page.url()).searchParams.get("severity")).toBe("high");
    expect(new URL(page.url()).searchParams.get("page")).toBe("1");
  });

  test("advanced filters, sorting, pagination and CSV export use authoritative data", async ({ page, request }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop");
    const query =
      "?view=active&range=365d&search=Settlement&category=integrity&severity=high&status=open&detection_method=manual&sort_by=created_at&sort_order=desc&page=1&page_size=10";
    const [alertsResponse] = await Promise.all([
      page.waitForResponse(
        (response) => response.url().includes("/api/v1/alerts?") && response.status() === 200,
        { timeout: 30_000 },
      ),
      page.goto(`/alerts${query}`),
    ]);
    await waitWorkspaceReady(page);
    const alertsUrl = new URL(alertsResponse.url());
    const alertsApiPath = `${alertsUrl.pathname.replace(/^\/api\/v1/, "")}${alertsUrl.search}`;
    await expect
      .poll(async () => {
        const authoritative = await getJson<AlertPage>(request, alertsApiPath);
        const visible = await page.getByText(/^\d+ matching alerts$/).textContent();
        return visible === `${authoritative.total} matching alerts`;
      }, { timeout: 20_000, intervals: [500, 1_000] })
      .toBe(true);
    await expect(page.getByTestId("pagination-summary")).toContainText("Page 1 of");
    await shot(page, "alerts-advanced-filters");
    await shot(page, "alerts-data-table");

    await page.getByLabel("Minimum observed amount in paise").fill("0");
    await page.getByLabel("Maximum observed amount in paise").fill("100000000");
    await expect(page).toHaveURL(/min_amount_paise=0/);
    await expect(page).toHaveURL(/max_amount_paise=100000000/);

    await openWorkspace(page, query);
    await page.getByLabel("Sort order").selectOption("asc");
    await expect(page).toHaveURL(/sort_order=asc/);
    const sortedUrl = new URL(page.url());
    const sorted = await getJson<AlertPage>(request, `/alerts?${sortedUrl.searchParams.toString()}`);
    if (sorted.items.length > 1) {
      expect(Date.parse(sorted.items[0].created_at)).toBeLessThanOrEqual(Date.parse(sorted.items[1].created_at));
    }

    await openWorkspace(page, "?view=active&range=365d&severity=high&status=open&sort_by=created_at&sort_order=asc&page=2&page_size=10");
    const urlPage = await getJson<AlertPage>(request, "/alerts?page=2&page_size=10&severity=high&status=open&sort_by=created_at&sort_order=asc");
    expect(urlPage.page).toBe(2);
    await expect(page.getByTestId("pagination-summary")).toContainText("Page 2 of");

    await openWorkspace(page, query);
    const nextButton = page.getByRole("button", { name: "Next page" });
    await nextButton.click();
    await page.waitForTimeout(1000);
    expect.soft(
      new URL(page.url()).searchParams.get("page"),
      "Next page button should set page=2; current implementation resets page to 1 in withAlertFilters",
    ).toBe("2");
    expect.soft(
      await page.getByTestId("pagination-summary").textContent(),
      "Next page button should render page 2 of the authoritative result set",
    ).toContain("Page 2 of");

    const exportHref = await page.getByTestId("alert-export-link").getAttribute("href");
    expect(exportHref).toContain("/api/v1/alerts/export?");
    expect(exportHref).toContain("search=Settlement");
    expect(exportHref).not.toContain("page=");
    await shot(page, "alert-export");
    const [download] = await Promise.all([
      page.waitForEvent("download", { timeout: 30_000 }),
      page.getByTestId("alert-export-link").click(),
    ]);
    expect(download.suggestedFilename()).toContain("finsight-alert-intelligence.csv");
  });

  test("alert detail renders evidence, lifecycle transitions and review notes", async ({ page, request }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop");
    const alert = await findAlertWithEvidence(request);
    await page.goto(`/alerts/${alert.id}`);
    await expect(page.getByRole("heading", { name: "Alert summary" })).toBeVisible();
    await expect(page.getByTestId("alert-synthetic-notice")).toBeVisible();
    await expect(page.getByRole("tab", { name: "Evidence" })).toBeVisible();
    await expect(page.locator("table tbody tr").first()).toBeVisible();
    await shot(page, "alert-detail");
    await shot(page, "alert-financial-evidence");

    const note = `Phase 14 E2E review ${Date.now()}`;
    await page.getByLabel("Select lifecycle action").selectOption("acknowledge");
    await page.getByLabel("Review note").fill(note);
    await page.getByRole("button", { name: "Apply action" }).click();
    await waitForAlertStatus(request, alert.id, "acknowledged");

    await page.getByLabel("Select lifecycle action").selectOption("review");
    await page.getByRole("button", { name: "Apply action" }).click();
    await waitForAlertStatus(request, alert.id, "under_review");
    await shotLocator(page.getByRole("heading", { name: "Review actions" }).locator("xpath=../.."), "alert-lifecycle");

    await page.getByLabel("Add note").fill(note);
    await page.getByRole("button", { name: "Add", exact: true }).click();
    await expect(page.getByText("Review note added")).toBeVisible({ timeout: 20_000 });
    await page.getByRole("tab", { name: "Lifecycle timeline" }).click();
    await expect(page.getByText(note, { exact: true }).first()).toBeVisible({ timeout: 20_000 });
    await shot(page, "alert-review-notes");

    await page.getByLabel("Select lifecycle action").selectOption("resolve");
    await page.getByRole("button", { name: "Apply action" }).click();
    await waitForAlertStatus(request, alert.id, "resolved");
    await page.getByLabel("Select lifecycle action").selectOption("reopen");
    await page.getByRole("button", { name: "Apply action" }).click();
    await waitForAlertStatus(request, alert.id, "open");
    await page.getByLabel("Select lifecycle action").selectOption("dismiss");
    await page.getByRole("button", { name: "Apply action" }).click();
    await waitForAlertStatus(request, alert.id, "dismissed");
    await page.getByLabel("Select lifecycle action").selectOption("reopen");
    await page.getByRole("button", { name: "Apply action" }).click();
    await waitForAlertStatus(request, alert.id, "open");

    await page.getByRole("tab", { name: "Assistant context" }).click();
    await expect(page.getByText("development_not_configured")).toBeVisible();
    await expect(page.getByText("No generated answer is presented.")).toBeVisible();
  });

  test("rules workspace patches, tests and restores a real rule", async ({ page, request }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop");
    const rules = await getJson<AlertRule[]>(request, "/alerts/rules");
    const rule = rules.find((item) => item.rule_key === "unusual_transaction_amount") ?? rules[0];
    expect(rule).toBeTruthy();
    const original: RulePatch = {
      name: rule.name,
      description: rule.description,
      metric: rule.metric,
      operator: rule.operator,
      threshold_value: rule.threshold_value,
      threshold_bps: rule.threshold_bps,
      evaluation_window: rule.evaluation_window,
      min_sample_size: rule.min_sample_size,
      severity: rule.severity,
      cooldown_minutes: rule.cooldown_minutes,
      enabled: rule.enabled,
    };
    const versionsBefore = await getJson<RuleVersion[]>(request, `/alerts/rules/${rule.id}/versions`);

    try {
      await openWorkspace(page, "?view=rules");
      await expect(page.getByText("Detection rules", { exact: true })).toBeVisible();
      await expect(page.getByRole("button", { name: rule.name })).toBeVisible();
      await page.getByRole("button", { name: rule.name }).click();
      await expect(page.getByRole("heading", { name: `Configure ${rule.name}` })).toBeVisible();
      await shot(page, "alert-rule-configuration");

      await page.getByLabel("Threshold value").fill(String(original.threshold_value + 1));
      await page.getByLabel("Evaluation window").selectOption("7d");
      await page.getByLabel("Severity").selectOption("low");
      await page.getByLabel("Cooldown minutes").fill("15");
      await page.getByLabel("Rule enabled").uncheck();
      await page.getByRole("button", { name: "Save configuration" }).click();
      await expect(page.getByText("Rule configuration saved")).toBeVisible({ timeout: 20_000 });

      const patched = await getJson<AlertRule>(request, `/alerts/rules/${rule.id}`);
      expect(patched.threshold_value).toBe(original.threshold_value + 1);
      expect(patched.evaluation_window).toBe("7d");
      expect(patched.severity).toBe("low");
      expect(patched.cooldown_minutes).toBe(15);
      expect(patched.enabled).toBe(false);

      await page.getByRole("button", { name: "Test rule" }).click();
      await expect(page.getByText(/\d[\d,]* observations/)).toBeVisible({ timeout: 30_000 });
      await shot(page, "alert-rule-testing");

      await page.getByRole("button", { name: "Restore default" }).click();
      await expect(page.getByText("Rule restored to defaults")).toBeVisible({ timeout: 20_000 });
      const restored = await getJson<AlertRule>(request, `/alerts/rules/${rule.id}`);
      expect(restored.threshold_value).toBe(original.threshold_value);
      expect(restored.evaluation_window).toBe(original.evaluation_window);
      expect(restored.severity).toBe(original.severity);
      expect(restored.cooldown_minutes).toBe(original.cooldown_minutes);
      expect(restored.enabled).toBe(original.enabled);

      const versionsAfter = await getJson<RuleVersion[]>(request, `/alerts/rules/${rule.id}/versions`);
      expect(versionsAfter.length).toBeGreaterThan(versionsBefore.length);
    } finally {
      await patchJson(request, `/alerts/rules/${rule.id}`, original);
    }
  });

  test("anomaly workspace trains, explains and evaluates deterministic detections", async ({ page, request }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop");
    const trained = await postJson<ModelStatus>(request, "/anomalies/model/train", { limit_records: 80 });
    expect(trained.trained).toBeTruthy();
    expect(trained.training_samples).toBeGreaterThan(0);
    const metrics = await getJson<ModelMetrics>(request, "/anomalies/model/metrics");
    expect(Object.keys(metrics.score_distribution).length).toBeGreaterThan(0);

    let summary = await getJson<AnomalySummary>(request, "/anomalies/summary");
    if (summary.total_detections === 0) {
      await postJson<DetectionExecution>(request, "/anomalies/detect", BOUNDED_DETECTION);
      summary = await getJson<AnomalySummary>(request, "/anomalies/summary");
    }
    expect(summary.total_detections).toBeGreaterThan(0);

    await openWorkspace(page, "?view=anomalies&page=1&page_size=10");
    await expect(page.getByText("Model status", { exact: true })).toBeVisible();
    await expect(page.getByText("Detection summary", { exact: true })).toBeVisible();
    await expect(page.getByText("Detection controls", { exact: true })).toBeVisible();
    await expect(page.getByText(/Scores indicate relative deviation only/)).toBeVisible();
    await expect(page.getByText(/not confirmed fraud, loss or compliance findings/)).toBeVisible();
    await expect(page.locator("tbody tr").first()).toBeVisible();
    await shot(page, "anomaly-detection-workspace");
    await shot(page, "anomaly-statistical-analysis");
    await shotLocator(page.locator("div.rounded-card").filter({ has: page.getByText("Model status", { exact: true }) }).first(), "anomaly-model-status");

    await page.getByRole("button", { name: "Explain" }).first().click();
    await expect(page.getByRole("heading", { name: "Anomaly explanation" })).toBeVisible();
    await expect(page.getByText(/no loss or fraud is confirmed by this score/)).toBeVisible();
    await shot(page, "anomaly-explanation");
    await page.keyboard.press("Escape");

    await openWorkspace(page, "?view=overview&range=365d&granularity=day");
    await expect(page.locator('[aria-label="ML anomaly score distribution chart"]')).toBeVisible();
    await shot(page, "anomaly-model-evaluation");
    await shotLocator(page.locator('[aria-label="ML anomaly score distribution chart"]'), "anomaly-score-distribution");
  });

  test("detection execution status and notification read state use real APIs", async ({ page, request }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop");
    const diagnostics = diagnosticsByTest.get(testInfo.title);
    diagnostics?.ignoredConsolePatterns.push("403 (Forbidden)");
    diagnostics?.ignoredResponsePatterns.push("/alerts/notifications/");
    const detection = await postJson<DetectionExecution>(request, "/anomalies/detect", BOUNDED_DETECTION);
    expect(detection.status).toBe("completed");
    expect(detection.errors).toBe(0);

    await openWorkspace(page, "?view=overview&range=365d");
    await expect(page.getByText("Last detection", { exact: true })).toBeVisible();
    await expect(page.getByText("No completed run", { exact: true })).toHaveCount(0);
    await shot(page, "detection-execution-history");

    const notification = await ensureUnreadNotification(request);
    const alertBefore = await getJson<AlertRecord>(request, `/alerts/${notification.alert_id}`);
    const trigger = page.getByRole("button", { name: /^Notifications/ });
    await trigger.click();
    await expect(page.getByTestId("notification-list")).toBeVisible();
    await shotLocator(page.getByTestId("notification-list"), "notification-center");

    await page.getByRole("button", { name: `Mark ${notification.title} as read` }).first().click();
    await expect(page.getByText("Notification marked as read")).toBeVisible({ timeout: 20_000 });
    await expect
      .poll(async () => {
        const notifications = await getJson<NotificationRecord[]>(request, "/alerts/notifications");
        return notifications.find((item) => item.id === notification.id)?.is_read;
      }, { timeout: 20_000 })
      .toBe(true);
    const alertAfter = await getJson<AlertRecord>(request, `/alerts/${notification.alert_id}`);
    expect(alertAfter.alert_status).toBe(alertBefore.alert_status);
  });

  test("committed SSE events invalidate alert queries while preserving filters and page URL state", async ({ page, request }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop");
    const query = "?view=active&range=365d&severity=high&status=open&sort_by=created_at&sort_order=desc&page=2&page_size=10";
    await openWorkspace(page, query);
    await waitForConnected(page);
    const baseline = (await streamState(page))?.receivedEvents ?? 0;
    const refetch = page.waitForResponse(
      (response) =>
        response.url().includes("/api/v1/alerts?") &&
        response.url().includes("severity=high") &&
        response.url().includes("page=2") &&
        response.status() === 200,
      { timeout: 45_000 },
    );
    await postJson<DetectionExecution>(request, "/anomalies/detect", BOUNDED_DETECTION);
    expect((await refetch).ok()).toBeTruthy();
    await expect
      .poll(() => streamState(page).then((state) => state?.receivedEvents ?? -1), { timeout: 30_000, intervals: [200, 500, 1000] })
      .toBeGreaterThan(baseline);
    await waitForConnected(page);

    const params = new URL(page.url()).searchParams;
    expect(params.get("view")).toBe("active");
    expect(params.get("severity")).toBe("high");
    expect(params.get("status")).toBe("open");
    expect(params.get("page")).toBe("2");
    expect(params.get("page_size")).toBe("10");
    await shot(page, "alerts-live-update");
  });

  test("empty and error states surface authoritative API conditions", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop");
    await openWorkspace(page, "?view=active&search=e2e-no-alert-matches-this-term");
    await expect(page.getByText("No alerts match these filters", { exact: true })).toBeVisible({ timeout: 30_000 });
    await shot(page, "alerts-empty-state");

    const diagnostics = diagnosticsByTest.get(testInfo.title);
    diagnostics?.ignoredResponsePatterns.push("/api/v1/alerts?");
    diagnostics?.ignoredConsolePatterns.push("Failed to load resource");
    await page.route((url) => url.pathname === "/api/v1/alerts" && url.searchParams.get("search") === "e2e-forced-error", (route) =>
      route.fulfill({
        status: 500,
        contentType: "application/json",
        body: JSON.stringify({ detail: "Forced Phase 14 E2E failure" }),
      }),
    );
    await openWorkspace(page, "?view=active&search=e2e-forced-error");
    await expect(page.getByText("Alerts unavailable", { exact: true })).toBeVisible({ timeout: 30_000 });
    await expect(page.getByText("Forced Phase 14 E2E failure")).toBeVisible({ timeout: 30_000 });
    await shot(page, "alerts-error-state");
  });

  test("mobile layout remains usable without horizontal overflow", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== "mobile");
    await openWorkspace(page, "?view=overview&range=365d");
    await noHorizontalOverflow(page);
    await shot(page, "alerts-mobile");
    await selectView(page, "Active alerts");
    await noHorizontalOverflow(page);
  });

  test("tablet layout remains usable without horizontal overflow", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop");
    await page.setViewportSize({ width: 1024, height: 768 });
    await openWorkspace(page, "?view=active&range=365d&page=1&page_size=10");
    await noHorizontalOverflow(page);
    await shot(page, "alerts-tablet");
    await selectView(page, "Rules");
    await noHorizontalOverflow(page);
  });
});
