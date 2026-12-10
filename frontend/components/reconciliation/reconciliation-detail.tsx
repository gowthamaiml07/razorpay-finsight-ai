"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Download, FileSearch, RefreshCw, ShieldCheck } from "lucide-react";
import { toast } from "sonner";
import { useActiveMerchant, useAuth } from "@/components/auth/auth-provider";
import { useConnectionStatus, useLiveActivity } from "@/components/events/event-stream-provider";
import {
  CalculationTrace,
  classificationVariant,
  FinancialEvidenceGraph,
  humanize,
  ReconciliationAiPanel,
  ReconciliationDifference,
  ReconciliationLiveUpdate,
  ReconciliationNotice,
  safeSourcePath,
} from "@/components/reconciliation/reconciliation-shared";
import { ErrorState } from "@/components/shared/error-state";
import { LoadingState } from "@/components/shared/loading-state";
import { PageHeader } from "@/components/shared/page-header";
import { FinancialAmount } from "@/components/shared/financial-amount";
import { StatusBadge } from "@/components/shared/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { NativeSelect } from "@/components/ui/native-select";
import { ApiError } from "@/lib/api/client";
import {
  addReconciliationNoteWithInvalidation,
  reconciliationQueries,
  reviewReconciliationWithInvalidation,
} from "@/lib/api/queries";
import { reconciliationExportUrl } from "@/lib/api/reconciliation";
import { formatDateTimeIST } from "@/lib/format";

function messageFromError(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback;
}

function forbidden(error: unknown): boolean {
  return error instanceof ApiError && error.status === 403;
}

