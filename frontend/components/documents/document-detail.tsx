"use client";

import Link from "next/link";
import { useMemo } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Download, FileText, RefreshCw } from "lucide-react";
import { toast } from "sonner";
import { DataTable } from "@/components/shared/data-table";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { StatusBadge } from "@/components/shared/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError } from "@/lib/api/client";
import {
  documentKeys,
  downloadDocumentFile,
  exportDocument,
  getDocumentAssistantContext,
  getDocumentDetail,
  processDocument,
  reprocessDocument,
} from "@/lib/api/documents";
import { formatDateTimeIST } from "@/lib/format";
import {
  DocumentAssistantPanel,
  DocumentNotice,
  EvidenceRows,
  RecordValue,
  confidenceLabel,
  formatBytes,
  formatRecordTime,
  humanize,
  safeHref,
} from "./document-shared";

const DETAIL_TABS = ["overview", "text", "tables", "fields", "validations", "evidence", "matches", "audit"] as const;
type DetailTab = (typeof DETAIL_TABS)[number];

function errorMessage(error: unknown, fallback: string): string {
  return error instanceof ApiError ? error.message : error instanceof Error ? error.message : fallback;
}

function parseTab(value: string | null): DetailTab {
  return DETAIL_TABS.includes((value ?? "") as DetailTab) ? (value as DetailTab) : "overview";
}

function asRows(value: unknown): Array<Record<string, unknown>> {
  return Array.isArray(value) ? (value.filter((item) => item && typeof item === "object") as Array<Record<string, unknown>>) : [];
}

function cellText(value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "string" || typeof value === "number" || typeof value === "boolean") return String(value);
  return JSON.stringify(value);
}

