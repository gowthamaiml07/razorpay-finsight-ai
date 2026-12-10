import type { DocumentListParams } from "@/lib/api/documents";

export const DOCUMENT_VIEWS = [
  "library",
  "upload",
  "processing",
  "review",
  "templates",
  "evidence",
] as const;

export type DocumentView = (typeof DOCUMENT_VIEWS)[number];

export const DOCUMENT_STATUSES = [
  "uploaded",
  "queued",
  "processing",
  "processed",
  "failed",
  "needs_review",
  "reviewed",
  "approved",
  "rejected",
] as const;

export const DOCUMENT_TYPES = [
  "bank_statement",
  "settlement_report",
  "invoice",
  "receipt",
  "tax_document",
  "refund_report",
  "unknown",
] as const;

export const DOCUMENT_SORT_FIELDS = [
  "uploaded_at",
  "processed_at",
  "original_filename",
  "processing_status",
  "document_type",
  "confidence",
] as const;

export const DOCUMENT_PAGE_SIZES = [10, 25, 50] as const;

export type DocumentUrlState = {
  view: DocumentView;
  status: string;
  documentType: string;
  search: string;
  page: number;
  pageSize: number;
  sortBy: string;
  sortOrder: "asc" | "desc";
  documentId: string;
};

export const DEFAULT_DOCUMENT_STATE: DocumentUrlState = {
  view: "library",
  status: "",
  documentType: "",
  search: "",
  page: 1,
  pageSize: 25,
  sortBy: "uploaded_at",
  sortOrder: "desc",
  documentId: "",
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

function pageValue(value: string | null | undefined): number {
  const parsed = positiveInt(value, DEFAULT_DOCUMENT_STATE.page);
  return parsed <= 100_000 ? parsed : DEFAULT_DOCUMENT_STATE.page;
}

function pageSizeValue(value: string | null | undefined): number {
  const parsed = positiveInt(value, DEFAULT_DOCUMENT_STATE.pageSize);
  return DOCUMENT_PAGE_SIZES.includes(parsed as (typeof DOCUMENT_PAGE_SIZES)[number])
    ? parsed
    : DEFAULT_DOCUMENT_STATE.pageSize;
}

export function parseDocumentUrlState(params: URLSearchParams): DocumentUrlState {
  const sortOrder = text(params.get("sort_order"));
  return {
    ...DEFAULT_DOCUMENT_STATE,
    view: oneOf(text(params.get("view")), DOCUMENT_VIEWS, DEFAULT_DOCUMENT_STATE.view),
    status: oneOf(text(params.get("status")), DOCUMENT_STATUSES, ""),
    documentType: oneOf(text(params.get("document_type")), DOCUMENT_TYPES, ""),
    search: text(params.get("search")),
    page: pageValue(params.get("page")),
    pageSize: pageSizeValue(params.get("page_size")),
    sortBy: oneOf(text(params.get("sort_by")), DOCUMENT_SORT_FIELDS, DEFAULT_DOCUMENT_STATE.sortBy),
    sortOrder: sortOrder === "asc" || sortOrder === "desc" ? sortOrder : DEFAULT_DOCUMENT_STATE.sortOrder,
    documentId: text(params.get("documentId")),
  };
}

export function documentSearchParams(state: DocumentUrlState): URLSearchParams {
  const params = new URLSearchParams();
  const values: Record<string, string | number> = {
    view: state.view,
    status: state.status,
    document_type: state.documentType,
    search: state.search,
    page: state.page,
    page_size: state.pageSize,
    sort_by: state.sortBy,
    sort_order: state.sortOrder,
    documentId: state.documentId,
  };
  for (const [key, value] of Object.entries(values)) {
    if (value !== "" && value !== "all") params.set(key, String(value));
  }
  if (!params.has("view")) params.set("view", state.view);
  if (!params.has("page")) params.set("page", String(state.page));
  if (!params.has("page_size")) params.set("page_size", String(state.pageSize));
  return params;
}

const REVIEW_STATUS_PARAMS: Record<string, string> = {
  needs_review: "needs_review",
  reviewed: "reviewed",
  approved: "accepted",
  rejected: "rejected",
};

export function documentListParamsFromState(state: DocumentUrlState): DocumentListParams {
  const reviewStatus = REVIEW_STATUS_PARAMS[state.status];
  return {
    view: state.view,
    status: reviewStatus ? undefined : state.status || undefined,
    reviewStatus,
    documentType: state.documentType || undefined,

    search: state.search || undefined,
    page: state.page,
    pageSize: state.pageSize,
    sortBy: state.sortBy,
    sortOrder: state.sortOrder,
  };
}
