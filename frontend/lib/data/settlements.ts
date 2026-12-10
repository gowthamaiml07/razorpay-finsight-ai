import type {
  SettlementDateBasis,
  SettlementDiscrepancyValue,
  SettlementExplorerParams,
  SettlementGranularity,
  SettlementRangeKey,
  SettlementReconciliationValue,
  SettlementScheduledValue,
  SettlementSortBy,
  SettlementSortOrder,
  SettlementStatusValue,
} from "@/lib/api/client";

export type SettlementUrlState = {
  range: SettlementRangeKey;
  startDate: string;
  endDate: string;
  dateBasis: SettlementDateBasis;
  status: SettlementStatusValue;
  search: string;
  minAmount: string;
  maxAmount: string;
  reconciliation: SettlementReconciliationValue;
  discrepancy: SettlementDiscrepancyValue;
  scheduled: SettlementScheduledValue;
  page: number;
  pageSize: number;
  sortBy: SettlementSortBy;
  sortOrder: SettlementSortOrder;
  granularity: SettlementGranularity;
};

export const SETTLEMENT_DEFAULT_RANGE: SettlementRangeKey = "30d";
export const SETTLEMENT_DEFAULT_DATE_BASIS: SettlementDateBasis = "settlement_date";
export const SETTLEMENT_DEFAULT_PAGE = 1;
export const SETTLEMENT_DEFAULT_PAGE_SIZE = 25;
export const SETTLEMENT_DEFAULT_SORT_BY: SettlementSortBy = "settlement_date";
export const SETTLEMENT_DEFAULT_SORT_ORDER: SettlementSortOrder = "desc";
export const SETTLEMENT_DEFAULT_GRANULARITY: SettlementGranularity = "day";
export const SETTLEMENT_PAGE_SIZES = [10, 25, 50, 100] as const;

export const SETTLEMENT_DATE_RANGE_OPTIONS: { value: SettlementRangeKey; label: string }[] = [
  { value: "today", label: "Today" },
  { value: "yesterday", label: "Yesterday" },
  { value: "7d", label: "Last 7 days" },
  { value: "30d", label: "Last 30 days" },
  { value: "90d", label: "Last 90 days" },
  { value: "365d", label: "Last 365 days" },
  { value: "this_month", label: "This month" },
  { value: "last_month", label: "Last month" },
  { value: "custom", label: "Custom range" },
];

export const SETTLEMENT_DATE_BASIS_OPTIONS: { value: SettlementDateBasis; label: string }[] = [
  { value: "settlement_date", label: "Settlement date" },
  { value: "created_at", label: "Created date" },
  { value: "completed_at", label: "Last updated (completion proxy)" },
];

export const SETTLEMENT_GRANULARITY_OPTIONS: { value: SettlementGranularity; label: string }[] = [
  { value: "day", label: "Day" },
  { value: "week", label: "Week" },
  { value: "month", label: "Month" },
];

export const SETTLEMENT_STATUS_OPTIONS: { value: SettlementStatusValue; label: string }[] = [
  { value: "all", label: "All statuses" },
  { value: "pending", label: "Pending" },
  { value: "processing", label: "Processing" },
  { value: "completed", label: "Completed" },
  { value: "failed", label: "Failed" },
];

export const SETTLEMENT_RECONCILIATION_OPTIONS: { value: SettlementReconciliationValue; label: string }[] = [
  { value: "all", label: "All reconciliation states" },
  { value: "not_eligible", label: "Not eligible" },
  { value: "matched", label: "Matched" },
  { value: "payout_shortfall", label: "Payout shortfall" },
  { value: "payout_excess", label: "Payout excess" },
  { value: "insufficient_evidence", label: "Insufficient evidence" },
  { value: "requires_review", label: "Requires review" },
];

