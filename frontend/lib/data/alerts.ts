import type { AlertQueryParams, AnomalyQueryParams } from "@/lib/api/alerts";
import { DATE_RANGE_DAYS, type DateRange } from "@/lib/data/merchant";
import { dateRangeParams } from "@/lib/hooks/use-date-range";

export type AlertView = "overview" | "active" | "anomalies" | "rules" | "history";
export type AlertRange = DateRange | "custom";
export type AlertSortKey =
  | "created_at"
  | "last_occurred_at"
  | "severity_level"
  | "status"
  | "category"
  | "detection_method"
  | "observed_value_paise"
  | "occurrence_count"
  | "id";
export type AnomalySortKey = "occurred_at" | "created_at" | "anomaly_score" | "severity" | "id";
export type AlertGranularity = "day" | "week" | "month";

export type AlertUrlState = {
  view: AlertView;
  range: AlertRange;
  startDate: string;
  endDate: string;
  search: string;
  category: string;
  severity: string;
  status: string;
  detectionMethod: string;
  minAmount: string;
  maxAmount: string;
  sortBy: AlertSortKey;
  sortOrder: "asc" | "desc";
  page: number;
  pageSize: number;
  anomalyKind: string;
  anomalySeverity: string;
  granularity: AlertGranularity;
  selectedRuleId: string;
  selectedAlertId: string;
};

export const ALERT_SYNTHETIC_NOTICE =
  "Synthetic financial data. Alerts and anomaly detections are deterministic demonstrations for review and are not confirmed fraud, financial loss or compliance findings.";

export const ALERT_VIEWS: AlertView[] = ["overview", "active", "anomalies", "rules", "history"];
export const ALERT_RANGES: AlertRange[] = ["today", "7d", "30d", "90d", "365d", "custom"];
export const ALERT_PAGE_SIZES = [10, 25, 50, 100, 200] as const;
export const ALERT_SORT_KEYS: AlertSortKey[] = [
  "created_at",
  "last_occurred_at",
  "severity_level",
  "status",
  "category",
  "detection_method",
  "observed_value_paise",
  "occurrence_count",
  "id",
];
export const ANOMALY_SORT_KEYS: AnomalySortKey[] = ["occurred_at", "created_at", "anomaly_score", "severity", "id"];
export const ALERT_CATEGORIES = [
  "payments",
  "settlements",
  "refunds",
  "invoices",
  "tax",
  "reporting",
  "integrity",
  "anomaly",
];
export const ALERT_SEVERITIES = ["critical", "high", "medium", "low", "info"];
export const ALERT_STATUSES = [
  "open",
  "monitoring",
  "acknowledged",
  "under_review",
  "resolved",
  "dismissed",
  "snoozed",
];
export const ALERT_DETECTION_METHODS = ["rule", "statistical", "ml", "hybrid", "manual"];
export const ANOMALY_DETECTION_KINDS = ["rule", "statistical", "ml"];
export const ALERT_OPERATORS = ["gt", "gte", "lt", "lte", "eq"];
export const ALERT_EVALUATION_WINDOWS = ["1h", "24h", "7d", "30d", "90d"];
export const ALERT_METRICS = [
  "payment_failure_rate_bps",
  "transaction_amount_paise",
  "captured_revenue_paise",
  "refund_rate_bps",
  "settlement_shortfall_paise",
  "settlement_delay_minutes",
  "unallocated_deduction_count",
  "processing_fee_rate_bps",
  "overdue_invoice_count",
  "tax_evidence_missing_count",
  "duplicate_financial_reference_count",
  "report_failed_count",
];

export const DEFAULT_ALERT_STATE: AlertUrlState = {
  view: "overview",
  range: "365d",
  startDate: "",
  endDate: "",
  search: "",
  category: "",
  severity: "",
  status: "",
  detectionMethod: "",
  minAmount: "",
  maxAmount: "",
  sortBy: "created_at",
  sortOrder: "desc",
  page: 1,
  pageSize: 25,
  anomalyKind: "",
  anomalySeverity: "",
  granularity: "day",
  selectedRuleId: "",
  selectedAlertId: "",
};

