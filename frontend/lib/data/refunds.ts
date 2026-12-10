import {
  REFUND_DATE_BASIS,
  REFUND_DEDUCTION_STATUSES,
  REFUND_GRANULARITIES,
  REFUND_RANGES,
  REFUND_RATE_BASIS,
  REFUND_SORT_FIELDS,
  REFUND_STATUSES,
  REFUND_TYPES,
  type RefundDateBasis,
  type RefundDeductionStatus,
  type RefundGranularity,
  type RefundIntelligenceParams,
  type RefundRangeKey,
  type RefundRateBasis,
  type RefundSortBy,
  type RefundSortOrder,
  type RefundStatusValue,
  type RefundTypeValue,
} from "@/lib/api/refunds";

export const REFUND_PAGE_SIZES = [10, 25, 50, 100] as const;
export type RefundPageSize = (typeof REFUND_PAGE_SIZES)[number];

export type RefundState = {
  range: RefundRangeKey;
  startDate: string;
  endDate: string;
  dateBasis: RefundDateBasis;
  rateBasis: RefundRateBasis;
  granularity: RefundGranularity;
  search: string;
  status: RefundStatusValue | "all";
  refundType: RefundTypeValue | "all";
  paymentMethod: string;
  reason: string;
  refundId: string;
  refundReference: string;
  paymentId: string;
  orderReference: string;
  customerReference: string;
  invoiceReference: string;
  settlementReference: string;
  minAmountPaise: number | null;
  maxAmountPaise: number | null;
  deductionStatus: RefundDeductionStatus | "all";
  sortBy: RefundSortBy;
  sortOrder: RefundSortOrder;
  page: number;
  pageSize: RefundPageSize;
};

const ALL_STATUSES = ["all", ...REFUND_STATUSES] as const;
const ALL_TYPES = ["all", ...REFUND_TYPES] as const;
const ALL_DEDUCTION_STATUSES = ["all", ...REFUND_DEDUCTION_STATUSES] as const;
const SORT_ORDERS = ["asc", "desc"] as const;

export const DEFAULT_REFUND_STATE: RefundState = {
  range: "30d",
  startDate: "",
  endDate: "",
  dateBasis: "created_at",
  rateBasis: "amount",
  granularity: "day",
  search: "",
  status: "all",
  refundType: "all",
  paymentMethod: "all",
  reason: "",
  refundId: "",
  refundReference: "",
  paymentId: "",
  orderReference: "",
  customerReference: "",
  invoiceReference: "",
  settlementReference: "",
  minAmountPaise: null,
  maxAmountPaise: null,
  deductionStatus: "all",
  sortBy: "initiated_at",
  sortOrder: "desc",
  page: 1,
  pageSize: 25,
};

function readValue(params: URLSearchParams, key: string): string {
  return (params.get(key) ?? "").trim();
}

function readEnum<T extends string>(value: string, values: readonly T[], fallback: T): T {
  return values.includes(value as T) ? (value as T) : fallback;
}

function readPositiveInt(value: string, fallback: number): number {
  if (!/^\d+$/.test(value)) return fallback;
  const parsed = Number(value);
  return Number.isSafeInteger(parsed) && parsed > 0 ? parsed : fallback;
}

function readMoney(value: string): number | null {
  if (!/^\d+$/.test(value)) return null;
  const parsed = Number(value);
  return Number.isSafeInteger(parsed) && parsed >= 0 ? parsed : null;
}

export function isValidCustomRange(startDate: string, endDate: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(startDate) || !/^\d{4}-\d{2}-\d{2}$/.test(endDate)) return false;
  const start = new Date(`${startDate}T00:00:00Z`);
  const end = new Date(`${endDate}T00:00:00Z`);
  if (!Number.isFinite(start.getTime()) || !Number.isFinite(end.getTime())) return false;
  return end.getTime() > start.getTime();
}

