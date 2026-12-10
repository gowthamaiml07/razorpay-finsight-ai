import { expect, test } from "../fixtures";
import type { APIRequestContext, ConsoleMessage, Page, Response, Route } from "@playwright/test";
import { BROWSER_REQUEST_HEADERS, OWNER_STATE_FILE } from "../auth/phase16-auth";

const API_BASE_URL = process.env.E2E_API_BASE_URL ?? "http://localhost:8010";
const STREAM_PATH = "/api/v1/events/stream";
const STREAM_ROUTE = "**/api/v1/events/stream**";

type AutomationStreamState = {
  state: string;
  cursor: number | null;
  reconnectAttempts: number;
  receivedEvents: number;
  lastError: string | null;
};

type AutomationStream = {
  close: () => void;
  reconnect: () => void;
  getState: () => AutomationStreamState;
};

type WindowWithStream = Window & { __finsightEventStream?: AutomationStream };

type ErrorCollectors = {
  pageErrors: string[];
  consoleErrors: ConsoleMessage[];
};

function isStreamUrl(url: string): boolean {
  return url.includes(STREAM_PATH);
}

function watchErrors(page: Page): ErrorCollectors {
  const pageErrors: string[] = [];
  const consoleErrors: ConsoleMessage[] = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") consoleErrors.push(message);
  });
  return { pageErrors, consoleErrors };
}

function isExpectedStreamAbort(message: ConsoleMessage): boolean {
  return /ERR_FAILED|ERR_ABORTED|EventSource|Failed to load resource/i.test(message.text());
}

function formatConsoleMessages(messages: ConsoleMessage[]): string[] {
  return messages.map((message) => `${message.text()} @ ${message.location().url}`);
}

function assertNoErrors(collectors: ErrorCollectors, allowStreamAbortNoise = false): void {
  expect(collectors.pageErrors).toEqual([]);
  const unexpected = allowStreamAbortNoise
    ? collectors.consoleErrors.filter((message) => !isExpectedStreamAbort(message))
    : collectors.consoleErrors;
  expect(formatConsoleMessages(unexpected)).toEqual([]);
}

async function getStreamState(page: Page): Promise<AutomationStreamState | null> {
  return page.evaluate(() => (window as WindowWithStream).__finsightEventStream?.getState() ?? null);
}

async function waitForStreamState(page: Page, state: string, timeout = 12_000): Promise<void> {
  await expect
    .poll(() => getStreamState(page).then((streamState) => streamState?.state ?? "MISSING"), {
      timeout,
      intervals: [100, 250, 500],
    })
    .toBe(state);
}

async function waitForConnected(page: Page, timeout = 12_000): Promise<void> {
  await waitForStreamState(page, "CONNECTED", timeout);
}

async function waitForReceivedEvents(page: Page, baseline: number, timeout = 25_000): Promise<void> {
  await expect
    .poll(() => getStreamState(page).then((streamState) => streamState?.receivedEvents ?? -1), {
      timeout,
      intervals: [200, 500, 1000],
    })
    .toBeGreaterThan(baseline);
}

async function ensureSimulationStopped(request: APIRequestContext): Promise<void> {
  let lastFailure = "no stop attempt was made";

  for (let attempt = 0; attempt < 5; attempt += 1) {
    try {
      const statusResponse = await request.get(`${API_BASE_URL}/api/v1/simulation/status`, { timeout: 10_000 });
      expect(statusResponse.ok(), `simulation status failed with ${statusResponse.status()}`).toBeTruthy();
      const current = (await statusResponse.json()) as { status?: string };
      if (current.status === "stopped") return;

      const response = await request.post(`${API_BASE_URL}/api/v1/simulation/stop`, { timeout: 10_000 });
      if (response.ok()) {
        const payload = (await response.json()) as { status?: string };
        if (payload.status === "stopped") return;
        lastFailure = `stop returned ${payload.status}`;
      } else {
        const detail = await response.text();
        lastFailure = `stop failed with ${response.status()}: ${detail.slice(0, 300)}`;
      }
    } catch (error) {
      lastFailure = error instanceof Error ? error.message : String(error);
    }
    await new Promise((resolve) => setTimeout(resolve, 500 * (attempt + 1)));
  }

  const finalStatus = await request.get(`${API_BASE_URL}/api/v1/simulation/status`, { timeout: 10_000 });
  expect(finalStatus.ok(), `simulation status failed with ${finalStatus.status()}`).toBeTruthy();
  const status = (await finalStatus.json()) as { status?: string };
  expect(status.status, `simulation did not stop; ${lastFailure}`).toBe("stopped");
}

