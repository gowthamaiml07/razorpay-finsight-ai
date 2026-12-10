import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { API_BASE_URL } from "@/lib/api/client";
import {
  addReconciliationNote,
  getReconciliationAssistantContext,
  getReconciliationCalculation,
  getReconciliationDiscrepancies,
  getReconciliationExecution,
  getReconciliationExecutions,
  getReconciliationEvidence,
  getReconciliationFees,
  getReconciliationInvoices,
  getReconciliationPayoutAnalysis,
  getReconciliationPayoutExplanation,
  getReconciliationRefunds,
  getReconciliationRelationships,
  getReconciliationResult,
  getReconciliationSettlements,
  getReconciliationSummary,
  getReconciliationTax,
  getReconciliationTransactions,
  getReconciliationTrends,
  reconciliationExportPath,
  reconciliationExportUrl,
  reconciliationQuerySuffix,
  reviewReconciliationResult,
  runReconciliation,
} from "@/lib/api/reconciliation";

const fetchMock = vi.fn();

function jsonResponse(data: unknown, ok = true, status = 200) {
  return { ok, status, json: async () => data };
}

function lastCall() {
  const call = fetchMock.mock.calls.at(-1);
  if (!call) throw new Error("fetch was not called");
  return { url: String(call[0]), init: call[1] as RequestInit };
}

const period = { key: "30d", label: "Last 30 days", start: "2026-10-29", end: "2026-11-28" };

const waterfall = {
  gross_allocated_paise: 1_000_000,
  refund_deduction_paise: 50_000,
  processing_fee_paise: 20_000,
  gst_deduction_paise: 3_600,
  signed_adjustment_paise: -5_000,
  expected_payout_paise: 921_400,
  actual_payout_paise: 920_000,
  reconciliation_difference_paise: -1_400,
};

const summary = {
  synthetic_data_notice: "Synthetic financial data. Reconciliation results are deterministic demonstrations for review and do not represent confirmed financial loss, fraud, official filings or real financial corrections.",
  calculation_version: "phase17-reconciliation-v1",
  generated_at: "2026-11-28T10:00:00Z",
  engine_status: "operational",
  last_successful_reconciliation_at: "2026-11-28T09:59:00Z",
  kpis: {
    expected_payout_paise: 921_400,
    actual_payout_paise: 920_000,
    unreconciled_difference_paise: -1_400,
    match_rate_bps: 9_850,
    eligible_records: 40,
    matched_records: 35,
    partially_matched_records: 3,
    unmatched_records: 1,
    missing_evidence_records: 1,
    requires_review_records: 2,
    confirmed_settlement_shortfalls: 1,
    confirmed_excess_payouts: 0,
    absolute_discrepancy_exposure_paise: 1_400,
    pending_settlement_value_paise: 12_000,
  },
  waterfall,
};

const discrepancy = {
  id: "result-1",
  reconciliation_reference: "REC-1",
  entity_type: "settlement",
  entity_id: "settle-1",
  entity_reference: "STL-1",
  discrepancy_category: "settlement_shortfall",
  expected_amount_paise: 100_000,
  actual_amount_paise: 98_600,
  signed_difference_paise: -1_400,
  absolute_difference_paise: 1_400,
  evidence_status: "missing_evidence",
  review_priority: "high",
  reconciliation_status: "shortfall",
  evaluated_at: "2026-11-28T09:59:00Z",
  source_path: "/settlements/settle-1",
};

const explanation = {
  synthetic_data_notice: summary.synthetic_data_notice,
  calculation_version: summary.calculation_version,
  explanation_id: "exp-1",
  current_period: period,
  previous_period: { ...period, key: "previous" },
  current_actual_payout_paise: 920_000,
  previous_actual_payout_paise: 900_000,
  absolute_change_paise: 20_000,
  change_bps: 222,
  contributions: [
    { key: "gross", label: "Gross allocations", amount_paise: 25_000, note: "Increased allocated value", references: ["settle-2"] },
  ],
  explained_total_paise: 20_000,
  residual_paise: 0,
  evidence_limitations: ["Evidence is limited to recorded PostgreSQL records."],
  comparison_disclosure: "Comparison is deterministic.",
};

const execution = {
  id: "exec-1",
  execution_reference: "EXEC-1",
  status: "completed",
  trigger_type: "manual",
  range_key: "30d",
  started_at: "2026-11-28T09:58:00Z",
  completed_at: "2026-11-28T09:59:00Z",
  created_at: "2026-11-28T09:58:00Z",
  records_evaluated: 40,
  discrepancies_found: 4,
};

