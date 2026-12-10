import type {
  TransactionDateBasis,
  TransactionDiscrepancyValue,
  TransactionExplorerParams,
  TransactionGranularity,
  TransactionRangeKey,
  TransactionSortBy,
  TransactionSortOrder,
} from "@/lib/api/client";

export type TransactionUrlState = {
  range: TransactionRangeKey;
  startDate: string;
  endDate: string;
  dateBasis: TransactionDateBasis;
  search: string;
  paymentId: string;
  orderId: string;
  customerReference: string;
  invoiceReference: string;
  settlementReference: string;
  paymentMethod: string;
  status: string;
  refundStatus: string;
  settlementStatus: string;
  minAmount: string;
  maxAmount: string;
  failureCategory: string;
  discrepancy: TransactionDiscrepancyValue;
  page: number;
  pageSize: number;
  sortBy: TransactionSortBy;
  sortOrder: TransactionSortOrder;
  granularity: TransactionGranularity;
};

export const TRANSACTION_DEFAULT_RANGE: TransactionRangeKey = "30d";
export const TRANSACTION_DEFAULT_DATE_BASIS: TransactionDateBasis = "created_at";
export const TRANSACTION_DEFAULT_PAGE = 1;
export const TRANSACTION_DEFAULT_PAGE_SIZE = 25;
export const TRANSACTION_DEFAULT_SORT_BY: TransactionSortBy = "created_at";
export const TRANSACTION_DEFAULT_SORT_ORDER: TransactionSortOrder = "desc";
export const TRANSACTION_DEFAULT_GRANULARITY: TransactionGranularity = "day";
export const TRANSACTION_PAGE_SIZES = [10, 25, 50, 100] as const;

export const TRANSACTION_DATE_RANGE_OPTIONS: { value: TransactionRangeKey; label: string }[] = [
  { value: "today", label: "Today" },
  { value: "yesterday", label: "Yesterday" },
  { value: "7d", label: "Last 7 days" },
  { value: "30d", label: "Last 30 days" },
  { value: "90d", label: "Last 90 days" },
  { value: "365d", label: "Last 365 days" },
  { value: "12m", label: "Last 12 months" },
  { value: "this_month", label: "This month" },
  { value: "last_month", label: "Last month" },
  { value: "custom", label: "Custom range" },
];

export const TRANSACTION_DATE_BASIS_OPTIONS: { value: TransactionDateBasis; label: string }[] = [
  { value: "created_at", label: "Created date" },
  { value: "captured_at", label: "Captured date" },
  { value: "updated_at", label: "Last updated" },
];

export const TRANSACTION_GRANULARITY_OPTIONS: { value: TransactionGranularity; label: string }[] = [
  { value: "hour", label: "Hour" },
  { value: "day", label: "Day" },
  { value: "week", label: "Week" },
  { value: "month", label: "Month" },
];

export const TRANSACTION_STATUS_OPTIONS: { value: string; label: string }[] = [
  { value: "all", label: "All statuses" },
  { value: "Created", label: "Created" },
  { value: "Authorized", label: "Authorized" },
  { value: "Captured", label: "Captured" },
  { value: "Failed", label: "Failed" },
  { value: "Partially Refunded", label: "Partially refunded" },
  { value: "Refunded", label: "Refunded" },
];

export const TRANSACTION_PAYMENT_METHOD_OPTIONS: { value: string; label: string }[] = [
  { value: "all", label: "All methods" },
  { value: "UPI", label: "UPI" },
  { value: "Credit Card", label: "Credit card" },
  { value: "Debit Card", label: "Debit card" },
  { value: "Net Banking", label: "Net banking" },
  { value: "Wallet", label: "Wallet" },
];

export const TRANSACTION_REFUND_STATUS_OPTIONS: { value: string; label: string }[] = [
  { value: "all", label: "Any refund status" },
  { value: "none", label: "No refund" },
  { value: "pending", label: "Pending" },
  { value: "processed", label: "Processed" },
  { value: "failed", label: "Failed" },
];

export const TRANSACTION_SETTLEMENT_STATUS_OPTIONS: { value: string; label: string }[] = [
  { value: "all", label: "Any settlement status" },
  { value: "unsettled", label: "Unsettled" },
  { value: "allocated", label: "Allocated" },
  { value: "pending", label: "Pending" },
  { value: "processing", label: "Processing" },
  { value: "completed", label: "Completed" },
  { value: "failed", label: "Failed" },
];

export const TRANSACTION_DISCREPANCY_OPTIONS: { value: TransactionDiscrepancyValue; label: string }[] = [
  { value: "all", label: "Any discrepancy" },
  { value: "associated", label: "Discrepancy associated" },
  { value: "none", label: "No discrepancy" },
];

