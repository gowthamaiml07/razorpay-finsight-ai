"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileSearch, FileUp, Filter, RefreshCw, ShieldAlert, WandSparkles } from "lucide-react";
import { toast } from "sonner";
import { useConnectionStatus, useFallbackPolling, useLiveActivity } from "@/components/events/event-stream-provider";
import { DataTable } from "@/components/shared/data-table";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { KpiCard } from "@/components/shared/kpi-card";
import { PageHeader } from "@/components/shared/page-header";
import { StatusBadge } from "@/components/shared/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { ApiError } from "@/lib/api/client";
import {
  DOCUMENT_SYNTHETIC_NOTICE,
  documentKeys,
  exportDocumentsList,
  generateDocumentSamples,
  getDocumentAnalytics,
  getDocumentCapabilities,
  getDocumentDetail,
  getDocumentTemplates,
  getDocuments,
  processDocument,
  reprocessDocument,
  reviewDocument,
  uploadDocument,
  type DocumentItem,
} from "@/lib/api/documents";
import {
  DOCUMENT_PAGE_SIZES,
  DOCUMENT_SORT_FIELDS,
  DOCUMENT_STATUSES,
  DOCUMENT_TYPES,
  DOCUMENT_VIEWS,
  documentListParamsFromState,
  type DocumentUrlState,
  type DocumentView,
} from "@/lib/data/documents";
import { formatDateTimeIST } from "@/lib/format";
import { cn } from "@/lib/utils";
import {
  DocumentLiveUpdate,
  DocumentNotice,
  EvidenceRows,
  confidenceLabel,
  formatBytes,
  humanize,
} from "./document-shared";

const VIEW_LABELS: Record<DocumentView, string> = {
  library: "Library",
  upload: "Upload",
  processing: "Processing",
  review: "Review",
  templates: "Templates",
  evidence: "Evidence",
};

function errorMessage(error: unknown, fallback: string): string {
  return error instanceof ApiError ? error.message : error instanceof Error ? error.message : fallback;
}

function statusFilterValue(status: string): string {
  return status || "all";
}