export function DocumentDetail({ documentId }: { documentId: string }) {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const queryClient = useQueryClient();
  const tab = parseTab(searchParams.get("tab"));
  const detailQuery = useQuery({ queryKey: documentKeys.detail(documentId), queryFn: () => getDocumentDetail(documentId), enabled: documentId.length > 0 });
  const assistantQuery = useQuery({ queryKey: documentKeys.assistantContext(documentId), queryFn: () => getDocumentAssistantContext(documentId), enabled: documentId.length > 0 });

  const invalidate = async () => { await queryClient.invalidateQueries({ queryKey: documentKeys.all }); };
  const processMutation = useMutation({ mutationFn: () => processDocument(documentId), onSuccess: async () => { toast.success("Processing started"); await invalidate(); }, onError: (error) => toast.error(errorMessage(error, "Unable to process document.")) });
  const reprocessMutation = useMutation({ mutationFn: () => reprocessDocument(documentId), onSuccess: async () => { toast.success("Reprocessing started"); await invalidate(); }, onError: (error) => toast.error(errorMessage(error, "Unable to reprocess document.")) });

  const detail = detailQuery.data;
  const rows = useMemo(() => {
    const extraction = detail?.extraction && typeof detail.extraction === "object"
      ? (detail.extraction as Record<string, unknown>)
      : {};
    return {
      pages: asRows(detail?.pages ?? extraction.pages),
      blocks: asRows(detail?.blocks ?? extraction.blocks),
      tables: asRows(detail?.tables ?? extraction.tables),
      fields: asRows(detail?.fields ?? extraction.fields),
      validations: asRows(detail?.validations ?? extraction.validations),
      evidence: asRows(detail?.evidence ?? extraction.evidence),
      matches: asRows(detail?.matches ?? extraction.matches),
      timeline: asRows(detail?.timeline ?? extraction.timeline),
      audit: asRows(detail?.audit ?? extraction.audit),
      chunks: asRows(detail?.chunks ?? extraction.chunks),
    };
  }, [detail]);


  if (detailQuery.error) {
    return <ErrorState title="Unable to load document" message={errorMessage(detailQuery.error, "The document could not be loaded.")} onRetry={() => void detailQuery.refetch()} />;
  }

  const setTab = (next: DetailTab) => {
    const params = new URLSearchParams(searchParams.toString());
    params.set("tab", next);
    router.replace(`${pathname}?${params.toString()}`, { scroll: false });
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Document intelligence"
        title={detail?.original_filename ?? "Document detail"}
        description="Deterministic extraction, validation, matching and evidence for a single synthetic document."
        badge={<Badge variant="primary"><FileText className="h-3 w-3" /> Detail</Badge>}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="secondary" size="sm" onClick={() => router.push("/documents")}><ArrowLeft className="h-4 w-4" /> Back</Button>
            <Button variant="secondary" size="sm" onClick={() => void detailQuery.refetch()}><RefreshCw className="h-4 w-4" /> Refresh</Button>
            {detail ? <Button variant="secondary" size="sm" onClick={() => void downloadDocumentFile(detail.id, detail.original_filename).catch((error) => toast.error(errorMessage(error, "Download failed.")))}><Download className="h-4 w-4" /> Download</Button> : null}
          </div>
        }
      />
      <DocumentNotice />

      {detail ? (
        <>
          <Card>
            <CardContent className="flex flex-col gap-4 p-4 lg:flex-row lg:items-start lg:justify-between">
              <div className="space-y-2">
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge status={detail.processing_status} />
                  <StatusBadge status={detail.review_status || "not_reviewed"} />
                  <Badge variant="neutral">{humanize(detail.document_type || detail.normalized_type)}</Badge>
                  <Badge variant="neutral">{confidenceLabel(detail.confidence)}</Badge>
                </div>
                <p className="text-xs text-muted-foreground">Uploaded {formatRecordTime(detail.uploaded_at)} · Processed {formatRecordTime(detail.processed_at)} · {formatBytes(detail.file_size)}</p>
                {detail.failure_message ? <p className="text-xs text-destructive">{detail.failure_message}</p> : null}
              </div>
              <div className="flex flex-wrap gap-2">
                <Button size="sm" variant="secondary" disabled={processMutation.isPending} onClick={() => processMutation.mutate()}>Process</Button>
                <Button size="sm" variant="secondary" disabled={reprocessMutation.isPending} onClick={() => reprocessMutation.mutate()}>Reprocess</Button>
                <Button size="sm" variant="secondary" onClick={() => void exportDocument(detail.id, "csv", `${detail.id}.csv`).catch((error) => toast.error(errorMessage(error, "Export failed.")))}>Export CSV</Button>
                <Button size="sm" variant="secondary" onClick={() => void exportDocument(detail.id, "xlsx", `${detail.id}.xlsx`).catch((error) => toast.error(errorMessage(error, "Export failed.")))}>Export XLSX</Button>
                <Button size="sm" variant="secondary" onClick={() => void exportDocument(detail.id, "pdf", `${detail.id}.pdf`).catch((error) => toast.error(errorMessage(error, "Export failed.")))}>Export PDF</Button>
              </div>
            </CardContent>
          </Card>

          <div className="flex flex-wrap gap-2">
            {DETAIL_TABS.map((value) => (
              <Button key={value} variant={tab === value ? "default" : "secondary"} size="sm" onClick={() => setTab(value)} data-testid={`document-tab-${value}`}>
                {humanize(value)}
              </Button>
            ))}
          </div>

          {tab === "overview" ? (
            <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_360px]">
              <Card>
                <CardHeader><CardTitle>Overview</CardTitle><CardDescription>Authoritative document metadata and processing summary.</CardDescription></CardHeader>
                <CardContent className="grid gap-3 sm:grid-cols-2">
                  <RecordValue label="Document ID" value={<span className="font-mono text-xs">{detail.id}</span>} />
                  <RecordValue label="Original filename" value={detail.original_filename} />
                  <RecordValue label="Type" value={humanize(detail.document_type || detail.normalized_type)} />
                  <RecordValue label="MIME type" value={detail.mime_type ?? "—"} />
                  <RecordValue label="Pages" value={detail.page_count ?? "—"} />
                  <RecordValue label="OCR engine" value={detail.ocr_engine ?? "—"} />
                  <RecordValue label="Extraction method" value={detail.text_extraction_method ?? "—"} />
                  <RecordValue label="Checksum" value={<span className="font-mono text-xs break-all">{detail.checksum ?? "—"}</span>} />
                </CardContent>
              </Card>
              <Card>
                <CardHeader><CardTitle>Summary</CardTitle><CardDescription>Deterministic counts from extraction and review.</CardDescription></CardHeader>
                <CardContent className="space-y-3">
                  <RecordValue label="Fields" value={rows.fields.length} />
                  <RecordValue label="Validations" value={rows.validations.length} />
                  <RecordValue label="Matches" value={rows.matches.length} />
                  <RecordValue label="Evidence rows" value={rows.evidence.length} />
                </CardContent>
              </Card>
            </div>
          ) : null}

          {tab === "text" ? (
            <Card>
              <CardHeader><CardTitle>Extracted text</CardTitle><CardDescription>Page and block text with deterministic citations where available.</CardDescription></CardHeader>
              <CardContent className="space-y-3">
                {rows.pages.length === 0 && rows.blocks.length === 0 ? <EmptyState title="No extracted text" description="Text extraction results were not returned for this document." /> : null}
                {rows.pages.map((page, index) => (
                  <div key={String(page.id ?? index)} className="rounded-card border border-border p-3">
                    <div className="mb-2 flex items-center gap-2"><Badge variant="neutral">Page {cellText(page.page_number ?? index + 1)}</Badge>{page.confidence ? <Badge variant="ai">{confidenceLabel(Number(page.confidence))}</Badge> : null}</div>
                    <p className="whitespace-pre-wrap text-sm text-muted-foreground">{cellText(page.text ?? page.content ?? page.extracted_text)}</p>
                  </div>
                ))}
                {rows.blocks.map((block, index) => (
                  <div key={String(block.id ?? index)} className="rounded-card border border-border p-3 text-sm text-muted-foreground">
                    <div className="mb-1 flex flex-wrap gap-2"><Badge variant="neutral">{humanize(cellText(block.block_type ?? block.type ?? "block"))}</Badge>{block.page_number ? <Badge variant="neutral">Page {cellText(block.page_number)}</Badge> : null}</div>
                    <p className="whitespace-pre-wrap">{cellText(block.text ?? block.content ?? block.value)}</p>
                  </div>
                ))}
              </CardContent>
            </Card>
          ) : null}

          {tab === "tables" ? (
            <Card>
              <CardHeader><CardTitle>Extracted tables</CardTitle><CardDescription>Structured table outputs from deterministic extraction.</CardDescription></CardHeader>
              <CardContent className="space-y-4">
                {rows.tables.length === 0 ? <EmptyState title="No tables extracted" description="No structured tables were returned." /> : null}
                {rows.tables.map((table, index) => {
                  const tableRows = Array.isArray(table.rows) ? (table.rows as Array<unknown>) : [];
                  const columns = Array.isArray(table.columns) ? (table.columns as Array<unknown>).map(String) : Object.keys((tableRows[0] && typeof tableRows[0] === "object" ? tableRows[0] : {}) as Record<string, unknown>);
                  const normalizedRows = tableRows.map((row) => (row && typeof row === "object" ? (row as Record<string, unknown>) : { value: row }));
                  return (
                    <div key={String(table.id ?? index)} className="space-y-2">
                      <div className="flex items-center gap-2"><Badge variant="neutral">Table {index + 1}</Badge>{table.page_number ? <Badge variant="neutral">Page {cellText(table.page_number)}</Badge> : null}</div>
                      <DataTable<Record<string, unknown>>
                        columns={(columns.length > 0 ? columns : ["value"]).map((column) => ({ id: column, header: humanize(column), cell: ({ row }) => <span className="text-xs text-muted-foreground">{cellText(row.original[column])}</span> }))}
                        data={normalizedRows}
                        getRowId={(_row, rowIndex) => `${index}-${rowIndex}`}
                        emptyMessage="No table rows"
                      />
                    </div>
                  );
                })}
              </CardContent>
            </Card>
          ) : null}

          {tab === "fields" ? (
            <Card>
              <CardHeader><CardTitle>Extracted fields</CardTitle><CardDescription>Normalized fields and confidence from deterministic extraction.</CardDescription></CardHeader>
              <DataTable<Record<string, unknown>>
                columns={[
                  { id: "field", header: "Field", cell: ({ row }) => <span className="font-medium">{humanize(cellText(row.original.field_name ?? row.original.name ?? row.original.key))}</span> },
                  { id: "value", header: "Value", cell: ({ row }) => <span className="text-xs text-muted-foreground">{cellText(row.original.normalized_value ?? row.original.value ?? row.original.extracted_value)}</span> },
                  { id: "confidence", header: "Confidence", cell: ({ row }) => <span className="font-mono text-xs">{confidenceLabel(typeof row.original.confidence === "number" ? row.original.confidence : undefined)}</span> },
                  { id: "page", header: "Page", cell: ({ row }) => <span className="text-xs text-muted-foreground">{cellText(row.original.page_number)}</span> },
                ]}
                data={rows.fields}
                getRowId={(_row, index) => String(_row.id ?? index)}
                emptyMessage="No extracted fields"
              />
            </Card>
          ) : null}

          {tab === "validations" ? (
            <Card>
              <CardHeader><CardTitle>Validation findings</CardTitle><CardDescription>Deterministic checks against extracted and normalized values.</CardDescription></CardHeader>
              <DataTable<Record<string, unknown>>
                columns={[
                  { id: "status", header: "Status", cell: ({ row }) => <StatusBadge status={cellText(row.original.status ?? row.original.severity ?? "info")} /> },
                  { id: "rule", header: "Rule", cell: ({ row }) => <span className="font-medium">{humanize(cellText(row.original.rule ?? row.original.code ?? row.original.field))}</span> },
                  { id: "message", header: "Message", cell: ({ row }) => <span className="text-xs text-muted-foreground">{cellText(row.original.message ?? row.original.detail ?? row.original.note)}</span> },
                ]}
                data={rows.validations}
                getRowId={(_row, index) => String(_row.id ?? index)}
                emptyMessage="No validation findings"
              />
            </Card>
          ) : null}

          {tab === "evidence" ? (
            <Card>
              <CardHeader><CardTitle>Evidence</CardTitle><CardDescription>Evidence rows and citations tied to extracted document content.</CardDescription></CardHeader>
              <CardContent><EvidenceRows rows={rows.evidence.length > 0 ? rows.evidence : rows.chunks} empty="No evidence rows were returned." /></CardContent>
            </Card>
          ) : null}

          {tab === "matches" ? (
            <Card>
              <CardHeader><CardTitle>Matches</CardTitle><CardDescription>Potential links to existing financial records. No records are mutated.</CardDescription></CardHeader>
              <DataTable<Record<string, unknown>>
                columns={[
                  { id: "type", header: "Type", cell: ({ row }) => <span className="font-medium">{humanize(cellText(row.original.entity_type ?? row.original.match_type ?? row.original.type))}</span> },
                  { id: "reference", header: "Reference", cell: ({ row }) => {
                    const href = safeHref(cellText(row.original.navigation_href ?? row.original.source_path ?? row.original.href));
                    const label = cellText(row.original.reference ?? row.original.entity_id ?? row.original.id);
                    return href ? <Link href={href} className="text-xs font-medium text-primary hover:underline">{label}</Link> : <span className="text-xs text-muted-foreground">{label}</span>;
                  } },
                  { id: "confidence", header: "Confidence", cell: ({ row }) => <span className="font-mono text-xs">{confidenceLabel(typeof row.original.confidence === "number" ? row.original.confidence : undefined)}</span> },
                  { id: "reason", header: "Reason", cell: ({ row }) => <span className="text-xs text-muted-foreground">{cellText(row.original.reason ?? row.original.note ?? row.original.match_reason)}</span> },
                ]}
                data={rows.matches}
                getRowId={(_row, index) => String(_row.id ?? index)}
                emptyMessage="No matches found"
              />
            </Card>
          ) : null}

          {tab === "audit" ? (
            <div className="grid gap-4 xl:grid-cols-2">
              <Card>
                <CardHeader><CardTitle>Timeline</CardTitle><CardDescription>Processing and review timeline events.</CardDescription></CardHeader>
                <CardContent className="space-y-2">
                  {rows.timeline.length === 0 ? <EmptyState title="No timeline events" description="Timeline events were not returned." /> : null}
                  {rows.timeline.map((event, index) => (
                    <div key={String(event.id ?? index)} className="rounded-card border border-border px-3 py-2">
                      <div className="flex flex-wrap items-center gap-2"><span className="text-sm font-medium">{humanize(cellText(event.event_type ?? event.label ?? event.status))}</span><span className="text-xs text-muted-foreground">{formatDateTimeIST(String(event.occurred_at ?? event.created_at ?? ""))}</span></div>
                      <p className="mt-1 text-xs text-muted-foreground">{cellText(event.detail ?? event.message ?? event.note)}</p>
                    </div>
                  ))}
                </CardContent>
              </Card>
              <Card>
                <CardHeader><CardTitle>Audit</CardTitle><CardDescription>Recorded audit entries for document operations.</CardDescription></CardHeader>
                <CardContent className="space-y-2">
                  {rows.audit.length === 0 ? <EmptyState title="No audit entries" description="Audit entries were not returned." /> : null}
                  {rows.audit.map((entry, index) => (
                    <div key={String(entry.id ?? index)} className="rounded-card border border-border px-3 py-2 text-xs text-muted-foreground">
                      <div className="flex flex-wrap items-center gap-2"><span className="font-medium text-foreground">{humanize(cellText(entry.action ?? entry.event_type ?? "audit"))}</span><span>{formatDateTimeIST(String(entry.created_at ?? entry.occurred_at ?? ""))}</span></div>
                      <p className="mt-1">{cellText(entry.detail ?? entry.message ?? entry.note)}</p>
                    </div>
                  ))}
                </CardContent>
              </Card>
            </div>
          ) : null}

          <DocumentAssistantPanel context={assistantQuery.data?.context ?? null} citations={assistantQuery.data?.citations ?? []} />
        </>
      ) : null}
    </div>
  );
}
