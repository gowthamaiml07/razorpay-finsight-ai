import type { DashboardGranularity } from "@/lib/api/client";

export type DashboardDateRange =
  | "today"
  | "yesterday"
  | "7d"
  | "30d"
  | "90d"
  | "365d"
  | "this_month"
  | "last_month"
  | "custom";

export type DashboardSeriesKey = "sales" | "refunds" | "fees" | "net_payout";

export const DASHBOARD_DEFAULT_RANGE: DashboardDateRange = "30d";
export const DASHBOARD_DEFAULT_GRANULARITY: DashboardGranularity = "auto";
export const DASHBOARD_DEFAULT_SERIES: DashboardSeriesKey[] = ["sales", "net_payout"];
export const DASHBOARD_DEFAULT_INSIGHT_CATEGORY = "all";

export const DASHBOARD_DATE_RANGE_OPTIONS: { value: DashboardDateRange; label: string }[] = [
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

export const DASHBOARD_GRANULARITY_OPTIONS: { value: DashboardGranularity; label: string }[] = [
  { value: "auto", label: "Auto" },
  { value: "hour", label: "Hour" },
  { value: "day", label: "Day" },
  { value: "week", label: "Week" },
  { value: "month", label: "Month" },
];

export const DASHBOARD_SERIES_OPTIONS: { value: DashboardSeriesKey; label: string }[] = [
  { value: "sales", label: "Sales" },
  { value: "refunds", label: "Refunds" },
  { value: "fees", label: "Fees" },
  { value: "net_payout", label: "Net payout" },
];

const DATE_RANGE_VALUES = new Set<string>(DASHBOARD_DATE_RANGE_OPTIONS.map((option) => option.value));
const GRANULARITY_VALUES = new Set<string>(DASHBOARD_GRANULARITY_OPTIONS.map((option) => option.value));
const SERIES_VALUES = new Set<string>(DASHBOARD_SERIES_OPTIONS.map((option) => option.value));

export function parseDashboardRange(value: string | null): DashboardDateRange {
  return value && DATE_RANGE_VALUES.has(value) ? (value as DashboardDateRange) : DASHBOARD_DEFAULT_RANGE;
}

export function parseDashboardGranularity(value: string | null): DashboardGranularity {
  return value && GRANULARITY_VALUES.has(value)
    ? (value as DashboardGranularity)
    : DASHBOARD_DEFAULT_GRANULARITY;
}

export function parseDashboardSeries(value: string | null): DashboardSeriesKey[] {
  if (value === "none") return [];
  if (!value) return DASHBOARD_DEFAULT_SERIES;
  const parsed = value
    .split(",")
    .map((item) => item.trim())
    .filter((item): item is DashboardSeriesKey => SERIES_VALUES.has(item));
  return parsed.length > 0 ? parsed : DASHBOARD_DEFAULT_SERIES;
}

export function parseInsightCategory(value: string | null): string {
  return value && value !== DASHBOARD_DEFAULT_INSIGHT_CATEGORY ? value : DASHBOARD_DEFAULT_INSIGHT_CATEGORY;
}

export function validateCustomRange(start: string, end: string): string | null {
  if (!start || !end) return "Select both a start and an end date.";
  if (start > end) return "Start date must be on or before end date.";
  const startMs = Date.parse(`${start}T00:00:00Z`);
  const endMs = Date.parse(`${end}T00:00:00Z`);
  if (!Number.isFinite(startMs) || !Number.isFinite(endMs)) return "Enter valid calendar dates.";
  const inclusiveDays = Math.round((endMs - startMs) / 86_400_000) + 1;
  if (inclusiveDays > 366) return "A custom range may span at most 366 days.";
  return null;
}