export function parseRefundState(params: URLSearchParams): RefundState {
  const range = readEnum(readValue(params, "range"), REFUND_RANGES, DEFAULT_REFUND_STATE.range);
  const startDate = readValue(params, "start_date");
  const endDate = readValue(params, "end_date");
  const minAmountPaise = readMoney(readValue(params, "min_amount_paise"));
  const maxAmountPaise = readMoney(readValue(params, "max_amount_paise"));
  const pageSizeValue = readPositiveInt(readValue(params, "page_size"), DEFAULT_REFUND_STATE.pageSize);
  const pageSize = (REFUND_PAGE_SIZES as readonly number[]).includes(pageSizeValue)
    ? (pageSizeValue as RefundPageSize)
    : DEFAULT_REFUND_STATE.pageSize;
  return {
    range,
    startDate,
    endDate,
    dateBasis: readEnum(readValue(params, "date_basis"), REFUND_DATE_BASIS, DEFAULT_REFUND_STATE.dateBasis),
    rateBasis: readEnum(readValue(params, "rate_basis"), REFUND_RATE_BASIS, DEFAULT_REFUND_STATE.rateBasis),
    granularity: readEnum(readValue(params, "granularity"), REFUND_GRANULARITIES, DEFAULT_REFUND_STATE.granularity),
    search: readValue(params, "search"),
    status: readEnum(readValue(params, "status"), ALL_STATUSES, DEFAULT_REFUND_STATE.status),
    refundType: readEnum(readValue(params, "type"), ALL_TYPES, DEFAULT_REFUND_STATE.refundType),
    paymentMethod: readValue(params, "payment_method") || "all",
    reason: readValue(params, "reason"),
    refundId: readValue(params, "refund_id"),
    refundReference: readValue(params, "refund_reference"),
    paymentId: readValue(params, "payment_id"),
    orderReference: readValue(params, "order_reference"),
    customerReference: readValue(params, "customer_reference"),
    invoiceReference: readValue(params, "invoice_reference"),
    settlementReference: readValue(params, "settlement_reference"),
    minAmountPaise,
    maxAmountPaise,
    deductionStatus: readEnum(
      readValue(params, "deduction_status"),
      ALL_DEDUCTION_STATUSES,
      DEFAULT_REFUND_STATE.deductionStatus,
    ),
    sortBy: readEnum(readValue(params, "sort_by"), REFUND_SORT_FIELDS, DEFAULT_REFUND_STATE.sortBy),
    sortOrder: readEnum(readValue(params, "sort_order"), SORT_ORDERS, DEFAULT_REFUND_STATE.sortOrder),
    page: readPositiveInt(readValue(params, "page"), DEFAULT_REFUND_STATE.page),
    pageSize: Number(pageSize) as RefundPageSize,
  };
}

export function serializeRefundState(state: RefundState): URLSearchParams {
  const params = new URLSearchParams();
  const put = (key: string, value: string | number | null | undefined, fallback: string | number | null) => {
    if (value === null || value === undefined || value === "" || value === fallback) return;
    params.set(key, String(value));
  };
  put("range", state.range, DEFAULT_REFUND_STATE.range);
  put("start_date", state.startDate, "");
  put("end_date", state.endDate, "");
  put("date_basis", state.dateBasis, DEFAULT_REFUND_STATE.dateBasis);
  put("rate_basis", state.rateBasis, DEFAULT_REFUND_STATE.rateBasis);
  put("granularity", state.granularity, DEFAULT_REFUND_STATE.granularity);
  put("search", state.search, "");
  put("status", state.status, "all");
  put("type", state.refundType, "all");
  put("payment_method", state.paymentMethod, "all");
  put("reason", state.reason, "");
  put("refund_id", state.refundId, "");
  put("refund_reference", state.refundReference, "");
  put("payment_id", state.paymentId, "");
  put("order_reference", state.orderReference, "");
  put("customer_reference", state.customerReference, "");
  put("invoice_reference", state.invoiceReference, "");
  put("settlement_reference", state.settlementReference, "");
  put("min_amount_paise", state.minAmountPaise, null);
  put("max_amount_paise", state.maxAmountPaise, null);
  put("deduction_status", state.deductionStatus, "all");
  put("sort_by", state.sortBy, DEFAULT_REFUND_STATE.sortBy);
  put("sort_order", state.sortOrder, DEFAULT_REFUND_STATE.sortOrder);
  put("page", state.page, DEFAULT_REFUND_STATE.page);
  put("page_size", state.pageSize, DEFAULT_REFUND_STATE.pageSize);
  return params;
}

export function refundStateToApiParams(state: RefundState): RefundIntelligenceParams {
  return {
    range: state.range,
    startDate: state.range === "custom" ? state.startDate : undefined,
    endDate: state.range === "custom" ? state.endDate : undefined,
    dateBasis: state.dateBasis,
    rateBasis: state.rateBasis,
    granularity: state.granularity,
    search: state.search || undefined,
    refundStatus: state.status === "all" ? undefined : state.status,
    refundType: state.refundType === "all" ? undefined : state.refundType,
    paymentMethod: state.paymentMethod === "all" ? undefined : state.paymentMethod,
    reason: state.reason || undefined,
    refundId: state.refundId || undefined,
    refundReference: state.refundReference || undefined,
    paymentId: state.paymentId || undefined,
    orderReference: state.orderReference || undefined,
    customerReference: state.customerReference || undefined,
    invoiceReference: state.invoiceReference || undefined,
    settlementReference: state.settlementReference || undefined,
    minAmountPaise: state.minAmountPaise ?? undefined,
    maxAmountPaise: state.maxAmountPaise ?? undefined,
    deductionStatus: state.deductionStatus === "all" ? undefined : state.deductionStatus,
    sortBy: state.sortBy,
    sortOrder: state.sortOrder,
    page: state.page,
    pageSize: state.pageSize,
  };
}

export function isRefundStateFiltered(state: RefundState): boolean {
  const defaults = serializeRefundState(DEFAULT_REFUND_STATE).toString();
  return serializeRefundState(state).toString() !== defaults;
}

export function validateRefundState(state: RefundState): string | null {
  if (state.range === "custom" && !isValidCustomRange(state.startDate, state.endDate)) {
    return "Custom range requires a valid start date before the end date.";
  }
  if (state.minAmountPaise !== null && state.maxAmountPaise !== null && state.minAmountPaise > state.maxAmountPaise) {
    return "Minimum amount cannot exceed maximum amount.";
  }
  return null;
}
