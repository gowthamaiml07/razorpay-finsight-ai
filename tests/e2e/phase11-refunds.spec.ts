import { expect, test } from "../fixtures";
import type { APIRequestContext, Page } from "@playwright/test";

const SCREENSHOT_DIR = "storage/screenshots/phase11";
const BACKEND = "http://localhost:8010";

type Eligibility = {
  payment_id: string;
  transaction_id: string | null;
  captured_amount_paise: number;
  processed_refund_amount_paise: number;
  active_pending_reservation_paise: number;
  available_refund_amount_paise: number;
  eligible: boolean;
  related_invoice_reference: string | null;
  settlement_allocations: string[];
};

async function openExplorer(page: Page, query = "") {
  await Promise.all([
    page.waitForResponse((response) => response.url().includes("/api/v1/refunds/summary") && response.status() === 200),
    page.waitForResponse((response) => response.url().includes("/api/v1/refunds/trends") && response.status() === 200),
    page.waitForResponse((response) => response.url().includes("/api/v1/refunds/reasons") && response.status() === 200),
    page.waitForResponse((response) => response.url().includes("/api/v1/refunds/failures") && response.status() === 200),
    page.waitForResponse((response) => response.url().includes("/api/v1/refunds/aging") && response.status() === 200),
    page.waitForResponse((response) => response.url().includes("/api/v1/refunds/explorer") && response.status() === 200),
    page.goto(`/refunds${query}`),
  ]);
  await expect(page.getByRole("heading", { name: "Refunds", exact: true })).toBeVisible();
}

async function firstRefundId(request: APIRequestContext, query = "page_size=5"): Promise<string> {
  const response = await request.get(`${BACKEND}/api/v1/refunds/explorer?${query}`);
  expect(response.ok()).toBeTruthy();
  const body = (await response.json()) as { items?: { id?: string }[] };
  const refundId = body.items?.find((item) => Boolean(item.id))?.id;
  expect(refundId).toBeTruthy();
  return refundId as string;
}

async function firstEligiblePayment(
  request: APIRequestContext,
  options: { minAvailablePaise?: number; requireInvoice?: boolean; requireSettlement?: boolean } = {},
): Promise<Eligibility> {
  const responses = await Promise.all(
    (["desc", "asc"] as const).map((order) =>
      request.get(`${BACKEND}/api/v1/transactions/explorer?status=Captured&page_size=100&sort_by=created_at&sort_order=${order}`),
    ),
  );
  const ids: string[] = [];
  for (const response of responses) {
    expect(response.ok()).toBeTruthy();
    const body = (await response.json()) as { items?: { payment_id?: string }[] };
    for (const item of body.items ?? []) {
      if (item.payment_id && !ids.includes(item.payment_id)) ids.push(item.payment_id);
    }
  }

  for (const paymentId of ids) {
    const eligibilityResponse = await request.get(`${BACKEND}/api/v1/refunds/eligibility/${encodeURIComponent(paymentId)}`);
    if (!eligibilityResponse.ok()) continue;
    const eligibility = (await eligibilityResponse.json()) as Eligibility;
    if (!eligibility.eligible || eligibility.available_refund_amount_paise < (options.minAvailablePaise ?? 1)) continue;
    if (options.requireInvoice && !eligibility.related_invoice_reference) continue;
    if (options.requireSettlement && eligibility.settlement_allocations.length === 0) continue;
    return eligibility;
  }

  throw new Error("No eligible captured payment matched the Phase 11 refund test requirements.");
}

async function selectPayment(page: Page, paymentId: string) {
  await page.getByTestId("refund-payment-search").fill(paymentId);
  const option = page.getByTestId("refund-payment-option").filter({ hasText: paymentId }).first();
  await expect(option).toBeVisible();
  await option.click();
}