const detail = {
  ...discrepancy,
  merchant_id: "merchant-1",
  matching_method: "reference_and_amount",
  matched_amount_paise: 98_600,
  unmatched_amount_paise: 1_400,
  matching_rule_version: "phase17-matching-v1",
  review_status: "pending",
  calculation_version: summary.calculation_version,
  calculation_breakdown: [{ key: "expected", label: "Expected", amount_paise: 100_000, note: "Settlement formula" }],
  related_records: [
    { entity_type: "settlement", entity_id: "settle-1", reference: "STL-1", relationship: "source", source_path: "/settlements/settle-1" },
  ],
  review_events: [
    { id: "review-1", actor_label: "System", previous_review_status: null, new_review_status: "pending", note: null, created_at: "2026-11-28T09:59:00Z" },
  ],
  related_alerts: ["alert-1"],
  source_path: "/settlements/settle-1",
  synthetic_data_notice: summary.synthetic_data_notice,
};

const evidenceItems = {
  synthetic_data_notice: summary.synthetic_data_notice,
  items: [
    {
      evidence_id: "ev-1",
      merchant_id: "merchant-1",
      source_entity_type: "settlement",
      source_entity_id: "settle-1",
      source_field: "actual_payout_paise",
      recorded_value: "9800000",
      amount_paise: 9_800_000,
      currency: "INR",
      period_start: "2026-11-01",
      period_end: "2026-11-28",
      calculation_reference: "calc-1",
      source_record_at: "2026-11-28T08:00:00Z",
      evidence_created_at: "2026-11-28T09:59:00Z",
      source_navigation_path: "/settlements/settle-1",
      classification: "recorded_financial_value",
      calculation_version: summary.calculation_version,
    },
  ],
};

const calculation = {
  synthetic_data_notice: summary.synthetic_data_notice,
  calculation: {
    calculation_id: "calc-1",
    calculation_name: "Expected payout",
    formula_version: "phase17-reconciliation-v1",
    inputs: [{ key: "gross", amount_paise: 100_000 }],
    intermediate_totals: [{ key: "deductions", amount_paise: 1_400 }],
    operations: [{ operation: "subtract", operands: [100_000, 1_400], result_paise: 98_600 }],
    final_result_paise: 98_600,
    missing_inputs: [],
    rounding_rules: ["Integer paise only"],
    executed_at: "2026-11-28T09:59:00Z",
  },
};

const relationships = {
  synthetic_data_notice: summary.synthetic_data_notice,
  nodes: [{ id: "settlement-1", type: "settlement", label: "Settlement", reference: "STL-1", source_path: "/settlements/settle-1" }],
  edges: [{ from_id: "result-1", to_id: "settlement-1", relationship: "source", amount_paise: 98_600 }],
};

const assistant = {
  synthetic_data_notice: summary.synthetic_data_notice,
  suggested_questions: ["Why is this payout short?"],
  deterministic_findings: [{ label: "Difference", value: "-₹14", evidence_ids: ["ev-1"] }],
  evidence_state: "deterministic PostgreSQL records only",
  gemini_configured: false,
  articles: [],
};

