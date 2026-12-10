import type {
  InvoiceDateBasis,
  InvoiceExplorerParams,
  InvoiceGranularity,
  InvoiceRangeKey,
  InvoiceSortBy,
  InvoiceSortOrder,
} from "@/lib/api/invoices";
import { INVOICE_SORT_FIELDS } from "@/lib/api/invoices";
import { parseRupeesInputToPaise } from "@/lib/invoice-math";
import { validateCustomRange } from "@/lib/data/transactions";

export type InvoiceUrlState = {
  range: InvoiceRangeKey;
  startDate: string;
  endDate: string;
  dateBasis: InvoiceDateBasis;
  granularity: InvoiceGranularity;
  search: string;
  customerReference: string;
  invoiceNumber: string;
  status: string;
  minAmount: string;
  maxAmount: string;
  page: number;
  pageSize: number;
  sortBy: InvoiceSortBy;
  sortOrder: InvoiceSortOrder;
};

export const INVOICE_DEFAULT_RANGE: InvoiceRangeKey = "30d";
export const INVOICE_DEFAULT_DATE_BASIS: InvoiceDateBasis = "issued_at";
export const INVOICE_DEFAULT_GRANULARITY: InvoiceGranularity = "day";
export const INVOICE_DEFAULT_PAGE = 1;
export const INVOICE_DEFAULT_PAGE_SIZE = 25;
export const INVOICE_DEFAULT_SORT_BY: InvoiceSortBy = "issued_at";
export const INVOICE_DEFAULT_SORT_ORDER: InvoiceSortOrder = "desc";
export const INVOICE_PAGE_SIZES = [10, 25, 50, 100] as const;