export const SETTLEMENT_DISCREPANCY_OPTIONS: { value: SettlementDiscrepancyValue; label: string }[] = [
  { value: "all", label: "Any discrepancy" },
  { value: "none", label: "No discrepancy" },
  { value: "shortfall", label: "Shortfall" },
  { value: "excess", label: "Excess" },
];

export const SETTLEMENT_SCHEDULED_OPTIONS: { value: SettlementScheduledValue; label: string }[] = [
  { value: "all", label: "All schedules" },
  { value: "upcoming", label: "Upcoming" },
  { value: "not_upcoming", label: "Not upcoming" },
];

const RANGE_VALUES = new Set<string>(SETTLEMENT_DATE_RANGE_OPTIONS.map((option) => option.value));
const DATE_BASIS_VALUES = new Set<string>(SETTLEMENT_DATE_BASIS_OPTIONS.map((option) => option.value));
const GRANULARITY_VALUES = new Set<string>(SETTLEMENT_GRANULARITY_OPTIONS.map((option) => option.value));
const STATUS_VALUES = new Set<string>(SETTLEMENT_STATUS_OPTIONS.map((option) => option.value));
const RECONCILIATION_VALUES = new Set<string>(SETTLEMENT_RECONCILIATION_OPTIONS.map((option) => option.value));
const DISCREPANCY_VALUES = new Set<string>(SETTLEMENT_DISCREPANCY_OPTIONS.map((option) => option.value));
const SCHEDULED_VALUES = new Set<string>(SETTLEMENT_SCHEDULED_OPTIONS.map((option) => option.value));
const SORT_BY_VALUES = new Set<string>([
  "settlement_date",
  "created_at",
  "expected_payout_paise",
  "actual_payout_paise",
  "id",
]);
const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
const RUPEE_PATTERN = /^\d{1,12}(?:\.\d{1,2})?$/;
const IST_OFFSET_MS = 5.5 * 60 * 60 * 1000;
const DAY_MS = 24 * 60 * 60 * 1000;

function pick<T extends string>(value: string | null, values: Set<string>, fallback: T): T {
  return value && values.has(value) ? (value as T) : fallback;
}

function parsePositiveInt(value: string | null, fallback: number, max: number): number {
  if (!value || !/^\d+$/.test(value)) return fallback;
  const parsed = Number(value);
  if (!Number.isSafeInteger(parsed) || parsed < 1) return fallback;
  return Math.min(parsed, max);
}

function parseDate(value: string | null): string {
  if (!value || !DATE_PATTERN.test(value)) return "";
  const parsed = new Date(`${value}T00:00:00Z`);
  if (Number.isNaN(parsed.getTime()) || parsed.toISOString().slice(0, 10) !== value) return "";
  return value;
}

export function parseRupeesToPaise(value: string): number | null {
  const trimmed = value.trim();
  if (!RUPEE_PATTERN.test(trimmed)) return null;
  const [rupees, decimal = ""] = trimmed.split(".");
  const paise = BigInt(rupees) * 100n + BigInt((decimal + "00").slice(0, 2));
  if (paise > BigInt(Number.MAX_SAFE_INTEGER)) return null;
  return Number(paise);
}

export function formatPaiseAsRupeeInput(value: number | null): string {
  if (value === null || !Number.isSafeInteger(value) || value < 0) return "";
  const rupees = BigInt(value) / 100n;
  const paise = BigInt(value) % 100n;
  return paise === 0n ? rupees.toString() : `${rupees}.${paise.toString().padStart(2, "0")}`;
}

