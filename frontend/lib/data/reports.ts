import type { ReportConfig, ReportFormat, ReportTemplate } from "@/lib/api/reports";

export type ReportView = "builder" | "history" | "schedules";

export type ReportUrlState = {
  view: ReportView;
  templateId: string;
  name: string;
  range: string;
  startDate: string;
  endDate: string;
  financialYear: string;
  quarter: "" | "Q1" | "Q2" | "Q3" | "Q4";
  dateBasis: string;
  grouping: string;
  format: ReportFormat;
  comparison: boolean;
  columns: string[];
  paymentMethod: string;
  transactionStatus: string;
  settlementStatus: string;
  refundStatus: string;
  invoiceStatus: string;
  customerReference: string;
  reconciliationStatus: string;
  taxCategory: string;
  minAmount: string;
  maxAmount: string;
  search: string;
  status: string;
  page: number;
  pageSize: number;
  sortBy: string;
  sortOrder: "asc" | "desc";
  selectedScheduleId: string;
};

export const REPORT_PAGE_SIZES = [10, 25, 50, 100] as const;
export const REPORT_VIEWS: ReportView[] = ["builder", "history", "schedules"];
export const REPORT_FORMATS: ReportFormat[] = ["csv", "xlsx", "pdf"];
export const REPORT_RANGES = [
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
];

