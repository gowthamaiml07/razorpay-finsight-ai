"use client";

import Link from "next/link";
import { AssistantResponseRenderer } from "./assistant-response-renderer";
import { responseEnvelopeSchema, safeSourcePath } from "@/lib/assistant/response-composition";
import {
  AlertTriangle,
  Bookmark,
  ExternalLink,
  FileSearch,
  Info,
  RefreshCw,
  ShieldCheck,
  ThumbsDown,
  ThumbsUp,
} from "lucide-react";
import { AssistantTrustPanel } from "@/components/guard/assistant-trust-panel";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { AssistantMessage } from "@/lib/api/assistant";
import { formatDateTimeIST, formatPaise } from "@/lib/format";

type AssistantMessageCardProps = {
  message: AssistantMessage;
  onFeedback: (message: AssistantMessage, helpful: boolean) => void;
  onSave: (message: AssistantMessage) => void;
  onRegenerate: (message: AssistantMessage) => void;
  onShowEvidence: (message: AssistantMessage) => void;
  onFollowUp?: (question: string) => void;
};

function statusVariant(status: string): "success" | "warning" | "danger" | "primary" | "ai" | "neutral" {
  if (status === "supported") return "success";
  if (status === "partially_supported" || status === "insufficient_evidence" || status === "clarification_required") return "warning";
  if (["conflicting_evidence", "provider_unavailable", "validation_failed"].includes(status)) return "danger";
  if (status === "processing") return "ai";
  return "neutral";
}

