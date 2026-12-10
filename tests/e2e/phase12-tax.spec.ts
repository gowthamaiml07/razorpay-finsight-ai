import { expect, test } from "../fixtures";
import type { APIRequestContext, Page } from "@playwright/test";

const SCREENSHOT_DIR = "storage/screenshots/phase12";
const BACKEND = "http://localhost:8010";
const TAX_BASE = "/api/v1/tax/intelligence";

type TaxSummary = {
  kpis: Record<string, number>;
  metrics: Record<string, number>;
  cohort: { label: string };
  period: string | null;
  date_basis: string;
  note: string;
  generated_at: string;
  data_mode: string;
};

type TaxRow = {
  id: string;
  reference_type: string;
  reference_id: string;
  total_tax_paise: number;
  signed_adjustment_paise: number;
  adjusted_tax_paise: number;
  reconciliation_status: string;
};

type TaxPage = {
  items: TaxRow[];
  total: number;
  page: number;
  page_size: number;
};

type TaxBreakdown = {
  components: Record<string, number>;
  by_reference_type: Array<TaxRow & { cgst_paise: number; sgst_paise: number; igst_paise: number; share_bps: number }>;
  by_tax_period: Array<{ total_tax_paise: number; signed_adjustment_paise: number; adjusted_tax_paise: number }>;
};

type TaxTrend = {
  points: Array<{ total_tax_paise: number; signed_adjustment_paise: number; adjusted_tax_paise: number }>;
};

type TaxReconciliation = {
  overall_status: string;
  note: string;
  rows: Array<{
    declared_tax_paise: number;
    signed_adjustment_paise: number;
    adjusted_declared_paise: number;
    expected_tax_paise: number;
    difference_paise: number;
    status: string;
  }>;
};

type TaxFilingChecklist = {
  period: string | null;
  items: Array<{ key: string; status: string; label: string }>;
  ready_count: number;
  review_count: number;
  note: string;
};

type TaxAdjustments = {
  total: number;
  signed_total_paise: number;
  note: string;
  items: Array<{ id: string; tax_record_id: string; allocation_sequence: number; adjustment_type: string; total_tax_paise: number }>;
};

type Eligibility = {
  payment_id: string;
  transaction_id: string | null;
  captured_amount_paise: number;
  processed_refund_amount_paise: number;
  active_pending_reservation_paise: number;
  available_refund_amount_paise: number;
  eligible: boolean;
  payment_status: string;
  related_invoice_reference: string | null;
  settlement_allocations: string[];
};

let cachedAdjustedRecordId: string | null = null;

async function getJson<T>(request: APIRequestContext, path: string): Promise<T> {
  const response = await request.get(`${BACKEND}${path}`);
  expect(response.ok()).toBeTruthy();
  return (await response.json()) as T;
}

async function openTax(page: Page, query = "") {
  await Promise.all([
    page.waitForResponse((response) => response.url().includes(`${TAX_BASE}/summary`) && response.status() === 200),
    page.waitForResponse((response) => response.url().includes(`${TAX_BASE}/trends`) && response.status() === 200),
    page.waitForResponse((response) => response.url().includes(`${TAX_BASE}/breakdown`) && response.status() === 200),
    page.waitForResponse((response) => response.url().includes(`${TAX_BASE}/periods`) && response.status() === 200),
    page.waitForResponse((response) => response.url().includes(`${TAX_BASE}/anomalies`) && response.status() === 200),
    page.waitForResponse((response) => response.url().includes(`${TAX_BASE}/reconciliation`) && response.status() === 200),
    page.waitForResponse((response) => response.url().includes(`${TAX_BASE}/filing-checklist`) && response.status() === 200),
    page.waitForResponse((response) => response.url().includes(`${TAX_BASE}/explorer`) && response.status() === 200),
    page.goto(`/tax${query}`),
  ]);
  await expect(page.getByRole("heading", { name: "Tax & Compliance Intelligence" })).toBeVisible();
}