describe("reconciliation API client", () => {
  beforeEach(() => {
    fetchMock.mockReset();
    fetchMock.mockResolvedValue(jsonResponse({}));
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("uses authoritative paths for every read endpoint", async () => {
    fetchMock.mockResolvedValue(jsonResponse(summary));
    await getReconciliationSummary();
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reconciliation/summary`);

    fetchMock.mockResolvedValue(jsonResponse({
      synthetic_data_notice: summary.synthetic_data_notice,
      calculation_version: summary.calculation_version,
      granularity: "day",
      points: [],
    }));
    await getReconciliationTrends();
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reconciliation/trends`);

    for (const [fn, path] of [
      [getReconciliationSettlements, "settlements"],
      [getReconciliationTransactions, "transactions"],
      [getReconciliationRefunds, "refunds"],
      [getReconciliationInvoices, "invoices"],
      [getReconciliationFees, "fees"],
      [getReconciliationTax, "tax"],
    ] as const) {
      fetchMock.mockResolvedValue(jsonResponse([{ id: "row-1", amount_paise: 100 }]));
      await fn();
      expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reconciliation/${path}`);
    }

    fetchMock.mockResolvedValue(jsonResponse({
      synthetic_data_notice: summary.synthetic_data_notice,
      calculation_version: summary.calculation_version,
      items: [discrepancy],
      total: 1,
      page: 1,
      page_size: 25,
      sort_by: "evaluated_at",
      sort_order: "desc",
    }));
    await getReconciliationDiscrepancies();
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reconciliation/discrepancies`);

    for (const [fn, path] of [
      [getReconciliationPayoutAnalysis, "payout-analysis"],
      [getReconciliationPayoutExplanation, "payout-explanation"],
    ] as const) {
      fetchMock.mockResolvedValue(jsonResponse(explanation));
      await fn();
      expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reconciliation/${path}`);
    }

    fetchMock.mockResolvedValue(jsonResponse({ synthetic_data_notice: summary.synthetic_data_notice, calculation_version: summary.calculation_version, items: [execution] }));
    await getReconciliationExecutions();
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reconciliation/executions`);
    fetchMock.mockResolvedValue(jsonResponse(execution));
    await getReconciliationExecution("exec/1");
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reconciliation/executions/exec%2F1`);

    fetchMock.mockResolvedValue(jsonResponse(detail));
    await getReconciliationResult("result/1");
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reconciliation/results/result%2F1`);
    fetchMock.mockResolvedValue(jsonResponse(evidenceItems));
    await getReconciliationEvidence("result-1");
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reconciliation/results/result-1/evidence`);
    fetchMock.mockResolvedValue(jsonResponse(calculation));
    await getReconciliationCalculation("result-1");
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reconciliation/results/result-1/calculation`);
    fetchMock.mockResolvedValue(jsonResponse(relationships));
    await getReconciliationRelationships("result-1");
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reconciliation/results/result-1/relationships`);
    fetchMock.mockResolvedValue(jsonResponse(assistant));
    await getReconciliationAssistantContext("result-1");
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reconciliation/results/result-1/assistant-context`);
  });

  it("maps URL filters to authoritative snake_case query parameters", () => {
    expect(reconciliationQuerySuffix({
      range: "custom",
      startDate: "2026-11-01",
      endDate: "2026-11-28",
      status: "shortfall",
      category: "settlement_shortfall",
      entityType: "settlement",
      entityId: "settle-1",
      evidenceStatus: "missing_evidence",
      priority: "high",
      search: "STL",
      minAmountPaise: 1_000,
      maxAmountPaise: 500_000,
      page: 2,
      pageSize: 50,
      sortBy: "signed_difference_paise",
      sortOrder: "asc",
    })).toBe(
      "?range_key=custom&start_date=2026-11-01&end_date=2026-11-28&status=shortfall&category=settlement_shortfall&entity_type=settlement&entity_id=settle-1&evidence_status=missing_evidence&priority=high&search=STL&min_amount_paise=1000&max_amount_paise=500000&page=2&page_size=50&sort_by=signed_difference_paise&sort_order=asc",
    );
  });

  it("builds export paths and URLs for csv, xlsx and pdf scopes", () => {
    const params = { format: "csv" as const, scope: "discrepancies" as const, range: "30d", page: 2 };
    expect(reconciliationExportPath(params)).toBe("/api/v1/reconciliation/export?format=csv&scope=discrepancies&range_key=30d&page=2");
    expect(reconciliationExportUrl(params)).toBe(`${API_BASE_URL}/api/v1/reconciliation/export?format=csv&scope=discrepancies&range_key=30d&page=2`);
    for (const format of ["xlsx", "pdf"] as const) {
      expect(reconciliationExportPath({ ...params, format })).toContain(`format=${format}`);
    }
  });

  it("sends run, review and note mutations with JSON bodies", async () => {
    fetchMock.mockResolvedValue(jsonResponse(execution));
    await runReconciliation({ trigger_type: "manual", range_key: "30d" });
    expect(lastCall()).toMatchObject({
      url: `${API_BASE_URL}/api/v1/reconciliation/run`,
      init: { method: "POST" },
    });
    expect(JSON.parse(String(lastCall().init.body))).toEqual({ trigger_type: "manual", range_key: "30d" });

    fetchMock.mockResolvedValue(jsonResponse(detail));
    await reviewReconciliationResult("result-1", { review_status: "requires_review", note: "Review", actor_label: "Analyst" });
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reconciliation/results/result-1/review`);
    expect(JSON.parse(String(lastCall().init.body))).toEqual({ review_status: "requires_review", note: "Review", actor_label: "Analyst" });

    await addReconciliationNote("result-1", { note: "Checked evidence", actor_label: "Analyst" });
    expect(lastCall().url).toBe(`${API_BASE_URL}/api/v1/reconciliation/results/result-1/notes`);
    expect(JSON.parse(String(lastCall().init.body))).toEqual({ note: "Checked evidence", actor_label: "Analyst" });
  });

  it("rejects malformed financial responses instead of substituting values", async () => {
    fetchMock.mockResolvedValue(jsonResponse({ ...summary, waterfall: { ...waterfall, expected_payout_paise: 1.5 } }));
    await expect(getReconciliationSummary()).rejects.toThrow("unexpected response shape");
  });
});