export function parseSettlementUrlState(params: URLSearchParams): SettlementUrlState {
  return {
    range: pick(params.get("range"), RANGE_VALUES, SETTLEMENT_DEFAULT_RANGE),
    startDate: parseDate(params.get("start_date")),
    endDate: parseDate(params.get("end_date")),
    dateBasis: pick(params.get("date_basis"), DATE_BASIS_VALUES, SETTLEMENT_DEFAULT_DATE_BASIS),
    status: pick(params.get("status"), STATUS_VALUES, "all"),
    search: (params.get("search") ?? "").slice(0, 120),
    minAmount: params.get("min_amount") ?? "",
    maxAmount: params.get("max_amount") ?? "",
    reconciliation: pick(params.get("reconciliation"), RECONCILIATION_VALUES, "all"),
    discrepancy: pick(params.get("discrepancy"), DISCREPANCY_VALUES, "all"),
    scheduled: pick(params.get("scheduled"), SCHEDULED_VALUES, "all"),
    page: parsePositiveInt(params.get("page"), SETTLEMENT_DEFAULT_PAGE, 10_000),
    pageSize: parsePositiveInt(params.get("page_size"), SETTLEMENT_DEFAULT_PAGE_SIZE, 200),
    sortBy: pick(params.get("sort_by"), SORT_BY_VALUES, SETTLEMENT_DEFAULT_SORT_BY),
    sortOrder: params.get("sort_order") === "asc" ? "asc" : "desc",
    granularity: pick(params.get("granularity"), GRANULARITY_VALUES, SETTLEMENT_DEFAULT_GRANULARITY),
  };
}

export function validateCustomRange(start: string, end: string): string | null {
  const startDate = parseDate(start);
  const endDate = parseDate(end);
  if (!startDate || !endDate) return "Select both a valid start and end date.";
  const startMs = Date.parse(`${startDate}T00:00:00Z`);
  const endMs = Date.parse(`${endDate}T00:00:00Z`);
  if (endMs < startMs) return "End date must be on or after start date.";
  if (endMs - startMs > 366 * DAY_MS) return "A custom range may span at most 366 days.";
  return null;
}

export function validateSettlementFilters(state: SettlementUrlState): string | null {
  if (state.range === "custom") {
    const rangeError = validateCustomRange(state.startDate, state.endDate);
    if (rangeError) return rangeError;
  }
  if (state.search.length > 120) return "Search must be 120 characters or fewer.";
  if (state.minAmount && parseRupeesToPaise(state.minAmount) === null) return "Enter a valid minimum amount in rupees.";
  if (state.maxAmount && parseRupeesToPaise(state.maxAmount) === null) return "Enter a valid maximum amount in rupees.";
  const min = parseRupeesToPaise(state.minAmount);
  const max = parseRupeesToPaise(state.maxAmount);
  if (min !== null && max !== null && min > max) return "Minimum amount must be less than or equal to maximum amount.";
  return null;
}

export function settlementIstBoundary(date: string, end = false): string {
  const parsed = parseDate(date);
  if (!parsed) return "";
  const [year, month, day] = parsed.split("-").map(Number);
  const utcMidnight = Date.UTC(year, month - 1, day) - IST_OFFSET_MS;
  return new Date(utcMidnight + (end ? DAY_MS : 0)).toISOString();
}

export function settlementIstDate(value: string): string {
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return "";
  return new Date(parsed.getTime() + IST_OFFSET_MS).toISOString().slice(0, 10);
}

export function settlementBucketFilter(
  start: string,
  granularity: SettlementGranularity,
): Pick<SettlementUrlState, "range" | "startDate" | "endDate" | "page"> | null {
  const startDate = settlementIstDate(start);
  if (!startDate) return null;
  const [year, month, day] = startDate.split("-").map(Number);
  const startMs = Date.UTC(year, month - 1, day);
  let endMs: number;
  if (granularity === "week") endMs = startMs + 7 * DAY_MS;
  else if (granularity === "month") endMs = Date.UTC(year, month, 1);
  else endMs = startMs + DAY_MS;
  return {
    range: "custom",
    startDate,
    endDate: new Date(endMs).toISOString().slice(0, 10),
    page: SETTLEMENT_DEFAULT_PAGE,
  };
}