const RANGE_VALUES = new Set<string>(TRANSACTION_DATE_RANGE_OPTIONS.map((option) => option.value));
const DATE_BASIS_VALUES = new Set<string>(TRANSACTION_DATE_BASIS_OPTIONS.map((option) => option.value));
const GRANULARITY_VALUES = new Set<string>(TRANSACTION_GRANULARITY_OPTIONS.map((option) => option.value));
const DISCREPANCY_VALUES = new Set<string>(TRANSACTION_DISCREPANCY_OPTIONS.map((option) => option.value));
const SORT_BY_VALUES = new Set<string>([
  "created_at",
  "captured_at",
  "updated_at",
  "amount_paise",
  "net_paise",
  "payment_id",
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

function shortText(value: string | null, max = 120): string {
  return (value ?? "").slice(0, max);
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

export function parseTransactionUrlState(params: URLSearchParams): TransactionUrlState {
  return {
    range: pick(params.get("range"), RANGE_VALUES, TRANSACTION_DEFAULT_RANGE),
    startDate: parseDate(params.get("start_date")),
    endDate: parseDate(params.get("end_date")),
    dateBasis: pick(params.get("date_basis"), DATE_BASIS_VALUES, TRANSACTION_DEFAULT_DATE_BASIS),
    search: shortText(params.get("search")),
    paymentId: shortText(params.get("payment_id"), 160),
    orderId: shortText(params.get("order_id"), 160),
    customerReference: shortText(params.get("customer_reference"), 160),
    invoiceReference: shortText(params.get("invoice_reference"), 160),
    settlementReference: shortText(params.get("settlement_reference"), 160),
    paymentMethod: params.get("payment_method") ? shortText(params.get("payment_method"), 80) : "all",
    status: params.get("status") ? shortText(params.get("status"), 80) : "all",
    refundStatus: params.get("refund_status") ? shortText(params.get("refund_status"), 80) : "all",
    settlementStatus: params.get("settlement_status") ? shortText(params.get("settlement_status"), 80) : "all",
    minAmount: shortText(params.get("min_amount"), 24),
    maxAmount: shortText(params.get("max_amount"), 24),
    failureCategory: shortText(params.get("failure_category"), 80),
    discrepancy: pick(params.get("discrepancy"), DISCREPANCY_VALUES, "all"),
    page: parsePositiveInt(params.get("page"), TRANSACTION_DEFAULT_PAGE, 10_000),
    pageSize: parsePositiveInt(params.get("page_size"), TRANSACTION_DEFAULT_PAGE_SIZE, 200),
    sortBy: pick(params.get("sort_by"), SORT_BY_VALUES, TRANSACTION_DEFAULT_SORT_BY),
    sortOrder: params.get("sort_order") === "asc" ? "asc" : "desc",
    granularity: pick(params.get("granularity"), GRANULARITY_VALUES, TRANSACTION_DEFAULT_GRANULARITY),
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

export function validateTransactionFilters(state: TransactionUrlState): string | null {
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

export function transactionIstBoundary(date: string, end = false): string {
  const parsed = parseDate(date);
  if (!parsed) return "";
  const [year, month, day] = parsed.split("-").map(Number);
  const utcMidnight = Date.UTC(year, month - 1, day) - IST_OFFSET_MS;
  return new Date(utcMidnight + (end ? DAY_MS : 0)).toISOString();
}

export function transactionIstDate(value: string): string {
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return "";
  return new Date(parsed.getTime() + IST_OFFSET_MS).toISOString().slice(0, 10);
}

export function transactionBucketFilter(
  start: string,
  granularity: TransactionGranularity,
): Pick<TransactionUrlState, "range" | "startDate" | "endDate" | "page"> | null {
  const startDate = transactionIstDate(start);
  if (!startDate) return null;
  const [year, month, day] = startDate.split("-").map(Number);
  const startMs = Date.UTC(year, month - 1, day);
  let endMs: number;
  if (granularity === "month") endMs = Date.UTC(year, month, 1);
  else if (granularity === "week") endMs = startMs + 7 * DAY_MS;
  else endMs = startMs + DAY_MS;
  return {
    range: "custom",
    startDate,
    endDate: new Date(endMs).toISOString().slice(0, 10),
    page: TRANSACTION_DEFAULT_PAGE,
  };
}

function optionalText(value: string): string | undefined {
  const trimmed = value.trim();
  return trimmed && trimmed !== "all" ? trimmed : undefined;
}

export function transactionApiParams(state: TransactionUrlState): TransactionExplorerParams {
  const minAmountPaise = parseRupeesToPaise(state.minAmount) ?? undefined;
  const maxAmountPaise = parseRupeesToPaise(state.maxAmount) ?? undefined;
  return {
    range: state.range,
    ...(state.range === "custom" && state.startDate && state.endDate
      ? {
          startDate: transactionIstBoundary(state.startDate),
          endDate: transactionIstBoundary(state.endDate, true),
        }
      : {}),
    dateBasis: state.dateBasis,
    search: optionalText(state.search),
    paymentId: optionalText(state.paymentId),
    orderId: optionalText(state.orderId),
    customerReference: optionalText(state.customerReference),
    invoiceReference: optionalText(state.invoiceReference),
    settlementReference: optionalText(state.settlementReference),
    paymentMethod: optionalText(state.paymentMethod),
    status: optionalText(state.status),
    refundStatus: optionalText(state.refundStatus),
    settlementStatus: optionalText(state.settlementStatus),
    minAmountPaise,
    maxAmountPaise,
    failureCategory: optionalText(state.failureCategory),
    discrepancy: state.discrepancy === "all" ? undefined : state.discrepancy,
    page: state.page,
    pageSize: state.pageSize,
    sortBy: state.sortBy,
    sortOrder: state.sortOrder,
    granularity: state.granularity,
  };
}

export function transactionSearchParams(state: TransactionUrlState): URLSearchParams {
  const params = new URLSearchParams();
  const values: Record<string, string> = {
    range: state.range,
    start_date: state.range === "custom" ? state.startDate : "",
    end_date: state.range === "custom" ? state.endDate : "",
    date_basis: state.dateBasis,
    search: state.search.trim(),
    payment_id: state.paymentId.trim(),
    order_id: state.orderId.trim(),
    customer_reference: state.customerReference.trim(),
    invoice_reference: state.invoiceReference.trim(),
    settlement_reference: state.settlementReference.trim(),
    payment_method: state.paymentMethod === "all" ? "" : state.paymentMethod,
    status: state.status === "all" ? "" : state.status,
    refund_status: state.refundStatus === "all" ? "" : state.refundStatus,
    settlement_status: state.settlementStatus === "all" ? "" : state.settlementStatus,
    min_amount: state.minAmount,
    max_amount: state.maxAmount,
    failure_category: state.failureCategory,
    discrepancy: state.discrepancy,
    page: String(state.page),
    page_size: String(state.pageSize),
    sort_by: state.sortBy,
    sort_order: state.sortOrder,
    granularity: state.granularity,
  };
  const defaults: Record<string, string> = {
    range: TRANSACTION_DEFAULT_RANGE,
    date_basis: TRANSACTION_DEFAULT_DATE_BASIS,
    discrepancy: "all",
    page: String(TRANSACTION_DEFAULT_PAGE),
    page_size: String(TRANSACTION_DEFAULT_PAGE_SIZE),
    sort_by: TRANSACTION_DEFAULT_SORT_BY,
    sort_order: TRANSACTION_DEFAULT_SORT_ORDER,
    granularity: TRANSACTION_DEFAULT_GRANULARITY,
  };
  for (const [key, value] of Object.entries(values)) {
    if (value && defaults[key] !== value) params.set(key, value);
  }
  return params;
}

export function transactionToggleFilter(current: string, value: string, allValue = "all"): string {
  return current === value ? allValue : value;
}

export function transactionActiveFilters(state: TransactionUrlState): { key: string; label: string }[] {
  const active: { key: string; label: string }[] = [];
  const labels: Record<string, string> = {
    search: `Search: ${state.search.trim()}`,
    paymentId: `Payment: ${state.paymentId.trim()}`,
    orderId: `Order: ${state.orderId.trim()}`,
    customerReference: `Customer: ${state.customerReference.trim()}`,
    invoiceReference: `Invoice: ${state.invoiceReference.trim()}`,
    settlementReference: `Settlement: ${state.settlementReference.trim()}`,
    paymentMethod: `Method: ${state.paymentMethod}`,
    status: `Status: ${state.status}`,
    refundStatus: `Refund: ${state.refundStatus}`,
    settlementStatus: `Settlement: ${state.settlementStatus}`,
    minAmount: `Min: ₹${state.minAmount}`,
    maxAmount: `Max: ₹${state.maxAmount}`,
    failureCategory: `Failure: ${state.failureCategory}`,
    discrepancy:
      TRANSACTION_DISCREPANCY_OPTIONS.find((option) => option.value === state.discrepancy)?.label ?? state.discrepancy,
  };
  const keys = [
    "search",
    "paymentId",
    "orderId",
    "customerReference",
    "invoiceReference",
    "settlementReference",
    "paymentMethod",
    "status",
    "refundStatus",
    "settlementStatus",
    "minAmount",
    "maxAmount",
    "failureCategory",
    "discrepancy",
  ] as const;
  for (const key of keys) {
    const value = state[key];
    if (value && value !== "all") active.push({ key, label: labels[key] });
  }
  return active;
}

export function transactionDefaultView(state: TransactionUrlState): boolean {
  return (
    state.range === TRANSACTION_DEFAULT_RANGE &&
    state.dateBasis === TRANSACTION_DEFAULT_DATE_BASIS &&
    state.page === TRANSACTION_DEFAULT_PAGE &&
    state.pageSize === TRANSACTION_DEFAULT_PAGE_SIZE &&
    state.search.trim() === "" &&
    state.paymentId.trim() === "" &&
    state.orderId.trim() === "" &&
    state.customerReference.trim() === "" &&
    state.invoiceReference.trim() === "" &&
    state.settlementReference.trim() === "" &&
    state.paymentMethod === "all" &&
    state.status === "all" &&
    state.refundStatus === "all" &&
    state.settlementStatus === "all" &&
    state.minAmount.trim() === "" &&
    state.maxAmount.trim() === "" &&
    state.failureCategory.trim() === "" &&
    state.discrepancy === "all"
  );
}

export function transactionClearState(): TransactionUrlState {
  return parseTransactionUrlState(new URLSearchParams());
}