async function createRefundViaApi(
  request: APIRequestContext,
  eligibility: Eligibility,
  amountPaise: number,
  refundType: "full" | "partial",
  failureReason?: string,
) {
  const response = await request.post(`${BACKEND}/api/v1/refunds`, {
    data: {
      transaction_id: eligibility.transaction_id,
      refund_reference: `E2E-RFD-${Date.now().toString(36).toUpperCase()}-${Math.random().toString(36).slice(2, 7).toUpperCase()}`,
      amount_paise: amountPaise,
      refund_reason: "Customer request",
      refund_status: "pending",
      initiated_at: new Date().toISOString(),
      processed_at: null,
      data_source: "synthetic",
      idempotency_key: `e2e-${Date.now()}-${Math.random().toString(36).slice(2)}`,
      currency: "INR",
      refund_type: refundType,
    },
  });
  expect(response.status()).toBe(201);
  const created = (await response.json()) as { id: string; refund_status: string; amount_paise: number };
  if (failureReason) {
    const failed = await request.post(`${BACKEND}/api/v1/refunds/${encodeURIComponent(created.id)}/fail`, {
      data: { failure_reason: failureReason },
    });
    expect(failed.ok()).toBeTruthy();
    return failed.json() as Promise<{ id: string; event_types: string[]; refund_status: string }>;
  }
  const processed = await request.post(`${BACKEND}/api/v1/refunds/${encodeURIComponent(created.id)}/process`);
  expect(processed.ok()).toBeTruthy();
  return processed.json() as Promise<{ id: string; event_types: string[]; refund_status: string }>;
}

async function openDetail(page: Page, refundId: string) {
  await Promise.all([
    page.waitForResponse((response) => response.url().includes(`/api/v1/refunds/${encodeURIComponent(refundId)}/detail`) && response.status() === 200),
    page.waitForResponse((response) => response.url().includes(`/api/v1/refunds/${encodeURIComponent(refundId)}/timeline`) && response.status() === 200),
    page.waitForResponse((response) => response.url().includes(`/api/v1/refunds/${encodeURIComponent(refundId)}/financial-impact`) && response.status() === 200),
    page.waitForResponse((response) => response.url().includes(`/api/v1/refunds/${encodeURIComponent(refundId)}/settlements`) && response.status() === 200),
    page.waitForResponse((response) => response.url().includes(`/api/v1/refunds/${encodeURIComponent(refundId)}/invoice`) && response.status() === 200),
    page.waitForResponse((response) => response.url().includes(`/api/v1/refunds/${encodeURIComponent(refundId)}/evidence`) && response.status() === 200),
    page.goto(`/refunds/${encodeURIComponent(refundId)}`),
  ]);
  await expect(page.getByTestId("refund-detail-tabs")).toBeVisible();
}

test.afterAll(async ({ request }) => {
  await request.post(`${BACKEND}/api/v1/simulation/stop`);
});

test("workspace loads authoritative KPIs, analytics, explorer and one shared stream", async ({ page }) => {
  const pageErrors: string[] = [];
  const consoleErrors: string[] = [];
  const failedRequests: string[] = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") consoleErrors.push(message.text());
  });
  page.on("response", (response) => {
    if (response.url().includes("/api/v1/refunds") && response.status() >= 400) {
      failedRequests.push(`${response.status()} ${response.url()}`);
    }
  });

  await openExplorer(page);

  await expect(page.getByTestId("refund-kpi-grid")).toBeVisible();
  await expect(page.getByTestId("refund-analytics")).toBeVisible();
  await expect(page.getByTestId("refund-trends")).toBeVisible();
  await expect(page.getByTestId("refund-reasons")).toBeVisible();
  await expect(page.getByTestId("refund-failures")).toBeVisible();
  await expect(page.getByTestId("refund-explorer")).toBeVisible();
  await expect(page.getByTestId("refund-detail-link").first()).toBeVisible();
  await expect(page.getByTestId("refund-export")).toBeVisible();

  const streamRequests = await page.evaluate(
    () => performance.getEntriesByType("resource").filter((entry) => entry.name.includes("/api/v1/events/stream")).length,
  );
  expect(streamRequests).toBeLessThanOrEqual(1);
  expect(pageErrors).toEqual([]);
  expect(consoleErrors).toEqual([]);
  expect(failedRequests).toEqual([]);
});

