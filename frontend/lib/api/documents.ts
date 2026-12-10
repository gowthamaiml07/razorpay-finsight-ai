import { z } from "zod";

import { downloadBlob, requestFormData, requestJson } from "@/lib/api/client";

export const DOCUMENT_SYNTHETIC_NOTICE =
  "Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.";

const looseRecord = z.record(z.string(), z.unknown());

export const documentCapabilitiesSchema = z.looseObject({
  synthetic_data_notice: z.string().optional(),
  version: z.string().optional(),
  extraction_version: z.string().optional(),
  ocr_engine: z.string().optional(),
  pdf_text_engine: z.string().optional(),
  spreadsheet_engine: z.string().optional(),
  supported_formats: z.array(z.string()).optional(),
  limits: looseRecord.optional(),
});

export const documentTemplateSchema = z.looseObject({
  key: z.string(),
  label: z.string(),
  description: z.string().optional(),
  document_type: z.string().optional(),
  expected_fields: z.array(z.string()).optional(),
  sample_filename: z.string().optional(),
});

export const documentTemplatesResponseSchema = z.looseObject({
  synthetic_data_notice: z.string().optional(),
  templates: z.array(documentTemplateSchema),
});

export const documentAnalyticsSchema = z.looseObject({
  synthetic_data_notice: z.string().optional(),
  kpis: z.looseObject({
    total_documents: z.number().int(),
    processed: z.number().int(),
    failed: z.number().int(),
    under_review: z.number().int(),
    extracted_fields: z.number().int(),
    matches_found: z.number().int(),
    validation_findings: z.number().int(),
  }),
  by_type: z.array(z.looseObject({ key: z.string(), label: z.string(), count: z.number().int() })),
  by_status: z.array(z.looseObject({ key: z.string(), label: z.string(), count: z.number().int() })),
});

export const documentItemSchema = z.looseObject({
  id: z.string(),
  document_type: z.string().optional(),
  normalized_type: z.string().optional(),
  original_filename: z.string(),
  mime_type: z.string().optional(),
  file_size: z.number().int().optional(),
  checksum: z.string().optional(),
  processing_status: z.string(),
  processing_stage: z.string().optional(),
  review_status: z.string().optional(),
  ocr_engine: z.string().nullable().optional(),
  text_extraction_method: z.string().nullable().optional(),
  page_count: z.number().int().nullable().optional(),
  confidence: z.union([z.number(), z.string()]).nullable().optional(),

  uploaded_at: z.string().optional(),
  processed_at: z.string().nullable().optional(),
  validation_count: z.number().int().optional(),
  match_count: z.number().int().optional(),
  failure_code: z.string().nullable().optional(),
  failure_message: z.string().nullable().optional(),
});

export const documentListResponseSchema = z.looseObject({
  synthetic_data_notice: z.string().optional(),
  items: z.array(documentItemSchema),
  total: z.number().int(),
  page: z.number().int(),
  page_size: z.number().int(),
  filters: looseRecord.optional(),
});

export const documentActionResponseSchema = z.looseObject({
  synthetic_data_notice: z.string().optional(),
  document: documentItemSchema,
  job: looseRecord.optional(),
});

export const documentGenerateResponseSchema = z.looseObject({
  synthetic_data_notice: z.string().optional(),
  generated: z.number().int(),
  documents: z.array(documentItemSchema),
});

export const documentDetailSchema = documentItemSchema.extend({
  classification: z.unknown().optional(),
  extraction: z.unknown().optional(),
  pages: z.array(looseRecord).optional(),
  blocks: z.array(looseRecord).optional(),
  tables: z.array(looseRecord).optional(),
  fields: z.array(looseRecord).optional(),
  validations: z.array(looseRecord).optional(),
  matches: z.array(looseRecord).optional(),
  evidence: z.array(looseRecord).optional(),
  chunks: z.array(looseRecord).optional(),
  timeline: z.array(looseRecord).optional(),
  audit: z.array(looseRecord).optional(),
  assistant_context: z.unknown().optional(),
});

export const documentAssistantContextSchema = z.looseObject({
  synthetic_data_notice: z.string().optional(),
  document_id: z.string(),
  context: z.string(),
  citations: z.array(z.unknown()),
});

export type DocumentCapabilities = z.infer<typeof documentCapabilitiesSchema>;
export type DocumentTemplate = z.infer<typeof documentTemplateSchema>;
export type DocumentTemplatesResponse = z.infer<typeof documentTemplatesResponseSchema>;
export type DocumentAnalytics = z.infer<typeof documentAnalyticsSchema>;
export type DocumentItem = z.infer<typeof documentItemSchema>;
export type DocumentListResponse = z.infer<typeof documentListResponseSchema>;
export type DocumentActionResponse = z.infer<typeof documentActionResponseSchema>;
export type DocumentGenerateResponse = z.infer<typeof documentGenerateResponseSchema>;
export type DocumentDetail = z.infer<typeof documentDetailSchema>;
export type DocumentAssistantContext = z.infer<typeof documentAssistantContextSchema>;

