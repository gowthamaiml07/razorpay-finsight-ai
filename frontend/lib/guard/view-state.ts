import {
  GUARD_DECISIONS,
  GUARD_EVALUATION_OUTCOMES,
  GUARD_ANSWER_STATUSES,
  GUARD_VIEWS,
  type GuardPeriod,
} from "@/lib/api/guard";

export const GUARD_VIEW_IDS = GUARD_VIEWS;
export type GuardViewId = (typeof GUARD_VIEW_IDS)[number];
export type GuardValidationSort = "created_desc" | "created_asc" | "coverage_desc" | "coverage_asc";

export const DEFAULT_GUARD_VIEW: GuardViewId = "overview";
export const DEFAULT_GUARD_PERIOD: GuardPeriod = "30d";
export const GUARD_PAGE_SIZES = [10, 25, 50] as const;
export const GUARD_SORTS: GuardValidationSort[] = ["created_desc", "created_asc", "coverage_desc", "coverage_asc"];

export type GuardUrlState = {
  view: GuardViewId;
  period: GuardPeriod;
  status: string;
  decision: string;
  search: string;
  sort: GuardValidationSort;
  page: number;
  pageSize: number;
  validationId: string;
  runId: string;
  outcome: string;
};

export const DEFAULT_GUARD_URL_STATE: GuardUrlState = {
  view: DEFAULT_GUARD_VIEW,
  period: DEFAULT_GUARD_PERIOD,
  status: "all",
  decision: "all",
  search: "",
  sort: "created_desc",
  page: 1,
  pageSize: 25,
  validationId: "",
  runId: "",
  outcome: "all",
};

function firstValue(value: string | null | undefined): string {
  return typeof value === "string" ? value.trim() : "";
}

function positiveInt(value: string, fallback: number, max: number): number {
  const parsed = Number.parseInt(value, 10);
  return Number.isFinite(parsed) && parsed >= 1 && parsed <= max ? parsed : fallback;
}

export function parseGuardView(value: string | null | undefined): GuardViewId {
  const resolved = firstValue(value);
  return GUARD_VIEW_IDS.find((item) => item === resolved) ?? DEFAULT_GUARD_VIEW;
}

export function parseGuardPeriod(value: string | null | undefined): GuardPeriod {
  const resolved = firstValue(value);
  return resolved === "24h" || resolved === "7d" || resolved === "30d" || resolved === "90d"
    ? resolved
    : DEFAULT_GUARD_PERIOD;
}

export function parseGuardSort(value: string | null | undefined): GuardValidationSort {
  const resolved = firstValue(value);
  return GUARD_SORTS.find((item) => item === resolved) ?? "created_desc";
}

export function parseGuardUrlState(params: URLSearchParams | null | undefined): GuardUrlState {
  const search = params ?? new URLSearchParams();
  const status = firstValue(search.get("status"));
  const decision = firstValue(search.get("decision"));
  const outcome = firstValue(search.get("outcome"));
  const pageSize = positiveInt(firstValue(search.get("page_size")), DEFAULT_GUARD_URL_STATE.pageSize, 200);
  return {
    view: parseGuardView(search.get("view")),
    period: parseGuardPeriod(search.get("period")),
    status: GUARD_ANSWER_STATUSES.includes(status as (typeof GUARD_ANSWER_STATUSES)[number]) ? status : "all",
    decision: GUARD_DECISIONS.includes(decision as (typeof GUARD_DECISIONS)[number]) ? decision : "all",
    search: firstValue(search.get("search")).slice(0, 120),
    sort: parseGuardSort(search.get("sort")),
    page: positiveInt(firstValue(search.get("page")), 1, 10000),
    pageSize: GUARD_PAGE_SIZES.includes(pageSize as (typeof GUARD_PAGE_SIZES)[number]) ? pageSize : 25,
    validationId: firstValue(search.get("validation")),
    runId: firstValue(search.get("run")),
    outcome: GUARD_EVALUATION_OUTCOMES.includes(outcome as (typeof GUARD_EVALUATION_OUTCOMES)[number]) ? outcome : "all",
  };
}

export function guardUrlStateToParams(state: GuardUrlState): URLSearchParams {
  const params = new URLSearchParams();
  params.set("view", state.view);
  if (state.period !== DEFAULT_GUARD_PERIOD) params.set("period", state.period);
  if (state.status && state.status !== "all") params.set("status", state.status);
  if (state.decision !== "all") params.set("decision", state.decision);
  if (state.search) params.set("search", state.search);
  if (state.sort !== "created_desc") params.set("sort", state.sort);
  if (state.page !== 1) params.set("page", String(state.page));
  if (state.pageSize !== DEFAULT_GUARD_URL_STATE.pageSize) params.set("page_size", String(state.pageSize));
  if (state.validationId) params.set("validation", state.validationId);
  if (state.runId) params.set("run", state.runId);
  if (state.outcome !== "all") params.set("outcome", state.outcome);
  return params;
}

export function guardHref(state: GuardUrlState, patch: Partial<GuardUrlState> = {}): string {
  const next = { ...state, ...patch };
  const query = guardUrlStateToParams(next).toString();
  return query ? `/guard?${query}` : "/guard";
}

export function guardDetailHref(validationId: string, state: GuardUrlState): string {
  const params = guardUrlStateToParams(state);
  params.delete("validation");
  params.set("view", state.view === "overview" ? "validations" : state.view);
  const query = params.toString();
  return `/guard/${encodeURIComponent(validationId)}${query ? `?${query}` : ""}`;
}
