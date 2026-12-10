"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { FinancialAmount } from "@/components/shared/financial-amount";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { formatBps } from "@/lib/format";
import { cn } from "@/lib/utils";

export type TaxComplianceData<T> = {
  metrics: Record<string, unknown>;
  items: T[];
  note?: string;
  previous_metrics?: Record<string, unknown> | null;
};

export function TaxPanel({
  title,
  description,
  testId,
  icon,
  children,
  className,
}: {
  title: string;
  description: string;
  testId: string;
  icon?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <Card className={cn("min-w-0", className)} data-testid={testId}>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          {icon}
          {title}
        </CardTitle>
        <CardDescription className="mt-1">{description}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">{children}</CardContent>
    </Card>
  );
}

export function metricNumber(payload: Record<string, unknown> | undefined, key: string): number {
  const value = payload?.[key];
  return typeof value === "number" && Number.isSafeInteger(value) ? value : 0;
}

export function metricText(payload: Record<string, unknown> | undefined, key: string): string {
  const value = payload?.[key];
  return typeof value === "string" ? value : "";
}

export function fieldNumber(record: Record<string, unknown>, key: string): number {
  const value = record[key];
  return typeof value === "number" && Number.isSafeInteger(value) ? value : 0;
}

export function fieldString(record: Record<string, unknown>, key: string): string {
  const value = record[key];
  return typeof value === "string" ? value : "";
}

export function fieldBoolean(record: Record<string, unknown>, key: string): boolean {
  return record[key] === true;
}

export function formatLabel(value: string): string {
  return value.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

export function statusVariant(status: string): "neutral" | "success" | "warning" | "danger" | "primary" | "ai" {
  if (["matched", "satisfied", "recorded", "available", "reviewed_internally", "completed"].includes(status)) return "success";
  if (["difference_detected", "data_inconsistency", "additional_evidence_required", "failed"].includes(status)) return "danger";
  if (["missing_evidence", "review_required", "requires_review", "under_review", "not_applicable"].includes(status)) return "warning";
  if (["informational", "not_reviewed"].includes(status)) return "primary";
  return "neutral";
}

export function TaxStatusBadge({ status }: { status: string }) {
  return <Badge variant={statusVariant(status)}>{formatLabel(status)}</Badge>;
}

export type TaxMetricKind = "money" | "signed-money" | "count" | "bps" | "text";

export function MetricStrip({
  metrics,
  rows,
}: {
  metrics: Record<string, unknown> | undefined;
  rows: { label: string; key: string; kind?: TaxMetricKind }[];
}) {
  return (
    <div className="grid grid-cols-2 gap-2 lg:grid-cols-4">
      {rows.map((row) => {
        const kind = row.kind ?? "money";
        const value = metrics?.[row.key];
        let content: ReactNode;
        if (kind === "money") content = <FinancialAmount value={metricNumber(metrics, row.key)} />;
        else if (kind === "signed-money") content = <FinancialAmount value={metricNumber(metrics, row.key)} signed />;
        else if (kind === "bps") content = formatBps(metricNumber(metrics, row.key));
        else if (kind === "count") content = metricNumber(metrics, row.key).toLocaleString("en-IN");
        else content = typeof value === "string" && value ? value : "—";
        return (
          <div key={row.key} className="min-w-0 rounded-lg border border-border bg-muted/20 p-3">
            <div className="truncate text-[11px] text-muted-foreground">{row.label}</div>
            <div className="financial-number mt-1 text-sm font-semibold text-foreground">{content}</div>
          </div>
        );
      })}
    </div>
  );
}

export function TaxSourceLink({ href, label = "Open source" }: { href: string; label?: string }) {
  if (!href.startsWith("/") || href.startsWith("//")) return <span className="text-xs text-muted-foreground">Source unavailable</span>;
  return (
    <Link
      href={href}
      className="text-xs font-medium text-primary hover:underline"
      data-testid="tax-source-link"
    >
      {label}
    </Link>
  );
}

export function TaxEmptyRow({ label }: { label: string }) {
  return <p className="py-6 text-center text-sm text-muted-foreground">{label}</p>;
}

export function TaxRecordRow({
  title,
  subtitle,
  badge,
  children,
  sourcePath,
}: {
  title: string;
  subtitle?: string;
  badge?: ReactNode;
  children?: ReactNode;
  sourcePath?: string;
}) {
  return (
    <div className="rounded-lg border border-border p-3 text-xs" data-testid="tax-compliance-row">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="truncate font-semibold text-foreground">{title}</div>
          {subtitle ? <div className="mt-0.5 truncate text-muted-foreground">{subtitle}</div> : null}
        </div>
        {badge}
      </div>
      {children ? <div className="mt-2 grid grid-cols-1 gap-1.5 text-muted-foreground sm:grid-cols-2">{children}</div> : null}
      {sourcePath ? <div className="mt-2">{<TaxSourceLink href={sourcePath} />}</div> : null}
    </div>
  );
}

export function DataPoint({ label, children }: { label: string; children: ReactNode }) {
  return (
    <span className="min-w-0 truncate">
      {label}: <span className="financial-number text-foreground">{children}</span>
    </span>
  );
}
