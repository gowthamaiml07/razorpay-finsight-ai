import {
  TAX_COMPLIANCE_RECONCILIATION_STATUSES,
  TAX_COMPLIANCE_VIEWS,
  TAX_DATA_QUALITY_STATUSES,
  TAX_DATE_BASIS,
  TAX_GRANULARITIES,
  TAX_QUARTERS,
  TAX_RANGES,
  TAX_REFERENCE_TYPES,
  TAX_REVIEW_STATUSES,
  TAX_SORT_FIELDS,
  TAX_SORT_ORDERS,
  type TaxComplianceParams,
  type TaxComplianceReconciliationStatus,
  type TaxComplianceView,
  type TaxDataQualityStatus,
  type TaxDateBasis,
  type TaxGranularity,
  type TaxIntelligenceParams,
  type TaxQuarter,
  type TaxRangeKey,
  type TaxReferenceType,
  type TaxReviewStatus,
  type TaxSortBy,
  type TaxSortOrder,
} from "@/lib/api/tax";

export const TAX_PAGE_SIZES = [10, 25, 50, 100] as const;
export type TaxPageSize = (typeof TAX_PAGE_SIZES)[number];

export type TaxUrlState = {
  view: TaxComplianceView;
  period: string;
  range: TaxRangeKey;
  startDate: string;
  endDate: string;
  dateBasis: TaxDateBasis;
  granularity: TaxGranularity;
  financialYear: string;
  quarter: TaxQuarter | "";
  referenceType: TaxReferenceType | "all";
  search: string;
  referenceId: string;
  paymentMethod: string;
  invoiceStatus: string;
  settlementId: string;
  refundId: string;
  reconciliationStatus: TaxComplianceReconciliationStatus | "";
  dataQualityStatus: TaxDataQualityStatus | "";
  reviewStatus: TaxReviewStatus | "";
  minAmountPaise: number | null;
  maxAmountPaise: number | null;
  sortBy: TaxSortBy;
  sortOrder: TaxSortOrder;
  page: number;
  pageSize: TaxPageSize;
};

const ALL_REFERENCE_TYPES = ["all", ...TAX_REFERENCE_TYPES] as const;
const ALL_QUARTERS = ["", ...TAX_QUARTERS] as const;
const ALL_RECONCILIATION_STATUSES = ["", ...TAX_COMPLIANCE_RECONCILIATION_STATUSES] as const;
const ALL_DATA_QUALITY_STATUSES = ["", ...TAX_DATA_QUALITY_STATUSES] as const;
const ALL_REVIEW_STATUSES = ["", ...TAX_REVIEW_STATUSES] as const;

export const DEFAULT_TAX_STATE: TaxUrlState = {
  view: "overview",
  period: "",
  range: "30d",
  startDate: "",
  endDate: "",
  dateBasis: "created_at",
  granularity: "month",
  financialYear: "",
  quarter: "",
  referenceType: "all",
  search: "",
  referenceId: "",
  paymentMethod: "",
  invoiceStatus: "",
  settlementId: "",
  refundId: "",
  reconciliationStatus: "",
  dataQualityStatus: "",
  reviewStatus: "",
  minAmountPaise: null,
  maxAmountPaise: null,
  sortBy: "created_at",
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

export function isValidTaxPeriod(value: string): boolean {
  return /^\d{4}-(0[1-9]|1[0-2])$/.test(value);
}

export function isValidTaxCustomRange(startDate: string, endDate: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(startDate) || !/^\d{4}-\d{2}-\d{2}$/.test(endDate)) return false;
  const start = new Date(`${startDate}T00:00:00Z`);
  const end = new Date(`${endDate}T00:00:00Z`);
  if (!Number.isFinite(start.getTime()) || !Number.isFinite(end.getTime())) return false;
  return end.getTime() > start.getTime();
}

