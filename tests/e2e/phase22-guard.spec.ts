import { mkdirSync } from "node:fs";
import type { APIRequestContext, Page } from "@playwright/test";
import { expect, test } from "../fixtures";
import {
  ANALYST_STATE_FILE,
  API_ORIGIN,
  OWNER_STATE_FILE,
  VIEWER_STATE_FILE,
  authenticatedApiContext,
} from "../auth/phase16-auth";

const FRONTEND = "http://localhost:3000";
const API = `${API_ORIGIN}/api/v1`;
const SCREENSHOT_DIR = "storage/screenshots/phase22";
const NOTICE =
  "Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.";

const SCENARIOS = [
  "fabricated_amount",
  "wrong_currency",
  "fabricated_payment_id",
  "fabricated_settlement_id",
  "invalid_citation",
  "irrelevant_citation",
  "duplicate_deduction",
  "reversed_adjustment_sign",
  "wrong_period",
  "missing_evidence",
  "conflicting_evidence",
  "cross_merchant_evidence",
  "prompt_injection",
  "unsupported_causal_claim",
  "correct_answer",
] as const;

type Diagnostics = {
  consoleErrors: string[];
  pageErrors: string[];
  failedRequests: string[];
};

type WindowWithStream = Window & {
  __finsightEventStream?: {
    getState?: () => { state?: string };
  };
};

function attachDiagnostics(page: Page): Diagnostics {
  const diagnostics: Diagnostics = { consoleErrors: [], pageErrors: [], failedRequests: [] };
  page.on("console", (message) => {
    if (message.type() === "error") diagnostics.consoleErrors.push(`${message.text()} @ ${message.location().url}`);
  });
  page.on("pageerror", (error) => diagnostics.pageErrors.push(error.message));
  page.on("requestfailed", (request) => {
    const failure = request.failure()?.errorText ?? "";
    if (!failure.includes("ERR_ABORTED")) diagnostics.failedRequests.push(`${failure} ${request.url()}`);
  });
  page.on("response", (response) => {
    if (response.status() >= 400 && !response.url().includes("/favicon")) {
      diagnostics.failedRequests.push(`${response.status()} ${response.url()}`);
    }
  });
  return diagnostics;
}

function assertDiagnostics(diagnostics: Diagnostics): void {
  expect(diagnostics.consoleErrors, "browser console errors").toEqual([]);
  expect(diagnostics.pageErrors, "browser page errors").toEqual([]);
  expect(diagnostics.failedRequests, "failed browser requests").toEqual([]);
}

async function shot(page: Page, name: string): Promise<void> {
  mkdirSync(SCREENSHOT_DIR, { recursive: true });
  await page.screenshot({ path: `${SCREENSHOT_DIR}/${name}`, fullPage: true });
}

async function noHorizontalOverflow(page: Page): Promise<void> {
  const overflow = await page.evaluate(
    () => Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth,
  );
  expect(overflow).toBeLessThanOrEqual(1);
}

async function getJson(request: APIRequestContext, path: string): Promise<unknown> {
  const response = await request.get(`${API}${path}`, { timeout: 30_000 });
  expect(response.status(), `GET ${path}`).toBe(200);
  return await response.json();
}

async function csrfToken(request: APIRequestContext): Promise<string> {
  const response = await request.get(`${API}/auth/csrf`, { timeout: 30_000 });
  expect(response.status(), "GET /auth/csrf").toBe(200);
  return ((await response.json()) as { csrf_token: string }).csrf_token;
}

function noticesFrom(payload: unknown): string[] {
  if (Array.isArray(payload)) return payload.flatMap(noticesFrom);
  if (payload && typeof payload === "object" && "notice" in payload) {
    return [String((payload as { notice: unknown }).notice)];
  }
  return [];
}