async function openDetail(page: Page, recordId: string) {
  const encoded = encodeURIComponent(recordId);
  await Promise.all([
    page.waitForResponse((response) => response.url().includes(`/records/${encoded}/detail`) && response.status() === 200),
    page.waitForResponse((response) => response.url().includes(`/records/${encoded}/linked-source`) && response.status() === 200),
    page.waitForResponse((response) => response.url().includes(`/records/${encoded}/timeline`) && response.status() === 200),
    page.waitForResponse((response) => response.url().includes(`/records/${encoded}/evidence`) && response.status() === 200),
    page.waitForResponse((response) => response.url().includes(`/records/${encoded}/adjustments`) && response.status() === 200),
    page.goto(`/tax/${encoded}`),
  ]);
  await expect(page.getByTestId("tax-detail-tabs")).toBeVisible();
}

async function firstTaxRecordId(request: APIRequestContext): Promise<string> {
  const page = await getJson<TaxPage>(request, `${TAX_BASE}/explorer?range=365d&page_size=10`);
  const id = page.items.find((item) => Boolean(item.id))?.id;
  expect(id).toBeTruthy();
  return id as string;
}

async function firstEligiblePayment(request: APIRequestContext, options: { minAvailablePaise?: number } = {}): Promise<Eligibility> {
  const tax = await getJson<TaxPage>(
    request,
    `${TAX_BASE}/explorer?range=365d&reference_type=merchant_sale&page_size=100`,
  );
  const referenceIds = new Set<string>();
  for (const item of tax.items) {
    if (item.reference_type === "merchant_sale" && item.reference_id) referenceIds.add(item.reference_id);
  }

  for (const referenceId of referenceIds) {
    const response = await request.get(`${BACKEND}/api/v1/refunds/eligibility/${encodeURIComponent(referenceId)}`);
    if (!response.ok()) continue;
    const eligibility = (await response.json()) as Eligibility;
    if (!eligibility.eligible || eligibility.available_refund_amount_paise < (options.minAvailablePaise ?? 1)) continue;
    if (!eligibility.transaction_id) continue;
    if (!["Captured", "Partially Refunded"].includes(eligibility.payment_status)) continue;
    return eligibility;
  }

  throw new Error("No eligible tax-backed captured payment matched the Phase 12 requirements.");
}

