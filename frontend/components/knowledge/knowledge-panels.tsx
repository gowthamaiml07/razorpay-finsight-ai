"use client";

import { useState, type FormEvent, type ReactNode } from "react";
import { BadgeCheck, Database, FileSearch, RefreshCw, Search, ShieldCheck, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import {
  type EvaluationRun,
  type EvaluationRunRequest,
  type RAGAnswer,
  type RAGCapabilities,
  type RAGDiagnostics,
  type RAGQueryResult,
  type RAGEvidence,
  type RetrievalResult,
  type RetrievalRequest,
} from "@/lib/api/rag";
import {
  useCancelKnowledgeJob,
  useEmbeddingStatus,
  useExcludeKnowledgeSource,
  useIndexKnowledgeSource,
  useKnowledgeDiagnostics,
  useKnowledgeSources,
  useKnowledgeSummary,
  useKnowledgeChunks,
  useKnowledgeJobs,
  useKnowledgeWorkerStatus,
  useRAGCapabilities,
  useRAGDataset,
  useRAGDiagnostics,
  useRAGEvaluationCases,
  useRAGEvaluationRun,
  useRAGEvaluationRuns,
  useRAGQuery,
  useRAGRequest,
  useRAGRequestAnswer,
  useRAGRequestEvidence,
  useRAGRequests,
  useRAGRetrieve,
  useReindexKnowledgeSource,
  useRetryKnowledgeJob,
  useRunKnowledgeIndex,
  useRunRAGEvaluation,
} from "@/lib/rag/queries";
import { asArray, asRecord, percent, statusVariant, textValue } from "@/lib/rag/display";

type PanelProps = { canRead: boolean };

function MetricCard({ label, value, note, tone = "primary" }: { label: string; value: string; note: string; tone?: "primary" | "ai" | "success" }) {
  return (
    <Card className="p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-[11px] font-semibold uppercase tracking-[0.1em] text-muted-foreground">{label}</p>
          <p className={`mt-2 text-2xl font-semibold tabular-nums ${tone === "ai" ? "text-accent" : tone === "success" ? "text-success" : "text-foreground"}`}>{value}</p>
          <p className="mt-1 truncate text-[11px] text-muted-foreground">{note}</p>
        </div>
        <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-muted text-muted-foreground">
          {tone === "ai" ? <Sparkles className="h-4 w-4" /> : tone === "success" ? <BadgeCheck className="h-4 w-4" /> : <Database className="h-4 w-4" />}
        </span>
      </div>
    </Card>
  );
}

function CardState({ error, retry, children }: { error: unknown; retry: () => void; children: ReactNode }) {
  if (error) {
    return <ErrorState title="Knowledge data is unavailable" message={error instanceof Error ? error.message : "The request failed."} onRetry={retry} />;
  }
  return <>{children}</>;
}

function KnowledgeOverviewPanel({ canRead }: PanelProps) {
  const summary = useKnowledgeSummary();
  const embedding = useEmbeddingStatus();
  const worker = useKnowledgeWorkerStatus();
  const indexRun = useRunKnowledgeIndex();

  if (!canRead) return <EmptyState title="Read access required" description="Your role does not include knowledge:read. No index or evidence data is shown." />;

  return (
    <CardState error={summary.error} retry={() => void summary.refetch()}>
      <div className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <MetricCard label="Sources" value={String(summary.data?.source_count ?? 0)} note={`${summary.data?.stale_chunks ?? 0} stale chunks`} />
          <MetricCard label="Chunks" value={String(summary.data?.chunk_count ?? 0)} note={`${summary.data?.embedding_count ?? 0} embedded`} tone="ai" />
          <MetricCard label="Verified coverage" value={percent(summary.data?.verified_coverage ?? 0)} note="Authoritative records only" tone="success" />
          <MetricCard label="Citation validity" value={percent(summary.data?.citation_validation_rate ?? 0)} note={`${summary.data?.retrieval_requests ?? 0} retrieval requests`} tone="success" />
        </div>
        <div className="grid gap-4 lg:grid-cols-3">
          <Card>
            <CardHeader>
              <CardTitle>Index pipeline</CardTitle>
              <CardDescription>Deterministic Gemini embeddings with bounded local fallback.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-[11px]">
              <div className="flex justify-between gap-3"><span className="text-muted-foreground">Embedding model</span><span className="font-medium text-foreground">{embedding.data?.model ?? "—"}</span></div>
              <div className="flex justify-between gap-3"><span className="text-muted-foreground">Vector backend</span><span className="font-medium text-foreground">{embedding.data?.vector_backend ?? "—"}</span></div>
              <div className="flex justify-between gap-3"><span className="text-muted-foreground">Completed embeddings</span><span className="font-medium tabular-nums text-foreground">{embedding.data?.completed ?? 0}</span></div>
              <div className="flex justify-between gap-3"><span className="text-muted-foreground">Pending jobs</span><span className="font-medium tabular-nums text-foreground">{summary.data?.pending_jobs ?? 0}</span></div>
              <Button size="sm" variant="outline" disabled={indexRun.isPending} onClick={() => indexRun.mutate({ limit: 80, force: false })}>
                <RefreshCw className={`h-3.5 w-3.5 ${indexRun.isPending ? "animate-spin" : ""}`} /> Queue source discovery
              </Button>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Retrieval quality</CardTitle>
              <CardDescription>Measured from persisted RAG request history.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-[11px]">
              <div className="flex justify-between gap-3"><span className="text-muted-foreground">Average retrieval</span><span className="font-medium tabular-nums text-foreground">{Math.round(summary.data?.average_retrieval_ms ?? 0)} ms</span></div>
              <div className="flex justify-between gap-3"><span className="text-muted-foreground">Index storage</span><span className="font-medium tabular-nums text-foreground">{Math.round((summary.data?.index_storage_bytes ?? 0) / 1024)} KB</span></div>
              <div className="flex justify-between gap-3"><span className="text-muted-foreground">Failed jobs</span><span className="font-medium tabular-nums text-foreground">{summary.data?.failed_jobs ?? 0}</span></div>
              <div className="flex justify-between gap-3"><span className="text-muted-foreground">App version</span><span className="font-medium text-foreground">{summary.data?.app_version ?? "—"}</span></div>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Background worker</CardTitle>
              <CardDescription>Committed-outbox indexing jobs.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-[11px]">
              <div className="flex justify-between gap-3"><span className="text-muted-foreground">Worker state</span><Badge variant={statusVariant(textValue(worker.data?.state ?? worker.data?.status))}>{textValue(worker.data?.state ?? worker.data?.status ?? "unknown")}</Badge></div>
              <div className="flex justify-between gap-3"><span className="text-muted-foreground">Queue depth</span><span className="font-medium tabular-nums text-foreground">{textValue(worker.data?.queue_depth ?? worker.data?.queued ?? 0)}</span></div>
              <div className="flex justify-between gap-3"><span className="text-muted-foreground">Last job</span><span className="font-medium text-foreground">{textValue(worker.data?.last_job_at ?? "—")}</span></div>
              <p className="leading-relaxed text-muted-foreground">Events are published only after database commit. Index refresh never mutates source financial records.</p>
            </CardContent>
          </Card>
        </div>
      </div>
    </CardState>
  );
}

function KnowledgeSourcesPanel({ canRead }: PanelProps) {
  const [search, setSearch] = useState("");
  const [sourceType, setSourceType] = useState("");
  const [status, setStatus] = useState("");
  const [selectedId, setSelectedId] = useState("");
  const [jobStatus, setJobStatus] = useState("");
  const sources = useKnowledgeSources({ search, source_type: sourceType, status, page: 1, page_size: 50 });
  const selectedSourceId = selectedId || sources.data?.items[0]?.id || "";
  const chunks = useKnowledgeChunks(selectedSourceId, { page: 1, page_size: 25 });
  const jobs = useKnowledgeJobs({ status: jobStatus, page: 1, page_size: 25 });
  const indexSource = useIndexKnowledgeSource();
  const reindexSource = useReindexKnowledgeSource();
  const excludeSource = useExcludeKnowledgeSource();
  const retryJob = useRetryKnowledgeJob();
  const cancelJob = useCancelKnowledgeJob();

  if (!canRead) return <EmptyState title="Read access required" description="Your role does not include knowledge:read. Source and chunk content is hidden." />;

  return (
    <CardState error={sources.error} retry={() => void sources.refetch()}>
      <div className="space-y-4">
        <Card>
          <CardHeader>
            <CardTitle>Source library</CardTitle>
            <CardDescription>Authoritative database records and excluded untrusted document evidence.</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid gap-2 md:grid-cols-[1fr_180px_180px]">
              <Input aria-label="Search knowledge sources" placeholder="Search title or reference" value={search} onChange={(event) => setSearch(event.target.value)} />
              <NativeSelect aria-label="Source type" value={sourceType} onChange={(event) => setSourceType(event.target.value)}>
                <option value="">All source types</option>
                {["invoice", "settlement_summary", "reconciliation_explanation", "document"].map((item) => <option key={item} value={item}>{item}</option>)}
              </NativeSelect>
              <NativeSelect aria-label="Index status" value={status} onChange={(event) => setStatus(event.target.value)}>
                <option value="">All statuses</option>
                <option value="completed">Completed</option>
                <option value="queued">Queued</option>
                <option value="failed">Failed</option>
                <option value="excluded">Excluded</option>
              </NativeSelect>
            </div>
            <div className="thin-scrollbar mt-4 max-h-[320px] divide-y divide-border overflow-y-auto rounded-lg border border-border">
              {sources.data?.items.length ? sources.data.items.map((source) => (
                <button
                  key={source.id}
                  type="button"
                  onClick={() => setSelectedId(source.id)}
                  className={`flex w-full items-center justify-between gap-3 px-3 py-2.5 text-left transition-colors hover:bg-muted/50 ${selectedSourceId === source.id ? "bg-primary-soft/60" : ""}`}
                  data-testid="knowledge-source-row"
                >
                  <span className="min-w-0">
                    <span className="block truncate text-xs font-medium text-foreground">{source.title}</span>
                    <span className="block truncate font-mono text-[10px] text-muted-foreground">{source.source_ref}</span>
                  </span>
                  <span className="flex shrink-0 items-center gap-2">
                    <Badge variant={statusVariant(source.index_status)}>{source.index_status}</Badge>
                    <span className="text-[10px] tabular-nums text-muted-foreground">{source.chunk_count} chunks</span>
                  </span>
                </button>
              )) : <div className="p-6 text-center text-xs text-muted-foreground">No sources match these filters.</div>}
            </div>
          </CardContent>
        </Card>
        <div className="grid gap-4 xl:grid-cols-2">
          <Card>
            <CardHeader className="flex-row items-start justify-between gap-3">
              <div>
                <CardTitle>Chunk evidence</CardTitle>
                <CardDescription>{selectedSourceId || "Select a source"} · deterministic financial references.</CardDescription>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button size="sm" variant="outline" disabled={!selectedSourceId || indexSource.isPending} onClick={() => indexSource.mutate(selectedSourceId)}>Index</Button>
                <Button size="sm" variant="secondary" disabled={!selectedSourceId || reindexSource.isPending} onClick={() => reindexSource.mutate(selectedSourceId)}>Reindex</Button>
                <Button size="sm" variant="ghost" disabled={!selectedSourceId || excludeSource.isPending} onClick={() => excludeSource.mutate(selectedSourceId)}>Exclude</Button>
              </div>
            </CardHeader>
            <CardContent>
              <div className="thin-scrollbar max-h-[360px] space-y-2 overflow-y-auto">
                {chunks.data?.items.length ? chunks.data.items.map((chunk) => (
                  <div key={chunk.id} className="rounded-lg border border-border bg-muted/30 p-3" data-testid="knowledge-chunk">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <Badge variant={chunk.untrusted ? "danger" : "success"}>{chunk.source_authority}</Badge>
                      <span className="text-[10px] tabular-nums text-muted-foreground">#{chunk.chunk_index} · {chunk.chunk_size} chars</span>
                    </div>
                    <p className="mt-2 line-clamp-4 text-[11px] leading-relaxed text-foreground">{chunk.content}</p>
                    <div className="mt-2 flex flex-wrap gap-1">
                      {chunk.financial_refs.slice(0, 6).map((ref) => <Badge key={ref} variant="primary" className="font-mono text-[9px]">{ref}</Badge>)}
                    </div>
                  </div>
                )) : <EmptyState title="No chunks indexed" description="This source has no accepted chunks yet. Queue indexing to generate deterministic embeddings." icon={FileSearch} />}
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="flex-row items-start justify-between gap-3">
              <div>
                <CardTitle>Indexing jobs</CardTitle>
                <CardDescription>Retryable committed-outbox work items.</CardDescription>
              </div>
              <NativeSelect aria-label="Job status" value={jobStatus} onChange={(event) => setJobStatus(event.target.value)} className="h-8 text-xs">
                <option value="">All jobs</option>
                <option value="queued">Queued</option>
                <option value="running">Running</option>
                <option value="completed">Completed</option>
                <option value="failed">Failed</option>
              </NativeSelect>
            </CardHeader>
            <CardContent>
              <div className="thin-scrollbar max-h-[360px] divide-y divide-border overflow-y-auto rounded-lg border border-border">
                {jobs.data?.items.length ? jobs.data.items.map((job) => (
                  <div key={job.id} className="flex items-center justify-between gap-3 p-3" data-testid="knowledge-job">
                    <div className="min-w-0">
                      <p className="truncate font-mono text-[10px] text-foreground">{job.id}</p>
                      <p className="mt-1 text-[10px] text-muted-foreground">{job.action} · {job.progress_current}/{job.progress_total || "—"}</p>
                    </div>
                    <div className="flex shrink-0 items-center gap-2">
                      <Badge variant={statusVariant(job.status)}>{job.status}</Badge>
                      {job.status === "failed" ? <Button size="sm" variant="secondary" disabled={retryJob.isPending} onClick={() => retryJob.mutate(job.id)}>Retry</Button> : null}
                      {["queued", "running"].includes(job.status) ? <Button size="sm" variant="ghost" disabled={cancelJob.isPending} onClick={() => cancelJob.mutate(job.id)}>Cancel</Button> : null}
                    </div>
                  </div>
                )) : <div className="p-6 text-center text-xs text-muted-foreground">No indexing jobs.</div>}
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </CardState>
  );
}

function EvidenceCards({ items }: { items: RAGEvidence[] }) {
  if (!items.length) return <EmptyState title="No evidence selected" description="Retrieval did not return accepted evidence for this query." icon={Search} />;
  return (
    <div className="thin-scrollbar max-h-[420px] space-y-2 overflow-y-auto" data-testid="rag-evidence-list">
      {items.map((item) => (
        <div key={item.evidence_id} className="rounded-lg border border-border bg-muted/30 p-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="ai">#{item.rank}</Badge>
              <span className="text-xs font-medium text-foreground">{item.title}</span>
              <Badge variant={item.untrusted ? "danger" : statusVariant(item.verification_status)}>{item.verification_status}</Badge>
            </div>
            <span className="text-[10px] tabular-nums text-muted-foreground">score {item.score.toFixed(4)}</span>
          </div>
          <p className="mt-2 line-clamp-4 font-mono text-[10px] leading-relaxed text-muted-foreground">{item.excerpt}</p>
          <div className="mt-2 flex flex-wrap gap-1">
            {item.financial_refs.slice(0, 6).map((ref) => <Badge key={ref} variant="primary" className="font-mono text-[9px]">{ref}</Badge>)}
            <Badge variant="neutral" className="font-mono text-[9px]">{item.citation.source_type} · {item.citation.source_ref}</Badge>
          </div>
        </div>
      ))}
    </div>
  );
}

function RetrievalSummary({ result }: { result: RetrievalResult }) {
  return (
    <div className="grid gap-2 sm:grid-cols-3 xl:grid-cols-6">
      {[
        ["Intent", result.intent],
        ["Strategy", result.strategy],
        ["Candidates", String(result.candidate_count)],
        ["Exact matches", String(result.exact_count)],
        ["Vector hits", String(result.vector_count)],
        ["Retrieval ms", String(result.retrieval_ms)],
      ].map(([label, value]) => (
        <div key={label} className="rounded-lg border border-border bg-muted/30 p-2.5">
          <p className="text-[10px] uppercase tracking-wide text-muted-foreground">{label}</p>
          <p className="mt-1 truncate text-xs font-semibold tabular-nums text-foreground">{value}</p>
        </div>
      ))}
    </div>
  );
}

function RetrievalAnswer({ result }: { result: RAGQueryResult }) {
  const validation = asRecord(result.validation);
  return (
    <div className="space-y-3" data-testid="rag-answer-card">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Badge variant={statusVariant(result.answer_status)}>{result.answer_status}</Badge>
        <span className="text-[10px] text-muted-foreground">{result.provider_model ?? "no provider"} · {result.generation_ms} ms</span>
      </div>
      <div>
        <p className="text-sm font-medium text-foreground">{result.answer_summary}</p>
        <p className="mt-2 whitespace-pre-wrap text-[11px] leading-relaxed text-muted-foreground">{result.detailed_explanation}</p>
      </div>
      {result.findings.length ? (
        <div className="space-y-2">
          <p className="text-[10px] font-semibold uppercase tracking-wide text-foreground">Evidence findings</p>
          {result.findings.map((finding, index) => (
            <div key={`${finding.claim}-${index}`} className="rounded-lg border border-border bg-muted/30 p-2.5">
              <p className="text-[11px] leading-relaxed text-foreground">{finding.claim}</p>
              <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                {finding.amount_paise !== null ? <Badge variant="primary" className="tabular-nums">{finding.amount_paise} paise</Badge> : null}
                {finding.financial_reference ? <Badge variant="ai" className="font-mono text-[9px]">{finding.financial_reference}</Badge> : null}
                {finding.evidence_ids.map((id) => <Badge key={id} variant="neutral" className="font-mono text-[9px]">{id.slice(0, 8)}</Badge>)}
              </div>
            </div>
          ))}
        </div>
      ) : null}
      <div className="grid gap-2 sm:grid-cols-3">
        <div className="rounded-lg border border-border p-2.5 text-[10px]"><span className="text-muted-foreground">Citations</span><p className="mt-1 font-semibold tabular-nums text-foreground">{result.citations.length}</p></div>
        <div className="rounded-lg border border-border p-2.5 text-[10px]"><span className="text-muted-foreground">Citation valid</span><p className="mt-1 font-semibold text-foreground">{textValue(validation.citation_valid)}</p></div>
        <div className="rounded-lg border border-border p-2.5 text-[10px]"><span className="text-muted-foreground">Unsupported claims</span><p className="mt-1 font-semibold tabular-nums text-foreground">{asArray(validation.unsupported_claims).length}</p></div>
      </div>
      {result.limitations.length ? (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-[10px] leading-relaxed text-foreground">
          <p className="font-semibold">Limitations</p>
          {result.limitations.map((item) => <p key={item} className="mt-1">{item}</p>)}
        </div>
      ) : null}
    </div>
  );
}

function KnowledgeRetrievalPanel({ canRead }: PanelProps) {
  const [question, setQuestion] = useState("Explain the latest settlement payout and processing fees using authoritative evidence.");
  const [strategy, setStrategy] = useState<RetrievalRequest["strategy"]>("auto");
  const [topK, setTopK] = useState(8);
  const [financialRef, setFinancialRef] = useState("");
  const [sourceType, setSourceType] = useState("");
  const [verification, setVerification] = useState<"verified" | "unverified" | "any">("verified");
  const [retrieval, setRetrieval] = useState<RetrievalResult | null>(null);
  const [answer, setAnswer] = useState<RAGQueryResult | null>(null);
  const retrieve = useRAGRetrieve();
  const generate = useRAGQuery();

  if (!canRead) return <EmptyState title="Read access required" description="Your role does not include knowledge:read. Retrieval is unavailable." />;

  function payload(): RetrievalRequest {
    return {
      question: question.trim(),
      strategy,
      top_k: topK,
      filters: {
        verification_status: verification,
        currency: "INR",
        financial_ref: financialRef.trim() || null,
        source_type: sourceType || null,
      },
    };
  }

  function submit(event: FormEvent, mode: "retrieve" | "answer") {
    event.preventDefault();
    if (question.trim().length < 3) return;
    setAnswer(null);
    if (mode === "retrieve") {
      retrieve.mutate(payload(), {
        onSuccess: (result) => {
          setRetrieval(result);
          toast.success("Evidence retrieved", { description: `${result.selected_count} chunks · ${result.retrieval_ms} ms` });
        },
      });
      return;
    }
    generate.mutate(payload(), {
      onSuccess: (result) => {
        setAnswer(result);
        setRetrieval(null);
      },
    });
  }

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Retrieval playground</CardTitle>
          <CardDescription>Read-only hybrid retrieval with exact references, deterministic tools and Gemini explanation.</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={(event) => submit(event, "answer")} className="space-y-3">
            <Input aria-label="RAG question" value={question} onChange={(event) => setQuestion(event.target.value)} maxLength={4000} />
            <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-5">
              <NativeSelect aria-label="Retrieval strategy" value={strategy} onChange={(event) => setStrategy(event.target.value as RetrievalRequest["strategy"])}>
                {["auto", "exact", "keyword", "semantic", "hybrid"].map((item) => <option key={item} value={item}>{item}</option>)}
              </NativeSelect>
              <NativeSelect aria-label="Verification filter" value={verification} onChange={(event) => setVerification(event.target.value as typeof verification)}>
                <option value="verified">verified</option>
                <option value="any">any</option>
                <option value="unverified">unverified</option>
              </NativeSelect>
              <NativeSelect aria-label="Top K" value={topK} onChange={(event) => setTopK(Number(event.target.value))}>
                {[5, 8, 12, 20].map((item) => <option key={item} value={item}>top {item}</option>)}
              </NativeSelect>
              <Input aria-label="Financial reference filter" placeholder="SIMSET / SIMPAY ref" value={financialRef} onChange={(event) => setFinancialRef(event.target.value)} />
              <Input aria-label="Source type filter" placeholder="settlement_summary" value={sourceType} onChange={(event) => setSourceType(event.target.value)} />
            </div>
            <div className="flex flex-wrap gap-2">
              <Button type="button" variant="secondary" size="sm" disabled={retrieve.isPending} onClick={(event) => submit(event, "retrieve")}>
                {retrieve.isPending ? "Retrieving…" : "Retrieve evidence"}
              </Button>
              <Button type="submit" size="sm" disabled={generate.isPending}>
                {generate.isPending ? "Generating…" : "Generate RAG answer"}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
      {retrieval ? (
        <div className="space-y-4" data-testid="rag-retrieval-result">
          <Card><CardContent className="pt-5"><RetrievalSummary result={retrieval} /></CardContent></Card>
          <div className="grid gap-4 xl:grid-cols-2">
            <Card>
              <CardHeader><CardTitle>Selected evidence</CardTitle><CardDescription>Ranked chunks with citation architecture.</CardDescription></CardHeader>
              <CardContent><EvidenceCards items={retrieval.evidence} /></CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle>Exact matches and tools</CardTitle><CardDescription>Authoritative DB records and deterministic calculations.</CardDescription></CardHeader>
              <CardContent className="space-y-3">
                {retrieval.exact_matches.length ? retrieval.exact_matches.map((item) => (
                  <div key={`${item.entity_type}-${item.entity_id}`} className="rounded-lg border border-border bg-muted/30 p-2.5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <Badge variant="primary">{item.entity_type}</Badge>
                      <span className="font-mono text-[10px] text-foreground">{item.reference}</span>
                    </div>
                    <p className="mt-1 break-all font-mono text-[10px] text-muted-foreground">{item.entity_id}</p>
                  </div>
                )) : <p className="text-[11px] text-muted-foreground">No exact reference match.</p>}
                {retrieval.deterministic_tool_outputs.map((item, index) => (
                  <div key={index} className="rounded-lg border border-indigo-200 bg-ai-soft/40 p-2.5">
                    <p className="text-[10px] font-semibold text-ai">{textValue(item.tool)}</p>
                    <pre className="mt-1 max-h-40 overflow-auto whitespace-pre-wrap font-mono text-[10px] leading-relaxed text-foreground">{JSON.stringify(item.result ?? {}, null, 2)}</pre>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>
        </div>
      ) : null}
      {answer ? (
        <Card data-testid="rag-answer-result">
          <CardHeader><CardTitle>Grounded answer</CardTitle><CardDescription>Generated text is never an authoritative financial calculation.</CardDescription></CardHeader>
          <CardContent><RetrievalAnswer result={answer} /></CardContent>
        </Card>
      ) : null}
    </div>
  );
}

function KnowledgeAnswersPanel({ canRead }: PanelProps) {
  const [selectedId, setSelectedId] = useState("");
  const requests = useRAGRequests({ page: 1, page_size: 30 });
  const selectedRequestId = selectedId || requests.data?.items[0]?.id || "";
  const request = useRAGRequest(selectedRequestId);
  const evidence = useRAGRequestEvidence(selectedRequestId);
  const answer = useRAGRequestAnswer(selectedRequestId);

  if (!canRead) return <EmptyState title="Read access required" description="Your role does not include knowledge:read. RAG history is hidden." />;

  const answerData: RAGAnswer | undefined = answer.data ?? undefined;
  const answerPayload = asRecord(answerData?.answer);

  return (
    <CardState error={requests.error} retry={() => void requests.refetch()}>
      <div className="grid gap-4 xl:grid-cols-[360px_1fr]">
        <Card>
          <CardHeader><CardTitle>RAG request history</CardTitle><CardDescription>Persisted merchant-scoped requests.</CardDescription></CardHeader>
          <CardContent>
            <div className="thin-scrollbar max-h-[520px] divide-y divide-border overflow-y-auto rounded-lg border border-border">
              {requests.data?.items.length ? requests.data.items.map((item) => (
                <button key={item.id} type="button" onClick={() => setSelectedId(item.id)} className={`w-full p-3 text-left transition-colors hover:bg-muted/50 ${selectedRequestId === item.id ? "bg-primary-soft/60" : ""}`}
>
                  <p className="line-clamp-2 text-[11px] font-medium text-foreground">{item.question}</p>
                  <div className="mt-1.5 flex flex-wrap items-center gap-2">
                    <Badge variant={statusVariant(item.status)}>{item.status}</Badge>
                    <span className="text-[10px] text-muted-foreground">{item.intent} · {item.strategy}</span>
                  </div>
                </button>
              )) : <EmptyState title="No RAG requests" description="Generate an answer from the retrieval playground to populate history." icon={Sparkles} />}
            </div>
          </CardContent>
        </Card>
        <div className="space-y-4">
          <Card>
            <CardHeader><CardTitle>Request trace</CardTitle><CardDescription>{selectedRequestId || "Select a request"}</CardDescription>
</CardHeader>
            <CardContent className="grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
              {[
                ["Intent", request.data?.intent],
                ["Strategy", request.data?.strategy],
                ["Candidates", request.data?.candidate_count],
                ["Retrieval ms", request.data?.retrieval_ms],
              ].map(([label, value]) => (
                <div key={label} className="rounded-lg border border-border p-2.5">
                  <p className="text-[10px] uppercase tracking-wide text-muted-foreground">{label}</p>
                  <p className="mt-1 truncate text-xs font-semibold text-foreground">{textValue(value)}</p>
                </div>
              ))}
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>Stored answer</CardTitle><CardDescription>Validation state and generated findings.</CardDescription></CardHeader>
            <CardContent>
              {answerData ? (
                <div className="space-y-3" data-testid="rag-stored-answer">
                  <Badge variant={statusVariant(answerData.status)}>{answerData.status}</Badge>
                  <p className="text-xs font-medium text-foreground">{textValue(answerPayload.answer_summary)}</p>
                  <p className="whitespace-pre-wrap text-[11px] leading-relaxed text-muted-foreground">{textValue(answerPayload.detailed_explanation)}</p>
                  <div className="grid gap-2 sm:grid-cols-3">
                    <div className="rounded-lg border border-border p-2 text-[10px]"><span className="text-muted-foreground">Prompt</span><p className="mt-1 font-medium text-foreground">{answerData.prompt_version}</p></div>
                    <div className="rounded-lg border border-border p-2 text-[10px]"><span className="text-muted-foreground">Citations valid</span><p className="mt-1 font-medium text-foreground">{textValue(asRecord(answerData.validation).citation_valid)}</p></div>
                    <div className="rounded-lg border border-border p-2 text-[10px]"><span className="text-muted-foreground">Model</span><p className="mt-1 truncate font-medium text-foreground">{textValue(answerData.provider_model)}</p></div>
                  </div>
                </div>
              ) : <EmptyState title="No stored answer" description="This request did not produce an accepted answer." icon={FileSearch} />}
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>Request evidence</CardTitle><CardDescription>Exact chunks associated with the retrieval.</CardDescription></CardHeader>
            <CardContent><EvidenceCards items={evidence.data?.items ?? []} /></CardContent>
          </Card>
        </div>
      </div>
    </CardState>
  );
}

function MetricRows({ metrics }: { metrics: Record<string, unknown> }) {
  const entries = Object.entries(metrics);
  if (!entries.length) return <p className="text-[11px] text-muted-foreground">No metrics recorded.</p>;
  return (
    <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
      {entries.map(([key, value]) => (
        <div key={key} className="rounded-lg border border-border bg-muted/30 p-2.5">
          <p className="truncate text-[10px] uppercase tracking-wide text-muted-foreground">{key}</p>
          <p className="mt-1 truncate text-xs font-semibold tabular-nums text-foreground">{typeof value === "number" ? String(value) : textValue(value)}</p>
        </div>
      ))}
    </div>
  );
}

function KnowledgeEvaluationPanel({ canRead }: PanelProps) {
  const [providerMode, setProviderMode] = useState<"mock" | "live">("mock");
  const [strategy, setStrategy] = useState<NonNullable<EvaluationRunRequest["strategy"]> | "">("");
  const [limit, setLimit] = useState(24);
  const [selectedRunId, setSelectedRunId] = useState("");
  const dataset = useRAGDataset();
  const runs = useRAGEvaluationRuns({ page: 1, page_size: 30 });
  const activeRunId = selectedRunId || runs.data?.items[0]?.id || "";
  const selected = useRAGEvaluationRun(activeRunId);
  const cases = useRAGEvaluationCases(activeRunId, { page: 1, page_size: 100 });
  const evaluation = useRunRAGEvaluation();

  if (!canRead) return <EmptyState title="Read access required" description="Your role does not include knowledge:read. Evaluation results are hidden." />;

  const activeRun: EvaluationRun | undefined = selected.data ?? runs.data?.items.find((item) => item.id === activeRunId);
  const liveInvalid = providerMode === "live" && limit > 12;

  return (
    <CardState error={dataset.error} retry={() => void dataset.refetch()}>
      <div className="space-y-4">
        <Card>
          <CardHeader><CardTitle>Evaluation harness</CardTitle><CardDescription>Deterministic 24-case dataset with bounded live provider mode.</CardDescription></CardHeader>
          <CardContent className="space-y-3">
            <div className="grid gap-2 sm:grid-cols-3">
              <NativeSelect aria-label="Evaluation provider mode" value={providerMode} onChange={(event) => setProviderMode(event.target.value as typeof providerMode)}>
                <option value="mock">mock</option>
                <option value="live">live</option>
              </NativeSelect>
              <NativeSelect aria-label="Evaluation strategy" value={strategy} onChange={(event) => setStrategy(event.target.value as NonNullable<EvaluationRunRequest["strategy"]> | "")}
>
                <option value="">auto strategy</option>
                {["auto", "exact", "keyword", "semantic", "hybrid"].map((item) => <option key={item} value={item}>{item}</option>)}
              </NativeSelect>
              <Input aria-label="Evaluation limit" type="number" min={1} max={providerMode === "live" ? 12 : 50} value={limit} onChange={(event) => setLimit(Number(event.target.value))} />
            </div>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="text-[11px] text-muted-foreground">Dataset {dataset.data?.version ?? "—"} · {dataset.data?.case_count ?? 0} cases · checksum {dataset.data?.checksum.slice(0, 12) ?? "—"}</p>
              <Button size="sm" disabled={evaluation.isPending || liveInvalid} onClick={() => evaluation.mutate({ provider_mode: providerMode, strategy: strategy || null, limit })}>
                {evaluation.isPending ? "Running…" : "Run evaluation"}
              </Button>
            </div>
            {liveInvalid ? <p className="text-[10px] text-destructive">Live evaluation is bounded to 12 cases per run.</p> : null}
          </CardContent>
        </Card>
        <div className="grid gap-4 xl:grid-cols-[320px_1fr]">
          <Card>
            <CardHeader><CardTitle>Evaluation runs</CardTitle><CardDescription>Persisted pass rates and retrieval metrics.</CardDescription></CardHeader>
            <CardContent>
              <div className="thin-scrollbar max-h-[480px] divide-y divide-border overflow-y-auto rounded-lg border border-border">
                {runs.data?.items.length ? runs.data.items.map((run) => (
                  <button key={run.id} type="button" onClick={() => setSelectedRunId(run.id)} className={`w-full p-3 text-left transition-colors hover:bg-muted/50 ${activeRunId === run.id ? "bg-primary-soft/60" : ""}`}
>
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-[10px] text-foreground">{run.id.slice(0, 8)}</span>
                      <Badge variant={statusVariant(run.status)}>{run.status}</Badge>
                    </div>
                    <p className="mt-1 text-[10px] text-muted-foreground">{run.provider_mode} · {run.question_count} cases · {percent(Number(run.metrics.pass_rate ?? 0))}</p>
                  </button>
                )) : <div className="p-6 text-center text-xs text-muted-foreground">No evaluation runs yet.</div>}
              </div>
            </CardContent>
          </Card>
          <div className="space-y-4">
            <Card>
              <CardHeader><CardTitle>Run metrics</CardTitle><CardDescription>{activeRun?.id ?? "Select a run"}</CardDescription></CardHeader>
              <CardContent><MetricRows metrics={activeRun?.metrics ?? {}} /></CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle>Case results</CardTitle><CardDescription>Per-question retrieval and generation checks.</CardDescription></CardHeader>
              <CardContent>
                <div className="thin-scrollbar max-h-[360px] space-y-2 overflow-y-auto">
                  {cases.data?.items.length ? cases.data.items.map((item) => (
                    <div key={item.id} className="rounded-lg border border-border bg-muted/30 p-2.5">
                      <div className="flex items-start justify-between gap-3">
                        <p className="text-[11px] leading-relaxed text-foreground">{item.question}</p>
                        <Badge variant={item.passed ? "success" : "danger"}>{item.passed ? "pass" : "fail"}</Badge>
                      </div>
                      <p className="mt-1 text-[10px] text-muted-foreground">{item.category} · intent {textValue(asRecord(item.actual).intent)}</p>
                    </div>
                  )) : <EmptyState title="No cases" description="Run the evaluation dataset to inspect case-level results." icon={ShieldCheck} />}
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      </div>
    </CardState>
  );
}

function KnowledgeDiagnosticsPanel({ canRead }: PanelProps) {
  const capabilities = useRAGCapabilities();
  const diagnostics = useRAGDiagnostics();
  const knowledge = useKnowledgeDiagnostics();
  const embedding = useEmbeddingStatus();

  if (!canRead) return <EmptyState title="Read access required" description="Your role does not include knowledge:read. Diagnostics are hidden." />;

  const capabilityData: RAGCapabilities | undefined = capabilities.data;
  const ragData: RAGDiagnostics | undefined = diagnostics.data;
  const knowledgeData = asRecord(knowledge.data);

  return (
    <CardState error={capabilities.error} retry={() => void capabilities.refetch()}>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>RAG capabilities</CardTitle><CardDescription>Read-only, merchant-scoped and deterministic by design.</CardDescription></CardHeader>
          <CardContent className="space-y-2 text-[11px]">
            <div className="flex justify-between gap-3"><span className="text-muted-foreground">Read only</span><span className="font-medium text-foreground">{String(capabilityData?.read_only ?? "—")}</span></div>
            <div className="flex justify-between gap-3"><span className="text-muted-foreground">Mutations enabled</span><span className="font-medium text-foreground">{String(capabilityData?.mutations_enabled ?? "—")}</span></div>
            <div className="flex justify-between gap-3"><span className="text-muted-foreground">Strategies</span><span className="font-medium text-foreground">{(capabilityData?.retrieval_strategies ?? []).join(", ")}</span></div>
            <div className="flex justify-between gap-3"><span className="text-muted-foreground">Embedding model</span><span className="font-medium text-foreground">{capabilityData?.embedding_model ?? "—"}</span></div>
            <div className="flex justify-between gap-3"><span className="text-muted-foreground">Prompt version</span><span className="font-medium text-foreground">{capabilityData?.prompt_version ?? "—"}</span></div>
            <div className="mt-3 space-y-1 rounded-lg border border-border bg-muted/30 p-3">
              <p className="font-semibold text-foreground">Limitations</p>
              {(capabilityData?.limitations ?? []).map((item) => <p key={item} className="leading-relaxed text-muted-foreground">{item}</p>)}
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Backend diagnostics</CardTitle><CardDescription>Retrieval, indexing and vector storage state.</CardDescription></CardHeader>
          <CardContent className="space-y-2 text-[11px]">
            <div className="flex justify-between gap-3"><span className="text-muted-foreground">Vector backend</span><span className="font-medium text-foreground">{ragData?.vector_backend ?? "—"}</span></div>
            <div className="flex justify-between gap-3"><span className="text-muted-foreground">pgvector installed</span><span className="font-medium text-foreground">{String(ragData?.pgvector_available ?? "—")}</span></div>
            <div className="flex justify-between gap-3"><span className="text-muted-foreground">Average retrieval</span><span className="font-medium tabular-nums text-foreground">{Math.round(ragData?.average_retrieval_ms ?? 0)} ms</span></div>
            <div className="flex justify-between gap-3"><span className="text-muted-foreground">Average context</span><span className="font-medium tabular-nums text-foreground">{ragData?.average_context_chars ?? 0} chars</span></div>
            <div className="flex justify-between gap-3"><span className="text-muted-foreground">Citation validity</span><span className="font-medium tabular-nums text-foreground">{percent(ragData?.citation_validation_rate ?? 0)}</span></div>
            <div className="flex justify-between gap-3"><span className="text-muted-foreground">Embedding cache</span><span className="font-medium tabular-nums text-foreground">{embedding.data?.cache_hits ?? 0} hits · {embedding.data?.cache_misses ?? 0} misses</span></div>
            <div className="flex justify-between gap-3"><span className="text-muted-foreground">Index status</span><span className="font-medium text-foreground">{textValue(knowledgeData.index_status ?? knowledgeData.worker_state ?? "available")}</span></div>
          </CardContent>
        </Card>
      </div>
    </CardState>
  );
}

export function KnowledgeOverview() {
  return <KnowledgeOverviewPanel canRead />;
}

export function KnowledgeWorkspacePanels({ view, canRead }: { view: string; canRead: boolean }) {
  if (view === "sources") return <KnowledgeSourcesPanel canRead={canRead} />;
  if (view === "retrieval") return <KnowledgeRetrievalPanel canRead={canRead} />;
  if (view === "answers") return <KnowledgeAnswersPanel canRead={canRead} />;
  if (view === "evaluation") return <KnowledgeEvaluationPanel canRead={canRead} />;
  if (view === "diagnostics") return <KnowledgeDiagnosticsPanel canRead={canRead} />;
  return <KnowledgeOverviewPanel canRead={canRead} />;
}