export function DocumentWorkspace({
  state,
  onStateChange,
}: {
  state: DocumentUrlState;
  onStateChange: (patch: Partial<DocumentUrlState>) => void;
}) {
  const queryClient = useQueryClient();
  const fallbackPolling = useFallbackPolling();
  const connection = useConnectionStatus();
  const liveActivity = useLiveActivity();
  const refetchInterval = fallbackPolling ? 15_000 : false;
  const listParams = useMemo(() => documentListParamsFromState(state), [state]);
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [reviewNotes, setReviewNotes] = useState<Record<string, string>>({});

  const analyticsQuery = useQuery({
    queryKey: documentKeys.analytics(),
    queryFn: getDocumentAnalytics,
    refetchInterval,
  });
  const capabilitiesQuery = useQuery({
    queryKey: documentKeys.capabilities(),
    queryFn: getDocumentCapabilities,
    staleTime: 60_000,
  });
  const templatesQuery = useQuery({
    queryKey: documentKeys.templates(),
    queryFn: getDocumentTemplates,
    staleTime: 60_000,
  });
  const listQuery = useQuery({
    queryKey: documentKeys.list(listParams),
    queryFn: () => getDocuments(listParams),
    refetchInterval,
  });
  const processingQuery = useQuery({
    queryKey: documentKeys.list({ page: 1, pageSize: 50, sortBy: "uploaded_at", sortOrder: "desc" }),
    queryFn: () => getDocuments({ page: 1, pageSize: 50, sortBy: "uploaded_at", sortOrder: "desc" }),
    enabled: state.view === "processing" || state.view === "evidence",
    refetchInterval,
  });
  const reviewQuery = useQuery({
    queryKey: documentKeys.list({ reviewStatus: "needs_review", page: 1, pageSize: 50, sortBy: "uploaded_at", sortOrder: "desc" }),
    queryFn: () => getDocuments({ reviewStatus: "needs_review", page: 1, pageSize: 50, sortBy: "uploaded_at", sortOrder: "desc" }),

    enabled: state.view === "review",
    refetchInterval,
  });
  const selectedDetailQuery = useQuery({
    queryKey: documentKeys.detail(state.documentId),
    queryFn: () => getDocumentDetail(state.documentId),
    enabled: state.view === "evidence" && state.documentId.length > 0,
    refetchInterval,
  });

  const invalidateDocuments = async () => {
    await queryClient.invalidateQueries({ queryKey: documentKeys.all });
  };

  const uploadMutation = useMutation({
    mutationFn: uploadDocument,
    onSuccess: async (document) => {
      setUploadFile(null);
      setUploadError(null);
      toast.success(`Uploaded ${document.original_filename}`);
      await invalidateDocuments();
      onStateChange({ view: "library", documentId: document.id, page: 1 });
    },
    onError: (error) => {
      const message = errorMessage(error, "Upload failed.");
      setUploadError(message);
      toast.error(message);
    },
  });

  const processMutation = useMutation({
    mutationFn: (documentId: string) => processDocument(documentId),
    onSuccess: async (result) => {
      toast.success(`Processing started for ${result.document.original_filename}`);
      await invalidateDocuments();
    },
    onError: (error) => toast.error(errorMessage(error, "Unable to process document.")),
  });

  const reprocessMutation = useMutation({
    mutationFn: (documentId: string) => reprocessDocument(documentId),
    onSuccess: async (result) => {
      toast.success(`Reprocessing started for ${result.document.original_filename}`);
      await invalidateDocuments();
    },
    onError: (error) => toast.error(errorMessage(error, "Unable to reprocess document.")),
  });

  const reviewMutation = useMutation({
    mutationFn: ({ documentId, reviewStatus, note }: { documentId: string; reviewStatus: string; note: string }) =>
      reviewDocument(documentId, { review_status: reviewStatus, note, actor_label: "workspace-user" }),
    onSuccess: async (result) => {
      toast.success(`Review updated for ${result.document.original_filename}`);
      await invalidateDocuments();
    },
    onError: (error) => toast.error(errorMessage(error, "Unable to update review.")),
  });

  const sampleMutation = useMutation({
    mutationFn: (template: string) => generateDocumentSamples({ template, count: 1 }),
    onSuccess: async (result) => {
      toast.success(`Generated ${result.generated} sample document${result.generated === 1 ? "" : "s"}`);
      await invalidateDocuments();
      onStateChange({ view: "library", page: 1 });
    },
    onError: (error) => toast.error(errorMessage(error, "Unable to generate sample document.")),
  });

  const analytics = analyticsQuery.data;
  const listData = listQuery.data;
  const processingItems = (processingQuery.data?.items ?? []).filter((item) =>
    ["uploaded", "queued", "processing", "failed"].includes(item.processing_status),
  );
  const reviewItems = reviewQuery.data?.items ?? [];
  const evidenceItems = processingQuery.data?.items ?? listData?.items ?? [];

  const activeError = listQuery.error ?? analyticsQuery.error;
  if (activeError && state.view === "library") {
    return (
      <div className="space-y-6">
        <PageHeader
          eyebrow="Document intelligence"
          title="Documents"
          description="Upload, process, review and export synthetic financial documents with deterministic evidence."
          badge={<Badge variant="primary"><FileSearch className="h-3 w-3" /> Phase 18</Badge>}
        />
        <DocumentNotice />
        <ErrorState title="Unable to load documents" message={errorMessage(activeError, "Check backend connectivity and try again.")} onRetry={() => void listQuery.refetch()} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Document intelligence"
        title="Documents"
        description="Authoritative document processing, extraction, validation, matching and evidence from PostgreSQL."
        badge={<Badge variant="primary"><FileSearch className="h-3 w-3" /> Phase 18</Badge>}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="secondary" size="sm" onClick={() => void invalidateDocuments()}>
              <RefreshCw className="h-4 w-4" /> Refresh
            </Button>
            <Button variant="secondary" size="sm" onClick={() => void exportDocumentsList().catch((error) => toast.error(errorMessage(error, "Export failed.")))}>
              <Download className="h-4 w-4" /> Export CSV
            </Button>
          </div>
        }
      />
      <DocumentNotice />
      <DocumentLiveUpdate items={liveActivity} connectionState={connection.state} />

      <div className="flex flex-wrap gap-2">
        {DOCUMENT_VIEWS.map((view) => (
          <Button
            key={view}
            variant={state.view === view ? "default" : "secondary"}
            size="sm"
            data-testid={`document-view-${view}`}
            onClick={() => onStateChange({ view, page: 1 })}
          >
            {VIEW_LABELS[view]}
          </Button>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard label="Total documents" value={String(analytics?.kpis.total_documents ?? 0)} caption="Authoritative document records" icon={FileSearch} loading={analyticsQuery.isLoading} />
        <KpiCard label="Processed" value={String(analytics?.kpis.processed ?? 0)} caption="Deterministic processing complete" icon={WandSparkles} accent="emerald" loading={analyticsQuery.isLoading} />
        <KpiCard label="Under review" value={String(analytics?.kpis.under_review ?? 0)} caption="Needs human review" icon={ShieldAlert} accent="amber" loading={analyticsQuery.isLoading} />
        <KpiCard label="Validation findings" value={String(analytics?.kpis.validation_findings ?? 0)} caption="Extraction and validation checks" icon={Filter} accent="indigo" loading={analyticsQuery.isLoading} />
      </div>

      {state.view === "library" ? (
        <Card data-testid="document-library">
          <CardHeader className="flex flex-row items-start justify-between gap-3">
            <div>
              <CardTitle>Document library</CardTitle>
              <CardDescription>Filter, review status, and open deterministic document details.</CardDescription>
            </div>
            <Badge variant="neutral">{listData?.total ?? 0} records</Badge>
          </CardHeader>
          <div className="grid gap-3 border-b border-border px-4 py-3 md:grid-cols-2 xl:grid-cols-6">
            <Input
              aria-label="Search documents"
              placeholder="Search filename or document"
              value={state.search}
              onChange={(event) => onStateChange({ search: event.target.value, page: 1 })}
            />
            <NativeSelect aria-label="Status filter" value={statusFilterValue(state.status)} onChange={(event) => onStateChange({ status: event.target.value === "all" ? "" : event.target.value, page: 1 })}>
              <option value="all">All statuses</option>
              {DOCUMENT_STATUSES.map((status) => <option key={status} value={status}>{humanize(status)}</option>)}
            </NativeSelect>
            <NativeSelect aria-label="Document type filter" value={state.documentType || "all"} onChange={(event) => onStateChange({ documentType: event.target.value === "all" ? "" : event.target.value, page: 1 })}>
              <option value="all">All types</option>
              {DOCUMENT_TYPES.map((type) => <option key={type} value={type}>{humanize(type)}</option>)}
            </NativeSelect>
            <NativeSelect aria-label="Sort by" value={state.sortBy} onChange={(event) => onStateChange({ sortBy: event.target.value, page: 1 })}>
              {DOCUMENT_SORT_FIELDS.map((field) => <option key={field} value={field}>{humanize(field)}</option>)}
            </NativeSelect>
            <NativeSelect aria-label="Sort order" value={state.sortOrder} onChange={(event) => onStateChange({ sortOrder: event.target.value === "asc" ? "asc" : "desc", page: 1 })}>
              <option value="desc">Descending</option>
              <option value="asc">Ascending</option>
            </NativeSelect>
            <NativeSelect aria-label="Page size" value={String(state.pageSize)} onChange={(event) => onStateChange({ pageSize: Number(event.target.value), page: 1 })}>
              {DOCUMENT_PAGE_SIZES.map((size) => <option key={size} value={size}>{size} / page</option>)}
            </NativeSelect>
          </div>
          <DataTable<DocumentItem>
            columns={[
              {
                id: "filename",
                header: "Document",
                cell: ({ row }) => (
                  <div className="min-w-0">
                    <Link href={`/documents/${encodeURIComponent(row.original.id)}?tab=overview`} className="font-medium text-primary hover:underline">
                      {row.original.original_filename}
                    </Link>
                    <p className="text-[11px] text-muted-foreground">{humanize(row.original.document_type || row.original.normalized_type)}</p>
                  </div>
                ),
              },
              { id: "status", header: "Processing", cell: ({ row }) => <StatusBadge status={row.original.processing_status} /> },
              { id: "review", header: "Review", cell: ({ row }) => <StatusBadge status={row.original.review_status || "not_reviewed"} /> },
              { id: "confidence", header: "Confidence", cell: ({ row }) => <span className="font-mono text-xs">{confidenceLabel(row.original.confidence)}</span> },
              { id: "uploaded", header: "Uploaded", cell: ({ row }) => <span className="text-xs text-muted-foreground">{formatDateTimeIST(row.original.uploaded_at)}</span> },
              {
                id: "actions",
                header: "Actions",
                cell: ({ row }) => (
                  <div className="flex items-center gap-2">
                    <Link href={`/documents/${encodeURIComponent(row.original.id)}?tab=overview`} className="text-xs font-medium text-primary hover:underline">Open</Link>
                    <button type="button" className="text-xs font-medium text-muted-foreground hover:text-foreground" onClick={() => onStateChange({ documentId: row.original.id, view: "evidence" })}>Evidence</button>
                  </div>
                ),
              },
            ]}
            data={listData?.items ?? []}
            getRowId={(row) => row.id}
            emptyMessage="No documents found."
            isLoading={listQuery.isLoading}
            page={state.page}
            pageSize={state.pageSize}
            total={listData?.total}
            onPageChange={(page) => onStateChange({ page })}
          />
        </Card>
      ) : null}
      {state.view === "upload" ? (
        <Card data-testid="document-upload">
          <CardHeader>
            <CardTitle>Upload document</CardTitle>
            <CardDescription>Files are treated as untrusted synthetic uploads and are never executed. Upload only synthetic demo files.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="rounded-card border border-warning/30 bg-warning/5 px-3 py-2 text-xs text-warning">
              <p className="font-medium">Untrusted synthetic uploads only</p>
              <p>{DOCUMENT_SYNTHETIC_NOTICE}</p>
            </div>
            <div className="flex flex-col gap-3 rounded-card border border-dashed border-border bg-secondary/30 p-6 text-center">
              <FileUp className="mx-auto h-8 w-8 text-muted-foreground" aria-hidden="true" />
              <div className="space-y-1">
                <p className="text-sm font-medium text-foreground">Drop a file or choose one to upload</p>
                <p className="text-xs text-muted-foreground">Supported formats: {(capabilitiesQuery.data?.supported_formats ?? ["pdf", "png", "jpg", "csv", "xlsx", "txt"]).join(", ")}</p>
              </div>
              <Input aria-label="Upload document file" type="file" onChange={(event) => { setUploadError(null); setUploadFile(event.target.files?.[0] ?? null); }} />
              {uploadFile ? <p className="text-xs text-muted-foreground">Selected: {uploadFile.name} ({formatBytes(uploadFile.size)})</p> : null}
              <div className="flex justify-center gap-2">
                <Button size="sm" disabled={!uploadFile || uploadMutation.isPending} onClick={() => { if (uploadFile) uploadMutation.mutate(uploadFile); }}>
                  {uploadMutation.isPending ? "Uploading..." : "Upload document"}
                </Button>
                <Button variant="secondary" size="sm" onClick={() => { setUploadFile(null); setUploadError(null); }}>Clear</Button>
              </div>
              {uploadError ? <p className="text-xs text-destructive" role="alert">{uploadError}</p> : null}
            </div>
          </CardContent>
        </Card>
      ) : null}

      {state.view === "processing" ? (
        <Card data-testid="document-processing">
          <CardHeader>
            <CardTitle>Processing queue</CardTitle>
            <CardDescription>Track deterministic extraction stages and reprocess failed or stale documents.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {processingQuery.isLoading ? <p className="text-sm text-muted-foreground">Loading processing documents...</p> : null}
            {!processingQuery.isLoading && processingItems.length === 0 ? <EmptyState title="No documents in processing" description="Uploaded and failed documents will appear here for processing." /> : null}
            {processingItems.map((item) => (
              <div key={item.id} className="flex flex-col gap-3 rounded-card border border-border p-3 sm:flex-row sm:items-center sm:justify-between">
                <div className="min-w-0 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Link href={`/documents/${encodeURIComponent(item.id)}`} className="font-medium text-primary hover:underline">{item.original_filename}</Link>
                    <StatusBadge status={item.processing_status} />
                    {item.processing_stage ? <Badge variant="neutral">{humanize(item.processing_stage)}</Badge> : null}
                  </div>
                  <p className="text-xs text-muted-foreground">{humanize(item.document_type || item.normalized_type)} · Uploaded {formatDateTimeIST(item.uploaded_at)}</p>
                  {item.failure_message ? <p className="text-xs text-destructive">{item.failure_message}</p> : null}
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button size="sm" variant="secondary" disabled={processMutation.isPending} onClick={() => processMutation.mutate(item.id)}>Process</Button>
                  <Button size="sm" variant="secondary" disabled={reprocessMutation.isPending} onClick={() => reprocessMutation.mutate(item.id)}>Reprocess</Button>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      ) : null}

      {state.view === "review" ? (
        <Card data-testid="document-review">
          <CardHeader>
            <CardTitle>Review queue</CardTitle>
            <CardDescription>Review extracted documents. Actions are recorded as deterministic review metadata.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {!reviewQuery.isLoading && reviewItems.length === 0 ? <EmptyState title="No documents need review" description="Documents marked for review will appear here." /> : null}
            {reviewItems.map((item) => (
              <div key={item.id} className="rounded-card border border-border p-3">
                <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
                  <div>
                    <Link href={`/documents/${encodeURIComponent(item.id)}?tab=validations`} className="font-medium text-primary hover:underline">{item.original_filename}</Link>
                    <div className="mt-1 flex flex-wrap gap-2">
                      <StatusBadge status={item.processing_status} />
                      <StatusBadge status={item.review_status || "needs_review"} />
                      <Badge variant="neutral">{item.validation_count ?? 0} findings</Badge>
                      <Badge variant="neutral">{item.match_count ?? 0} matches</Badge>
                    </div>
                  </div>
                  <span className="text-xs text-muted-foreground">{formatDateTimeIST(item.uploaded_at)}</span>
                </div>
                <div className="mt-3 grid gap-2 sm:grid-cols-[1fr_auto_auto_auto]">
                  <Input
                    aria-label={`Review note for ${item.original_filename}`}
                    placeholder="Review note"
                    value={reviewNotes[item.id] ?? ""}
                    onChange={(event) => setReviewNotes((current) => ({ ...current, [item.id]: event.target.value }))}
                  />
                  <Button size="sm" variant="secondary" disabled={reviewMutation.isPending} onClick={() => reviewMutation.mutate({ documentId: item.id, reviewStatus: "accepted", note: reviewNotes[item.id] ?? "Accepted after review." })}>Accept</Button>
                  <Button size="sm" variant="secondary" disabled={reviewMutation.isPending} onClick={() => reviewMutation.mutate({ documentId: item.id, reviewStatus: "in_review", note: reviewNotes[item.id] ?? "Marked in review." })}>In review</Button>
                  <Button size="sm" variant="secondary" disabled={reviewMutation.isPending} onClick={() => reviewMutation.mutate({ documentId: item.id, reviewStatus: "rejected", note: reviewNotes[item.id] ?? "Rejected during review." })}>Reject</Button>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      ) : null}

      {state.view === "templates" ? (
        <Card data-testid="document-templates">
          <CardHeader>
            <CardTitle>Sample templates</CardTitle>
            <CardDescription>Generate deterministic synthetic documents for testing extraction, validation and review flows.</CardDescription>
          </CardHeader>
          <CardContent className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {(templatesQuery.data?.templates ?? []).map((template) => (
              <div key={template.key} className="rounded-card border border-border p-4">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="font-medium text-foreground">{template.label}</p>
                    <p className="text-xs text-muted-foreground">{template.description}</p>
                  </div>
                  <Badge variant="neutral">{humanize(template.document_type)}</Badge>
                </div>
                <div className="mt-3 flex flex-wrap gap-1">
                  {(template.expected_fields ?? []).slice(0, 4).map((field) => <Badge key={field} variant="neutral">{humanize(field)}</Badge>)}
                </div>
                <Button className="mt-4 w-full" size="sm" variant="secondary" disabled={sampleMutation.isPending} onClick={() => sampleMutation.mutate(template.key)}>
                  Generate sample
                </Button>
              </div>
            ))}
            {!templatesQuery.isLoading && (templatesQuery.data?.templates.length ?? 0) === 0 ? <EmptyState title="No templates available" description="Template metadata was not returned by the backend." /> : null}
          </CardContent>
        </Card>
      ) : null}

      {state.view === "evidence" ? (
        <div className="grid gap-4 xl:grid-cols-[360px_minmax(0,1fr)]">
          <Card data-testid="document-evidence-list">
            <CardHeader>
              <CardTitle>Evidence documents</CardTitle>
              <CardDescription>Select a document to inspect extracted evidence and citations.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2">
              {evidenceItems.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  className={cn("w-full rounded-card border px-3 py-2 text-left transition-colors", state.documentId === item.id ? "border-primary bg-primary-soft/40" : "border-border hover:bg-muted/40")}
                  onClick={() => onStateChange({ documentId: item.id })}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate text-sm font-medium text-foreground">{item.original_filename}</span>
                    <StatusBadge status={item.processing_status} />
                  </div>
                  <p className="mt-1 text-[11px] text-muted-foreground">{item.match_count ?? 0} matches · {item.validation_count ?? 0} findings</p>
                </button>
              ))}
              {evidenceItems.length === 0 ? <EmptyState title="No documents available" description="Upload or generate a document to inspect evidence." /> : null}
            </CardContent>
          </Card>
          <Card data-testid="document-evidence-detail">
            <CardHeader>
              <CardTitle>Document evidence</CardTitle>
              <CardDescription>Evidence rows and citations are deterministic outputs from document processing.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {!state.documentId ? <EmptyState title="Select a document" description="Choose a document from the list to view evidence." /> : null}
              {selectedDetailQuery.isLoading ? <p className="text-sm text-muted-foreground">Loading evidence...</p> : null}
              {selectedDetailQuery.data ? (
                <>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="neutral">{selectedDetailQuery.data.original_filename}</Badge>
                    <StatusBadge status={selectedDetailQuery.data.processing_status} />
                    <Link href={`/documents/${encodeURIComponent(selectedDetailQuery.data.id)}?tab=evidence`} className="ml-auto text-xs font-medium text-primary hover:underline">Open full detail</Link>
                  </div>
                  <EvidenceRows rows={(selectedDetailQuery.data.evidence ?? []) as Array<Record<string, unknown>>} empty="No evidence rows were returned for this document." />
                </>
              ) : null}
            </CardContent>
          </Card>
        </div>
      ) : null}
    </div>
  );
}
