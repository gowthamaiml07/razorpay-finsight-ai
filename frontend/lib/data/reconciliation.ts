import type { ReconciliationQueryParams } from "@/lib/api/reconciliation";

export const RECONCILIATION_VIEWS = [
  "overview",
  "settlements",
  "transactions",
  "refunds",
  "invoices",
  "fees",
  "tax",
  "discrepancies",
  "payout-analysis",
  "evidence",
  "history",
] as const;

export type ReconciliationView = (typeof RECONCILIATION_VIEWS)[number];

export const RECONCILIATION_RANGES = [
  "today",
  "yesterday",
  "7d",
  "30d",
  "90d",
  "12m",
  "this_month",
  "previous_month",
  "current_quarter",
  "previous_quarter",
  "current_fy",
  "previous_fy",
  "custom",
] as const;

export const RECONCILIATION_STATUSES = [
  "matched",
  "partially_matched",
  "unmatched",
  "shortfall",
  "excess_payout",
  "missing_evidence",
  "pending_settlement",
  "not_eligible",
  "requires_review",
  "resolved_internally",
] as const;

export const RECONCILIATION_CATEGORIES = [
  "settlement_shortfall",
  "settlement_excess",
  "missing_payout_evidence",
  "missing_transaction_allocation",
  "partial_transaction_allocation",
  "duplicate_allocation",
  "refund_deduction_mismatch",
  "processing_fee_mismatch",
  "tax_deduction_mismatch",
  "adjustment_mismatch",
  "invoice_allocation_mismatch",
  "missing_financial_reference",
  "ambiguous_matching_candidate",
  "unsupported_financial_difference",
] as const;

export const RECONCILIATION_EVIDENCE_STATUSES = [
  "recorded_financial_value",
  "deterministically_calculated_value",
  "historical_comparison",
  "statistical_estimate",
  "missing_evidence",
  "explicit_assumption",
] as const;

export const RECONCILIATION_PRIORITIES = ["critical", "high", "medium", "low"] as const;
export const RECONCILIATION_PAGE_SIZES = [10, 25, 50, 100] as const;
export const RECONCILIATION_SORT_FIELDS = [
  "evaluated_at",
  "signed_difference_paise",
  "absolute_difference_paise",
  "expected_amount_paise",
  "actual_amount_paise",
  "entity_reference",
  "review_priority",
] as const;

export type ReconciliationUrlState = {
  view: ReconciliationView;
  range: string;
  startDate: string;
  endDate: string;
  status: string;
  category: string;
  entityType: string;
  entityId: string;
  evidenceStatus: string;
  priority: string;
  minAmount: string;
  maxAmount: string;
  search: string;
  page: number;
  pageSize: number;
  sortBy: string;
  sortOrder: "asc" | "desc";
  resultId: string;
};

export const DEFAULT_RECONCILIATION_STATE: ReconciliationUrlState = {
  view: "overview",
  range: "30d",
  startDate: "",
  endDate: "",
  status: "",
  category: "",
  entityType: "",
  entityId: "",
  evidenceStatus: "",
  priority: "",
  minAmount: "",
  maxAmount: "",
  search: "",
  page: 1,
  pageSize: 25,
  sortBy: "evaluated_at",
  sortOrder: "desc",
  resultId: "",
};

function text(value: string | null | undefined): string {
  const cleaned = (value ?? "").trim();
  return cleaned && cleaned !== "all" ? cleaned : "";
}

function oneOf<T extends string>(value: string, options: readonly T[], fallback: T): T {
  return (options as readonly string[]).includes(value) ? (value as T) : fallback;
}

function positiveInt(value: string | null | undefined, fallback: number): number {
  if (!value) return fallback;
  const parsed = Number(value);
  return Number.isSafeInteger(parsed) && parsed > 0 ? parsed : fallback;
}

function pageValue(value: string | null | undefined, fallback: number): number {
  const parsed = positiveInt(value, fallback);
  return Number.isSafeInteger(parsed) && parsed <= 100_000 ? parsed : fallback;
}

function pageSizeValue(value: string | null | undefined): number {
  const parsed = positiveInt(value, DEFAULT_RECONCILIATION_STATE.pageSize);
  return RECONCILIATION_PAGE_SIZES.includes(parsed as (typeof RECONCILIATION_PAGE_SIZES)[number])
    ? parsed
    : DEFAULT_RECONCILIATION_STATE.pageSize;
}

function dateValue(value: string | null | undefined): string {
  const parsed = text(value);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(parsed)) return "";
  const date = new Date(`${parsed}T00:00:00Z`);
  return Number.isNaN(date.getTime()) || date.toISOString().slice(0, 10) !== parsed ? "" : parsed;
}

