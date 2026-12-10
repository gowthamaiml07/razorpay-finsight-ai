import type { ReactNode } from "react";
import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { ALERT_SYNTHETIC_NOTICE } from "@/lib/data/alerts";
import { cn } from "@/lib/utils";

export function AlertNotice({ className, children }: { className?: string; children?: ReactNode }) {
  return (
    <p
      className={cn("rounded-lg border border-indigo-200 bg-ai-soft/50 px-3 py-2 text-[11px] leading-relaxed text-muted-foreground", className)}
      data-testid="alert-synthetic-notice"
    >
      {children ?? ALERT_SYNTHETIC_NOTICE}
    </p>
  );
}

export function humanize(value: string): string {
  return value
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (character) => character.toUpperCase());
}

export function formatCount(value: number | undefined): string {
  if (value === undefined) return "—";
  return value.toLocaleString("en-IN");
}

export function formatScore(value: number | null | undefined): string {
  if (value === undefined || value === null) return "—";
  return value.toFixed(3);
}

export function SeverityDot({ severity }: { severity: string }) {
  const tone =
    severity === "critical" || severity === "danger"
      ? "bg-destructive"
      : severity === "high" || severity === "warning"
        ? "bg-warning"
        : severity === "medium"
          ? "bg-primary"
          : "bg-muted-foreground/60";
  return <span className={cn("h-1.5 w-1.5 shrink-0 rounded-full", tone)} aria-hidden="true" />;
}

export function AlertTypeBadge({ value }: { value: string }) {
  return (
    <Badge variant="neutral" className="whitespace-normal text-left">
      {humanize(value)}
    </Badge>
  );
}

export function relatedRecordLink(entityType: string, entityId: string): { href: string; label: string } | null {
  if (!entityId) return null;
  const type = entityType.toLowerCase();
  if (type.includes("refund")) return { href: `/refunds/${encodeURIComponent(entityId)}`, label: "Refund detail" };
  if (type.includes("payment") || type.includes("transaction")) {
    return { href: `/transactions/${encodeURIComponent(entityId)}`, label: "Payment detail" };
  }
  if (type.includes("settlement") || type.includes("payout")) {
    return { href: `/settlements/${encodeURIComponent(entityId)}`, label: "Payout detail" };
  }
  if (type.includes("invoice")) return { href: `/invoices/${encodeURIComponent(entityId)}`, label: "Invoice detail" };
  if (type.includes("tax")) return { href: `/tax/${encodeURIComponent(entityId)}`, label: "Tax record" };
  if (type.includes("report")) return { href: `/reports/${encodeURIComponent(entityId)}`, label: "Report detail" };
  return null;
}

export function RelatedRecordLink({ entityType, entityId }: { entityType: string; entityId: string }) {
  const link = relatedRecordLink(entityType, entityId);
  if (!link) return <span className="text-muted-foreground">—</span>;
  return (
    <Link href={link.href} className="text-xs font-medium text-primary hover:underline" data-testid="alert-related-record">
      {link.label}
    </Link>
  );
}

export function DetailRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1 border-b border-border/70 py-2.5 last:border-0 sm:flex-row sm:items-start sm:justify-between sm:gap-6">
      <span className="shrink-0 text-[11px] font-medium uppercase tracking-wide text-muted-foreground">{label}</span>
      <span className="min-w-0 text-right text-xs text-foreground">{children}</span>
    </div>
  );
}