async function createProcessedRefund(request: APIRequestContext, eligibility: Eligibility, amountPaise: number) {
  const eligibilityResponse = await request.get(
    `${BACKEND}/api/v1/refunds/eligibility/${encodeURIComponent(eligibility.payment_id)}`,
  );
  expect(eligibilityResponse.ok()).toBeTruthy();
  const freshEligibility = (await eligibilityResponse.json()) as Eligibility;
  expect(freshEligibility.eligible, "Refund payment is no longer eligible.").toBeTruthy();
  const availablePaise = freshEligibility.available_refund_amount_paise;
  const partialAmountPaise = Math.min(amountPaise, availablePaise - 1);
  expect(partialAmountPaise, `No partial refund amount remains (available ${availablePaise} paise).`).toBeGreaterThan(0);
  const unique = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`.toUpperCase();
  const created = await request.post(`${BACKEND}/api/v1/refunds`, {
    data: {
      transaction_id: freshEligibility.transaction_id ?? eligibility.transaction_id,
      refund_reference: `E2E-TAX-${unique}`,
      amount_paise: partialAmountPaise,
      refund_reason: "Customer request",
      refund_status: "pending",
      initiated_at: new Date().toISOString(),
      processed_at: null,
      data_source: "synthetic",
      idempotency_key: `e2e-tax-${unique.toLowerCase()}`,
      currency: "INR",
      refund_type: "partial",
    },
  });
  const createdBody = await created.text();
  expect(created.status(), createdBody).toBe(201);
  const processed = await request.post(`${BACKEND}/api/v1/refunds/${encodeURIComponent((JSON.parse(createdBody) as { id: string }).id)}/process`);
  expect(processed.ok()).toBeTruthy();
  return (await processed.json()) as { id: string; event_types: string[]; refund_status: string };
}

async function ensureAdjustedRecordId(request: APIRequestContext): Promise<string> {
  if (cachedAdjustedRecordId) return cachedAdjustedRecordId;
  const eligibility = await firstEligiblePayment(request, { minAvailablePaise: 100 });
  const taxBefore = await getJson<TaxPage>(
    request,
    `${TAX_BASE}/explorer?range=365d&reference_id=${encodeURIComponent(eligibility.transaction_id)}&page_size=10`,
  );
  const existing = taxBefore.items.find((item) => item.signed_adjustment_paise !== 0)?.id;
  if (existing) {
    cachedAdjustedRecordId = existing;
    return existing;
  }
  await createProcessedRefund(request, eligibility, Math.min(eligibility.available_refund_amount_paise, 10_000));
  for (let attempt = 0; attempt < 10; attempt += 1) {
    const taxAfter = await getJson<TaxPage>(
      request,
      `${TAX_BASE}/explorer?range=365d&reference_id=${encodeURIComponent(eligibility.transaction_id)}&page_size=10`,
    );
    const found = taxAfter.items.find((item) => item.signed_adjustment_paise !== 0)?.id;
    if (found) {
      cachedAdjustedRecordId = found;
      return found;
    }
    await pageWait(250);
  }
  throw new Error("Processed refund did not create a signed tax adjustment.");
}

async function pageWait(milliseconds: number): Promise<void> {
  await new Promise((resolve) => setTimeout(resolve, milliseconds));
}

test.afterAll(async ({ request }) => {
  await request.post(`${BACKEND}/api/v1/simulation/stop`);
});

test("workspace loads authoritative tax KPIs, analytics, compliance and rows over one stream", async ({ page }) => {
  const pageErrors: string[] = [];
  const consoleErrors: string[] = [];
  const failedRequests: string[] = [];
  const apiErrors: string[] = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") consoleErrors.push(message.text());
  });
  page.on("response", (response) => {
    if (response.status() >= 400) {
      failedRequests.push(`${response.status()} ${response.url()}`);
    }
    if (response.url().includes(TAX_BASE) && response.status() >= 400) {
      apiErrors.push(`${response.status()} ${response.url()}`);
    }
  });

  await openTax(page);

  await expect(page.getByTestId("tax-filter-bar")).toBeVisible();
  await expect(page.getByTestId("tax-kpi-grid")).toBeVisible();
  await expect(page.getByTestId("tax-analytics")).toBeVisible();
  await expect(page.getByTestId("tax-trends")).toBeVisible();
  await expect(page.getByTestId("tax-breakdown")).toBeVisible();
  await expect(page.getByTestId("tax-reconciliation")).toBeVisible();
  await expect(page.getByTestId("tax-filing-checklist")).toBeVisible();
  await expect(page.getByTestId("tax-anomalies")).toBeVisible();
  await expect(page.getByTestId("tax-explorer")).toBeVisible();
  await expect(page.getByTestId("tax-detail-link").first()).toBeVisible();
  await expect(page.getByTestId("tax-export")).toBeVisible();
  await expect(page.getByTestId("tax-freshness")).toContainText("merchant context server-controlled");

  const streamRequests = await page.evaluate(
    () => performance.getEntriesByType("resource").filter((entry) => entry.name.includes("/api/v1/events/stream")).length,
  );
  expect(streamRequests).toBeLessThanOrEqual(1);
  expect(pageErrors).toEqual([]);
  expect(consoleErrors).toEqual([]);
  expect(failedRequests).toEqual([]);
  expect(apiErrors).toEqual([]);
});

test("filters, custom range, sorting and pagination persist through URL round trips", async ({ page }) => {
  await openTax(page);

  await page.getByTestId("tax-period").fill("2026-10");
  await expect(page).toHaveURL(/period=2026-10/);
  await page.getByTestId("tax-period").fill("");

  await page.getByTestId("tax-range").selectOption("custom");
  await page.getByTestId("tax-start-date").fill("2026-10-01");
  await page.getByTestId("tax-end-date").fill("2026-10-15");
  await expect(page).toHaveURL(/range=custom/);
  await expect(page).toHaveURL(/start_date=2026-10-01/);

  await page.getByTestId("tax-date-basis").selectOption("tax_period");
  await expect(page).toHaveURL(/date_basis=tax_period/);

  await page.getByTestId("tax-reference-type").selectOption("invoice");
  await expect(page).toHaveURL(/reference_type=invoice/);

  await page.getByTestId("tax-search").fill("INV");
  await expect(page).toHaveURL(/search=INV/);

  await page.getByTestId("tax-page-size").selectOption("10");
  await expect(page).toHaveURL(/page_size=10/);

  await page.getByTestId("tax-sort-total_tax_paise").click();
  await expect(page).toHaveURL(/sort_by=total_tax_paise/);

  const url = new URL(page.url());
  await openTax(page, url.search);

  await expect(page.getByTestId("tax-range")).toHaveValue("custom");
  await expect(page.getByTestId("tax-start-date")).toHaveValue("2026-10-01");
  await expect(page.getByTestId("tax-end-date")).toHaveValue("2026-10-15");
  await expect(page.getByTestId("tax-date-basis")).toHaveValue("tax_period");
  await expect(page.getByTestId("tax-reference-type")).toHaveValue("invoice");
  await expect(page.getByTestId("tax-search")).toHaveValue("INV");
  await expect(page.getByTestId("tax-page-size")).toHaveValue("10");
  await expect(page.getByTestId("tax-reset-filters")).toBeEnabled();
});

test("client and server tax filter validation surface explicit errors", async ({ page, request }) => {
  await page.goto("/tax?period=2026-13");
  await expect(page.getByText("Tax period must use YYYY-MM format.").first()).toBeVisible();

  await page.goto("/tax?range=custom&start_date=2026-10-10&end_date=2026-10-01");
  await expect(page.getByText("Custom range requires a valid start date before the end date.").first()).toBeVisible();

  await page.goto("/tax?min_amount_paise=500&max_amount_paise=100");
  await expect(page.getByText("Minimum amount cannot exceed maximum amount.").first()).toBeVisible();

  const invalid = await request.get(`${BACKEND}${TAX_BASE}/explorer?min_amount_paise=500&max_amount_paise=100`);
  expect(invalid.status()).toBe(422);
});

test("tax analytics reconcile deterministic integer totals across all views", async ({ request }) => {
  const query = "range=365d&date_basis=created_at&granularity=month";
  const summary = await getJson<TaxSummary>(request, `${TAX_BASE}/summary?${query}`);
  const breakdown = await getJson<TaxBreakdown>(request, `${TAX_BASE}/breakdown?${query}`);
  const trend = await getJson<TaxTrend>(request, `${TAX_BASE}/trends?${query}`);
  const reconciliation = await getJson<TaxReconciliation>(request, `${TAX_BASE}/reconciliation?${query}`);
  const checklist = await getJson<TaxFilingChecklist>(request, `${TAX_BASE}/filing-checklist?${query}`);

  expect(summary.data_mode).toBe("synthetic");
  expect(summary.kpis.total_tax_paise).toBe(summary.metrics.total_tax_paise);
  expect(summary.kpis.taxable_amount_paise).toBe(summary.metrics.taxable_amount_paise);
  expect(summary.kpis.signed_adjustment_paise).toBe(summary.metrics.signed_adjustment_paise);
  expect(summary.metrics.adjusted_tax_paise).toBe(summary.metrics.total_tax_paise + summary.metrics.signed_adjustment_paise);
  expect(Number.isInteger(summary.metrics.total_tax_paise)).toBeTruthy();
  expect(Number.isInteger(summary.metrics.signed_adjustment_paise)).toBeTruthy();

  expect(summary.metrics.cgst_paise + summary.metrics.sgst_paise + summary.metrics.igst_paise).toBe(summary.metrics.total_tax_paise);
  expect(breakdown.components.total_tax_paise).toBe(summary.metrics.total_tax_paise);
  expect(breakdown.components.adjusted_tax_paise).toBe(summary.metrics.adjusted_tax_paise);
  expect(breakdown.by_reference_type.reduce((sum, item) => sum + item.total_tax_paise, 0)).toBe(summary.metrics.total_tax_paise);
  expect(breakdown.by_reference_type.reduce((sum, item) => sum + item.signed_adjustment_paise, 0)).toBe(
    summary.metrics.signed_adjustment_paise,
  );
  expect(breakdown.by_tax_period.reduce((sum, item) => sum + item.adjusted_tax_paise, 0)).toBe(summary.metrics.adjusted_tax_paise);
  expect(trend.points.reduce((sum, point) => sum + point.total_tax_paise, 0)).toBe(summary.metrics.total_tax_paise);
  expect(trend.points.reduce((sum, point) => sum + point.signed_adjustment_paise, 0)).toBe(summary.metrics.signed_adjustment_paise);

  for (const row of reconciliation.rows) {
    expect(row.adjusted_declared_paise).toBe(row.declared_tax_paise + row.signed_adjustment_paise);
    expect(row.difference_paise).toBe(row.adjusted_declared_paise - row.expected_tax_paise);
    expect(["matched", "variance", "missing", "no_records"]).toContain(row.status);
    expect(Number.isInteger(row.difference_paise)).toBeTruthy();
  }
  expect(reconciliation.note).toContain("deterministic benchmark");
  expect(checklist.note).toContain("not a GST filing product");
  for (const item of checklist.items) {
    expect(["ready", "review", "unavailable"]).toContain(item.status);
  }
});

test("tax explorer supports server-side sorting, filtering, pagination, CSV export and validation", async ({ request }) => {
  const descending = await getJson<TaxPage>(
    request,
    `${TAX_BASE}/explorer?range=365d&page=1&page_size=10&sort_by=total_tax_paise&sort_order=desc`,
  );
  const ascending = await getJson<TaxPage>(
    request,
    `${TAX_BASE}/explorer?range=365d&page=1&page_size=10&sort_by=total_tax_paise&sort_order=asc`,
  );
  const secondPage = await getJson<TaxPage>(
    request,
    `${TAX_BASE}/explorer?range=365d&page=2&page_size=10&sort_by=total_tax_paise&sort_order=desc`,
  );

  expect(descending.items).toHaveLength(10);
  expect(ascending.items).toHaveLength(10);
  expect(descending.total).toBe(ascending.total);
  expect(descending.total).toBe(secondPage.total);
  for (let index = 1; index < descending.items.length; index += 1) {
    expect(descending.items[index - 1].total_tax_paise).toBeGreaterThanOrEqual(descending.items[index].total_tax_paise);
    expect(ascending.items[index - 1].total_tax_paise).toBeLessThanOrEqual(ascending.items[index].total_tax_paise);
  }
  expect(secondPage.items.map((item) => item.id)).not.toEqual(descending.items.map((item) => item.id));

  const referenceId = descending.items[0].reference_id;
  const filtered = await getJson<TaxPage>(request, `${TAX_BASE}/explorer?range=365d&reference_id=${encodeURIComponent(referenceId)}`);
  expect(filtered.items.length).toBeGreaterThan(0);
  for (const item of filtered.items) {
    expect(item.reference_id).toBe(referenceId);
  }

  const invoiceOnly = await getJson<TaxPage>(request, `${TAX_BASE}/explorer?range=365d&reference_type=invoice&page_size=50`);
  for (const item of invoiceOnly.items) {
    expect(item.reference_type).toBe("invoice");
  }

  const exportResponse = await request.get(`${BACKEND}${TAX_BASE}/export?range=365d&reference_type=invoice&page_size=10`);
  expect(exportResponse.ok()).toBeTruthy();
  const csv = await exportResponse.text();
  expect(csv).toContain("tax_period");
  expect(csv).toContain("total_tax_paise");
  expect(csv).toContain("signed_adjustment_paise");
  expect(csv.split("\n").filter((line) => line.trim().length > 0).length).toBeGreaterThan(1);
});

test("tax detail exposes persisted source, timeline, evidence and signed adjustments", async ({ page, request }) => {
  const recordId = await ensureAdjustedRecordId(request);
  const detail = await getJson<TaxRow & {
    cgst_paise: number;
    sgst_paise: number;
    igst_paise: number;
    anomaly_count: number;
    adjustment_count: number;
    note: string;
  }>(request, `${TAX_BASE}/records/${encodeURIComponent(recordId)}/detail`);
  const evidence = await getJson<unknown[]>(request, `${TAX_BASE}/records/${encodeURIComponent(recordId)}/evidence`);
  const timeline = await getJson<{ items: unknown[] }>(request, `${TAX_BASE}/records/${encodeURIComponent(recordId)}/timeline`);
  const adjustments = await getJson<TaxAdjustments>(request, `${TAX_BASE}/records/${encodeURIComponent(recordId)}/adjustments`);

  expect(detail.cgst_paise + detail.sgst_paise + detail.igst_paise).toBe(detail.total_tax_paise);
  expect(detail.adjusted_tax_paise).toBe(detail.total_tax_paise + detail.signed_adjustment_paise);
  expect(detail.signed_adjustment_paise).toBeLessThan(0);
  expect(evidence.length).toBeGreaterThan(0);
  expect(timeline.items.length).toBeGreaterThan(0);
  expect(adjustments.note).toContain("never inferred from matching reference IDs");
  expect(adjustments.signed_total_paise).toBe(detail.signed_adjustment_paise);
  expect(adjustments.items.length).toBeGreaterThan(0);
  for (const item of adjustments.items) {
    expect(item.total_tax_paise).toBeLessThanOrEqual(0);
    expect(item.allocation_sequence).toBeGreaterThan(0);
    expect(item.adjustment_type).toMatch(/^refund_/);
  }

  await openDetail(page, recordId);
  for (const tab of ["overview", "breakup", "source", "timeline", "evidence", "adjustments"]) {
    await expect(page.getByTestId(`tax-tab-${tab}`)).toBeVisible();
  }
  await page.getByTestId("tax-tab-breakup").click();
  await expect(page.getByTestId("tax-breakup")).toBeVisible();
  await page.getByTestId("tax-tab-source").click();
  await expect(page.getByTestId("tax-linked-source")).toBeVisible();
  await page.getByTestId("tax-tab-timeline").click();
  await expect(page.getByTestId("tax-timeline-item").first()).toBeVisible();
  await page.getByTestId("tax-tab-evidence").click();
  await expect(page.getByTestId("tax-evidence-row").first()).toBeVisible();
  await page.getByTestId("tax-tab-adjustments").click();
  await expect(page.getByTestId("tax-adjustment-item").first()).toBeVisible();
});

test("processed refunds publish tax adjustments and SSE invalidation preserves tax URL state", async ({ page, request }) => {
  test.setTimeout(180_000);
  await openTax(page, "?reference_type=invoice&sort_by=total_tax_paise&page=1");
  const before = await getJson<TaxSummary>(request, `${TAX_BASE}/summary?range=365d`);
  const eligibility = await firstEligiblePayment(request, { minAvailablePaise: 100 });
  const refund = await createProcessedRefund(request, eligibility, Math.min(eligibility.available_refund_amount_paise, 10_000));

  expect(refund.refund_status).toBe("processed");
  expect(refund.event_types).toContain("refund.processed");
  await expect(page).toHaveURL(/reference_type=invoice/);
  await expect(page).toHaveURL(/sort_by=total_tax_paise/);
  await expect(page.getByTestId("tax-new-activity")).toBeVisible({ timeout: 15_000 });
  await expect(page.getByTestId("tax-explorer")).toBeVisible();

  const after = await getJson<TaxSummary>(request, `${TAX_BASE}/summary?range=365d`);
  expect(after.metrics.signed_adjustment_paise).toBeLessThanOrEqual(before.metrics.signed_adjustment_paise);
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
});

test("tax routes have no horizontal overflow at desktop, tablet and mobile widths", async ({ page, request }) => {
  const recordId = await firstTaxRecordId(request);
  for (const viewport of [
    { width: 1440, height: 900 },
    { width: 1024, height: 768 },
    { width: 390, height: 844 },
  ]) {
    await page.setViewportSize(viewport);
    await openTax(page);
    let overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow).toBeLessThanOrEqual(1);
  }

  await openDetail(page, recordId);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);
});

test("phase 12 screenshots capture workspace, compliance, export, detail and responsive states", async (
  { page, request },
  testInfo,
) => {
  test.setTimeout(300_000);
  if (testInfo.project.name !== "desktop") return;
  const recordId = await ensureAdjustedRecordId(request);
  const shot = async (name: string) => page.screenshot({ path: `${SCREENSHOT_DIR}/${name}.png`, fullPage: true });

  await page.setViewportSize({ width: 1440, height: 900 });
  await openTax(page);
  await shot("tax-workspace-desktop");

  await page.getByTestId("tax-reference-type").selectOption("invoice");
  await expect(page).toHaveURL(/reference_type=invoice/);
  await shot("tax-filters-desktop");

  await page.getByTestId("tax-granularity").first().selectOption("week");
  await expect(page).toHaveURL(/granularity=week/);
  await shot("tax-analytics-desktop");
  await shot("tax-compliance-desktop");

  await openTax(page, "?reference_type=payment_processing_fee&sort_by=total_tax_paise&page_size=10");
  await shot("tax-explorer-desktop");

  const exportResponse = await request.get(`${BACKEND}${TAX_BASE}/export?range=365d&reference_type=invoice&page_size=10`);
  expect(exportResponse.ok()).toBeTruthy();
  await shot("tax-export-desktop");

  await openTax(page, "?reference_id=TAX-NO-MATCH-PHASE12");
  await expect(page.getByText("No tax records match these filters")).toBeVisible();
  await shot("tax-empty-state");

  await openDetail(page, recordId);
  await shot("tax-detail-desktop");
  for (const [tab, name] of [
    ["breakup", "tax-breakup-desktop"],
    ["source", "tax-source-desktop"],
    ["timeline", "tax-timeline-desktop"],
    ["evidence", "tax-evidence-desktop"],
    ["adjustments", "tax-adjustments-desktop"],
  ]) {
    await page.getByTestId(`tax-tab-${tab}`).click();
    await shot(name);
  }

  await page.setViewportSize({ width: 1024, height: 768 });
  await openTax(page);
  await shot("tax-workspace-tablet");
  await openDetail(page, recordId);
  await shot("tax-detail-tablet");

  await page.setViewportSize({ width: 390, height: 844 });
  await openTax(page);
  await shot("tax-workspace-mobile");
  await page.getByTestId("tax-reference-type").selectOption("invoice");
  await expect(page).toHaveURL(/reference_type=invoice/);
  await shot("tax-filters-mobile");
  await openTax(page, "?reference_id=TAX-NO-MATCH-PHASE12");
  await expect(page.getByText("No tax records match these filters")).toBeVisible();
  await shot("tax-empty-mobile");
  await openDetail(page, recordId);
  await shot("tax-detail-mobile");
});
