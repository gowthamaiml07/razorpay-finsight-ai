"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { ArrowLeft, ExternalLink, ShieldCheck } from "lucide-react";
import { useAuth } from "@/components/auth/auth-provider";
import { useConnectionStatus, useLiveActivity } from "@/components/events/event-stream-provider";
import {
  GuardDecisionBadge,
  GuardDetailRow,
  GuardMetricCard,
  GuardNotice,
  GuardStatusBadge,
} from "@/components/guard/guard-primitives";
import { ErrorState } from "@/components/shared/error-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import type { GuardClaim, GuardCitationCheck, GuardConflict } from "@/lib/api/guard";
import { formatBps, formatDateTimeIST, formatPaise } from "@/lib/format";
import {
  useGuardValidation,
  useGuardValidationClaims,
  useGuardValidationCitations,
} from "@/lib/guard/queries";
import { guardHumanize } from "@/lib/guard/trust-panel";
import { guardHref, parseGuardUrlState } from "@/lib/guard/view-state";

type DetailTab = "claims" | "citations" | "timeline" | "repaired" | "audit";

type TimelineEntry = {
  id: string;
  kind: string;
  label: string;
  status: string;
  amountPaise: number | null;
  detail: string;
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function metricNumber(metrics: Record<string, unknown>, key: string): number {
  const value = metrics[key];
  return typeof value === "number" && Number.isFinite(value) ? value : 0;
}

function records(value: unknown): Record<string, unknown>[] {
  return Array.isArray(value) ? value.filter(isRecord) : [];
}

function referenceHref(value: string): string | null {
  const reference = value.trim();
  if (/^SET[-_]/i.test(reference)) return `/settlements/${encodeURIComponent(reference)}`;
  if (/^pay_/i.test(reference)) return `/transactions/${encodeURIComponent(reference)}`;
  if (/^(rfnd|refund)[-_]/i.test(reference)) return `/refunds/${encodeURIComponent(reference)}`;
  if (/^INV[-_]/i.test(reference)) return `/invoices/${encodeURIComponent(reference)}`;
  return null;
}

function collectReferences(value: unknown, seen = new Set<string>()): string[] {
  if (typeof value === "string") {
    if (referenceHref(value)) seen.add(value.trim());
    return Array.from(seen);
  }
  if (Array.isArray(value)) {
    for (const item of value) collectReferences(item, seen);
    return Array.from(seen);
  }
  if (isRecord(value)) {
    for (const item of Object.values(value)) collectReferences(item, seen);
  }
  return Array.from(seen);
}

function ReferenceLink({ value }: { value: string }) {
  const href = referenceHref(value);
  if (!href) return <span className="break-all">{value}</span>;
  return (
    <Link href={href} className="inline-flex items-center gap-1 break-all text-primary hover:underline">
      {value} <ExternalLink className="h-3 w-3 shrink-0" aria-hidden="true" />
    </Link>
  );
}

function JsonBlock({ value }: { value: unknown }) {
  return (
    <pre className="thin-scrollbar mt-2 max-h-56 overflow-auto whitespace-pre-wrap break-all text-[10px] leading-relaxed text-muted-foreground">
      {JSON.stringify(value ?? {}, null, 2)}
    </pre>
  );
}

export function GuardDetail({ validationId }: { validationId: string }) {
  const router = useRouter();
  const params = useSearchParams();
  const { can } = useAuth();
  const connection = useConnectionStatus();
  const activity = useLiveActivity();
  const state = parseGuardUrlState(new URLSearchParams(params.toString()));
  const canRead = can("guard:read");
  const initialTab: DetailTab =
    state.view === "citations" ? "citations" : state.view === "conflicts" ? "timeline" : "claims";
  const [tab, setTab] = useState<DetailTab>(initialTab);

  const detail = useGuardValidation(validationId, canRead);
  const claimsQuery = useGuardValidationClaims(validationId, canRead);
  const citationsQuery = useGuardValidationCitations(validationId, canRead);

  const data = detail.data;
  const claims = records(claimsQuery.data?.items) as unknown as GuardClaim[];
  const citations = records(citationsQuery.data?.items) as unknown as GuardCitationCheck[];
  const conflicts = data?.conflicts ?? [];
  const metrics = data?.metrics ?? {};
  const calculationTrace = isRecord(data?.calculation_trace) ? data.calculation_trace : {};
  const calculationEntries = records(calculationTrace.entries);
  const references = collectReferences([...claims, ...citations, ...conflicts, calculationTrace]);
  const auditItems = activity.filter(
    (item) => item.family === "guard" && (item.reference === validationId || item.href.includes(validationId)),
  );

  const timeline: TimelineEntry[] = [
    ...claims.map((claim, index) => ({
      id: `claim-${claim.id ?? index}`,
      kind: "claim",
      label: claim.text,
      status: claim.status,
      amountPaise: claim.value_paise ?? null,
      detail: claim.reason_code ?? guardHumanize(claim.claim_type ?? "claim"),
    })),
    ...citations.map((citation, index) => ({
      id: `citation-${citation.id ?? index}`,
      kind: "citation",
      label: citation.citation_id,
      status: citation.status,
      amountPaise: null,
      detail: citation.reason_code ?? "Citation status",
    })),
    ...conflicts.map((conflict, index) => ({
      id: `conflict-${conflict.id ?? index}`,
      kind: "conflict",
      label: guardHumanize(conflict.conflict_type),
      status: conflict.severity,
      amountPaise: conflict.expected_paise ?? conflict.actual_paise ?? null,
      detail: conflict.description,
    })),
    ...calculationEntries.map((entry, index) => ({
      id: `calculation-${index}`,
      kind: "calculation",
      label: String(entry.label ?? `entry_${index}`),
      status: String(entry.calculation ?? "integer paise"),
      amountPaise: typeof entry.value_paise === "number" ? entry.value_paise : null,
      detail: String(entry.calculation ?? "Authoritative calculation entry"),
    })),
  ];

  if (!canRead) {
    return (
      <div className="space-y-4" data-testid="phase22-guard-detail">
        <GuardNotice variant="full" testId="phase22-guard-detail-notice" />
        <Card className="p-6">
          <p className="text-sm font-semibold text-foreground">Validation detail is restricted</p>
          <p className="mt-2 text-[12px] leading-relaxed text-muted-foreground">
            Your role does not include <code>guard:read</code>. No validation record, claim, citation or audit item is shown.
          </p>
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-4" data-testid="phase22-guard-detail">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Button variant="ghost" size="sm" onClick={() => router.push(guardHref(state, { view: "validations" }))}>
          <ArrowLeft className="h-3.5 w-3.5" /> Back to validations
        </Button>
        <div className="flex flex-wrap items-center gap-2">
          <Badge
            variant={connection.state === "CONNECTED" ? "success" : "warning"}
            data-testid="phase22-guard-sse-status"
          >
            SSE {connection.state}
          </Badge>
          {data ? <GuardDecisionBadge decision={data.final_decision} /> : null}
        </div>
      </div>
      <GuardNotice variant="full" testId="phase22-guard-detail-notice" />
      {detail.isError || claimsQuery.isError || citationsQuery.isError ? (
        <ErrorState
          message={
            detail.error instanceof Error
              ? detail.error.message
              : claimsQuery.error instanceof Error
                ? claimsQuery.error.message
                : citationsQuery.error instanceof Error
                  ? citationsQuery.error.message
                  : "The authoritative validation detail could not be loaded."
          }
          onRetry={() => {
            void detail.refetch();
            void claimsQuery.refetch();
            void citationsQuery.refetch();
          }}
        />
      ) : detail.isLoading && !data ? (
        <div className="grid gap-4" role="status">
          <div className="h-28 animate-pulse rounded-card bg-muted/40" />
          <div className="h-64 animate-pulse rounded-card bg-muted/40" />
        </div>
      ) : data ? (
        <>
          <Card className="p-4">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0">
                <p className="break-all text-sm font-semibold text-foreground">{data.validation_id}</p>
                <p className="mt-1 text-[11px] leading-relaxed text-muted-foreground">{data.question}</p>
              </div>
              <Badge variant="ai"><ShieldCheck className="h-3 w-3" /> {data.policy_version}</Badge>
            </div>
            <p className="mt-3 text-[12px] leading-relaxed text-foreground">{data.answer_summary}</p>
            <div className="mt-4 grid grid-cols-1 gap-2 sm:grid-cols-2">
              <GuardDetailRow label="Created">{formatDateTimeIST(data.created_at)}</GuardDetailRow>
              <GuardDetailRow label="Data cutoff">{formatDateTimeIST(data.data_cutoff)}</GuardDetailRow>
              <GuardDetailRow label="Source">{guardHumanize(data.source_channel)}</GuardDetailRow>
              <GuardDetailRow label="Answer status"><GuardStatusBadge status={data.answer_status} /></GuardDetailRow>
              <GuardDetailRow label="Current policy">{data.evaluated_by_current_policy ? "yes" : "earlier policy"}</GuardDetailRow>
              <GuardDetailRow label="Validation time">{data.validation_duration_ms} ms</GuardDetailRow>
            </div>
          </Card>
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <GuardMetricCard label="Coverage" value={formatBps(data.evidence_coverage_bps)} description="Evidence coverage in basis points" />
            <GuardMetricCard label="Amounts" value={String(metricNumber(metrics, "amounts_checked"))} description="Monetary claims checked" />
            <GuardMetricCard label="Citations" value={String(metricNumber(metrics, "citations_checked"))} description="Citations resolved against evidence" />
            <GuardMetricCard label="Removed" value={String(metricNumber(metrics, "unsupported_claims_removed"))} description="Unsupported claims withheld" />
          </div>
          <Tabs value={tab} onValueChange={(value) => setTab(value as DetailTab)}>
            <TabsList className="flex h-auto w-full flex-wrap gap-1 overflow-x-auto">
              <TabsTrigger value="claims">Claims</TabsTrigger>
              <TabsTrigger value="citations">Citations</TabsTrigger>
              <TabsTrigger value="timeline">Evidence timeline</TabsTrigger>
              <TabsTrigger value="repaired">Repaired response</TabsTrigger>
              <TabsTrigger value="audit">Live audit</TabsTrigger>
            </TabsList>
            <TabsContent value="claims" className="space-y-3" data-testid="phase22-claim-inspector">
              {claims.length === 0 ? (
                <Card className="p-4 text-[11px] text-muted-foreground">No claims were extracted for this validation.</Card>
              ) : (
                claims.map((claim, index) => (
                  <Card key={claim.id ?? index} className="p-4">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <p className="min-w-0 flex-1 text-[12px] leading-relaxed text-foreground">{claim.text}</p>
                      <GuardStatusBadge status={claim.status} />
                    </div>
                    <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
                      <GuardDetailRow label="Claim type">{guardHumanize(claim.claim_type)}</GuardDetailRow>
                      <GuardDetailRow label="Severity">{guardHumanize(claim.severity)}</GuardDetailRow>
                      <GuardDetailRow label="Observed">
                        {claim.value_paise === null || claim.value_paise === undefined ? "—" : formatPaise(claim.value_paise)}
                      </GuardDetailRow>
                      <GuardDetailRow label="Expected">
                        {claim.expected_paise === null || claim.expected_paise === undefined ? "—" : formatPaise(claim.expected_paise)}
                      </GuardDetailRow>
                      <GuardDetailRow label="Reason">{claim.reason_code ?? "—"}</GuardDetailRow>
                      <GuardDetailRow label="Evidence refs">{claim.evidence_refs.join(", ") || "—"}</GuardDetailRow>
                    </div>
                    <JsonBlock value={claim.detail} />
                  </Card>
                ))
              )}
              <Card className="p-4">
                <p className="text-xs font-semibold text-foreground">Linked financial records</p>
                {references.length === 0 ? (
                  <p className="mt-2 text-[11px] text-muted-foreground">No authoritative financial record references were attached.</p>
                ) : (
                  <div className="mt-2 flex flex-wrap gap-2">
                    {references.map((reference) => (
                      <Badge key={reference} variant="primary"><ReferenceLink value={reference} /></Badge>
                    ))}
                  </div>
                )}
              </Card>
            </TabsContent>
            <TabsContent value="citations" className="space-y-3" data-testid="phase22-citation-inspector">
              {citations.length === 0 ? (
                <Card className="p-4 text-[11px] text-muted-foreground">No citations were checked for this validation.</Card>
              ) : (
                citations.map((citation, index) => (
                  <Card key={citation.id ?? index} className="p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="break-all text-[12px] font-medium text-foreground">{citation.citation_id}</p>
                      <GuardStatusBadge status={citation.status} />
                    </div>
                    <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
                      <GuardDetailRow label="Evidence">{citation.evidence_id ?? "—"}</GuardDetailRow>
                      <GuardDetailRow label="Reason">{citation.reason_code ?? "—"}</GuardDetailRow>
                    </div>
                    <JsonBlock value={citation.detail} />
                  </Card>
                ))
              )}
            </TabsContent>
            <TabsContent value="timeline" className="space-y-3" data-testid="phase22-evidence-timeline">
              {timeline.length === 0 ? (
                <Card className="p-4 text-[11px] text-muted-foreground">No deterministic evidence events were recorded.</Card>
              ) : (
                <Card className="p-4">
                  <div className="relative space-y-3 border-l border-border pl-4">
                    {timeline.map((entry) => (
                      <div key={entry.id} className="relative">
                        <span className="absolute -left-[21px] top-1.5 h-2.5 w-2.5 rounded-full border border-primary bg-card" aria-hidden="true" />
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div className="min-w-0">
                            <p className="text-[10px] font-semibold uppercase tracking-wide text-accent">{guardHumanize(entry.kind)}</p>
                            <p className="mt-0.5 break-words text-[11px] leading-relaxed text-foreground">{entry.label}</p>
                            <p className="mt-0.5 text-[10px] leading-relaxed text-muted-foreground">{entry.detail}</p>
                          </div>
                          <div className="flex flex-wrap items-center gap-2">
                            {entry.amountPaise === null ? null : (
                              <span className="financial-number text-[10px] tabular-nums text-foreground">
                                {formatPaise(entry.amountPaise, { signed: true })}
                              </span>
                            )}
                            <GuardStatusBadge status={entry.status} />
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </Card>
              )}
              {conflicts.length > 0 ? (
                <Card className="p-4">
                  <p className="text-xs font-semibold text-foreground">Evidence conflicts</p>
                  {conflicts.map((conflict: GuardConflict, index) => (
                    <div key={conflict.id ?? index} className="mt-3 border-b border-border pb-3 last:border-0 last:pb-0">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p className="text-[11px] font-medium text-foreground">{guardHumanize(conflict.conflict_type)}</p>
                        <GuardStatusBadge status={conflict.severity} />
                      </div>
                      <p className="mt-1 text-[10px] leading-relaxed text-muted-foreground">{conflict.description}</p>
                      <JsonBlock value={conflict.detail} />
                    </div>
                  ))}
                </Card>
              ) : null}
            </TabsContent>
            <TabsContent value="repaired" className="space-y-3" data-testid="phase22-repaired-response">
              <Card className="p-4">
                <p className="text-xs font-semibold text-foreground">Review-only repaired response</p>
                <p className="mt-1 text-[11px] leading-relaxed text-muted-foreground">
                  Unsupported claims are withheld; this text is not a new authoritative answer.
                </p>
                {Object.entries(data.repaired_response).length === 0 ? (
                  <p className="mt-3 text-[11px] text-muted-foreground">No repaired fields were produced.</p>
                ) : (
                  <div className="mt-3 space-y-2">
                    {Object.entries(data.repaired_response).map(([key, value]) => (
                      <div key={key} className="rounded-lg border border-border bg-muted/30 p-3">
                        <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">{guardHumanize(key)}</p>
                        <p className="mt-1 whitespace-pre-wrap text-[11px] leading-relaxed text-foreground">{value}</p>
                      </div>
                    ))}
                  </div>
                )}
              </Card>
              <Card className="p-4">
                <p className="text-xs font-semibold text-foreground">Limitations</p>
                {data.limitations.length === 0 ? (
                  <p className="mt-2 text-[11px] text-muted-foreground">No limitations were reported.</p>
                ) : (
                  <ul className="mt-2 space-y-1">
                    {data.limitations.map((limitation) => (
                      <li key={limitation} className="text-[11px] leading-relaxed text-muted-foreground">- {limitation}</li>
                    ))}
                  </ul>
                )}
              </Card>
            </TabsContent>
            <TabsContent value="audit" className="space-y-3" data-testid="phase22-guard-audit-trail">
              <Card className="p-4">
                <p className="text-xs font-semibold text-foreground">Live guard audit trail</p>
                <p className="mt-1 text-[11px] leading-relaxed text-muted-foreground">
                  Committed-outbox SSE events received in this browser session. Historical audit is authoritative in the backend, not reconstructed here.
                </p>
                {auditItems.length === 0 ? (
                  <p className="mt-3 text-[11px] text-muted-foreground">No live guard events have been received for this validation.</p>
                ) : (
                  <div className="thin-scrollbar mt-3 overflow-auto">
                    <table className="w-full text-left text-[11px]">
                      <thead className="bg-muted/50 text-[10px] uppercase tracking-wide text-muted-foreground">
                        <tr>
                          <th className="px-2 py-2">Event</th>
                          <th className="px-2 py-2">Reference</th>
                          <th className="px-2 py-2">Status</th>
                          <th className="px-2 py-2">Occurred</th>
                        </tr>
                      </thead>
                      <tbody>
                        {auditItems.map((item) => (
                          <tr key={item.id} className="border-t border-border">
                            <td className="px-2 py-2 font-medium text-foreground">{item.eventType}</td>
                            <td className="max-w-[180px] truncate px-2 py-2 font-mono text-[10px] text-muted-foreground">{item.reference}</td>
                            <td className="px-2 py-2 text-muted-foreground">{guardHumanize(item.status)}</td>
                            <td className="whitespace-nowrap px-2 py-2 tabular-nums text-muted-foreground">
                              {formatDateTimeIST(item.occurredAt, true)}{item.isReplay ? " · replay" : ""}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </Card>
            </TabsContent>
          </Tabs>
        </>
      ) : null}
    </div>
  );
}