export function parseReconciliationUrlState(params: URLSearchParams): ReconciliationUrlState {
  const sortOrder = text(params.get("sort_order"));
  return {
    ...DEFAULT_RECONCILIATION_STATE,
    view: oneOf(text(params.get("view")), RECONCILIATION_VIEWS, DEFAULT_RECONCILIATION_STATE.view),
    range: oneOf(text(params.get("range")), RECONCILIATION_RANGES, DEFAULT_RECONCILIATION_STATE.range),
    startDate: dateValue(params.get("start_date")),
    endDate: dateValue(params.get("end_date")),
    status: oneOf(text(params.get("status")), RECONCILIATION_STATUSES, ""),
    category: oneOf(text(params.get("category")), RECONCILIATION_CATEGORIES, ""),
    entityType: text(params.get("entity_type")),
    entityId: text(params.get("entity_id")),
    evidenceStatus: oneOf(text(params.get("evidence_status")), RECONCILIATION_EVIDENCE_STATUSES, ""),
    priority: oneOf(text(params.get("priority")), RECONCILIATION_PRIORITIES, ""),
    minAmount: text(params.get("min_amount")),
    maxAmount: text(params.get("max_amount")),
    search: text(params.get("search")),
    page: pageValue(params.get("page"), DEFAULT_RECONCILIATION_STATE.page),
    pageSize: pageSizeValue(params.get("page_size")),
    sortBy: oneOf(text(params.get("sort_by")), RECONCILIATION_SORT_FIELDS, DEFAULT_RECONCILIATION_STATE.sortBy),
    sortOrder: sortOrder === "asc" || sortOrder === "desc" ? sortOrder : DEFAULT_RECONCILIATION_STATE.sortOrder,
    resultId: text(params.get("result")),
  };
}

export function reconciliationSearchParams(state: ReconciliationUrlState): URLSearchParams {
  const params = new URLSearchParams();
  const values: Record<string, string | number> = {
    view: state.view,
    range: state.range,
    start_date: state.startDate,
    end_date: state.endDate,
    status: state.status,
    category: state.category,
    entity_type: state.entityType,
    entity_id: state.entityId,
    evidence_status: state.evidenceStatus,
    priority: state.priority,
    min_amount: state.minAmount,
    max_amount: state.maxAmount,
    search: state.search,
    page: state.page,
    page_size: state.pageSize,
    sort_by: state.sortBy,
    sort_order: state.sortOrder,
    result: state.resultId,
  };
  for (const [key, value] of Object.entries(values)) {
    if (value !== "" && value !== "all") params.set(key, String(value));
  }
  if (!params.has("view")) params.set("view", state.view);
  if (!params.has("range")) params.set("range", state.range);
  if (!params.has("page")) params.set("page", String(state.page));
  if (!params.has("page_size")) params.set("page_size", String(state.pageSize));
  return params;
}

export function parseRupeesToPaise(value: string, options: { allowNegative?: boolean } = {}): bigint | null {
  const parsed = text(value);
  if (!parsed) return null;
  if (!/^[+-]?\d+(?:\.\d{1,2})?$/.test(parsed)) return null;
  const negative = parsed.startsWith("-");
  if (negative && options.allowNegative !== true) return null;
  const unsigned = parsed.replace(/^[+-]/, "");
  const [rupees, fraction = ""] = unsigned.split(".");
  const paise = fraction.padEnd(2, "0");
  const total = BigInt(rupees) * 100n + BigInt(paise || "0");
  return negative ? -total : total;
}

export function parseAmountFilterToPaise(value: string): number | null {
  const paise = parseRupeesToPaise(value);
  if (paise === null || paise > BigInt(Number.MAX_SAFE_INTEGER)) return null;
  return Number(paise);
}

export function formatPaiseAsRupeesInput(value: number | bigint | null | undefined): string {
  if (value === null || value === undefined) return "";
  const amount = typeof value === "bigint" ? value : BigInt(Math.trunc(value));
  const negative = amount < 0n;
  const absolute = negative ? -amount : amount;
  const rupees = absolute / 100n;
  const paise = absolute % 100n;
  return `${negative ? "-" : ""}${rupees.toString()}${paise === 0n ? "" : `.${paise.toString().padStart(2, "0")}`}`;
}

export function reconciliationParamsFromState(state: ReconciliationUrlState): ReconciliationQueryParams {
  const custom = state.range === "custom";
  return {
    range: state.range,
    startDate: custom ? state.startDate : undefined,
    endDate: custom ? state.endDate : undefined,
    status: state.status || undefined,
    category: state.category || undefined,
    entityType: state.entityType || undefined,
    entityId: state.entityId || undefined,
    evidenceStatus: state.evidenceStatus || undefined,
    priority: state.priority || undefined,
    search: state.search || undefined,
    minAmountPaise: parseAmountFilterToPaise(state.minAmount) ?? undefined,
    maxAmountPaise: parseAmountFilterToPaise(state.maxAmount) ?? undefined,
    page: state.page,
    pageSize: state.pageSize,
    sortBy: state.sortBy,
    sortOrder: state.sortOrder,
  };
}

export function reconciliationRunRequestFromState(state: ReconciliationUrlState, triggerType: "manual" | "entity" | "period" | "incremental" | "scheduled" | "event" = "manual") {
  const custom = state.range === "custom";
  return {
    trigger_type: triggerType,
    range_key: custom ? null : state.range,
    start_date: custom ? state.startDate || null : null,
    end_date: custom ? state.endDate || null : null,
    entity_type: state.entityId ? state.entityType || null : null,
    entity_id: state.entityId || null,
  };
}