function text(value: string | null | undefined): string {
  const cleaned = (value ?? "").trim();
  return cleaned && cleaned !== "all" ? cleaned : "";
}

function positiveInt(value: string | null | undefined, fallback: number): number {
  if (!value) return fallback;
  const parsed = Number(value);
  return Number.isSafeInteger(parsed) && parsed > 0 ? parsed : fallback;
}

function amount(value: string | null | undefined): string {
  const cleaned = text(value);
  if (!cleaned) return "";
  const parsed = Number(cleaned);
  return Number.isSafeInteger(parsed) && parsed >= 0 ? String(parsed) : "";
}

function oneOf<T extends string>(value: string | null | undefined, allowed: readonly T[], fallback: T): T {
  const cleaned = text(value);
  return allowed.includes(cleaned as T) ? (cleaned as T) : fallback;
}

export function parseAlertUrlState(params: URLSearchParams): AlertUrlState {
  const declaredRange = text(params.get("range"));
  const range = ALERT_RANGES.includes(declaredRange as AlertRange)
    ? (declaredRange as AlertRange)
    : DEFAULT_ALERT_STATE.range;
  const pageSize = positiveInt(params.get("page_size"), DEFAULT_ALERT_STATE.pageSize);
  const ancestorSort = text(params.get("sort_by"));
  const sortBy = ALERT_SORT_KEYS.includes(ancestorSort as AlertSortKey)
    ? (ancestorSort as AlertSortKey)
    : DEFAULT_ALERT_STATE.sortBy;
  return {
    ...DEFAULT_ALERT_STATE,
    view: oneOf(params.get("view"), ALERT_VIEWS, DEFAULT_ALERT_STATE.view),
    range,
    startDate: text(params.get("start_date")),
    endDate: text(params.get("end_date")),
    search: text(params.get("search")),
    category: text(params.get("category")),
    severity: text(params.get("severity")),
    status: text(params.get("status")),
    detectionMethod: text(params.get("detection_method")),
    minAmount: amount(params.get("min_amount_paise")),
    maxAmount: amount(params.get("max_amount_paise")),
    sortBy,
    sortOrder: text(params.get("sort_order")) === "asc" ? "asc" : "desc",
    page: positiveInt(params.get("page"), DEFAULT_ALERT_STATE.page),
    pageSize: (ALERT_PAGE_SIZES as readonly number[]).includes(pageSize)
      ? pageSize
      : DEFAULT_ALERT_STATE.pageSize,
    anomalyKind: oneOf(params.get("anomaly_kind"), ANOMALY_DETECTION_KINDS, ""),
    anomalySeverity: oneOf(params.get("anomaly_severity"), ALERT_SEVERITIES, ""),
    granularity: oneOf(params.get("granularity"), ["day", "week", "month"] as const, "day"),
    selectedRuleId: text(params.get("rule")),
    selectedAlertId: text(params.get("alert")),
  };
}

export function alertSearchParams(state: AlertUrlState): URLSearchParams {
  const params = new URLSearchParams();
  const values: Record<string, string | number> = {
    view: state.view,
    range: state.range,
    start_date: state.startDate,
    end_date: state.endDate,
    search: state.search,
    category: state.category,
    severity: state.severity,
    status: state.status,
    detection_method: state.detectionMethod,
    min_amount_paise: state.minAmount,
    max_amount_paise: state.maxAmount,
    sort_by: state.sortBy,
    sort_order: state.sortOrder,
    page: state.page,
    page_size: state.pageSize,
    anomaly_kind: state.anomalyKind,
    anomaly_severity: state.anomalySeverity,
    granularity: state.granularity,
    rule: state.selectedRuleId,
    alert: state.selectedAlertId,
  };
  for (const [key, value] of Object.entries(values)) {
    if (value !== "" && value !== "all" && value !== "none") params.set(key, String(value));
  }
  if (!params.has("view")) params.set("view", state.view);
  if (!params.has("range")) params.set("range", state.range);
  if (!params.has("page")) params.set("page", String(state.page));
  if (!params.has("page_size")) params.set("page_size", String(state.pageSize));
  if (!params.has("granularity")) params.set("granularity", state.granularity);
  return params;
}