export type DocumentListParams = {
  view?: string;
  status?: string;
  reviewStatus?: string;
  documentType?: string;

  search?: string;
  page?: number;
  pageSize?: number;
  sortBy?: string;
  sortOrder?: "asc" | "desc";
};

function documentQuerySuffix(params: DocumentListParams = {}): string {
  const search = new URLSearchParams();
  const mapping: Record<string, string | number | undefined> = {
    view: params.view,
    status: params.status,
    review_status: params.reviewStatus,
    document_type: params.documentType,

    search: params.search,
    page: params.page,
    page_size: params.pageSize,
    sort_by: params.sortBy,
    sort_order: params.sortOrder,
  };
  for (const [key, value] of Object.entries(mapping)) {
    if (value === undefined || value === "" || value === "all") continue;
    search.set(key, String(value));
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

export function documentExportPath(documentId: string, format: "csv" | "xlsx" | "pdf"): string {
  return `/api/v1/documents/${encodeURIComponent(documentId)}/export?format=${format}`;
}

export function documentDownloadPath(documentId: string): string {
  return `/api/v1/documents/${encodeURIComponent(documentId)}/download`;
}

export function documentsListExportPath(): string {
  return "/api/v1/documents/export?format=csv";
}

export function getDocumentCapabilities(): Promise<DocumentCapabilities> {
  return requestJson("/api/v1/documents/capabilities", documentCapabilitiesSchema);
}

export function getDocumentTemplates(): Promise<DocumentTemplatesResponse> {
  return requestJson("/api/v1/documents/templates", documentTemplatesResponseSchema);
}

export function getDocumentAnalytics(): Promise<DocumentAnalytics> {
  return requestJson("/api/v1/documents/analytics", documentAnalyticsSchema);
}

export function getDocuments(params: DocumentListParams = {}): Promise<DocumentListResponse> {
  return requestJson(`/api/v1/documents${documentQuerySuffix(params)}`, documentListResponseSchema);
}

export function uploadDocument(file: File): Promise<DocumentItem> {
  const formData = new FormData();
  formData.append("file", file);
  return requestFormData("/api/v1/documents/upload", formData, documentItemSchema);
}

export function generateDocumentSamples(body: { template: string; count?: number }): Promise<DocumentGenerateResponse> {
  return requestJson("/api/v1/documents/samples/generate", documentGenerateResponseSchema, { method: "POST", body });
}

export function getDocumentDetail(documentId: string): Promise<DocumentDetail> {
  return requestJson(`/api/v1/documents/${encodeURIComponent(documentId)}`, documentDetailSchema);
}

export function processDocument(documentId: string): Promise<DocumentActionResponse> {
  return requestJson(`/api/v1/documents/${encodeURIComponent(documentId)}/process`, documentActionResponseSchema, { method: "POST" });
}

export function reprocessDocument(documentId: string): Promise<DocumentActionResponse> {
  return requestJson(`/api/v1/documents/${encodeURIComponent(documentId)}/reprocess`, documentActionResponseSchema, { method: "POST" });
}

export function reviewDocument(
  documentId: string,
  body: { review_status: string; note: string; actor_label: string },
): Promise<{ synthetic_data_notice?: string; document: DocumentItem }> {
  return requestJson(`/api/v1/documents/${encodeURIComponent(documentId)}/review`, z.looseObject({
    synthetic_data_notice: z.string().optional(),
    document: documentItemSchema,
  }), { method: "POST", body });
}

export function getDocumentAssistantContext(documentId: string): Promise<DocumentAssistantContext> {
  return requestJson(`/api/v1/documents/${encodeURIComponent(documentId)}/assistant-context`, documentAssistantContextSchema);
}

export function downloadDocumentFile(documentId: string, filename: string): Promise<void> {
  return downloadBlob(documentDownloadPath(documentId), filename);
}

export function exportDocument(documentId: string, format: "csv" | "xlsx" | "pdf", filename: string): Promise<void> {
  const accept = format === "csv" ? "text/csv" : "application/octet-stream";
  return downloadBlob(documentExportPath(documentId, format), filename, accept);
}

export function exportDocumentsList(): Promise<void> {
  return downloadBlob(documentsListExportPath(), "documents-export.csv", "text/csv");
}

export const documentKeys = {
  all: ["document-intelligence"] as const,
  capabilities: () => [...documentKeys.all, "capabilities"] as const,
  templates: () => [...documentKeys.all, "templates"] as const,
  analytics: () => [...documentKeys.all, "analytics"] as const,
  list: (params: DocumentListParams) => [...documentKeys.all, "list", params] as const,
  detail: (documentId: string) => [...documentKeys.all, "detail", documentId] as const,
  assistantContext: (documentId: string) => [...documentKeys.all, "assistant-context", documentId] as const,
};
