import type { ReactNode } from "react";
import type { BadgeProps } from "@/components/ui/badge-types";

export type StatusTone = "success" | "warning" | "danger" | "primary" | "neutral" | "ai";

export type StatusDescriptor = {
  label: string;
  tone: StatusTone;
  dotClassName: string;
};

const STATUS_MAP: Record<string, StatusDescriptor> = {
  created: { label: "Created", tone: "neutral", dotClassName: "bg-muted-foreground/60" },
  authorized: { label: "Authorized", tone: "primary", dotClassName: "bg-primary" },
  captured: { label: "Captured", tone: "success", dotClassName: "bg-success" },
  failed: { label: "Failed", tone: "danger", dotClassName: "bg-destructive" },
  partially_refunded: { label: "Partially refunded", tone: "warning", dotClassName: "bg-warning" },
  refunded: { label: "Refunded", tone: "primary", dotClassName: "bg-primary" },
  pending: { label: "Pending", tone: "warning", dotClassName: "bg-warning" },
  processing: { label: "Processing", tone: "warning", dotClassName: "bg-warning" },
  completed: { label: "Completed", tone: "success", dotClassName: "bg-success" },
  settled: { label: "Settled", tone: "success", dotClassName: "bg-success" },
  processed_refund: { label: "Processed", tone: "success", dotClassName: "bg-success" },
  draft: { label: "Draft", tone: "neutral", dotClassName: "bg-muted-foreground/60" },
  issued: { label: "Issued", tone: "primary", dotClassName: "bg-primary" },
  paid: { label: "Paid", tone: "success", dotClassName: "bg-success" },
  overdue: { label: "Overdue", tone: "danger", dotClassName: "bg-destructive" },
  cancelled: { label: "Cancelled", tone: "neutral", dotClassName: "bg-muted-foreground/60" },
  critical: { label: "Critical", tone: "danger", dotClassName: "bg-destructive" },
  high: { label: "High", tone: "warning", dotClassName: "bg-warning" },
  medium: { label: "Medium", tone: "primary", dotClassName: "bg-primary" },
  low: { label: "Low", tone: "neutral", dotClassName: "bg-muted-foreground/60" },
  resolved: { label: "Resolved", tone: "success", dotClassName: "bg-success" },
  running: { label: "Running", tone: "success", dotClassName: "bg-success" },
  paused: { label: "Paused", tone: "warning", dotClassName: "bg-warning" },
  stopped: { label: "Stopped", tone: "neutral", dotClassName: "bg-muted-foreground/60" },
  error: { label: "Error", tone: "danger", dotClassName: "bg-destructive" },
  connected: { label: "Connected", tone: "success", dotClassName: "bg-success" },
  connecting: { label: "Connecting", tone: "primary", dotClassName: "bg-primary" },
  reconnecting: { label: "Reconnecting", tone: "warning", dotClassName: "bg-warning" },
  disconnected: { label: "Disconnected", tone: "danger", dotClassName: "bg-destructive" },
  open: { label: "Open", tone: "warning", dotClassName: "bg-warning" },
  active: { label: "Active", tone: "success", dotClassName: "bg-success" },
  ready: { label: "Ready", tone: "success", dotClassName: "bg-success" },
  scheduled: { label: "Scheduled", tone: "neutral", dotClassName: "bg-muted-foreground/60" },
  sent: { label: "Sent", tone: "neutral", dotClassName: "bg-muted-foreground/60" },
  info: { label: "Info", tone: "primary", dotClassName: "bg-primary" },
  danger: { label: "Danger", tone: "danger", dotClassName: "bg-destructive" },
  discrepancy: { label: "Discrepancy", tone: "danger", dotClassName: "bg-destructive" },
  not_eligible: { label: "Not eligible", tone: "neutral", dotClassName: "bg-muted-foreground/60" },
  matched: { label: "Matched", tone: "success", dotClassName: "bg-success" },
  partially_matched: { label: "Partially matched", tone: "warning", dotClassName: "bg-warning" },
  unmatched: { label: "Unmatched", tone: "danger", dotClassName: "bg-destructive" },
  shortfall: { label: "Shortfall", tone: "danger", dotClassName: "bg-destructive" },
  excess_payout: { label: "Excess payout", tone: "warning", dotClassName: "bg-warning" },
  missing_evidence: { label: "Missing evidence", tone: "warning", dotClassName: "bg-warning" },
  pending_settlement: { label: "Pending settlement", tone: "primary", dotClassName: "bg-primary" },
  resolved_internally: { label: "Resolved internally", tone: "success", dotClassName: "bg-success" },
  payout_shortfall: { label: "Payout shortfall", tone: "danger", dotClassName: "bg-destructive" },
  payout_excess: { label: "Payout excess", tone: "warning", dotClassName: "bg-warning" },
  insufficient_evidence: { label: "Insufficient evidence", tone: "warning", dotClassName: "bg-warning" },
  requires_review: { label: "Requires review", tone: "warning", dotClassName: "bg-warning" },
  simulated: { label: "Simulated", tone: "ai", dotClassName: "bg-accent" },
};

function normalizeStatus(status: string): string {
  return status.trim().toLowerCase().replace(/[\s-]+/g, "_");
}

export function getStatusDescriptor(status: string): StatusDescriptor {
  const normalized = normalizeStatus(status);
  if (normalized === "processed" || normalized === "processed_refund") return STATUS_MAP.processed_refund;
  return (
    STATUS_MAP[normalized] ?? {
      label: status
        .replace(/[_-]+/g, " ")
        .replace(/\b\w/g, (char) => char.toUpperCase()),
      tone: "neutral",
      dotClassName: "bg-muted-foreground/60",
    }
  );
}

export function statusToneToBadgeVariant(tone: StatusTone): NonNullable<BadgeProps["variant"]> {
  return tone;
}

export type StatusBadgeProps = Omit<BadgeProps, "variant"> & {
  status: string;
  children?: ReactNode;
};
