"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { FileSearch, FlaskConical, Info, Radio, Sparkles } from "lucide-react";
import { FinancialAmount } from "@/components/shared/financial-amount";
import { StatusBadge } from "@/components/shared/status-badge";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import { DOCUMENT_SYNTHETIC_NOTICE } from "@/lib/api/documents";
import { formatDateTimeIST, formatRelativeTime } from "@/lib/format";
import type { LiveActivityItem, StreamConnectionState } from "@/lib/events/event-types";

export function DocumentNotice({ className }: { className?: string }) {
  return (
    <div
      className={cn(
        "flex items-start gap-2 rounded-card border border-indigo-200 bg-ai-soft/60 px-3 py-2 text-xs leading-relaxed text-accent",
        className,
      )}
      data-testid="document-notice"
      role="note"
    >
      <FlaskConical className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <p>{DOCUMENT_SYNTHETIC_NOTICE}</p>
    </div>
  );
}

export function humanize(value: string | null | undefined): string {
  if (!value) return "Unknown";
  return value
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (character) => character.toUpperCase())
    .replace(/\bGst\b/g, "GST")
    .replace(/\bCsv\b/g, "CSV")
    .replace(/\bXlsx\b/g, "XLSX")
    .replace(/\bPdf\b/g, "PDF");
}

export function safeHref(value: string | null | undefined): string | null {
  if (!value) return null;
  const match = value.match(/^\/(settlements|transactions|refunds|invoices|tax|alerts|reports|reconciliation|documents)\/?([^?#]*)/);
  if (!match) return value.startsWith("/documents") ? value : null;
  return match[2] ? `/${match[1]}/${match[2]}` : `/${match[1]}`;
}

export function confidenceLabel(value: number | string | null | undefined): string {
  if (typeof value === "string" && value.trim()) return humanize(value);
  if (typeof value !== "number" || Number.isNaN(value)) return "Unknown";
  const percent = value <= 1 ? value * 100 : value;
  return `${percent.toFixed(1)}%`;
}


export function formatBytes(value: number | null | undefined): string {
  if (typeof value !== "number" || value < 0) return "—";
  if (value < 1024) return `${value} B`;
  const units = ["KB", "MB", "GB"];
  let size = value / 1024;
  let unit = units[0];
  for (let i = 1; i < units.length && size >= 1024; i += 1) {
    size /= 1024;
    unit = units[i];
  }
  return `${size.toFixed(size >= 10 ? 0 : 1)} ${unit}`;
}

export function RecordValue({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="rounded-card border border-border bg-secondary/40 px-3 py-2">
      <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">{label}</p>
      <div className="mt-0.5 text-sm font-medium text-foreground">{value}</div>
    </div>
  );
}

export function DocumentLiveUpdate({
  items,
  connectionState,
}: {
  items: LiveActivityItem[];
  connectionState: StreamConnectionState;
}) {
  const latest = items.find((item) => item.eventType.startsWith("document.")) ?? null;
  return (
    <div
      className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-card border border-border bg-card px-3 py-2 text-xs text-muted-foreground"
      data-testid="document-live-update"
      role="status"
      aria-live="polite"
    >
      <span className="inline-flex items-center gap-1.5 font-medium text-foreground">
        <Radio className={cn("h-3.5 w-3.5", connectionState === "CONNECTED" ? "text-success" : "text-warning")} aria-hidden="true" />
        Live document updates
      </span>
      <Badge variant={connectionState === "CONNECTED" ? "success" : "warning"}>{connectionState}</Badge>
      {latest ? (
        <>
          <span className="font-mono">{latest.eventType}</span>
          <StatusBadge status={latest.status || "processing"} />
          <span>{formatRelativeTime(latest.occurredAt)}</span>
          {latest.amountPaise !== null ? <FinancialAmount value={latest.amountPaise} compact /> : null}
        </>
      ) : (
        <span>Authoritative document queries refresh automatically when committed events arrive.</span>
      )}
    </div>
  );
}

export function EvidenceRows({
  rows,
  empty,
}: {
  rows: Array<Record<string, unknown>>;
  empty: string;
}) {
  if (rows.length === 0) {
    return <p className="text-sm text-muted-foreground">{empty}</p>;
  }
  return (
    <div className="space-y-2">
      {rows.map((row, index) => {
        const href = safeHref(typeof row.source_navigation_path === "string" ? row.source_navigation_path : typeof row.navigation_href === "string" ? row.navigation_href : null);
        const label = String(row.label ?? row.field ?? row.evidence_type ?? row.source_entity_type ?? `Evidence ${index + 1}`);
        const value = row.value ?? row.recorded_value ?? row.excerpt ?? row.text ?? row.note;
        return (
          <div key={String(row.id ?? row.evidence_id ?? index)} className="rounded-card border border-border px-3 py-2 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-medium text-foreground">{humanize(label)}</span>
              {typeof row.page_number === "number" ? <Badge variant="neutral">Page {row.page_number}</Badge> : null}
              {typeof row.confidence === "number" ? <Badge variant="ai">{confidenceLabel(row.confidence)}</Badge> : null}
              {href ? <Link href={href} className="ml-auto text-primary hover:underline">Open source</Link> : null}
            </div>
            <p className="mt-1 break-words text-muted-foreground">{typeof value === "string" ? value : JSON.stringify(value)}</p>
          </div>
        );
      })}
    </div>
  );
}

export function DocumentAssistantPanel({
  context,
  citations,
}: {
  context: string | null;
  citations: Array<unknown>;
}) {
  return (
    <Card data-testid="document-assistant-context" className="border-indigo-200/70">
      <CardHeader className="flex flex-row items-start justify-between gap-3">
        <div>
          <CardTitle className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-accent" aria-hidden="true" />
            Assistant-ready evidence context
          </CardTitle>
          <CardDescription>Deterministic extracted evidence only. No Gemini calls and no verified AI answers.</CardDescription>
        </div>
        <Badge variant="ai">Deterministic only</Badge>
      </CardHeader>
      <CardContent className="space-y-3">
        <p className="flex items-start gap-2 text-xs leading-relaxed text-muted-foreground">
          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          This context is prepared from PostgreSQL-backed document processing results and citations. It is not a verified AI response.
        </p>
        <div className="rounded-card border border-border bg-secondary/40 p-3 text-sm text-foreground">
          {context ? <p className="whitespace-pre-wrap">{context}</p> : <p className="text-muted-foreground">Assistant context is unavailable for this document.</p>}
        </div>
        <div className="space-y-2">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Citations</p>
          {citations.length === 0 ? (
            <p className="text-xs text-muted-foreground">No citations available.</p>
          ) : (
            citations.map((citation, index) => (
              <div key={index} className="rounded-card border border-border px-3 py-2 text-xs text-muted-foreground">
                <span className="font-mono">{typeof citation === "string" ? citation : JSON.stringify(citation)}</span>
              </div>
            ))
          )}
        </div>
      </CardContent>
    </Card>
  );
}

export function DocumentSummaryCard({
  label,
  value,
  icon: Icon = FileSearch,
}: {
  label: string;
  value: ReactNode;
  icon?: typeof FileSearch;
}) {
  return (
    <Card>
      <CardContent className="flex items-center justify-between gap-3 p-4">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">{label}</p>
          <div className="mt-1 text-lg font-semibold text-foreground">{value}</div>
        </div>
        <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary-soft text-primary">
          <Icon className="h-4 w-4" aria-hidden="true" />
        </span>
      </CardContent>
    </Card>
  );
}

export function formatRecordTime(value: string | null | undefined): string {
  return value ? formatDateTimeIST(value) : "—";
}