function isoDate(value: string, endOfDay: boolean): string {
  if (!value) return "";
  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    return endOfDay ? `${value}T23:59:59+05:30` : `${value}T00:00:00+05:30`;
  }
  return value;
}

export function alertDateBounds(state: AlertUrlState, now: Date = new Date()): { startDate: string; endDate: string } {
  if (state.range === "custom") {
    return { startDate: isoDate(state.startDate, false), endDate: isoDate(state.endDate, true) };
  }
  return dateRangeParams(state.range, now);
}

export function alertApiParams(state: AlertUrlState, now: Date = new Date()): AlertQueryParams {
  const bounds = alertDateBounds(state, now);
  return {
    page: state.page,
    pageSize: state.pageSize,
    search: state.search || undefined,
    category: state.category || undefined,
    severity: state.severity || undefined,
    status: state.status || undefined,
    detectionMethod: state.detectionMethod || undefined,
    startDate: bounds.startDate || undefined,
    endDate: bounds.endDate || undefined,
    minAmountPaise: state.minAmount ? Number(state.minAmount) : undefined,
    maxAmountPaise: state.maxAmount ? Number(state.maxAmount) : undefined,
    sortBy: state.sortBy,
    sortOrder: state.sortOrder,
  };
}

export function anomalyApiParams(state: AlertUrlState, now: Date = new Date()): AnomalyQueryParams {
  const bounds = alertDateBounds(state, now);
  return {
    page: state.page,
    pageSize: state.pageSize,
    detectionKind: state.anomalyKind || undefined,
    category: state.category || undefined,
    severity: state.anomalySeverity || state.severity || undefined,
    startDate: bounds.startDate || undefined,
    endDate: bounds.endDate || undefined,
    sortBy: "occurred_at",
    sortOrder: state.sortOrder,
  };
}

export function alertAmountBoundsValid(state: AlertUrlState): boolean {
  if (!state.minAmount || !state.maxAmount) return true;
  return Number(state.minAmount) <= Number(state.maxAmount);
}

export function hasAlertFilters(state: AlertUrlState): boolean {
  return Boolean(
    state.search ||
      state.category ||
      state.severity ||
      state.status ||
      state.detectionMethod ||
      state.minAmount ||
      state.maxAmount ||
      state.anomalyKind ||
      state.anomalySeverity ||
      state.range !== DEFAULT_ALERT_STATE.range,
  );
}

export function withAlertView(state: AlertUrlState, view: AlertView): AlertUrlState {
  return { ...state, view, page: 1 };
}

export function withAlertFilters(state: AlertUrlState, patch: Partial<AlertUrlState>): AlertUrlState {
  return { ...state, ...patch, page: patch.page ?? 1 };
}

export function resetAlertFilterPatch(): Partial<AlertUrlState> {
  return Object.fromEntries(Object.entries(DEFAULT_ALERT_STATE).filter(([key]) => key !== "view")) as Partial<AlertUrlState>;
}

export function clearAlertFilters(state: AlertUrlState): AlertUrlState {
  return {
    ...state,
    ...DEFAULT_ALERT_STATE,
    view: state.view,
  };
}

export function alertPageCount(total: number | undefined, pageSize: number): number {
  if (!total || total <= 0) return 1;
  return Math.max(1, Math.ceil(total / pageSize));
}

export function alertRangeDays(range: AlertRange): number {
  return range === "custom" ? 0 : DATE_RANGE_DAYS[range];
}