export function ReconciliationDetail({ resultId }: { resultId: string }) {
  const queryClient = useQueryClient();
  const activeMerchant = useAuth();
  const merchant = useActiveMerchant();
  const { can } = activeMerchant;
  const connection = useConnectionStatus();
  const liveActivity = useLiveActivity();
  const [reviewStatus, setReviewStatus] = useState("in_review");
  const [note, setNote] = useState("");

  const detailQuery = useQuery({ ...reconciliationQueries.detail(resultId), enabled: resultId.length > 0 });
  const evidenceQuery = useQuery({ ...reconciliationQueries.evidence(resultId), enabled: resultId.length > 0 });
  const calculationQuery = useQuery({ ...reconciliationQueries.calculation(resultId), enabled: resultId.length > 0 });
  const relationshipsQuery = useQuery({ ...reconciliationQueries.relationships(resultId), enabled: resultId.length > 0 });
  const assistantQuery = useQuery({ ...reconciliationQueries.assistantContext(resultId), enabled: resultId.length > 0 });

  const reviewMutation = useMutation({
    mutationFn: () => reviewReconciliationWithInvalidation(queryClient, resultId, { review_status: reviewStatus, note: note || null }),
    onSuccess: () => {
      toast.success("Reconciliation review recorded");
      setNote("");
      void detailQuery.refetch();
    },
    onError: (error) => toast.error(messageFromError(error, "Unable to record the review.")),
  });

  const noteMutation = useMutation({
    mutationFn: () => addReconciliationNoteWithInvalidation(queryClient, resultId, { note }),
    onSuccess: () => {
      toast.success("Reconciliation note added");
      setNote("");
      void detailQuery.refetch();
    },
    onError: (error) => toast.error(messageFromError(error, "Unable to add the note.")),
  });

  const refetchAll = () => {
    void Promise.all([
      detailQuery.refetch(),
      evidenceQuery.refetch(),
      calculationQuery.refetch(),
      relationshipsQuery.refetch(),
      assistantQuery.refetch(),
    ]);
  };

  const detail = detailQuery.data;
  const canReview = can("reconciliation:review");
  const canExport = can("reconciliation:export");
  const reconciliationActivity = useMemo(
    () => liveActivity.filter((item) => item.family === "reconciliation" && item.reference === resultId).slice(0, 3),
    [liveActivity, resultId],
  );

  const header = (
    <PageHeader
      eyebrow="Financial intelligence"
      title={detail?.entity_reference ? `Reconciliation · ${detail.entity_reference}` : "Reconciliation result"}
      description={`Authoritative reconciliation result and financial evidence for ${merchant.name}. Timestamps display in Asia/Kolkata.`}
      badge={<Badge variant="primary">Phase 17 · {resultId}</Badge>}
      actions={
        <>
          <Link href="/reconciliation?view=discrepancies">
            <Button variant="secondary" size="sm">
              <ArrowLeft className="h-3.5 w-3.5" />
              Discrepancies
            </Button>
          </Link>
          {canExport ? (
            <Button
              variant="secondary"
              size="sm"
              data-testid="reconciliation-export-button"
              onClick={() => {
                window.location.assign(reconciliationExportUrl({ format: "csv", scope: "evidence", page: 1, pageSize: 25 }));
                toast.info("Evidence export requested");
              }}
            >
              <Download className="h-3.5 w-3.5" />
              Export evidence
            </Button>
          ) : null}
          <Button
            variant="secondary"
            size="sm"
            data-testid="reconciliation-refresh-button"
            onClick={refetchAll}
            disabled={detailQuery.isFetching}
          >
            <RefreshCw className={detailQuery.isFetching ? "h-3.5 w-3.5 animate-spin" : "h-3.5 w-3.5"} />
            Refresh
          </Button>
        </>
      }
    />
  );

  if (!resultId) {
    return (
      <div className="space-y-6" data-testid="reconciliation-header">
        {header}
        <ErrorState title="Result not identified" message="Open this page from the reconciliation explorer to provide a valid result identifier." />
      </div>
    );
  }

  if (detailQuery.isLoading) {
    return (
      <div className="space-y-6" data-testid="reconciliation-header">
        {header}
        <LoadingState cards={4} />
      </div>
    );
  }

  const activeError =
    detailQuery.error ?? evidenceQuery.error ?? calculationQuery.error ?? relationshipsQuery.error ?? assistantQuery.error;
  if (activeError || !detail) {
    return (
      <div className="space-y-6" data-testid="reconciliation-header">
        {header}
        <ErrorState
          title={forbidden(activeError) ? "Reconciliation access denied" : "Reconciliation result unavailable"}
          message={
            forbidden(activeError)
              ? "Your merchant role cannot read this reconciliation result."
              : messageFromError(activeError, "The authoritative reconciliation result request failed.")
          }
          onRetry={refetchAll}
          testId={forbidden(activeError) ? "reconciliation-access-denied" : "reconciliation-error-state"}
        />
      </div>
    );
  }

  return (
    <div className="space-y-6" data-testid="reconciliation-header">
      {header}
      <ReconciliationNotice />
      <ReconciliationLiveUpdate items={reconciliationActivity} connectionState={connection.state} />

      <Card>
        <CardHeader className="flex flex-row items-start justify-between gap-3">
          <div>
            <CardTitle className="text-lg">{detail.reconciliation_reference}</CardTitle>
            <CardDescription>
              {humanize(detail.entity_type)} · {detail.entity_reference} · evaluated {formatDateTimeIST(detail.evaluated_at)}
            </CardDescription>
          </div>
          <div className="flex flex-wrap justify-end gap-2">
            <StatusBadge status={detail.reconciliation_status} />
            <Badge variant="neutral">{humanize(detail.discrepancy_category)}</Badge>
            <Badge variant={classificationVariant(detail.evidence_status)}>{humanize(detail.evidence_status)}</Badge>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <div className="rounded-card border border-border p-3">
              <p className="text-[10px] uppercase tracking-wide text-muted-foreground">Expected amount</p>
              <FinancialAmount value={detail.expected_amount_paise} compact className="mt-1 text-base font-semibold" />
            </div>
            <div className="rounded-card border border-border p-3">
              <p className="text-[10px] uppercase tracking-wide text-muted-foreground">Actual amount</p>
              <FinancialAmount value={detail.actual_amount_paise} compact className="mt-1 text-base font-semibold" />
            </div>
            <div className="rounded-card border border-border p-3">
              <p className="text-[10px] uppercase tracking-wide text-muted-foreground">Signed difference</p>
              <ReconciliationDifference value={detail.signed_difference_paise} />
            </div>
            <div className="rounded-card border border-border p-3">
              <p className="text-[10px] uppercase tracking-wide text-muted-foreground">Review status</p>
              <StatusBadge status={detail.review_status} />
            </div>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <div className="rounded-card border border-border p-3">
              <p className="text-[10px] uppercase tracking-wide text-muted-foreground">Matching method</p>
              <p className="mt-1 text-xs font-medium">{humanize(detail.matching_method)}</p>
            </div>
            <div className="rounded-card border border-border p-3">
              <p className="text-[10px] uppercase tracking-wide text-muted-foreground">Matching rule</p>
              <p className="mt-1 font-mono text-[11px]">{detail.matching_rule_version}</p>
            </div>
            <div className="rounded-card border border-border p-3">
              <p className="text-[10px] uppercase tracking-wide text-muted-foreground">Matched / unmatched</p>
              <p className="financial-number mt-1 text-xs">
                <FinancialAmount value={detail.matched_amount_paise} compact /> / <FinancialAmount value={detail.unmatched_amount_paise} compact />
              </p>
            </div>
            <div className="rounded-card border border-border p-3">
              <p className="text-[10px] uppercase tracking-wide text-muted-foreground">Calculation version</p>
              <p className="mt-1 font-mono text-[11px]">{detail.calculation_version}</p>
            </div>
          </div>
          <div className="rounded-card border border-border p-3">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Calculation breakdown</p>
            <div className="mt-2 space-y-2">
              {detail.calculation_breakdown.map((entry) => (
                <div key={entry.key} className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <span className="text-muted-foreground">{entry.label}</span>
                  <FinancialAmount value={entry.amount_paise} compact signed />
                  {entry.note ? <span className="w-full text-[10px] text-muted-foreground">{entry.note}</span> : null}
                </div>
              ))}
            </div>
          </div>
          {detail.source_path ? (
            <Link href={safeSourcePath(detail.source_path)} className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline">
              <FileSearch className="h-3.5 w-3.5" aria-hidden="true" />
              Open source record
            </Link>
          ) : null}
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <FinancialEvidenceGraph relationships={relationshipsQuery.data} />
        <CalculationTrace calculation={calculationQuery.data?.calculation} />
      </div>

      <Card data-testid="reconciliation-evidence-list">
        <CardHeader>
          <CardTitle>Evidence records</CardTitle>
          <CardDescription>Recorded values, deterministic calculations and explicit evidence limitations.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-2">
          {(evidenceQuery.data?.items ?? []).length === 0 ? (
            <p className="text-sm text-muted-foreground">No evidence records are linked to this result.</p>
          ) : (
            evidenceQuery.data?.items.map((item) => (
              <div key={item.evidence_id} className="flex flex-col gap-2 rounded-card border border-border p-3 sm:flex-row sm:items-center sm:justify-between">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-medium">{item.evidence_id}</span>
                    <Badge variant={classificationVariant(item.classification)}>{humanize(item.classification)}</Badge>
                    <Badge variant="neutral">{humanize(item.source_entity_type)}</Badge>
                  </div>
                  <p className="mt-1 truncate font-mono text-[11px] text-muted-foreground">
                    {item.source_field} · {item.source_entity_id}
                  </p>
                  <p className="text-[11px] text-muted-foreground">
                    Recorded {String(item.recorded_value)} · {formatDateTimeIST(item.source_record_at)}
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  {item.amount_paise !== null ? <FinancialAmount value={item.amount_paise} compact className="font-medium" /> : null}
                  <Link
                    href={safeSourcePath(item.source_navigation_path)}
                    className="text-xs font-medium text-primary hover:underline"
                  >
                    Source →
                  </Link>
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>

      {canReview ? (
        <Card data-testid="reconciliation-review">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-accent" aria-hidden="true" />
              Review result
            </CardTitle>
            <CardDescription>Review state changes and notes are recorded against the merchant-scoped result.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
              <label className="space-y-1">
                <span className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Review status</span>
                <NativeSelect aria-label="Review status" value={reviewStatus} onChange={(event) => setReviewStatus(event.target.value)}>
                  <option value="in_review">In review</option>
                  <option value="accepted">Accepted</option>
                  <option value="rejected">Rejected</option>
                  <option value="resolved">Resolved</option>
                </NativeSelect>
              </label>
              <label className="min-w-0 flex-1 space-y-1">
                <span className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Review note</span>
                <textarea
                  aria-label="Review note"
                  rows={3}
                  className="w-full resize-y rounded-lg border border-border bg-card px-3 py-2 text-sm outline-none focus:border-primary focus:ring-2 focus:ring-primary/10"
                  value={note}
                  placeholder="Document the evidence checked and the review decision."
                  onChange={(event) => setNote(event.target.value)}
                />
              </label>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button
                size="sm"
                disabled={reviewMutation.isPending || noteMutation.isPending}
                onClick={() => reviewMutation.mutate()}
              >
                Record review
              </Button>
              <Button
                variant="secondary"
                size="sm"
                disabled={reviewMutation.isPending || noteMutation.isPending || note.trim().length === 0}
                onClick={() => noteMutation.mutate()}
              >
                Add note only
              </Button>
            </div>
          </CardContent>
        </Card>
      ) : null}

      <Card data-testid="reconciliation-review-notes">
        <CardHeader>
          <CardTitle>Review history</CardTitle>
          <CardDescription>Authoritative review transitions and notes in Asia/Kolkata.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-2">
          {detail.review_events.length === 0 ? (
            <p className="text-sm text-muted-foreground">No review actions have been recorded.</p>
          ) : (
            detail.review_events.map((event) => (
              <div key={event.id} className="rounded-card border border-border p-3 text-xs">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-medium text-foreground">{event.actor_label}</span>
                  <StatusBadge status={event.new_review_status} />
                  <span className="text-muted-foreground">{formatDateTimeIST(event.created_at)}</span>
                </div>
                {event.note ? <p className="mt-1 leading-relaxed text-muted-foreground">{event.note}</p> : null}
              </div>
            ))
          )}
        </CardContent>
      </Card>

      <ReconciliationAiPanel
        findings={(assistantQuery.data?.deterministic_findings ?? []).map((finding) => ({
          label: finding.label,
          value: finding.value,
          evidence_ids: finding.evidence_ids,
        }))}
        questions={assistantQuery.data?.suggested_questions ?? []}
        evidenceState={assistantQuery.data?.evidence_state}
      />

      <div className="flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
        <Badge variant="neutral">Merchant scoped</Badge>
        <Badge variant="neutral">Integer paise storage</Badge>
        <Badge variant="ai">Deterministic PostgreSQL evidence</Badge>
        <span>Alerts: {detail.related_alerts.length ? detail.related_alerts.join(", ") : "none"}</span>
      </div>
    </div>
  );
}