export const INVOICE_DATE_RANGE_OPTIONS: { value: InvoiceRangeKey; label: string }[] = [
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

export const INVOICE_DATE_BASIS_OPTIONS: { value: InvoiceDateBasis; label: string }[] = [
  { value: "issued_at", label: "Issued date" },
  { value: "due_at", label: "Due date" },
  { value: "updated_at", label: "Last updated" },
];

export const INVOICE_GRANULARITY_OPTIONS: { value: InvoiceGranularity; label: string }[] = [
  { value: "hour", label: "Hour" },
  { value: "day", label: "Day" },
  { value: "week", label: "Week" },
  { value: "month", label: "Month" },
];

export const INVOICE_STATUS_OPTIONS: { value: string; label: string }[] = [
  { value: "all", label: "All statuses" },
  { value: "draft", label: "Draft" },
  { value: "issued", label: "Issued" },
  { value: "sent", label: "Sent" },
  { value: "paid", label: "Paid" },
  { value: "overdue", label: "Overdue" },
  { value: "cancelled", label: "Cancelled" },
];

export const INVOICE_SORT_OPTIONS: { value: InvoiceSortBy; label: string }[] = [
  { value: "issued_at", label: "Issued date" },
  { value: "due_at", label: "Due date" },
  { value: "updated_at", label: "Last updated" },
  { value: "paid_at", label: "Paid date" },
  { value: "total_amount_paise", label: "Invoice amount" },
  { value: "outstanding_paise", label: "Outstanding" },
  { value: "invoice_number", label: "Invoice number" },
  { value: "customer_reference", label: "Customer" },
  { value: "id", label: "ID" },
];

const RANGE_VALUES = new Set<string>(INVOICE_DATE_RANGE_OPTIONS.map((option) => option.value));
const DATE_BASIS_VALUES = new Set<string>(INVOICE_DATE_BASIS_OPTIONS.map((option) => option.value));
const GRANULARITY_VALUES = new Set<string>(INVOICE_GRANULARITY_OPTIONS.map((option) => option.value));
const SORT_BY_VALUES = new Set<string>(INVOICE_SORT_FIELDS);
const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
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

export function parseInvoiceUrlState(params: URLSearchParams): InvoiceUrlState {
  return {
    range: pick(params.get("range"), RANGE_VALUES, INVOICE_DEFAULT_RANGE),
    startDate: parseDate(params.get("start_date")),
    endDate: parseDate(params.get("end_date")),
    dateBasis: pick(params.get("date_basis"), DATE_BASIS_VALUES, INVOICE_DEFAULT_DATE_BASIS),
    granularity: pick(params.get("granularity"), GRANULARITY_VALUES, INVOICE_DEFAULT_GRANULARITY),
    search: shortText(params.get("search")),
    customerReference: shortText(params.get("customer_reference"), 160),
    invoiceNumber: shortText(params.get("invoice_number"), 80),
    status: params.get("status") ? shortText(params.get("status"), 80) : "all",
    minAmount: shortText(params.get("min_amount"), 24),
    maxAmount: shortText(params.get("max_amount"), 24),
    page: parsePositiveInt(params.get("page"), INVOICE_DEFAULT_PAGE, 10_000),
    pageSize: parsePositiveInt(params.get("page_size"), INVOICE_DEFAULT_PAGE_SIZE, 200),
    sortBy: pick(params.get("sort_by"), SORT_BY_VALUES, INVOICE_DEFAULT_SORT_BY),
    sortOrder: params.get("sort_order") === "asc" ? "asc" : "desc",
  };
}

export function validateInvoiceFilters(state: InvoiceUrlState): string | null {
  if (state.range === "custom") {
    const rangeError = validateCustomRange(state.startDate, state.endDate);
    if (rangeError) return rangeError;
  }
  if (state.search.length > 120) return "Search must be 120 characters or fewer.";
  if (state.customerReference.length > 160) return "Customer reference must be 160 characters or fewer.";
  if (state.invoiceNumber.length > 80) return "Invoice number must be 80 characters or fewer.";
  if (state.minAmount && parseRupeesInputToPaise(state.minAmount) === null) {
    return "Enter a valid minimum amount in rupees.";
  }
  if (state.maxAmount && parseRupeesInputToPaise(state.maxAmount) === null) {
    return "Enter a valid maximum amount in rupees.";
  }
  const min = state.minAmount ? parseRupeesInputToPaise(state.minAmount) : null;
  const max = state.maxAmount ? parseRupeesInputToPaise(state.maxAmount) : null;
  if (min !== null && max !== null && min > max) {
    return "Minimum amount must be less than or equal to maximum amount.";
  }
  return null;
}

function optionalText(value: string): string | undefined {
  const trimmed = value.trim();
  return trimmed && trimmed !== "all" ? trimmed : undefined;
}

export function invoiceApiParams(state: InvoiceUrlState): InvoiceExplorerParams {
  return {
    range: state.range,
    ...(state.range === "custom" && state.startDate && state.endDate
      ? { startDate: state.startDate, endDate: state.endDate }
      : {}),
    dateBasis: state.dateBasis,
    granularity: state.granularity,
    search: optionalText(state.search),
    customerReference: optionalText(state.customerReference),
    invoiceNumber: optionalText(state.invoiceNumber),
    status: state.status === "all" ? undefined : (state.status as InvoiceExplorerParams["status"]),
    minAmountPaise: state.minAmount ? parseRupeesInputToPaise(state.minAmount) ?? undefined : undefined,
    maxAmountPaise: state.maxAmount ? parseRupeesInputToPaise(state.maxAmount) ?? undefined : undefined,
    page: state.page,
    pageSize: state.pageSize,
    sortBy: state.sortBy,
    sortOrder: state.sortOrder,
  };
}

export function invoiceSearchParams(state: InvoiceUrlState): URLSearchParams {
  const params = new URLSearchParams();
  const values: Record<string, string> = {
    range: state.range,
    start_date: state.range === "custom" ? state.startDate : "",
    end_date: state.range === "custom" ? state.endDate : "",
    date_basis: state.dateBasis,
    granularity: state.granularity,
    search: state.search.trim(),
    customer_reference: state.customerReference.trim(),
    invoice_number: state.invoiceNumber.trim(),
    status: state.status === "all" ? "" : state.status,
    min_amount: state.minAmount,
    max_amount: state.maxAmount,
    page: String(state.page),
    page_size: String(state.pageSize),
    sort_by: state.sortBy,
    sort_order: state.sortOrder,
  };
  const defaults: Record<string, string> = {
    range: INVOICE_DEFAULT_RANGE,
    date_basis: INVOICE_DEFAULT_DATE_BASIS,
    granularity: INVOICE_DEFAULT_GRANULARITY,
    page: String(INVOICE_DEFAULT_PAGE),
    page_size: String(INVOICE_DEFAULT_PAGE_SIZE),
    sort_by: INVOICE_DEFAULT_SORT_BY,
    sort_order: INVOICE_DEFAULT_SORT_ORDER,
  };
  for (const [key, value] of Object.entries(values)) {
    if (value && defaults[key] !== value) params.set(key, value);
  }
  return params;
}

export function invoiceActiveFilters(state: InvoiceUrlState): { key: string; label: string }[] {
  const active: { key: string; label: string }[] = [];
  const labels: Record<string, string> = {
    search: `Search: ${state.search.trim()}`,
    customerReference: `Customer: ${state.customerReference.trim()}`,
    invoiceNumber: `Invoice: ${state.invoiceNumber.trim()}`,
    status: `Status: ${state.status}`,
    minAmount: `Min: ₹${state.minAmount}`,
    maxAmount: `Max: ₹${state.maxAmount}`,
  };
  const keys = ["search", "customerReference", "invoiceNumber", "status", "minAmount", "maxAmount"] as const;
  for (const key of keys) {
    const value = state[key];
    if (value && value !== "all") active.push({ key, label: labels[key] });
  }
  return active;
}

export function invoiceDefaultView(state: InvoiceUrlState): boolean {
  return (
    state.range === INVOICE_DEFAULT_RANGE &&
    state.dateBasis === INVOICE_DEFAULT_DATE_BASIS &&
    state.granularity === INVOICE_DEFAULT_GRANULARITY &&
    state.page === INVOICE_DEFAULT_PAGE &&
    state.pageSize === INVOICE_DEFAULT_PAGE_SIZE &&
    state.search.trim() === "" &&
    state.customerReference.trim() === "" &&
    state.invoiceNumber.trim() === "" &&
    state.status === "all" &&
    state.minAmount.trim() === "" &&
    state.maxAmount.trim() === ""
  );
}

export function invoiceClearState(): InvoiceUrlState {
  return parseInvoiceUrlState(new URLSearchParams());
}

export function invoiceIstDate(value: string): string {
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return "";
  return new Date(parsed.getTime() + IST_OFFSET_MS).toISOString().slice(0, 10);
}

export function invoiceBucketFilter(
  start: string,
  granularity: InvoiceGranularity,
): Pick<InvoiceUrlState, "range" | "startDate" | "endDate" | "page"> | null {
  const startDate = invoiceIstDate(start);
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
    page: INVOICE_DEFAULT_PAGE,
  };
}