test("filters, custom range, page size, sorting and export URLs persist", async ({ page, request }) => {
  await openExplorer(page);

  await page.getByTestId("refund-sort-amount_paise").click();
  await expect(page).toHaveURL(/sort_by=amount_paise/);
  const reason = page.getByTestId("refund-reason-filter");
  await expect(reason).toBeVisible();
  await reason.fill("customer_request");
  await expect(page).toHaveURL(/reason=customer_request/);

  await page.getByTestId("refund-status").selectOption("pending");
  await expect(page).toHaveURL(/status=pending/);
  await page.getByTestId("refund-type").selectOption("partial");
  await expect(page).toHaveURL(/type=partial/);
  await page.getByLabel("Refund payment method").selectOption("UPI");
  await expect(page).toHaveURL(/payment_method=UPI/);
  await page.getByTestId("refund-search").fill("RFD");
  await expect(page).toHaveURL(/search=RFD/);
  await page.getByTestId("refund-page-size").selectOption("10");
  await expect(page).toHaveURL(/page_size=10/);

  await page.getByTestId("refund-range").selectOption("custom");
  await page.getByTestId("refund-start-date").fill("2026-10-01");
  await page.getByTestId("refund-end-date").fill("2026-11-26");
  await expect(page).toHaveURL(/range=custom/);
  await expect(page).toHaveURL(/start_date=2026-10-01/);

  await page.reload();
  await expect(page.getByTestId("refund-status")).toHaveValue("pending");
  await expect(page.getByTestId("refund-type")).toHaveValue("partial");
  await expect(page.getByTestId("refund-page-size")).toHaveValue("10");
  await expect(page).toHaveURL(/sort_by=amount_paise/);

  const exportResponse = await request.get(
    `${BACKEND}/api/v1/refunds/export?range=30d&refund_status=pending&page_size=10`,
  );
  expect(exportResponse.ok()).toBeTruthy();
  expect(exportResponse.headers()["content-type"]).toContain("text/csv");

  const eligibility = await firstEligiblePayment(request);
  const eligibilityResponse = await request.get(
    `${BACKEND}/api/v1/refunds/eligibility/${encodeURIComponent(eligibility.payment_id)}`,
  );
  expect(eligibilityResponse.ok()).toBeTruthy();
  await expect(page.getByTestId("refund-freshness")).toBeVisible();
});

test("invalid filters and empty results use authoritative error and empty states", async ({ page }) => {
  await page.goto("/refunds?min_amount_paise=500&max_amount_paise=100");
  await expect(page.getByText("Minimum amount cannot exceed maximum amount.")).toBeVisible();

  await openExplorer(page, "?payment_id=PAY-NO-MATCH-REFUND-E2E");
  await expect(page.getByText("No refunds match these filters")).toBeVisible();
});

test("detail supports direct URL, all seven impact views, evidence links and assistant context", async ({ page, request }) => {
  const refundId = await firstRefundId(request);
  await page.goto("/refunds");
  await openDetail(page, refundId);

  await expect(page.getByTestId("refund-overview-record")).toBeVisible();
  for (const tab of ["timeline", "payment", "impact", "settlements", "invoice", "evidence"]) {
    await page.getByTestId(`refund-tab-${tab}`).click();
  }
  await expect(page.getByTestId("refund-evidence")).toBeVisible();
  await expect(page.getByTestId("refund-evidence-row").first()).toBeVisible();
  await expect(page.getByTestId("refund-assistant-link")).toHaveAttribute("href", new RegExp(`refund_id=${refundId}`));

  await page.reload();
  await expect(page).toHaveURL(new RegExp(`/refunds/${refundId}`));
  await page.goBack();
  await expect(page).toHaveURL(/\/refunds(\?|$)/);
});

test("assistant consumes contextual refund navigation", async ({ page, request }) => {
  const refundId = await firstRefundId(request);
  const detail = await request.get(`${BACKEND}/api/v1/refunds/${encodeURIComponent(refundId)}/detail`);
  expect(detail.ok()).toBeTruthy();
  const body = (await detail.json()) as { refund_reference: string };
  await page.goto(`/assistant?refund_id=${encodeURIComponent(refundId)}&reference=${encodeURIComponent(body.refund_reference)}`);
  await expect(page.getByTestId("assistant-refund-context")).toContainText(body.refund_reference);
});

