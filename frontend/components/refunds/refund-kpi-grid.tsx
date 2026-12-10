"use client";

import { ArrowDownToLine, Clock3, Percent, ReceiptText } from "lucide-react";
import { KpiCard } from "@/components/shared/kpi-card";
import type { RefundSummary } from "@/lib/api/refunds";
import { formatBps, formatPaise } from "@/lib/format";

function metric(summary: RefundSummary | undefined, key: string): number {
  return summary?.kpis[key] ?? 0;
}

export function RefundKpiGrid({ summary, loading = false }: { summary?: RefundSummary; loading?: boolean }) {
  const rateBasis = summary?.rate_basis === "count" ? "refund request rate" : "refund value rate";
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4" data-testid="refund-kpi-grid">
      <KpiCard
        label="Processed refunds"
        value={formatPaise(metric(summary, "processed_refund_amount_paise"))}
        caption={`${metric(summary, "processed_refund_count").toLocaleString("en-IN")} processed requests`}
        icon={ArrowDownToLine}
        accent="red"
        loading={loading}
      />
      <KpiCard
        label="Pending reservations"
        value={formatPaise(metric(summary, "pending_refund_amount_paise"))}
        caption={`${metric(summary, "pending_refund_count").toLocaleString("en-IN")} awaiting completion`}
        icon={Clock3}
        accent="amber"
        loading={loading}
      />
      <KpiCard
        label="Refund rate"
        value={formatBps(metric(summary, "refund_rate_bps"))}
        caption={`${rateBasis} against captured payments`}
        icon={Percent}
        accent="blue"
        loading={loading}
      />
      <KpiCard
        label="Refund requests"
        value={(summary?.kpis.request_count ?? summary?.metrics.request_count ?? 0).toLocaleString("en-IN")}
        caption={`${summary?.metrics.full_refund_count ?? 0} full · ${summary?.metrics.partial_refund_count ?? 0} partial`}
        icon={ReceiptText}
        accent="indigo"
        loading={loading}
      />
    </div>
  );
}