export function settlementApiParams(state: SettlementUrlState): SettlementExplorerParams {
  const minAmountPaise = parseRupeesToPaise(state.minAmount) ?? undefined;
  const maxAmountPaise = parseRupeesToPaise(state.maxAmount) ?? undefined;
  return {
    range: state.range,
    ...(state.range === "custom" && state.startDate && state.endDate
      ? {
          startDate: settlementIstBoundary(state.startDate),
          endDate: settlementIstBoundary(state.endDate, true),
        }
      : {}),
    dateBasis: state.dateBasis,
    status: state.status,
    search: state.search.trim() || undefined,
    minAmountPaise,
    maxAmountPaise,
    reconciliationStatus: state.reconciliation,
    discrepancy: state.discrepancy,
    scheduledStatus: state.scheduled,
    page: state.page,
    pageSize: state.pageSize,
    sortBy: state.sortBy,
    sortOrder: state.sortOrder,
    granularity: state.granularity,
  };
}

export function settlementSearchParams(state: SettlementUrlState): URLSearchParams {
  const params = new URLSearchParams();
  const values: Record<string, string> = {
    range: state.range,
    start_date: state.range === "custom" ? state.startDate : "",
    end_date: state.range === "custom" ? state.endDate : "",
    date_basis: state.dateBasis,
    status: state.status,
    search: state.search.trim(),
    min_amount: state.minAmount,
    max_amount: state.maxAmount,
    reconciliation: state.reconciliation,
    discrepancy: state.discrepancy,
    scheduled: state.scheduled,
    page: String(state.page),
    page_size: String(state.pageSize),
    sort_by: state.sortBy,
    sort_order: state.sortOrder,
    granularity: state.granularity,
  };
  const defaults: Record<string, string> = {
    range: SETTLEMENT_DEFAULT_RANGE,
    date_basis: SETTLEMENT_DEFAULT_DATE_BASIS,
    status: "all",
    reconciliation: "all",
    discrepancy: "all",
    scheduled: "all",
    page: String(SETTLEMENT_DEFAULT_PAGE),
    page_size: String(SETTLEMENT_DEFAULT_PAGE_SIZE),
    sort_by: SETTLEMENT_DEFAULT_SORT_BY,
    sort_order: SETTLEMENT_DEFAULT_SORT_ORDER,
    granularity: SETTLEMENT_DEFAULT_GRANULARITY,
  };
  for (const [key, value] of Object.entries(values)) {
    if (value && defaults[key] !== value) params.set(key, value);
  }
  return params;
}

export function settlementToggleFilter(
  current: string,
  value: string,
  allValue = "all",
): string {
  return current === value ? allValue : value;
}

export function settlementActiveFilters(state: SettlementUrlState): { key: string; label: string }[] {
  const active: { key: string; label: string }[] = [];
  const labels: Record<string, string> = {
    status: SETTLEMENT_STATUS_OPTIONS.find((option) => option.value === state.status)?.label ?? state.status,
    reconciliation:
      SETTLEMENT_RECONCILIATION_OPTIONS.find((option) => option.value === state.reconciliation)?.label ??
      state.reconciliation,
    discrepancy:
      SETTLEMENT_DISCREPANCY_OPTIONS.find((option) => option.value === state.discrepancy)?.label ?? state.discrepancy,
    scheduled: SETTLEMENT_SCHEDULED_OPTIONS.find((option) => option.value === state.scheduled)?.label ?? state.scheduled,
    search: `Search: ${state.search.trim()}`,
    minAmount: `Min: ₹${state.minAmount}`,
    maxAmount: `Max: ₹${state.maxAmount}`,
  };
  for (const key of ["status", "reconciliation", "discrepancy", "scheduled", "search", "minAmount", "maxAmount"]) {
    const value = state[key as keyof SettlementUrlState] as string;
    const isDefault =
      key === "status" || key === "reconciliation" || key === "discrepancy" || key === "scheduled"
        ? value === "all"
        : value.trim() === "";
    if (!isDefault) active.push({ key, label: labels[key] });
  }
  return active;
}