export function parseTaxUrlState(params: URLSearchParams): TaxUrlState {
  const pageSizeValue = readPositiveInt(readValue(params, "page_size"), DEFAULT_TAX_STATE.pageSize);
  const pageSize = (TAX_PAGE_SIZES as readonly number[]).includes(pageSizeValue)
    ? (pageSizeValue as TaxPageSize)
    : DEFAULT_TAX_STATE.pageSize;
  const financialYearValue = readValue(params, "financial_year");
  return {
    view: readEnum(readValue(params, "view"), TAX_COMPLIANCE_VIEWS, DEFAULT_TAX_STATE.view),
    period: readValue(params, "period"),
    range: readEnum(readValue(params, "range"), TAX_RANGES, DEFAULT_TAX_STATE.range),
    startDate: readValue(params, "start_date"),
    endDate: readValue(params, "end_date"),
    dateBasis: readEnum(readValue(params, "date_basis"), TAX_DATE_BASIS, DEFAULT_TAX_STATE.dateBasis),
    granularity: readEnum(readValue(params, "granularity"), TAX_GRANULARITIES, DEFAULT_TAX_STATE.granularity),
    financialYear: /^\d{4}-\d{2}$/.test(financialYearValue) ? financialYearValue : "",
    quarter: readEnum(readValue(params, "quarter"), ALL_QUARTERS, ""),
    referenceType: readEnum(readValue(params, "reference_type"), ALL_REFERENCE_TYPES, DEFAULT_TAX_STATE.referenceType),
    search: readValue(params, "search"),
    referenceId: readValue(params, "reference_id"),
    paymentMethod: readValue(params, "payment_method"),
    invoiceStatus: readValue(params, "invoice_status"),
    settlementId: readValue(params, "settlement_id"),
    refundId: readValue(params, "refund_id"),
    reconciliationStatus: readEnum(
      readValue(params, "reconciliation_status"),
      ALL_RECONCILIATION_STATUSES,
      "",
    ),
    dataQualityStatus: readEnum(readValue(params, "data_quality_status"), ALL_DATA_QUALITY_STATUSES, ""),
    reviewStatus: readEnum(readValue(params, "review_status"), ALL_REVIEW_STATUSES, ""),
    minAmountPaise: readMoney(readValue(params, "min_amount_paise")),
    maxAmountPaise: readMoney(readValue(params, "max_amount_paise")),
    sortBy: readEnum(readValue(params, "sort_by"), TAX_SORT_FIELDS, DEFAULT_TAX_STATE.sortBy),
    sortOrder: readEnum(readValue(params, "sort_order"), TAX_SORT_ORDERS, DEFAULT_TAX_STATE.sortOrder),
    page: readPositiveInt(readValue(params, "page"), DEFAULT_TAX_STATE.page),
    pageSize,
  };
}

export function serializeTaxState(state: TaxUrlState): URLSearchParams {
  const params = new URLSearchParams();
  const put = (key: string, value: string | number | null | undefined, fallback: string | number | null) => {
    if (value === null || value === undefined || value === "" || value === fallback) return;
    params.set(key, String(value));
  };
  put("view", state.view, DEFAULT_TAX_STATE.view);
  put("period", state.period, DEFAULT_TAX_STATE.period);
  put("range", state.range, DEFAULT_TAX_STATE.range);
  put("start_date", state.startDate, "");
  put("end_date", state.endDate, "");
  put("date_basis", state.dateBasis, DEFAULT_TAX_STATE.dateBasis);
  put("granularity", state.granularity, DEFAULT_TAX_STATE.granularity);
  put("financial_year", state.financialYear, "");
  put("quarter", state.quarter, "");
  put("reference_type", state.referenceType, "all");
  put("search", state.search, "");
  put("reference_id", state.referenceId, "");
  put("payment_method", state.paymentMethod, "");
  put("invoice_status", state.invoiceStatus, "");
  put("settlement_id", state.settlementId, "");
  put("refund_id", state.refundId, "");
  put("reconciliation_status", state.reconciliationStatus, "");
  put("data_quality_status", state.dataQualityStatus, "");
  put("review_status", state.reviewStatus, "");
  put("min_amount_paise", state.minAmountPaise, null);
  put("max_amount_paise", state.maxAmountPaise, null);
  put("sort_by", state.sortBy, DEFAULT_TAX_STATE.sortBy);
  put("sort_order", state.sortOrder, DEFAULT_TAX_STATE.sortOrder);
  put("page", state.page, DEFAULT_TAX_STATE.page);
  put("page_size", state.pageSize, DEFAULT_TAX_STATE.pageSize);
  return params;
}

export function taxSearchParams(state: TaxUrlState): URLSearchParams {
  return serializeTaxState(state);
}

export function taxApiParams(state: TaxUrlState): TaxIntelligenceParams {
  const period = state.period.trim();
  const hasPeriod = isValidTaxPeriod(period);
  return {
    period: hasPeriod ? period : undefined,
    range: hasPeriod ? undefined : state.range,
    startDate: hasPeriod ? undefined : state.range === "custom" ? state.startDate : undefined,
    endDate: hasPeriod ? undefined : state.range === "custom" ? state.endDate : undefined,
    dateBasis: state.dateBasis,
    granularity: state.granularity,
    referenceType: state.referenceType === "all" ? undefined : state.referenceType,
    search: state.search || undefined,
    referenceId: state.referenceId || undefined,
    minAmountPaise: state.minAmountPaise ?? undefined,
    maxAmountPaise: state.maxAmountPaise ?? undefined,
    sortBy: state.sortBy,
    sortOrder: state.sortOrder,
    page: state.page,
    pageSize: state.pageSize,
  };
}

export function taxStateToApiParams(state: TaxUrlState): TaxIntelligenceParams {
  return taxApiParams(state);
}