async function controlSimulation(
  page: Page,
  action: "Start" | "Pause" | "Resume" | "Stop",
  expectedStatus: string,
): Promise<void> {
  const button = page.getByRole("button", { name: action, exact: true });
  await expect(button).toBeEnabled({ timeout: 10_000 });
  const [response] = await Promise.all([
    page.waitForResponse(
      (candidate) => candidate.url().includes(`/api/v1/simulation/${action.toLowerCase()}`) && candidate.status() === 200,
      10_000,
    ),
    button.click(),
  ]);
  const payload = (await response.json()) as { status?: string };
  expect(payload.status).toBe(expectedStatus);
}

async function openSettings(page: Page): Promise<void> {
  await page.goto("/settings");
  await expect(page.getByRole("heading", { name: "Settings", exact: true })).toBeVisible();
  await expect(page.getByText("Real-time engine", { exact: true })).toBeVisible();
  await waitForConnected(page);
}

async function openDashboard(page: Page): Promise<void> {
  await page.goto("/dashboard");
  await expect(page.getByRole("heading", { name: "Dashboard", exact: true })).toBeVisible();
  await waitForConnected(page);
}

function liveActivityRows(page: Page) {
  return page.getByTestId("live-activity-list").locator(":scope > li");
}

async function liveActivityEventIds(page: Page): Promise<string[]> {
  return liveActivityRows(page).evaluateAll((rows) =>
    rows.map((row) => row.getAttribute("data-event-id") ?? ""),
  );
}

async function waitForStableActivityEventIds(page: Page): Promise<string[]> {
  let previous = "";
  for (let attempt = 0; attempt < 20; attempt += 1) {
    const eventIds = await liveActivityEventIds(page);
    const current = eventIds.join("|");
    if (current === previous) return eventIds;
    previous = current;
    await page.waitForTimeout(500);
  }
  return liveActivityEventIds(page);
}