export const DEFAULT_REPORT_STATE: ReportUrlState = {
  view: "builder",
  templateId: "",
  name: "",
  range: "30d",
  startDate: "",
  endDate: "",
  financialYear: "",
  quarter: "",
  dateBasis: "",
  grouping: "none",
  format: "csv",
  comparison: true,
  columns: [],
  paymentMethod: "",
  transactionStatus: "",
  settlementStatus: "",
  refundStatus: "",
  invoiceStatus: "",
  customerReference: "",
  reconciliationStatus: "",
  taxCategory: "",
  minAmount: "",
  maxAmount: "",
  search: "",
  status: "",
  page: 1,
  pageSize: 25,
  sortBy: "created_at",
  sortOrder: "desc",
  selectedScheduleId: "",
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

export function parseReportUrlState(params: URLSearchParams): ReportUrlState {
  const view = text(params.get("view"));
  const quarter = text(params.get("quarter"));
  const format = text(params.get("format"));
  const sortOrder = text(params.get("sort_order"));
  return {
    ...DEFAULT_REPORT_STATE,
    view: REPORT_VIEWS.includes(view as ReportView) ? (view as ReportView) : DEFAULT_REPORT_STATE.view,
    templateId: text(params.get("template")),
    name: text(params.get("name")),
    range: REPORT_RANGES.includes(text(params.get("range"))) ? text(params.get("range")) : DEFAULT_REPORT_STATE.range,
    startDate: text(params.get("start_date")),
    endDate: text(params.get("end_date")),
    financialYear: text(params.get("fy")),
    quarter: quarter === "Q1" || quarter === "Q2" || quarter === "Q3" || quarter === "Q4" ? quarter : "",
    dateBasis: text(params.get("date_basis")),
    grouping: text(params.get("grouping")) || "none",
    format: REPORT_FORMATS.includes(format as ReportFormat) ? (format as ReportFormat) : "csv",
    comparison: params.get("comparison") !== "false",
    columns: text(params.get("columns"))
      .split(",")
      .map((value) => value.trim())
      .filter(Boolean),
    paymentMethod: text(params.get("payment_method")),
    transactionStatus: text(params.get("transaction_status")),
    settlementStatus: text(params.get("settlement_status")),
    refundStatus: text(params.get("refund_status")),
    invoiceStatus: text(params.get("invoice_status")),
    customerReference: text(params.get("customer_reference")),
    reconciliationStatus: text(params.get("reconciliation_status")),
    taxCategory: text(params.get("tax_category")),
    minAmount: text(params.get("min_amount")),
    maxAmount: text(params.get("max_amount")),
    search: text(params.get("search")),
    status: text(params.get("status")),
    page: positiveInt(params.get("page"), DEFAULT_REPORT_STATE.page),
    pageSize: REPORT_PAGE_SIZES.includes(positiveInt(params.get("page_size"), 25) as (typeof REPORT_PAGE_SIZES)[number])
      ? positiveInt(params.get("page_size"), 25)
      : DEFAULT_REPORT_STATE.pageSize,
    sortBy: text(params.get("sort_by")) || DEFAULT_REPORT_STATE.sortBy,
    sortOrder: sortOrder === "asc" || sortOrder === "desc" ? sortOrder : "desc",
    selectedScheduleId: text(params.get("schedule")),
  };
}

export function reportSearchParams(state: ReportUrlState): URLSearchParams {
  const params = new URLSearchParams();
  const values: Record<string, string | number> = {
    view: state.view,
    template: state.templateId,
    name: state.name,
    range: state.range,
    start_date: state.startDate,
    end_date: state.endDate,
    fy: state.financialYear,
    quarter: state.quarter,
    date_basis: state.dateBasis,
    grouping: state.grouping,
    format: state.format,
    comparison: state.comparison ? "true" : "false",
    columns: state.columns.join(","),
    payment_method: state.paymentMethod,
    transaction_status: state.transactionStatus,
    settlement_status: state.settlementStatus,
    refund_status: state.refundStatus,
    invoice_status: state.invoiceStatus,
    customer_reference: state.customerReference,
    reconciliation_status: state.reconciliationStatus,
    tax_category: state.taxCategory,
    min_amount: state.minAmount,
    max_amount: state.maxAmount,
    search: state.search,
    status: state.status,
    page: state.page,
    page_size: state.pageSize,
    sort_by: state.sortBy,
    sort_order: state.sortOrder,
    schedule: state.selectedScheduleId,
  };
  for (const [key, value] of Object.entries(values)) {
    if (value !== "" && value !== "none" && value !== "all") params.set(key, String(value));
  }
  if (!params.has("view")) params.set("view", state.view);
  if (!params.has("range")) params.set("range", state.range);
  if (!params.has("page")) params.set("page", String(state.page));
  if (!params.has("page_size")) params.set("page_size", String(state.pageSize));
  return params;
}

export function reportTemplateState(state: ReportUrlState, template: ReportTemplate): ReportUrlState {
  return {
    ...state,
    templateId: template.id,
    name: template.name,
    dateBasis: template.date_bases.includes(state.dateBasis) ? state.dateBasis : template.date_bases[0] ?? "created_at",
    grouping: template.supported_groupings.includes(state.grouping) ? state.grouping : "none",
    columns: state.columns.filter((key) => template.available_columns.some((column) => column.key === key)),
    paymentMethod: template.supported_filters.includes("payment_method") ? state.paymentMethod : "",
    transactionStatus: template.supported_filters.includes("transaction_status") ? state.transactionStatus : "",
    settlementStatus: template.supported_filters.includes("settlement_status") ? state.settlementStatus : "",
    refundStatus: template.supported_filters.includes("refund_status") ? state.refundStatus : "",
    invoiceStatus: template.supported_filters.includes("invoice_status") ? state.invoiceStatus : "",
    customerReference: template.supported_filters.includes("customer_reference") ? state.customerReference : "",
    reconciliationStatus: template.supported_filters.includes("reconciliation_status") ? state.reconciliationStatus : "",
    taxCategory: template.supported_filters.includes("tax_category") ? state.taxCategory : "",
    minAmount: template.supported_filters.includes("min_amount_paise") ? state.minAmount : "",
    maxAmount: template.supported_filters.includes("max_amount_paise") ? state.maxAmount : "",

    page: 1,
  };
}

function paise(value: string): number | null {
  if (!value) return null;
  const amount = Number(value);
  if (!Number.isFinite(amount) || amount < 0) return null;
  return Math.round(amount * 100);
}

export function reportConfigFromState(state: ReportUrlState, template: ReportTemplate): ReportConfig {
  const filters: ReportConfig["filters"] = {};
  if (state.paymentMethod) filters.payment_method = state.paymentMethod;
  if (state.transactionStatus) filters.transaction_status = state.transactionStatus;
  if (state.settlementStatus) filters.settlement_status = state.settlementStatus;
  if (state.refundStatus) filters.refund_status = state.refundStatus;
  if (state.invoiceStatus) filters.invoice_status = state.invoiceStatus;
  if (state.customerReference) filters.customer_reference = state.customerReference;
  if (state.reconciliationStatus) filters.reconciliation_status = state.reconciliationStatus;
  if (state.taxCategory) filters.tax_category = state.taxCategory;
  const minimum = paise(state.minAmount);
  const maximum = paise(state.maxAmount);
  if (minimum !== null) filters.min_amount_paise = minimum;
  if (maximum !== null) filters.max_amount_paise = maximum;
  const custom = state.range === "custom";
  return {
    template_id: template.id,
    name: state.name || template.name,
    description: template.description,
    range_key: state.financialYear ? null : state.range,
    start_date: custom ? state.startDate || null : null,
    end_date: custom ? state.endDate || null : null,
    financial_year: state.financialYear || null,
    quarter: state.quarter || null,
    date_basis: template.date_bases.includes(state.dateBasis) ? state.dateBasis : template.date_bases[0] ?? "created_at",
    filters,
    columns: state.columns,
    grouping: template.supported_groupings.includes(state.grouping) ? state.grouping : "none",
    export_format: state.format,
    include_comparison: state.comparison,
    idempotency_key: null,
  };
}

export function reportConfigKey(config: ReportConfig): string {
  return JSON.stringify(config);
}