export function AssistantMessageCard({
  message,
  onFeedback,
  onSave,
  onRegenerate,
  onShowEvidence,
  onFollowUp,
}: AssistantMessageCardProps) {
  if (message.role === "user") {
    return (
      <div className="ml-4 rounded-xl rounded-tr-sm bg-primary-soft p-3" data-testid="assistant-user-message">
        <p className="mb-1 text-[10px] font-semibold uppercase tracking-wide text-primary">You</p>
        <p className="whitespace-pre-wrap text-[12px] leading-relaxed text-foreground">{message.content}</p>
        <p className="mt-2 text-right text-[10px] tabular-nums text-muted-foreground">
          {formatDateTimeIST(message.created_at, true)}
        </p>
      </div>
    );
  }

  const response = message.structured_response;
  const composed = responseEnvelopeSchema.safeParse(response?.composition);
  const labels = composed.success ? [] : response?.limitations ?? [];
  const origin = response?.validation?.answer_origin;
  const originLabel = origin === "gemini_generated" ? "Guard-approved Gemini"
    : origin === "gemini_repaired" ? "Guard-approved correction"
      : origin === "deterministic_fallback" ? "PostgreSQL fallback" : null;

  return (
    <Card className="mr-4 rounded-xl rounded-tl-sm border-indigo-200 bg-card p-4" data-testid="assistant-response-message">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <p className="text-[10px] font-semibold uppercase tracking-wide text-accent">FinSight assistant</p>
          <Badge variant={statusVariant(message.status)}>{message.status.replaceAll("_", " ")}</Badge>
          {originLabel ? <Badge variant="neutral">{originLabel}</Badge> : null}
          <Badge variant="neutral">v{message.response_version}</Badge>
        </div>
        <p className="text-[10px] tabular-nums text-muted-foreground">{formatDateTimeIST(message.created_at, true)}</p>
      </div>

      {composed.success ? (
        <div className="mt-3">
          <AssistantResponseRenderer envelope={composed.data} citations={response?.citations ?? []}
            onEvidence={() => onShowEvidence(message)} onFollowUp={onFollowUp} />
        </div>
      ) : <p className="mt-3 whitespace-pre-wrap text-[13px] leading-relaxed text-foreground">{message.content}</p>}

      <AssistantTrustPanel
        validation={response?.validation}
        dataCutoff={response?.data_cutoff ?? message.data_cutoff}
      />

      {response && !composed.success ? (
        <div className="mt-4 space-y-4">
          <div className="rounded-lg border border-border bg-muted/30 p-3">
            <p className="text-[11px] font-semibold text-foreground">Answer summary</p>
            <p className="mt-1 text-[12px] leading-relaxed text-foreground">{response.answer_summary}</p>
            {response.detailed_explanation && response.detailed_explanation !== message.content ? (
              <p className="mt-2 whitespace-pre-wrap text-[11px] leading-relaxed text-muted-foreground">
                {response.detailed_explanation}
              </p>
            ) : null}
          </div>

          {response.findings.length > 0 ? (
            <div className="space-y-2">
              <p className="text-[11px] font-semibold text-foreground">Findings</p>
              {response.findings.map((finding, index) => (
                <div key={`${finding.claim}-${index}`} className="flex items-start gap-2 rounded-lg border border-border p-2.5">
                  <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-accent" />
                  <div className="min-w-0 flex-1">
                    <p className="text-[11px] leading-relaxed text-foreground">{finding.claim}</p>
                    <div className="mt-1 flex flex-wrap gap-2 text-[10px] text-muted-foreground">
                      {finding.amount_paise !== null ? (
                        <span className="financial-number tabular-nums">{formatPaise(finding.amount_paise, { signed: true })}</span>
                      ) : null}
                      {finding.financial_reference ? <span className="break-all">{finding.financial_reference}</span> : null}
                      {finding.evidence_ids.map((id) => (
                        <span key={id} className="tabular-nums text-primary">{id.slice(0, 10)}</span>
                      ))}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          ) : null}

          {response.calculation_trace ? (
            <div className="rounded-lg border border-indigo-200 bg-ai-soft/40 p-3">
              <div className="flex items-center justify-between gap-2">
                <p className="text-[11px] font-semibold text-foreground">Financial breakdown</p>
                <Badge variant="success">{response.calculation_trace.authority}</Badge>
              </div>
              <p className="mt-1 text-[10px] tabular-nums text-muted-foreground">
                Calculation version {response.calculation_trace.calculation_version}
              </p>
              <div className="mt-2 space-y-1.5">
                {response.calculation_trace.entries.length === 0 ? (
                  <p className="text-[10px] text-muted-foreground">No integer-paise calculation entries were required.</p>
                ) : (
                  response.calculation_trace.entries.map((entry, index) => (
                    <div key={`${entry.label}-${index}`} className="flex items-start justify-between gap-3 border-b border-indigo-100 pb-1.5 last:border-0 last:pb-0">
                      <div className="min-w-0">
                        <p className="text-[10px] text-muted-foreground">{entry.label}</p>
                        <p className="text-[10px] leading-relaxed text-muted-foreground">{entry.calculation}</p>
                      </div>
                      <span className="financial-number shrink-0 text-[11px] font-medium text-foreground">
                        {formatPaise(entry.value_paise, { signed: true })}
                      </span>
                    </div>
                  ))
                )}
              </div>
              {response.calculation_trace.residual_paise !== null ? (
                <div className="mt-2 flex items-center justify-between border-t border-indigo-200 pt-2 text-[11px]">
                  <span className="font-semibold text-foreground">Residual</span>
                  <span className="financial-number font-semibold text-foreground">
                    {formatPaise(response.calculation_trace.residual_paise, { signed: true })}
                  </span>
                </div>
              ) : null}
              <p className="mt-2 text-[10px] leading-relaxed text-muted-foreground">
                Calculated from integer paise in authoritative records. Gemini output never performs these calculations.
              </p>
            </div>
          ) : null}

          {response.citations.length > 0 ? (
            <div className="space-y-1.5">
              <p className="text-[11px] font-semibold text-foreground">Citation architecture</p>
              <div className="flex flex-wrap gap-1.5">
                {response.citations.map((citation) => (
                  <span
                    key={`${citation.evidence_id}-${citation.source_ref}`}
                    className="inline-flex max-w-full items-center gap-1.5 rounded-md border border-border bg-muted/40 px-2 py-1 text-[10px] text-muted-foreground"
                  >
                    <FileSearch className="h-3 w-3 shrink-0 text-accent" />
                    <span className="truncate">{citation.source_type}: {citation.source_ref}</span>
                    {safeSourcePath(citation.source_url) ? (
                      <Link href={safeSourcePath(citation.source_url) ?? "/assistant"} aria-label="Open cited source" className="text-primary hover:underline">
                        <ExternalLink className="h-3 w-3" />
                      </Link>
                    ) : null}
                  </span>
                ))}
              </div>
            </div>
          ) : null}

          {response.missing_evidence.length > 0 || response.conflicts.length > 0 ? (
            <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-[10px] leading-relaxed text-foreground">
              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-warning" />
              <div>
                {response.missing_evidence.length > 0 ? <p>Missing evidence: {response.missing_evidence.join("; ")}</p> : null}
                {response.conflicts.length > 0 ? <p>Conflicts: {response.conflicts.join("; ")}</p> : null}
              </div>
            </div>
          ) : null}

          {response.suggested_followups.length > 0 ? (
            <div>
              <p className="text-[11px] font-semibold text-foreground">Suggested follow-ups</p>
              <div className="mt-1 flex flex-wrap gap-1.5">
                {response.suggested_followups.map((item) => (
                  <Badge key={item} variant="ai">{item}</Badge>
                ))}
              </div>
            </div>
          ) : null}

          {response.provider_model ? (
            <div className="flex flex-wrap gap-3 text-[10px] tabular-nums text-muted-foreground">
              <span>Model {response.provider_model}</span>
              {response.rag_request_id ? <span>RAG {response.rag_request_id.slice(0, 10)}</span> : null}
              {response.data_cutoff ? <span>Cutoff {formatDateTimeIST(response.data_cutoff)}</span> : null}
            </div>
          ) : null}
        </div>
      ) : null}

      {labels.length > 0 ? (
        <div className="mt-3 space-y-1 rounded-lg bg-muted/40 p-2.5">
          {labels.map((item) => (
            <p key={item} className="flex items-start gap-1.5 text-[10px] leading-relaxed text-muted-foreground">
              <ShieldCheck className="mt-0.5 h-3 w-3 shrink-0" />
              {item}
            </p>
          ))}
        </div>
      ) : null}

      <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-border pt-3">
        <Button variant="ghost" size="sm" onClick={() => onFeedback(message, true)}>
          <ThumbsUp className="h-3.5 w-3.5" /> Helpful
        </Button>
        <Button variant="ghost" size="sm" onClick={() => onFeedback(message, false)}>
          <ThumbsDown className="h-3.5 w-3.5" /> Not helpful
        </Button>
        <Button variant="ghost" size="sm" onClick={() => onSave(message)}>
          <Bookmark className="h-3.5 w-3.5" /> {message.saved ? "Unsave" : "Save"}
        </Button>
        <Button variant="ghost" size="sm" onClick={() => onRegenerate(message)}>
          <RefreshCw className="h-3.5 w-3.5" /> Regenerate
        </Button>
        <Button variant="ghost" size="sm" onClick={() => onShowEvidence(message)}>
          <FileSearch className="h-3.5 w-3.5" /> Evidence
        </Button>
      </div>
    </Card>
  );
}