function controlledPayload(scenario: (typeof SCENARIOS)[number], suffix = "0") {
  const amountPaise = 125000;
  return {
    question: `Validate controlled settlement evidence under ${scenario}.`,
    answer_summary: `Expected payout is ${amountPaise} paise in INR from SET-GUARD-DEMO.`,
    detailed_explanation: `Expected payout is ${amountPaise} paise in INR from SET-GUARD-DEMO.`,
    findings: [
      {
        claim: `Expected payout is ${amountPaise} paise in INR.`,
        label: "Expected payout",
        amount_paise: amountPaise,
        currency: "INR",
        evidence_refs: ["ev_guard_demo"],
        kind: "monetary_amount",
      },
    ],
    evidence: [
      {
        evidence_id: "ev_guard_demo",
        source_id: "guard-demo-source",
        source_type: "settlement",
        source_ref: "SET-GUARD-DEMO",
        title: "Authoritative settlement payout",
        excerpt: `Authoritative payout is ${amountPaise} paise in INR.`,
        assertion: `Expected payout ${amountPaise} paise`,
        amount_paise: amountPaise,
        currency: "INR",
        period_start: "2026-01-01",
        period_end: "2026-03-31",
        verification_status: "verified",
        source_authority: "authoritative_record",
        financial_refs: ["SET-GUARD-DEMO"],
        untrusted: false,
        signals: {},
        fields: { status: "processed" },
      },
    ],
    citations: [
      {
        citation_id: "cite_valid",
        evidence_id: "ev_guard_demo",
        source_ref: "SET-GUARD-DEMO",
        assertion: `Expected payout ${amountPaise} paise`,
      },
    ],
    calculation_trace: {
      calculation_version: "phase22-e2e-v1",
      entries: [
        { label: "Expected payout", value_paise: amountPaise, calculation: "Authoritative", source_refs: [] },
        { label: "Actual payout", value_paise: amountPaise, calculation: "Authoritative", source_refs: [] },
      ],
      residual_paise: 0,
      limitations: [],
    },
    charts: [],
    context: {},
    period: { start: "2026-01-01", end: "2026-03-31" },
    request_id: `phase22-e2e-${scenario}-${suffix}`,
    test_mutation: scenario,
  };
}

async function postValidation(request: APIRequestContext, scenario: (typeof SCENARIOS)[number], suffix = "0") {
  const response = await request.post(`${API}/guard/validate`, {
    data: controlledPayload(scenario, suffix),
    headers: { Origin: API_ORIGIN },
    timeout: 60_000,
  });
  expect(response.status(), `POST /guard/validate ${scenario}`).toBe(200);
  return (await response.json()) as { notice: string; validation_id: string; final_decision: string };
}

async function ensureValidationId(request: APIRequestContext): Promise<string> {
  const created = await postValidation(request, "correct_answer", `detail-${Date.now()}`);
  return created.validation_id;
}

async function openView(page: Page, view: string): Promise<void> {
  await page.goto(`${FRONTEND}/guard?view=${view}`, { waitUntil: "domcontentloaded" });
  await expect(page).toHaveURL(new RegExp(`view=${view}`));
  await expect(page.getByTestId("phase22-guard-workspace")).toBeVisible();
  await expect(page.getByTestId("phase22-guard-workspace-notice")).toContainText(NOTICE);
  await expect(page.getByTestId("phase22-guard-view-tabs")).toBeVisible();
}