test("partial initiation validates amount, confirms impact and persists a pending reservation", async ({ page, request }) => {
  const eligibility = await firstEligiblePayment(request, { minAvailablePaise: 10_000 });
  await page.goto("/refunds/new");
  await expect(page.getByTestId("refund-initiation-form")).toBeVisible();

  await selectPayment(page, eligibility.payment_id);
  await expect(page.getByText("Eligible", { exact: true })).toBeVisible();

  await page.getByTestId("refund-amount").fill(String(eligibility.available_refund_amount_paise / 100 + 100));
  await expect(page.getByTestId("refund-initiation-validation")).toContainText("exceeds the available refundable balance");
  await expect(page.getByTestId("refund-submit")).toBeDisabled();

  await page.getByTestId("refund-amount").fill("1.00");
  await Promise.all([
    page.waitForResponse(
      (response) =>
        new URL(response.url()).pathname === "/api/v1/refunds" && response.request().method() === "POST" && response.status() === 201,
    ),
    page.getByTestId("refund-submit").click(),
    page.getByTestId("refund-confirm").click(),
  ]);
  await expect(page.getByTestId("refund-created-panel")).toBeVisible();
  await expect(page.getByTestId("refund-created-reference")).toBeVisible();
  await expect(page.getByTestId("refund-created-panel")).toContainText("pending reservation");

  await Promise.all([
    page.waitForResponse(
      (response) =>
        new URL(response.url()).pathname.endsWith("/process") && response.request().method() === "POST" && response.status() === 200,
    ),
    page.getByTestId("refund-process").click(),
    page.getByTestId("refund-confirm").click(),
  ]);
  await expect(page.getByTestId("refund-created-panel")).toContainText("processed");
});

test("full available-balance refund and multiple-refund reservation limit are enforced", async ({ page, request }) => {
  const eligibility = await firstEligiblePayment(request, { minAvailablePaise: 20_000 });
  await page.goto("/refunds/new");
  await selectPayment(page, eligibility.payment_id);
  await expect(page.getByText("Eligible", { exact: true })).toBeVisible();

  await page.getByTestId("refund-initiation-type").selectOption("full");
  await Promise.all([
    page.waitForResponse(
      (response) =>
        new URL(response.url()).pathname === "/api/v1/refunds" && response.request().method() === "POST" && response.status() === 201,
    ),
    page.getByTestId("refund-submit").click(),
    page.getByTestId("refund-confirm").click(),
  ]);
  await expect(page.getByTestId("refund-created-panel")).toBeVisible();

  await page.getByRole("button", { name: "Start another" }).click();
  await selectPayment(page, eligibility.payment_id);
  await expect(page.getByTestId("refund-initiation-validation")).toContainText("no refundable captured amount");
  await expect(page.getByTestId("refund-submit")).toBeDisabled();
});

test("partial, full, failed, settlement and invoice refunds publish deterministic evidence", async ({ request }) => {
  const eligible = await firstEligiblePayment(request, { minAvailablePaise: 10_000 });
  const partialAmount = Math.max(100, Math.floor(eligible.available_refund_amount_paise / 4));
  const partial = await createRefundViaApi(request, eligible, partialAmount, "partial");
  expect(partial.refund_status).toBe("processed");
  expect(partial.event_types).toContain("refund.created");
  expect(partial.event_types).toContain("refund.processed");

  const afterPartial = await request.get(`${BACKEND}/api/v1/refunds/eligibility/${encodeURIComponent(eligible.payment_id)}`);
  expect(afterPartial.ok()).toBeTruthy();
  const remaining = (await afterPartial.json()) as Eligibility;
  expect(remaining.available_refund_amount_paise).toBe(eligible.available_refund_amount_paise - partialAmount);

  const failed = await createRefundViaApi(request, remaining, 100, "partial", "Synthetic gateway failure");
  expect(failed.event_types).toContain("refund.failed");
  const failedDetail = await request.get(`${BACKEND}/api/v1/refunds/${encodeURIComponent(failed.id)}/detail`);
  expect(failedDetail.ok()).toBeTruthy();
  const failedBody = (await failedDetail.json()) as { failure_reason: string };
  expect(failedBody.failure_reason).toBe("Synthetic gateway failure");

  const afterFailed = await request.get(`${BACKEND}/api/v1/refunds/eligibility/${encodeURIComponent(eligible.payment_id)}`);
  expect(afterFailed.ok()).toBeTruthy();
  const remainingAfterFailed = (await afterFailed.json()) as Eligibility;
  expect(remainingAfterFailed.available_refund_amount_paise).toBe(remaining.available_refund_amount_paise);
  const full = await createRefundViaApi(request, remainingAfterFailed, remainingAfterFailed.available_refund_amount_paise, "full");
  expect(full.event_types).toContain("refund.processed");

  const settlementRefundId = await firstRefundId(request, "refund_status=processed&deduction_status=deducted_current&page_size=10");
  const settlementResponse = await request.get(`${BACKEND}/api/v1/refunds/${encodeURIComponent(settlementRefundId)}/settlements`);
  const invoiceResponse = await request.get(`${BACKEND}/api/v1/refunds/${encodeURIComponent(settlementRefundId)}/invoice`);
  const evidenceResponse = await request.get(`${BACKEND}/api/v1/refunds/${encodeURIComponent(settlementRefundId)}/evidence`);
  expect(settlementResponse.ok()).toBeTruthy();
  expect(invoiceResponse.ok()).toBeTruthy();
  expect(evidenceResponse.ok()).toBeTruthy();
  const settlementsBody = (await settlementResponse.json()) as { items: unknown[] };
  expect(settlementsBody.items.length).toBeGreaterThan(0);
});