export function taxComplianceApiParams(state: TaxUrlState): TaxComplianceParams {
  const period = state.period.trim();
  const fiscalMode = Boolean(state.financialYear || state.quarter);
  const hasPeriod = !fiscalMode && isValidTaxPeriod(period);
  const customRange = state.range === "custom" && Boolean(state.startDate && state.endDate);
  return {
    period: hasPeriod ? period : undefined,
    range: fiscalMode || hasPeriod ? undefined : state.range,
    startDate: !fiscalMode && !hasPeriod && customRange ? state.startDate : undefined,
    endDate: !fiscalMode && !hasPeriod && customRange ? state.endDate : undefined,
    dateBasis: state.dateBasis,
    granularity: state.granularity,
    financialYear: fiscalMode ? state.financialYear || undefined : undefined,
    quarter: fiscalMode ? state.quarter || undefined : undefined,
    referenceType: state.referenceType === "all" ? undefined : state.referenceType,
    search: state.search || undefined,
    referenceId: state.referenceId || undefined,
    paymentMethod: state.paymentMethod || undefined,
    invoiceStatus: state.invoiceStatus || undefined,
    settlementId: state.settlementId || undefined,
    refundId: state.refundId || undefined,
    reconciliationStatus: state.reconciliationStatus || undefined,
    dataQualityStatus: state.dataQualityStatus || undefined,
    minAmountPaise: state.minAmountPaise ?? undefined,
    maxAmountPaise: state.maxAmountPaise ?? undefined,
    sortBy: state.sortBy,
    sortOrder: state.sortOrder,
    page: state.page,
    pageSize: state.pageSize,
  };
}

export function taxComplianceParamsWithDefaultFiscal(params: TaxComplianceParams, financialYear: string): TaxComplianceParams {
  if (params.financialYear || !financialYear) return params;
  return {
    ...params,
    financialYear,
    period: undefined,
    range: undefined,
    startDate: undefined,
    endDate: undefined,
  };
}

export function validateTaxFilters(state: TaxUrlState): string | null {
  const period = state.period.trim();
  if (period && !isValidTaxPeriod(period)) return "Tax period must use YYYY-MM format.";
  if (state.financialYear && !/^\d{4}-\d{2}$/.test(state.financialYear)) {
    return "Financial year must use YYYY-YY format.";
  }
  if (state.quarter && !state.financialYear) return "Select a financial year before selecting a quarter.";
  const rangeIsActive =
    state.range !== DEFAULT_TAX_STATE.range || Boolean(state.startDate) || Boolean(state.endDate);
  if (state.financialYear && (period || rangeIsActive)) {
    return "Financial year cannot be combined with period or custom range filters.";
  }
  if (state.range === "custom" && !isValidTaxCustomRange(state.startDate, state.endDate)) {
    return "Custom range requires a valid start date before the end date.";
  }
  if (state.minAmountPaise !== null && state.maxAmountPaise !== null && state.minAmountPaise > state.maxAmountPaise) {
    return "Minimum amount cannot exceed maximum amount.";
  }
  return null;
}

export function resolveDefaultFinancialYear(payload: unknown): string {
  if (!payload || typeof payload !== "object") return "";
  const record = payload as { metrics?: unknown; items?: unknown };
  const metrics = record.metrics && typeof record.metrics === "object" ? record.metrics as Record<string, unknown> : {};
  const fromMetrics = metrics.current_financial_year;
  if (typeof fromMetrics === "string" && /^\d{4}-\d{2}$/.test(fromMetrics)) return fromMetrics;
  if (Array.isArray(record.items)) {
    const first = record.items[0];
    if (first && typeof first === "object") {
      const key = (first as { key?: unknown }).key;
      if (typeof key === "string" && /^\d{4}-\d{2}$/.test(key)) return key;
    }
  }
  return "";
}

export function taxDefaultView(): TaxUrlState {
  return { ...DEFAULT_TAX_STATE };
}

export const TAX_DEFAULT_VIEW = DEFAULT_TAX_STATE;

export function taxBucketFilter(
  start: string,
  granularity: TaxGranularity,
  state?: TaxUrlState,
): Partial<TaxUrlState> {
  const startDate = start.slice(0, 10);
  const endDate = new Date(`${startDate}T00:00:00Z`);
  if (granularity === "day") endDate.setUTCDate(endDate.getUTCDate() + 1);
  else if (granularity === "week") endDate.setUTCDate(endDate.getUTCDate() + 7);
  else endDate.setUTCMonth(endDate.getUTCMonth() + 1);
  return {
    period: "",
    range: "custom",
    financialYear: "",
    quarter: "",
    startDate,
    endDate: endDate.toISOString().slice(0, 10),
    dateBasis: state?.dateBasis && state.dateBasis !== "tax_period" ? state.dateBasis : "created_at",
    page: 1,
  };
}

export function activeTaxFilters(state: TaxUrlState): string[] {
  return Array.from(serializeTaxState(state).keys());
}

export function activeTaxFilterCount(state: TaxUrlState): number {
  return activeTaxFilters(state).length;
}

export function hasActiveTaxFilters(state: TaxUrlState): boolean {
  return activeTaxFilterCount(state) > 0;
}

export function isTaxStateFiltered(state: TaxUrlState): boolean {
  return serializeTaxState(state).toString() !== serializeTaxState(DEFAULT_TAX_STATE).toString();
}