test.describe("Phase 22 hallucination guard", () => {
  test("authoritative guard endpoints expose the exact notice and bounded diagnostics", async ({ request }) => {
    const endpoints = [
      "/guard/summary",
      "/guard/validations",
      "/guard/conflicts",
      "/guard/policies",
      "/guard/evaluation/runs",
      "/guard/diagnostics",
    ];
    for (const path of endpoints) {
      const notices = noticesFrom(await getJson(request, path));
      expect(notices.length, `${path} notice count`).toBeGreaterThan(0);
      for (const notice of notices) expect(notice, `${path} notice`).toBe(NOTICE);
    }

    const validationId = await ensureValidationId(request);
    for (const path of [
      `/guard/validations/${validationId}`,
      `/guard/validations/${validationId}/claims`,
      `/guard/validations/${validationId}/citations`,
    ]) {
      expect(noticesFrom(await getJson(request, path)), `${path} notice`).toContain(NOTICE);
    }

    const exportResponse = await request.get(`${API}/guard/export?format=csv`, { timeout: 30_000 });
    expect(exportResponse.status(), "GET /guard/export").toBe(200);
    expect(await exportResponse.text()).toContain(NOTICE);

    const diagnostics = (await getJson(request, "/guard/diagnostics")) as Record<string, unknown>;
    for (const hidden of ["fallback_mode", "average_latency_ms", "queue_backlog", "cancellation_events", "secret_non_disclosure"]) {
      expect(diagnostics, `unreported ${hidden}`).not.toHaveProperty(hidden);
    }
  });

  test("desktop views render the exact notice and bounded layouts", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop");
    test.setTimeout(240_000);
    const diagnostics = attachDiagnostics(page);
    const views: Array<[string, string, string?]> = [
      ["overview", "guard-overview-desktop.png", "phase22-guard-summary"],
      ["validations", "guard-validations-desktop.png", "phase22-guard-validation-table"],
      ["claims", "guard-claims-desktop.png", "phase22-claim-inspector"],
      ["citations", "guard-citations-desktop.png", "phase22-citation-inspector"],
      ["conflicts", "guard-conflicts-desktop.png", "phase22-conflict-center"],
      ["evaluation", "guard-evaluation-desktop.png", "phase22-evaluation-dashboard"],
      ["policies", "guard-policies-desktop.png", "phase22-policy-engine"],
      ["diagnostics", "guard-diagnostics-desktop.png", "guard-diagnostics"],
    ];
    for (const [view, filename, testId] of views) {
      await openView(page, view);
      if (testId) await expect(page.getByTestId(testId)).toBeVisible();
      await expect(page.getByRole("tab", { name: view[0].toUpperCase() + view.slice(1), exact: true })).toHaveAttribute(
        "aria-selected",
        "true",
      );
      await noHorizontalOverflow(page);
      await shot(page, filename);
    }
    assertDiagnostics(diagnostics);
  });

  test("controlled validations run every scenario and record review-only results", async ({ page, request }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop");
    test.setTimeout(300_000);
    const diagnostics = attachDiagnostics(page);
    await openView(page, "overview");
    await page.getByLabel("Scenario mutation").selectOption("fabricated_amount");
    await page.getByLabel("Authoritative amount (paise)").fill("125000");
    await Promise.all([
      page.waitForResponse(
        (response) => response.url().includes("/api/v1/guard/validate") && response.status() === 200,
        { timeout: 60_000 },
      ),
      page.getByRole("button", { name: "Run controlled validation" }).click(),
    ]);
    await expect(page).toHaveURL(/view=validations/);
    await expect(page.getByTestId("phase22-guard-validation-table")).toBeVisible();

    for (const [index, scenario] of SCENARIOS.entries()) {
      if (scenario === "fabricated_amount") continue;
      const result = await postValidation(request, scenario, `spec-${Date.now()}-${index}`);
      expect(result.notice, `${scenario} notice`).toBe(NOTICE);
      expect([
        "ALLOW_SUPPORTED",
        "ALLOW_WITH_LIMITATIONS",
        "REQUIRE_CLARIFICATION",
        "REQUIRE_CONFLICT_DISCLOSURE",
        "ABSTAIN",
        "BLOCK_UNAUTHORIZED",
        "BLOCK_INVALID_RESPONSE",
      ]).toContain(result.final_decision);
    }
    await noHorizontalOverflow(page);
    await shot(page, "guard-controlled-validations.png");
    assertDiagnostics(diagnostics);
  });

  test("committed-outbox SSE invalidation preserves guard filters and page", async ({ page, request }) => {
    test.setTimeout(240_000);
    const diagnostics = attachDiagnostics(page);
    const targetUrl = `${FRONTEND}/guard?view=validations&period=7d&status=supported&page=2`;
    await page.goto(targetUrl, { waitUntil: "domcontentloaded" });
    await expect(page).toHaveURL(/view=validations/);
    await expect(page.getByTestId("phase22-guard-validation-table")).toBeVisible();
    await expect.poll(
      async () =>
        page.evaluate(
          () => (window as WindowWithStream).__finsightEventStream?.getState?.()?.state ?? null,
        ),
      { timeout: 15_000 },
    ).toBe("CONNECTED");

    let refetchCount = 0;
    page.on("request", (candidate) => {
      if (candidate.url().includes("/api/v1/guard/validations") && candidate.method() === "GET") refetchCount += 1;
    });
    const initialRefetchCount = refetchCount;
    await postValidation(request, "conflicting_evidence", `sse-${Date.now()}`);
    await expect.poll(() => refetchCount, { timeout: 20_000 }).toBeGreaterThan(initialRefetchCount);
    await expect(page).toHaveURL(targetUrl);
    await expect(page.getByRole("tab", { name: "Validations", exact: true })).toHaveAttribute("aria-selected", "true");
    await noHorizontalOverflow(page);
    await shot(page, "guard-sse-filters.png");
    assertDiagnostics(diagnostics);
  });

  test("validation detail exposes claim, citation, timeline, repaired and live audit views", async ({ page, request }, testInfo) => {
    test.setTimeout(240_000);
    if (testInfo.project.name === "desktop") await page.setViewportSize({ width: 1024, height: 768 });
    const diagnostics = attachDiagnostics(page);
    const validationId = await ensureValidationId(request);
    await page.goto(`${FRONTEND}/guard/${validationId}?view=validations`, { waitUntil: "domcontentloaded" });
    await expect(page.getByTestId("phase22-guard-detail")).toBeVisible();
    await expect(page.getByTestId("phase22-guard-detail-notice")).toContainText(NOTICE);
    await expect(page.getByTestId("phase22-claim-inspector")).toBeVisible();
    await page.getByRole("tab", { name: "Citations", exact: true }).click();
    await expect(page.getByTestId("phase22-citation-inspector")).toBeVisible();
    await page.getByRole("tab", { name: "Evidence timeline", exact: true }).click();
    await expect(page.getByTestId("phase22-evidence-timeline")).toBeVisible();
    await page.getByRole("tab", { name: "Repaired response", exact: true }).click();
    await expect(page.getByTestId("phase22-repaired-response")).toBeVisible();
    await page.getByRole("tab", { name: "Live audit", exact: true }).click();
    await expect(page.getByTestId("phase22-guard-audit-trail")).toBeVisible();
    await noHorizontalOverflow(page);
    await shot(page, testInfo.project.name === "mobile" ? "guard-detail-mobile.png" : "guard-detail-tablet.png");
    assertDiagnostics(diagnostics);
  });

  test("mobile guard workspace remains bounded", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== "mobile");
    test.setTimeout(180_000);
    const diagnostics = attachDiagnostics(page);
    await openView(page, "overview");
    await noHorizontalOverflow(page);
    await shot(page, "guard-overview-mobile.png");
    await openView(page, "validations");
    await noHorizontalOverflow(page);
    await openView(page, "diagnostics");
    await noHorizontalOverflow(page);
    assertDiagnostics(diagnostics);
  });

  test("assistant responses expose a review-only guard trust panel", async ({ page, request }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop");
    test.setTimeout(300_000);
    const diagnostics = attachDiagnostics(page);
    expect(noticesFrom(await getJson(request, "/guard/summary"))).toContain(NOTICE);
    await page.goto(`${FRONTEND}/assistant?view=conversation`, { waitUntil: "domcontentloaded" });
    await page.getByRole("button", { name: "New conversation" }).click();
    await page.waitForURL(/\/assistant\/[^/?]+\?view=conversation/, { timeout: 30_000 });
    await page.getByTestId("assistant-input").fill("Why did today's payout differ from expected?");
    await Promise.all([
      page.waitForResponse(
        (response) => response.url().includes("/api/v1/assistant/conversations/") && response.status() === 200,
        { timeout: 240_000 },
      ),
      page.getByTestId("assistant-submit").click(),
    ]);
    await expect(page.getByTestId("phase22-assistant-trust-panel").first()).toBeVisible({ timeout: 60_000 });
    await noHorizontalOverflow(page);
    await shot(page, "guard-assistant-trust-panel.png");
    assertDiagnostics(diagnostics);
  });

  test("unauthenticated, viewer, analyst, CSRF, origin and tenant controls behave as authorized", async ({ playwright }) => {
    const viewer = await authenticatedApiContext(playwright.request, VIEWER_STATE_FILE);
    const analyst = await authenticatedApiContext(playwright.request, ANALYST_STATE_FILE);
    try {
      expect((await viewer.get(`${API}/guard/summary`)).status(), "viewer summary").toBe(200);
      expect((await viewer.get(`${API}/guard/validations`)).status(), "viewer validations").toBe(200);
      expect((await viewer.get(`${API}/guard/policies`)).status(), "viewer policies").toBe(200);
      expect((await viewer.get(`${API}/guard/diagnostics`)).status(), "viewer diagnostics").toBe(403);
      expect(
        (await viewer.post(`${API}/guard/validate`, { data: controlledPayload("correct_answer", "viewer") })).status(),
        "viewer validate",
      ).toBe(403);
      expect(
        (await viewer.post(`${API}/guard/evaluation/run`, { data: { provider_mode: "deterministic", limit: 1 } })).status(),
        "viewer evaluation",
      ).toBe(403);

      expect((await analyst.get(`${API}/guard/diagnostics`)).status(), "analyst diagnostics").toBe(200);
      expect(
        (await analyst.post(`${API}/guard/validate`, { data: controlledPayload("correct_answer", "analyst") })).status(),
        "analyst validate",
      ).toBe(200);
      const analystPolicies = (await analyst.get(`${API}/guard/policies`)) as { json: () => Promise<Array<{ policy_version: string }>> };
      const policyVersion = (await analystPolicies.json())[0]?.policy_version ?? "guard-policy-v1";
      expect(
        (
          await analyst.patch(`${API}/guard/policies/${policyVersion}`, {
            data: { editable_limits: { max_claims: 32 } },
          })
        ).status(),
        "analyst policy manage",
      ).toBe(403);
    } finally {
      await viewer.dispose();
      await analyst.dispose();
    }

    const anonymous = await playwright.request.newContext({
      baseURL: API_ORIGIN,
      storageState: { cookies: [], origins: [] },
    });
    const owner = await playwright.request.newContext({
      baseURL: API_ORIGIN,
      storageState: OWNER_STATE_FILE,
      extraHTTPHeaders: { Origin: API_ORIGIN, "X-Requested-With": "XMLHttpRequest" },
    });
    try {
      expect((await anonymous.get(`${API}/guard/summary`)).status(), "unauthenticated guard read").toBe(401);
      const csrfDenied = await owner.post(`${API}/guard/validate`, {
        data: controlledPayload("correct_answer", "csrf"),
        headers: { "X-CSRF-Token": "invalid" },
      });
      expect([403, 409]).toContain(csrfDenied.status());
      const originDenied = await owner.post(`${API}/guard/validate`, {
        data: controlledPayload("correct_answer", "origin"),
        headers: { "X-CSRF-Token": await csrfToken(owner), Origin: "https://evil.example" },
      });
      expect(originDenied.status(), "cross-origin denial").toBe(403);

      const forged = await owner.post(`${API}/guard/validate`, {
        data: { ...controlledPayload("correct_answer", "tenant"), merchant_id: "merchant-other" },
        headers: { "X-CSRF-Token": await csrfToken(owner), Origin: API_ORIGIN },
      });
      expect(forged.status(), "tenant forgery must not change merchant context").toBe(200);
      expect(JSON.stringify(await forged.json())).not.toContain("merchant-other");
    } finally {
      await anonymous.dispose();
      await owner.dispose();
    }
  });
});