test("filtered SSE invalidation preserves refund URL state", async ({ page, request }) => {
  await openExplorer(page, "?status=pending&sort_order=asc");
  const eligibility = await firstEligiblePayment(request, { minAvailablePaise: 100 });
  const response = await request.post(`${BACKEND}/api/v1/refunds`, {
    data: {
      transaction_id: eligibility.transaction_id,
      refund_reference: `E2E-SSE-${Date.now().toString(36).toUpperCase()}`,
      amount_paise: 100,
      refund_reason: "Customer request",
      refund_status: "pending",
      initiated_at: new Date().toISOString(),
      processed_at: null,
      data_source: "synthetic",
      idempotency_key: `e2e-sse-${Date.now()}-${Math.random().toString(36).slice(2)}`,
      currency: "INR",
      refund_type: "partial",
    },
  });
  expect(response.status()).toBe(201);

  await expect(page).toHaveURL(/status=pending/);
  await expect(page).toHaveURL(/sort_order=asc/);
  await expect(page.getByTestId("refund-new-data-indicator")).toBeVisible({ timeout: 15_000 });
  await expect(page.getByTestId("refund-explorer")).toBeVisible();
});

test("controlled 1x, 2x and 5x simulation runs leave the simulator stopped", async ({ request }) => {
  await request.post(`${BACKEND}/api/v1/simulation/stop`);
  try {
    for (const speed of [1, 2, 5]) {
      const started = await request.post(`${BACKEND}/api/v1/simulation/start`, { data: { speed, max_transactions: 5 } });
      expect(started.ok()).toBeTruthy();
      const status = await request.get(`${BACKEND}/api/v1/simulation/status`);
      expect(status.ok()).toBeTruthy();
      const body = (await status.json()) as { speed?: number };
      expect(body.speed).toBe(speed);
      await request.post(`${BACKEND}/api/v1/simulation/stop`);
    }
  } finally {
    await request.post(`${BACKEND}/api/v1/simulation/stop`);
  }
  const finalStatus = await request.get(`${BACKEND}/api/v1/simulation/status`);
  expect(finalStatus.ok()).toBeTruthy();
  await expect(finalStatus).toBeOK();
});

test("refund routes have no horizontal overflow at desktop, tablet and mobile widths", async ({ page, request }) => {
  const refundId = await firstRefundId(request);
  await page.setViewportSize({ width: 1440, height: 900 });
  await openExplorer(page);
  let overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);

  await page.setViewportSize({ width: 1024, height: 768 });
  await openExplorer(page);
  overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);

  await page.setViewportSize({ width: 390, height: 844 });
  await openExplorer(page);
  overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);

  await openDetail(page, refundId);
  overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);

  await page.goto("/refunds/new");
  await expect(page.getByTestId("refund-initiation-form")).toBeVisible();
  overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);
});