test.describe("Phase 05 SSE", () => {
  test.beforeEach(async ({ request }) => {
    test.setTimeout(60_000);
    await ensureSimulationStopped(request);
  });

  test.afterEach(async ({ request }) => {
    await ensureSimulationStopped(request);
  });

  test("dashboard opens exactly one event stream with SSE headers", async ({ page }) => {
    const collectors = watchErrors(page);
    const streamRequests: string[] = [];
    const streamResponses: Response[] = [];
    page.on("request", (request) => {
      if (isStreamUrl(request.url())) streamRequests.push(request.url());
    });
    page.on("response", (response) => {
      if (isStreamUrl(response.url())) streamResponses.push(response);
    });

    await openDashboard(page);
    await expect(page.getByLabel("Stream status: Live Stream Connected")).toHaveCount(1);
    await page.waitForTimeout(750);

    expect(streamRequests).toHaveLength(1);
    expect(streamResponses).toHaveLength(1);
    expect(streamResponses[0].status()).toBe(200);
    expect(await streamResponses[0].headerValue("content-type")).toContain("text/event-stream");
    expect(await streamResponses[0].headerValue("cache-control")).toContain("no-cache");

    const streamState = await getStreamState(page);
    expect(streamState?.state).toBe("CONNECTED");
    expect(streamState?.reconnectAttempts).toBe(0);

    assertNoErrors(collectors);
  });

  test("captures connected and reconnecting screenshots at responsive widths", async ({ page }, testInfo) => {
    const collectors = watchErrors(page);

    await openDashboard(page);
    if (testInfo.project.name === "desktop") {
      await expect(page.getByLabel("Stream status: Live Stream Connected")).toHaveCount(1);
      await page.screenshot({ path: "storage/sse-connected-desktop.png" });
    } else {
      await page.screenshot({ path: "storage/sse-connected-mobile.png" });
    }

    await openSettings(page);
    await expect(page.getByText("Stream connected", { exact: true })).toBeVisible();

    const handledReconnectRoutes = new WeakSet<Route>();
    const pendingReconnectContinuations: Promise<void>[] = [];
    const delayReconnect = async (route: Route) => {
      if (handledReconnectRoutes.has(route)) return;
      handledReconnectRoutes.add(route);
      const continuation = (async () => {
        await new Promise((resolve) => setTimeout(resolve, 1800));
        await route.continue().catch((error: unknown) => {
          const message = error instanceof Error ? error.message : String(error);
          if (!message.includes("already handled")) throw error;
        });
      })();
      pendingReconnectContinuations.push(continuation);
      await continuation;
    };
    await page.route(STREAM_ROUTE, delayReconnect);

    await page.evaluate(() => (window as WindowWithStream).__finsightEventStream?.reconnect());
    await expect(page.getByText("Stream reconnecting", { exact: true })).toBeVisible({ timeout: 5_000 });
    await waitForStreamState(page, "RECONNECTING", 5_000);

    if (testInfo.project.name === "desktop") {
      await page.screenshot({ path: "storage/sse-reconnecting-desktop.png" });
    } else {
      await page.screenshot({ path: "storage/sse-reconnecting-mobile.png" });
    }

    await Promise.all(pendingReconnectContinuations);
    await page.unroute(STREAM_ROUTE, delayReconnect);
    await waitForConnected(page, 10_000);
    assertNoErrors(collectors);
  });

  test("delivers simulated financial events to the dashboard live activity feed", async ({ browser, request }, testInfo) => {
    const context = await browser.newContext({
      viewport: testInfo.project.use.viewport as { width: number; height: number },
      storageState: OWNER_STATE_FILE,
      extraHTTPHeaders: { ...BROWSER_REQUEST_HEADERS },
    });
    const dashboard = await context.newPage();
    const settings = await context.newPage();
    const dashboardErrors = watchErrors(dashboard);
    const settingsErrors = watchErrors(settings);

    try {
      await openDashboard(dashboard);
      await openSettings(settings);

      const baseline = (await getStreamState(dashboard))?.receivedEvents ?? 0;
      await settings.getByLabel("Simulation speed").selectOption("5");
      await controlSimulation(settings, "Start", "running");

      const eventRow = liveActivityRows(dashboard)
        .filter({ hasText: /(payment|refund|settlement|adjustment|anomaly)\./ })
        .first();
      await expect(eventRow).toBeVisible({ timeout: 25_000 });
      await expect(eventRow).toContainText("Synthetic simulation");
      await expect(eventRow).toContainText(/^(payment|refund|settlement|adjustment|anomaly)\./);
      await waitForReceivedEvents(dashboard, baseline);
      await waitForConnected(dashboard);

      assertNoErrors(dashboardErrors);
      assertNoErrors(settingsErrors);
    } finally {
      await ensureSimulationStopped(request);
      await context.close();
    }
  });

  test("keeps independent dashboard and transaction tabs connected and synced", async ({ browser, request }, testInfo) => {
    test.setTimeout(180_000);
    const context = await browser.newContext({
      viewport: testInfo.project.use.viewport as { width: number; height: number },
      storageState: OWNER_STATE_FILE,
      extraHTTPHeaders: { ...BROWSER_REQUEST_HEADERS },
    });
    const dashboard = await context.newPage();
    const transactions = await context.newPage();
    const settings = await context.newPage();
    const collectors = [watchErrors(dashboard), watchErrors(transactions), watchErrors(settings)];
    const dashboardStreams: string[] = [];
    const transactionStreams: string[] = [];
    const transactionRefetches: string[] = [];
    dashboard.on("request", (request) => {
      if (isStreamUrl(request.url())) dashboardStreams.push(request.url());
    });
    transactions.on("request", (request) => {
      if (isStreamUrl(request.url())) transactionStreams.push(request.url());
      if (request.url().includes("/api/v1/transactions")) transactionRefetches.push(request.url());
    });

    try {
      await openDashboard(dashboard);
      await expect(dashboard.getByRole("heading", { name: "Live activity" })).toBeVisible({ timeout: 90_000 });
      const dashboardActivityBaseline = await waitForStableActivityEventIds(dashboard);
      await transactions.goto("/transactions");
      await expect(transactions.getByRole("heading", { name: "Transactions", exact: true })).toBeVisible();
      await waitForConnected(transactions);
      await openSettings(settings);

      expect(dashboardStreams).toHaveLength(1);
      expect(transactionStreams).toHaveLength(1);
      const dashboardBaseline = (await getStreamState(dashboard))?.receivedEvents ?? 0;
      const transactionsBaseline = (await getStreamState(transactions))?.receivedEvents ?? 0;
      const initialTransactionRequests = transactionRefetches.length;

      await settings.getByLabel("Simulation speed").selectOption("5");
      await controlSimulation(settings, "Start", "running");

      await waitForReceivedEvents(dashboard, dashboardBaseline);
      await waitForReceivedEvents(transactions, transactionsBaseline);
      await ensureSimulationStopped(request);
      await dashboard.bringToFront();
      await expect(dashboard.getByRole("heading", { name: "Live activity" })).toBeVisible({ timeout: 90_000 });
      await expect
        .poll(async () => {
          const currentEventIds = await liveActivityEventIds(dashboard);
          const freshEventIds = currentEventIds.filter((eventId) => !dashboardActivityBaseline.includes(eventId));
          return freshEventIds.length > 0
            && currentEventIds.every(Boolean)
            && new Set(currentEventIds).size === currentEventIds.length;
        }, { timeout: 45_000, intervals: [500, 1_000] })
        .toBe(true);
      await transactions.bringToFront();
      await expect
        .poll(() => transactionRefetches.length, { timeout: 20_000, intervals: [250, 500, 1000] })
        .toBeGreaterThan(initialTransactionRequests);
      await expect(transactions.getByText("Stream connected", { exact: true }).first()).toBeVisible();

      await waitForConnected(dashboard);
      await waitForConnected(transactions);
      expect(dashboardStreams).toHaveLength(1);
      expect(transactionStreams).toHaveLength(1);

      for (const collector of collectors) assertNoErrors(collector);
    } finally {
      await ensureSimulationStopped(request);
      await context.close();
    }
  });

  test("reconnects with a cursor without duplicating activity rows", async ({ page }) => {
    const collectors = watchErrors(page);
    const streamRequests: string[] = [];
    page.on("request", (request) => {
      if (isStreamUrl(request.url())) streamRequests.push(request.url());
    });

    await openDashboard(page);
    const eventIdsBefore = await waitForStableActivityEventIds(page);
    const initialRequests = streamRequests.length;
    const cursorBefore = (await getStreamState(page))?.cursor ?? 0;
    expect(cursorBefore).toBeGreaterThanOrEqual(0);

    let delayNextReconnect = true;
    let delayedRouteHandled: Promise<void> | null = null;
    const delayReconnect = async (route: Route) => {
      if (!delayNextReconnect) {
        await route.continue();
        return;
      }
      delayNextReconnect = false;
      delayedRouteHandled = new Promise<void>((resolve) => setTimeout(resolve, 1500))
        .then(() => route.continue())
        .then(() => undefined);
      await delayedRouteHandled;
    };
    await page.route(STREAM_ROUTE, delayReconnect);

    await page.evaluate(() => (window as WindowWithStream).__finsightEventStream?.reconnect());
    await expect(page.getByLabel("Stream status: Reconnecting")).toHaveCount(1, { timeout: 5_000 });
    await expect
      .poll(() => streamRequests.length, { timeout: 5_000, intervals: [100, 250, 500] })
      .toBeGreaterThan(initialRequests);

    const reconnectUrl = streamRequests.slice(initialRequests).find((url) => new URL(url).searchParams.has("cursor"));
    expect(reconnectUrl, `expected a cursor on a reconnect URL, saw ${streamRequests.slice(initialRequests).join(", ")}`).toBeTruthy();
    expect(Number(new URL(reconnectUrl as string).searchParams.get("cursor"))).toBeGreaterThanOrEqual(0);

    await expect.poll(() => delayedRouteHandled !== null, { timeout: 5_000 }).toBeTruthy();
    await delayedRouteHandled;
    await page.unroute(STREAM_ROUTE, delayReconnect);
    await waitForConnected(page, 10_000);
    await expect(page.getByLabel("Stream status: Live Stream Connected")).toHaveCount(1);
    await page.waitForTimeout(1000);

    const eventIdsAfterReconnect = await waitForStableActivityEventIds(page);
    expect(eventIdsAfterReconnect.length).toBeGreaterThanOrEqual(eventIdsBefore.length);
    expect(eventIdsAfterReconnect.every(Boolean)).toBeTruthy();
    expect(new Set(eventIdsAfterReconnect).size).toBe(eventIdsAfterReconnect.length);

    const requestsBeforeSecondReconnect = streamRequests.length;
    await page.evaluate(() => (window as WindowWithStream).__finsightEventStream?.reconnect());
    await expect
      .poll(() => streamRequests.length, { timeout: 5_000, intervals: [100, 250, 500] })
      .toBeGreaterThan(requestsBeforeSecondReconnect);
    await waitForConnected(page, 10_000);
    await page.waitForTimeout(1000);
    const eventIdsAfterSecondReconnect = await waitForStableActivityEventIds(page);
    expect(eventIdsAfterSecondReconnect.length).toBeGreaterThanOrEqual(eventIdsAfterReconnect.length);
    expect(eventIdsAfterSecondReconnect.every(Boolean)).toBeTruthy();
    expect(new Set(eventIdsAfterSecondReconnect).size).toBe(eventIdsAfterSecondReconnect.length);
    expect((await getStreamState(page))?.reconnectAttempts).toBe(0);

    assertNoErrors(collectors);
  });

  test("preserves transaction filters and page while showing new-record indicators", async ({ browser, request }, testInfo) => {
    test.setTimeout(90_000);
    const context = await browser.newContext({
      viewport: testInfo.project.use.viewport as { width: number; height: number },
      storageState: OWNER_STATE_FILE,
      extraHTTPHeaders: { ...BROWSER_REQUEST_HEADERS },
    });
    const transactions = await context.newPage();
    const settings = await context.newPage();
    const collectors = [watchErrors(transactions), watchErrors(settings)];
    const explorerRequests: string[] = [];
    transactions.on("request", (request) => {
      if (request.url().includes("/api/v1/transactions/explorer")) explorerRequests.push(request.url());
    });

    try {
      await transactions.goto("/transactions");
      await waitForConnected(transactions);
      await settings.goto("/settings");
      await waitForConnected(settings);

      const statusFilter = transactions
        .getByTestId("transaction-filters")
        .getByLabel("Filter by transaction status");
      await statusFilter.selectOption("Captured");
      await expect
        .poll(() => explorerRequests.some((url) => url.includes("status=Captured")), { timeout: 10_000 })
        .toBeTruthy();
      await expect(transactions.getByTestId("pagination-summary")).toBeVisible({ timeout: 20_000 });

      const nextPage = transactions.getByRole("button", { name: "Next page" });
      await expect(nextPage).toBeEnabled({ timeout: 10_000 });
      await nextPage.click();
      await expect(transactions.getByTestId("pagination-summary")).toContainText("Page 2 of", { timeout: 10_000 });

      const requestsBeforeEvent = explorerRequests.length;
      await settings.getByLabel("Simulation speed").selectOption("5");
      await controlSimulation(settings, "Start", "running");

      await expect(transactions.getByText(/New transactions available/)).toBeVisible({ timeout: 25_000 });
      await expect(statusFilter).toHaveValue("Captured");
      await expect(transactions.getByTestId("pagination-summary")).toContainText("Page 2 of");
      expect(explorerRequests.length).toBe(requestsBeforeEvent);
      await expect(transactions.getByText("Reconnecting stream", { exact: true })).toHaveCount(0);
      await waitForConnected(transactions);

      for (const collector of collectors) assertNoErrors(collector);
    } finally {
      await ensureSimulationStopped(request);
      await context.close();
    }
  });

  test("falls back to polling after stream failure and recovers when the route is removed", async ({ page }) => {
    test.setTimeout(75_000);
    test.info().annotations.push({
      type: "expected-console-noise",
      description: "Intentional stream abort may log EventSource/net::ERR_FAILED; all other console errors fail this test.",
    });
    const collectors = watchErrors(page);
    const statusRequests: string[] = [];
    const streamRequests: string[] = [];
    page.on("request", (request) => {
      if (request.url().includes("/api/v1/simulation/status")) statusRequests.push(request.url());
      if (isStreamUrl(request.url())) streamRequests.push(request.url());
    });

    const abortStream = (route: Route) => route.abort("failed");
    await page.route(STREAM_ROUTE, abortStream);
    await page.goto("/settings");
    await expect(page.getByRole("heading", { name: "Settings", exact: true })).toBeVisible();
    await expect(page.getByText("Stream reconnecting", { exact: true })).toBeVisible({ timeout: 10_000 });
    await expect
      .poll(() => getStreamState(page).then((state) => state?.state === "RECONNECTING" || state?.state === "ERROR"), {
        timeout: 10_000,
      })
      .toBeTruthy();

    await expect(page.getByText("Checking", { exact: true })).toHaveCount(0, { timeout: 10_000 });
    const statusBeforePolling = statusRequests.length;
    await expect
      .poll(() => statusRequests.length, { timeout: 22_000, intervals: [500, 1000] })
      .toBeGreaterThan(statusBeforePolling);

    await page.unroute(STREAM_ROUTE, abortStream);
    const streamsBeforeRecovery = streamRequests.length;
    await page.evaluate(() => (window as WindowWithStream).__finsightEventStream?.reconnect());
    await expect(page.getByText("Stream connected", { exact: true })).toBeVisible({ timeout: 10_000 });
    await waitForConnected(page, 10_000);
    await expect
      .poll(() => streamRequests.length, { timeout: 10_000, intervals: [100, 250, 500] })
      .toBeGreaterThan(streamsBeforeRecovery);

    await page.waitForTimeout(1_500);
    const statusAfterRecovery = statusRequests.length;
    await page.waitForTimeout(16_000);
    expect(statusRequests.length).toBe(statusAfterRecovery);

    assertNoErrors(collectors, true);
  });

  test("synchronizes simulation status across tabs without manual refresh", async ({ browser, request }, testInfo) => {
    test.setTimeout(120_000);
    const context = await browser.newContext({
      viewport: testInfo.project.use.viewport as { width: number; height: number },
      storageState: OWNER_STATE_FILE,
      extraHTTPHeaders: { ...BROWSER_REQUEST_HEADERS },
    });
    const settings = await context.newPage();
    const dashboard = await context.newPage();
    const collectors = [watchErrors(settings), watchErrors(dashboard)];

    try {
      await openDashboard(dashboard);
      await openSettings(settings);
      const simulationBadge = dashboard.getByText(/^Sandbox · (stopped|running|paused)$/);
      await expect(simulationBadge).toContainText("stopped", { timeout: 10_000 });

      await controlSimulation(settings, "Start", "running");
      await expect(simulationBadge).toContainText("running", { timeout: 15_000 });

      await controlSimulation(settings, "Pause", "paused");
      await expect(simulationBadge).toContainText("paused", { timeout: 15_000 });

      await controlSimulation(settings, "Resume", "running");
      await expect(simulationBadge).toContainText("running", { timeout: 15_000 });

      await controlSimulation(settings, "Stop", "stopped");
      await expect(simulationBadge).toContainText("stopped", { timeout: 15_000 });
      expect(dashboard.url()).toContain("/dashboard");

      for (const collector of collectors) assertNoErrors(collector);
    } finally {
      await test.step("cleanup", async () => {
        await ensureSimulationStopped(request);
        await context.close();
      }, { timeout: 20_000 });
    }
  });

  test("cleanup after simulation status sync is idempotent and keeps one stream", async ({ browser, request }, testInfo) => {
    test.setTimeout(90_000);
    const context = await browser.newContext({
      viewport: testInfo.project.use.viewport as { width: number; height: number },
      storageState: OWNER_STATE_FILE,
      extraHTTPHeaders: { ...BROWSER_REQUEST_HEADERS },
    });
    const page = await context.newPage();
    const collector = watchErrors(page);

    try {
      await openDashboard(page);
      await waitForConnected(page);
      const baseline = await getStreamState(page);
      expect(baseline?.state).toBe("CONNECTED");

      const started = await request.post(`${API_BASE_URL}/api/v1/simulation/start`, {
        data: { speed: 1, max_transactions: 10 },
        timeout: 10_000,
      });
      expect(started.ok(), `simulation start failed with ${started.status()}`).toBeTruthy();

      await expect
        .poll(async () => {
          const response = await request.get(`${API_BASE_URL}/api/v1/simulation/status`, { timeout: 10_000 });
          const payload = (await response.json()) as { status?: string };
          return payload.status;
        }, { timeout: 15_000, intervals: [200, 500, 1000] })
        .toBe("running");

      await test.step("first cleanup", async () => {
        await ensureSimulationStopped(request);
      }, { timeout: 20_000 });
      await test.step("second cleanup", async () => {
        await ensureSimulationStopped(request);
      }, { timeout: 20_000 });

      const finalStatus = await request.get(`${API_BASE_URL}/api/v1/simulation/status`, { timeout: 10_000 });
      expect((await finalStatus.json()) as { status?: string }).toMatchObject({ status: "stopped" });

      await expect.poll(() => getStreamState(page).then((state) => state?.state), { timeout: 15_000 }).toBe("CONNECTED");
      await expect(page.getByLabel("Stream status: Live Stream Connected")).toHaveCount(1);
      assertNoErrors(collector);
    } finally {
      await test.step("cleanup", async () => {
        await ensureSimulationStopped(request);
        await context.close();
      }, { timeout: 20_000 });
    }
  });
});