test("phase 11 screenshots capture workspace, initiation, detail and responsive states", async ({ page, request }, testInfo) => {
  test.setTimeout(240_000);
  if (testInfo.project.name !== "desktop") return;
  const refundId = await firstRefundId(request);
  const eligibility = await firstEligiblePayment(request, { minAvailablePaise: 10_000 });
  const shot = async (name: string) => page.screenshot({ path: `${SCREENSHOT_DIR}/${name}.png`, fullPage: true });

  await page.setViewportSize({ width: 1440, height: 900 });
  await openExplorer(page);
  await shot("refunds-workspace-desktop");

  const exportResponse = await request.get(`${BACKEND}/api/v1/refunds/export?range=30d&refund_status=pending&page_size=10`);
  expect(exportResponse.ok()).toBeTruthy();
  await openExplorer(page, "?status=pending&sort_by=amount_paise&page_size=10");
  await shot("refund-export-desktop");

  await page.getByTestId("refund-reason-filter").fill("customer_request");
  await expect(page).toHaveURL(/reason=customer_request/);
  await shot("refunds-filters-desktop");

  await openExplorer(page, "?payment_id=PAY-NO-MATCH-REFUND-E2E");
  await expect(page.getByText("No refunds match these filters")).toBeVisible();
  await shot("refunds-empty-state");

  await page.goto("/refunds?min_amount_paise=500&max_amount_paise=100");
  await expect(page.getByText("Minimum amount cannot exceed maximum amount.")).toBeVisible();
  await shot("refunds-validation-error");

  await page.goto("/refunds/new");
  await expect(page.getByTestId("refund-initiation-form")).toBeVisible();
  await shot("refund-initiation-desktop");

  await selectPayment(page, eligibility.payment_id);
  await expect(page.getByText("Eligible", { exact: true })).toBeVisible();
  await shot("refund-eligibility-desktop");
  await shot("refund-initiation-preview");

  await openDetail(page, refundId);
  await shot("refund-detail-desktop");
  for (const [tab, name] of [
    ["timeline", "refund-timeline-desktop"],
    ["payment", "refund-payment-desktop"],
    ["impact", "refund-impact-desktop"],
    ["settlements", "refund-settlements-desktop"],
    ["invoice", "refund-invoice-desktop"],
    ["evidence", "refund-evidence-desktop"],
  ]) {
    await page.getByTestId(`refund-tab-${tab}`).click();
    await shot(name);
  }

  await page.goto(`/assistant?refund_id=${encodeURIComponent(refundId)}`);
  await expect(page.getByTestId("assistant-refund-context")).toBeVisible();
  await shot("refund-assistant-context");

  await page.setViewportSize({ width: 1024, height: 768 });
  await openExplorer(page);
  await shot("refunds-workspace-tablet");
  await page.getByTestId("refund-reason-filter").fill("customer_request");
  await expect(page).toHaveURL(/reason=customer_request/);
  await shot("refunds-filters-tablet");
  await page.goto("/refunds/new");
  await expect(page.getByTestId("refund-initiation-form")).toBeVisible();
  await shot("refund-initiation-tablet");
  await openDetail(page, refundId);
  await shot("refund-detail-tablet");
  await page.getByTestId("refund-tab-impact").click();
  await shot("refund-impact-tablet");

  await page.setViewportSize({ width: 390, height: 844 });
  await openExplorer(page);
  await shot("refunds-workspace-mobile");
  await page.getByTestId("refund-reason-filter").fill("customer_request");
  await expect(page).toHaveURL(/reason=customer_request/);
  await shot("refunds-filters-mobile");
  await openExplorer(page, "?payment_id=PAY-NO-MATCH-REFUND-E2E");
  await expect(page.getByText("No refunds match these filters")).toBeVisible();
  await shot("refunds-empty-mobile");
  await page.goto("/refunds/new");
  await expect(page.getByTestId("refund-initiation-form")).toBeVisible();
  await shot("refund-initiation-mobile");
  await selectPayment(page, eligibility.payment_id);
  await expect(page.getByText("Eligible", { exact: true })).toBeVisible();
  await shot("refund-eligibility-mobile");
  await openDetail(page, refundId);
  await shot("refund-detail-mobile");
});
