"use client";

import { useState, type ReactNode } from "react";
import Link from "next/link";
import type { ColumnDef } from "@tanstack/react-table";
import { Bot, ExternalLink, Info, Sparkles } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { DataTable } from "@/components/shared/data-table";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { FinancialAmount } from "@/components/shared/financial-amount";
import { StatusBadge } from "@/components/shared/status-badge";
import { CopyReferenceButton } from "@/components/shared/copy-reference-button";
import { SettlementExportButton } from "@/components/settlements/settlement-filter-bar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Sheet, SheetBody, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  downloadCsvBlob,
  settlementDetailExportPath,
  type SettlementAdjustmentRow,
  type SettlementDetail,
  type SettlementDiscrepancy,
  type SettlementEvidence,
  type SettlementRefundRow,
  type SettlementTimelineEntry,
  type SettlementTransactionRow,
} from "@/lib/api/client";
import { settlementQueries } from "@/lib/api/queries";
import { useActiveMerchant } from "@/components/auth/auth-provider";
import { formatBps, formatDateIST, formatDateTimeIST, formatReference } from "@/lib/format";
import { useBackendStatus } from "@/lib/hooks/use-backend-status";

type SettlementDetailSectionsProps = {
  settlementId: string;
  detail: SettlementDetail;
  refetching?: boolean;
  refetchInterval?: number | false;
};

function message(error: Error | null | undefined, fallback: string): string {
  return error?.message ?? fallback;
}

function EmptySection({ title, description }: { title: string; description: string }) {
  return <EmptyState title={title} description={description} />;
}

function SectionError({ error, onRetry, title }: { error: Error | null; onRetry: () => void; title: string }) {
  return <ErrorState title={title} message={message(error, "This section could not be loaded.")} onRetry={onRetry} />;
}

function DetailRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="min-w-0 border-b border-border/60 py-2 last:border-0">
      <dt className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">{label}</dt>
      <dd className="mt-1 break-words text-xs text-foreground">{children}</dd>
    </div>
  );
}

function WaterfallTable({ detail }: { detail: SettlementDetail }) {
  const breakdown = detail.breakdown;
  const rows: { label: string; value: number; tone?: "muted" | "strong" | "danger" }[] = [
    { label: "Gross captured", value: breakdown.gross_captured_paise, tone: "strong" },
    { label: "Refund deductions", value: -breakdown.refund_deductions_paise, tone: "muted" },
    { label: "Processing fees", value: -breakdown.processing_fees_paise, tone: "muted" },
    { label: "Processing GST", value: -breakdown.processing_gst_paise, tone: "muted" },
    { label: "Signed adjustments", value: breakdown.signed_adjustments_paise, tone: "muted" },
    { label: "Expected payout", value: breakdown.expected_payout_paise, tone: "strong" },
    { label: "Actual payout", value: breakdown.actual_payout_paise, tone: "strong" },
    { label: "Signed discrepancy", value: breakdown.discrepancy_paise, tone: breakdown.discrepancy_paise === 0 ? "muted" : "danger" },
  ];
  return (
    <div className="thin-scrollbar overflow-x-auto">
      <table className="w-full min-w-[420px] border-collapse text-left text-xs">
        <caption className="mb-3 text-left text-[11px] text-muted-foreground">
          Payout waterfall with exact authoritative amounts in integer paise.
        </caption>
        <thead>
          <tr className="border-b border-border">
            <th scope="col" className="py-2 font-semibold text-muted-foreground">Component</th>
            <th scope="col" className="py-2 text-right font-semibold text-muted-foreground">Amount</th>
            <th scope="col" className="py-2 text-right font-semibold text-muted-foreground">Paise</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.label} className="border-b border-border/60 last:border-0">
              <th scope="row" className="py-2 font-medium text-foreground">{row.label}</th>
              <td className="py-2 text-right">
                <FinancialAmount
                  value={row.value}
                  signed
                  className={
                    row.tone === "danger"
                      ? "font-semibold text-destructive"
                      : row.tone === "strong"
                        ? "font-semibold"
                        : "text-muted-foreground"
                  }
                />
              </td>
              <td className="financial-number py-2 text-right text-muted-foreground">{row.value.toLocaleString("en-IN")}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function SettlementOverview({ detail }: { detail: SettlementDetail }) {
  const activeMerchant = useActiveMerchant();
  const settlement = detail.settlement;
  return (
    <div className="grid min-w-0 grid-cols-1 gap-4 2xl:grid-cols-[minmax(0,1fr)_minmax(360px,1.1fr)]">
      <Card className="min-w-0">
        <CardHeader>
          <CardTitle>Settlement ledger</CardTitle>
          <CardDescription className="mt-1">Authoritative record with Asia/Kolkata display timestamps.</CardDescription>
        </CardHeader>
        <CardContent>
          <dl className="grid min-w-0 grid-cols-1 gap-x-6 sm:grid-cols-2">
            <DetailRow label="Settlement ID">
              <span className="financial-number inline-flex items-center gap-1">
                {settlement.id}
                <CopyReferenceButton value={settlement.id} />
              </span>
            </DetailRow>
            <DetailRow label="Reference">
              <span className="financial-number inline-flex items-center gap-1">
                {formatReference(settlement.settlement_reference)}
                <CopyReferenceButton value={settlement.settlement_reference} />
              </span>
            </DetailRow>
            <DetailRow label="UTR"><span className="financial-number">{formatReference(settlement.utr_reference)}</span></DetailRow>
            <DetailRow label="Merchant">{activeMerchant.name} · {activeMerchant.accountLabel}</DetailRow>
            <DetailRow label="Settlement date">{formatDateIST(settlement.settlement_date)} IST</DetailRow>
            <DetailRow label="Created">{formatDateTimeIST(settlement.created_at, true)} IST</DetailRow>
            <DetailRow label="Last updated">{formatDateTimeIST(settlement.updated_at, true)} IST</DetailRow>
            <DetailRow label="Settlement status"><StatusBadge status={settlement.settlement_status} /></DetailRow>
            <DetailRow label="Reconciliation"><StatusBadge status={detail.reconciliation_status} /></DetailRow>
            <DetailRow label="Schedule"><Badge variant={settlement.scheduled_status === "upcoming" ? "warning" : "neutral"}>{settlement.scheduled_status.replace("_", " ")}</Badge></DetailRow>
            <DetailRow label="Transaction count">{detail.transaction_count.toLocaleString("en-IN")} · {detail.settlement.transaction_count.toLocaleString("en-IN")} allocated</DetailRow>
            <DetailRow label="Data source"><Badge variant="ai">{settlement.data_source}</Badge></DetailRow>
            <DetailRow label="Data freshness">{formatDateTimeIST(detail.generated_at, true)} IST</DetailRow>
          </dl>
        </CardContent>
      </Card>

      <div className="min-w-0 space-y-4">
        <Card className="min-w-0">
          <CardHeader>
            <CardTitle>Expected vs actual payout</CardTitle>
            <CardDescription className="mt-1">Signed discrepancy reconciles from the settlement breakdown.</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid min-w-0 grid-cols-1 gap-3 sm:grid-cols-3">
              <div className="rounded-lg border border-border bg-muted/30 p-3">
                <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Expected</p>
                <FinancialAmount value={settlement.expected_payout_paise} className="mt-1 text-base font-semibold" />
              </div>
              <div className="rounded-lg border border-border bg-muted/30 p-3">
                <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Actual</p>
                <FinancialAmount value={settlement.actual_payout_paise} className="mt-1 text-base font-semibold" />
              </div>
              <div className="rounded-lg border border-border bg-muted/30 p-3">
                <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Discrepancy</p>
                <FinancialAmount value={settlement.discrepancy_paise} signed className="mt-1 text-base font-semibold" />
              </div>
            </div>
          </CardContent>
        </Card>
        <Card className="min-w-0">
          <CardHeader>
            <CardTitle>Payout waterfall</CardTitle>
            <CardDescription className="mt-1">The table is the accessible equivalent of the waterfall.</CardDescription>
          </CardHeader>
          <CardContent><WaterfallTable detail={detail} /></CardContent>
        </Card>
      </div>
    </div>
  );
}

const transactionColumns: ColumnDef<SettlementTransactionRow>[] = [
  { accessorKey: "payment_id", header: "Payment", cell: ({ row }) => <Link href={`/transactions/${encodeURIComponent(row.original.payment_id)}`} className="financial-number text-xs text-primary hover:underline">{row.original.payment_id}</Link> },
  { accessorKey: "order_id", header: "Order", cell: ({ row }) => <span className="financial-number text-xs text-muted-foreground">{row.original.order_id}</span> },
  { accessorKey: "payment_method", header: "Method", cell: ({ row }) => <Badge variant="neutral">{row.original.payment_method}</Badge> },
  { accessorKey: "payment_status", header: "Status", cell: ({ row }) => <StatusBadge status={row.original.payment_status} /> },
  { accessorKey: "captured_at", header: "Captured", cell: ({ row }) => <span className="text-xs text-muted-foreground">{formatDateTimeIST(row.original.captured_at)}</span> },
  { accessorKey: "allocated_amount_paise", header: "Allocated", cell: ({ row }) => <FinancialAmount value={row.original.allocated_amount_paise} className="text-xs" /> },
  { accessorKey: "net_contribution_paise", header: "Net contribution", cell: ({ row }) => <FinancialAmount value={row.original.net_contribution_paise} className="text-xs font-semibold" /> },
  { accessorKey: "allocation_share_bps", header: "Share", cell: ({ row }) => <span className="financial-number text-xs">{formatBps(row.original.allocation_share_bps)}</span> },
];

const refundColumns: ColumnDef<SettlementRefundRow>[] = [
  { accessorKey: "refund_reference", header: "Refund", cell: ({ row }) => (
    <Link href={`/refunds/${encodeURIComponent(row.original.id)}`} className="text-xs font-medium text-primary hover:underline" data-testid="settlement-refund-link">
      {row.original.refund_reference}
    </Link>
  ) },
  { accessorKey: "payment_id", header: "Payment", cell: ({ row }) => <Link href={`/transactions/${encodeURIComponent(row.original.payment_id)}`} className="financial-number text-xs text-primary hover:underline">{row.original.payment_id}</Link> },
  { accessorKey: "amount_paise", header: "Amount", cell: ({ row }) => <FinancialAmount value={row.original.amount_paise} className="text-xs" /> },
  { accessorKey: "deducted_amount_paise", header: "Deducted", cell: ({ row }) => <FinancialAmount value={row.original.deducted_amount_paise} className="text-xs" /> },
  { accessorKey: "refund_status", header: "Status", cell: ({ row }) => <StatusBadge status={row.original.refund_status} /> },
  { accessorKey: "deduction_status", header: "Deduction", cell: ({ row }) => <StatusBadge status={row.original.deduction_status} /> },
  { accessorKey: "processed_at", header: "Processed", cell: ({ row }) => <span className="text-xs text-muted-foreground">{formatDateTimeIST(row.original.processed_at)}</span> },
];

const adjustmentColumns: ColumnDef<SettlementAdjustmentRow>[] = [
  { accessorKey: "adjustment_type", header: "Type", cell: ({ row }) => <Badge variant="neutral">{row.original.adjustment_type}</Badge> },
  { accessorKey: "signed_amount_paise", header: "Amount", cell: ({ row }) => <FinancialAmount value={row.original.signed_amount_paise} signed className="text-xs font-semibold" /> },
  { accessorKey: "reason", header: "Reason", cell: ({ row }) => <span className="text-xs text-muted-foreground">{row.original.reason}</span> },
  { accessorKey: "reference", header: "Reference", cell: ({ row }) => <span className="financial-number text-xs">{formatReference(row.original.reference)}</span> },
  { accessorKey: "created_at", header: "Recorded", cell: ({ row }) => <span className="text-xs text-muted-foreground">{formatDateTimeIST(row.original.created_at)}</span> },
];

function SettlementTransactionsSection({ settlementId, refetchInterval }: { settlementId: string; refetchInterval: number | false }) {
  const [page, setPage] = useState(1);
  const query = useQuery({ ...settlementQueries.transactions(settlementId, { page, pageSize: 10 }), refetchInterval });
  return (
    <Card className="min-w-0">
      <CardHeader>
        <CardTitle>Allocated transactions</CardTitle>
        <CardDescription className="mt-1">Payments contributing to this settlement payout.</CardDescription>
      </CardHeader>
      <CardContent className="p-0">
        {query.isError ? (
          <div className="p-4"><SectionError error={query.error} onRetry={() => void query.refetch()} title="Transactions unavailable" /></div>
        ) : (
          <DataTable
            columns={transactionColumns}
            data={query.data?.items ?? []}
            getRowId={(row) => row.id}
            isLoading={query.isLoading}
            page={page}
            pageSize={10}
            total={query.data?.total}
            emptyMessage="No allocated transactions"
            onPageChange={setPage}
          />
        )}
      </CardContent>
    </Card>
  );
}

function SettlementRefundsSection({ settlementId, refetchInterval }: { settlementId: string; refetchInterval: number | false }) {
  const [page, setPage] = useState(1);
  const query = useQuery({ ...settlementQueries.refunds(settlementId, { page, pageSize: 10 }), refetchInterval });
  return (
    <Card className="min-w-0">
      <CardHeader>
        <CardTitle>Refunds</CardTitle>
        <CardDescription className="mt-1">Refund deductions linked to this settlement cycle.</CardDescription>
      </CardHeader>
      <CardContent className="p-0">
        {query.isError ? (
          <div className="p-4"><SectionError error={query.error} onRetry={() => void query.refetch()} title="Refunds unavailable" /></div>
        ) : (
          <DataTable
            columns={refundColumns}
            data={query.data?.items ?? []}
            getRowId={(row) => row.id}
            isLoading={query.isLoading}
            page={page}
            pageSize={10}
            total={query.data?.total}
            emptyMessage="No refunds linked to this settlement"
            onPageChange={setPage}
          />
        )}
      </CardContent>
    </Card>
  );
}

function SettlementFeesTaxesSection({ settlementId, detail }: { settlementId: string; detail: SettlementDetail }) {
  const [exportError, setExportError] = useState<{ scope: "breakdown" | "transactions"; message: string } | null>(null);
  const [exporting, setExporting] = useState<string | null>(null);
  const breakdown = detail.breakdown;
  const rows: { label: string; value: number; detail?: string }[] = [
    { label: "Processing fees", value: breakdown.processing_fees_paise },
    { label: "Processing GST", value: breakdown.processing_gst_paise },
    { label: "Refund deductions", value: breakdown.refund_deductions_paise },
    { label: "Signed adjustments", value: breakdown.signed_adjustments_paise },
    { label: "Absolute discrepancy", value: breakdown.absolute_discrepancy_paise },
    { label: "Allocation variance", value: breakdown.allocation_variance_paise, detail: `${breakdown.item_count.toLocaleString("en-IN")} settlement items` },
  ];
  const exportCsv = async (scope: "breakdown" | "transactions") => {
    setExportError(null);
    setExporting(scope);
    try {
      await downloadCsvBlob(settlementDetailExportPath(settlementId, scope), `settlement-${scope}.csv`);
    } catch (error) {
      setExportError({
        scope,
        message: error instanceof Error ? error.message : "CSV export failed.",
      });
    } finally {
      setExporting(null);
    }
  };
  return (
    <div className="min-w-0 space-y-4">
      <Card className="min-w-0">
        <CardHeader>
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <CardTitle>Fees, taxes and adjustments</CardTitle>
              <CardDescription className="mt-1">Settlement-level totals and allocation reconciliation.</CardDescription>
            </div>
            <div className="flex flex-wrap items-start gap-2">
              <SettlementExportButton
                label="Breakdown CSV"
                loading={exporting === "breakdown"}
                disabled={exporting !== null}
                error={exportError?.scope === "breakdown" ? exportError.message : null}
                onClick={() => void exportCsv("breakdown")}
              />
              <SettlementExportButton
                label="Transactions CSV"
                loading={exporting === "transactions"}
                disabled={exporting !== null}
                error={exportError?.scope === "transactions" ? exportError.message : null}
                onClick={() => void exportCsv("transactions")}
              />
            </div>
          </div>
        </CardHeader>
        <CardContent>
          <div className="thin-scrollbar overflow-x-auto">
            <table className="w-full min-w-[420px] border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-border">
                  <th scope="col" className="py-2 font-semibold text-muted-foreground">Component</th>
                  <th scope="col" className="py-2 text-right font-semibold text-muted-foreground">Amount</th>
                  <th scope="col" className="py-2 text-right font-semibold text-muted-foreground">Paise</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.label} className="border-b border-border/60 last:border-0">
                    <th scope="row" className="py-2 font-medium text-foreground">
                      {row.label}
                      {row.detail ? <span className="ml-2 text-[10px] font-normal text-muted-foreground">{row.detail}</span> : null}
                    </th>
                    <td className="py-2 text-right"><FinancialAmount value={row.value} signed className="font-medium" /></td>
                    <td className="financial-number py-2 text-right text-muted-foreground">{row.value.toLocaleString("en-IN")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>
      <Card className="min-w-0">
        <CardHeader>
          <CardTitle>Settlement item allocation</CardTitle>
          <CardDescription className="mt-1">Item-level totals compared with the settlement ledger.</CardDescription>
        </CardHeader>
        <CardContent>
          <dl className="grid min-w-0 grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
            {[
              { label: "Item gross", value: breakdown.item_gross_paise },
              { label: "Item refunds", value: breakdown.item_refunds_paise },
              { label: "Item fees", value: breakdown.item_fees_paise },
              { label: "Item GST", value: breakdown.item_gst_paise },
              { label: "Item net", value: breakdown.item_net_paise },
              { label: "Ledger expected", value: breakdown.expected_payout_paise },
            ].map((item) => (
              <div key={item.label} className="min-w-0">
                <dt className="truncate text-[10px] font-medium uppercase tracking-wide text-muted-foreground">{item.label}</dt>
                <dd className="mt-1"><FinancialAmount value={item.value} compact className="text-sm font-semibold" /></dd>
              </div>
            ))}
          </dl>
        </CardContent>
      </Card>
    </div>
  );
}

function SettlementAdjustmentsSection({ settlementId, refetchInterval }: { settlementId: string; refetchInterval: number | false }) {
  const [page, setPage] = useState(1);
  const query = useQuery({ ...settlementQueries.adjustments(settlementId, { page, pageSize: 10 }), refetchInterval });
  return (
    <Card className="min-w-0">
      <CardHeader>
        <CardTitle>Adjustments</CardTitle>
        <CardDescription className="mt-1">Recorded, signed adjustments affecting the expected payout.</CardDescription>
      </CardHeader>
      <CardContent className="p-0">
        {query.isError ? (
          <div className="p-4"><SectionError error={query.error} onRetry={() => void query.refetch()} title="Adjustments unavailable" /></div>
        ) : (
          <DataTable
            columns={adjustmentColumns}
            data={query.data?.items ?? []}
            getRowId={(row) => row.id}
            isLoading={query.isLoading}
            page={page}
            pageSize={10}
            total={query.data?.total}
            emptyMessage="No adjustments recorded"
            onPageChange={setPage}
          />
        )}
      </CardContent>
    </Card>
  );
}

function TimelineSection({ settlementId, refetchInterval }: { settlementId: string; refetchInterval: number | false }) {
  const query = useQuery({ ...settlementQueries.timeline(settlementId), refetchInterval });
  if (query.isError) {
    return <SectionError error={query.error} onRetry={() => void query.refetch()} title="Timeline unavailable" />;
  }
  if (query.isLoading) {
    return <Card className="h-64 p-5" role="status" aria-label="Loading settlement timeline"><div className="h-48 animate-pulse rounded-lg bg-muted" /></Card>;
  }
  if (!query.data?.length) {
    return <EmptySection title="No timeline entries" description="No persisted or expected events are available for this settlement." />;
  }
  return (
    <Card className="min-w-0">
      <CardHeader>
        <CardTitle>Settlement timeline</CardTitle>
        <CardDescription className="mt-1">Persisted events, recorded timestamps and expected future steps.</CardDescription>
      </CardHeader>
      <CardContent>
        <ol className="relative space-y-4 border-l border-border pl-5">
          {query.data.map((entry: SettlementTimelineEntry) => (
            <li key={entry.id} className="relative min-w-0">
              <span className="absolute -left-[25px] top-1 h-2.5 w-2.5 rounded-full border-2 border-card bg-primary" aria-hidden="true" />
              <div className="flex flex-wrap items-center gap-2">
                <p className="text-xs font-semibold text-foreground">{entry.label}</p>
                <Badge variant={entry.source === "expected_future" ? "neutral" : entry.source === "persisted_event" ? "success" : "primary"}>
                  {entry.source.replace("_", " ")}
                </Badge>
              </div>
              <p className="mt-1 text-[11px] leading-relaxed text-muted-foreground">{entry.detail}</p>
              <p className="mt-1 text-[10px] text-muted-foreground">
                {formatDateTimeIST(entry.occurred_at ?? entry.scheduled_for)} IST · {entry.event_type}
              </p>
            </li>
          ))}
        </ol>
      </CardContent>
    </Card>
  );
}

function evidenceValue(value: unknown): string {
  if (value === null || value === undefined) return "—";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function DiscrepancyCard({ settlementId, refetchInterval }: { settlementId: string; refetchInterval: number | false }) {
  const query = useQuery({ ...settlementQueries.discrepancy(settlementId), refetchInterval });
  if (query.isError) {
    return <SectionError error={query.error} onRetry={() => void query.refetch()} title="Discrepancy analysis unavailable" />;
  }
  if (!query.data) {
    return <Card className="h-48 animate-pulse bg-muted/40" role="status" aria-label="Loading discrepancy analysis" />;
  }
  const data: SettlementDiscrepancy = query.data;
  return (
    <Card className="min-w-0">
      <CardHeader>
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <CardTitle>Discrepancy analysis</CardTitle>
            <CardDescription className="mt-1">Deterministic rules over retrieved settlement evidence.</CardDescription>
          </div>
          <StatusBadge status={data.reconciliation_status} />
        </div>
      </CardHeader>
      <CardContent className="min-w-0 space-y-4">
        <div className="grid min-w-0 grid-cols-1 gap-3 sm:grid-cols-3">
          <div><p className="text-[10px] font-semibold uppercase text-muted-foreground">Expected</p><FinancialAmount value={data.expected_payout_paise} className="text-sm font-semibold" /></div>
          <div><p className="text-[10px] font-semibold uppercase text-muted-foreground">Actual</p><FinancialAmount value={data.actual_payout_paise} className="text-sm font-semibold" /></div>
          <div><p className="text-[10px] font-semibold uppercase text-muted-foreground">Signed difference</p><FinancialAmount value={data.signed_discrepancy_paise} signed className="text-sm font-semibold" /></div>
        </div>
        <p className="text-xs leading-relaxed text-foreground">{data.conclusion}</p>
        {data.causes.length === 0 ? (
          <p className="text-[11px] text-muted-foreground">No discrepancy rules were triggered.</p>
        ) : (
          <ul className="space-y-2">
            {data.causes.map((cause) => (
              <li key={cause.rule_id} className="rounded-lg border border-border bg-muted/30 p-3">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant="warning">{cause.label}</Badge>
                  <span className="financial-number text-[10px] text-muted-foreground">{cause.rule_id}</span>
                </div>
                <p className="mt-1.5 text-[11px] leading-relaxed text-muted-foreground">{cause.detail}</p>
                {cause.evidence.length ? (
                  <p className="mt-1 text-[10px] text-muted-foreground">Evidence: {cause.evidence.join(" · ")}</p>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}

function EvidenceSection({ settlementId, refetchInterval }: { settlementId: string; refetchInterval: number | false }) {
  const query = useQuery({ ...settlementQueries.evidence(settlementId), refetchInterval });
  return (
    <div className="min-w-0 space-y-4">
      <DiscrepancyCard settlementId={settlementId} refetchInterval={refetchInterval} />
      <Card className="min-w-0">
        <CardHeader>
          <CardTitle>Financial evidence</CardTitle>
          <CardDescription className="mt-1">Recorded values and source references behind the reconciliation.</CardDescription>
        </CardHeader>
        <CardContent className="p-0">
          {query.isError ? (
            <div className="p-4"><SectionError error={query.error} onRetry={() => void query.refetch()} title="Evidence unavailable" /></div>
          ) : query.isLoading ? (
            <div className="space-y-2 p-4" role="status" aria-label="Loading financial evidence">
              <Skeleton className="h-8 w-full" />
              <Skeleton className="h-8 w-full" />
              <Skeleton className="h-8 w-full" />
            </div>
          ) : !query.data?.length ? (
            <EmptySection title="No evidence recorded" description="This settlement has no linked evidence records." />
          ) : (
            <div className="thin-scrollbar overflow-x-auto">
              <table className="w-full min-w-[720px] border-collapse text-left text-xs">
                <thead className="bg-muted/40">
                  <tr>
                    <th scope="col" className="px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Type</th>
                    <th scope="col" className="px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Entity</th>
                    <th scope="col" className="px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Field</th>
                    <th scope="col" className="px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Recorded value</th>
                    <th scope="col" className="px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Recorded at</th>
                    <th scope="col" className="px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Source</th>
                  </tr>
                </thead>
                <tbody>
                  {(query.data ?? []).map((item: SettlementEvidence, index) => (
                    <tr key={`${item.evidence_type}-${item.entity_id}-${item.field}-${index}`} className="border-b border-border/60 last:border-0">
                      <td className="px-4 py-3"><Badge variant="neutral">{item.evidence_type}</Badge></td>
                      <td className="financial-number px-4 py-3 text-muted-foreground">{item.entity_id}</td>
                      <td className="px-4 py-3 text-foreground">{item.field}</td>
                      <td className="financial-number px-4 py-3 text-foreground" title={evidenceValue(item.recorded_value)}>{evidenceValue(item.recorded_value)}</td>
                      <td className="px-4 py-3 text-muted-foreground">{formatDateTimeIST(item.recorded_at)}</td>
                      <td className="px-4 py-3">
                        <Link href={item.navigation_href} className="inline-flex items-center gap-1 text-[11px] font-medium text-primary hover:underline">
                          {item.source_table_or_api}
                          <ExternalLink className="h-3 w-3" />
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

export function SettlementAssistantAction({ settlementId }: { settlementId: string }) {
  const { config, isError } = useBackendStatus();
  const questions = [
    `Why does settlement ${settlementId} have a payout discrepancy?`,
    `Which transactions contributed to settlement ${settlementId}?`,
    `What evidence verifies the payout for settlement ${settlementId}?`,
  ];
  return (
    <Sheet>
      <SheetTrigger asChild>
        <Button type="button" variant="secondary" size="sm">
          <Sparkles className="h-3.5 w-3.5 text-accent" />
          Ask about settlement
        </Button>
      </SheetTrigger>
      <SheetContent className="max-w-lg">
        <SheetHeader>
          <SheetTitle className="flex items-center gap-2">
            <Bot className="h-4 w-4 text-accent" />
            FinSight Assistant
          </SheetTitle>
          <SheetDescription>
            Contextual questions for settlement {settlementId}. Deterministic evidence is shown in the Financial Evidence tab.
          </SheetDescription>
        </SheetHeader>
        <SheetBody>
          <div className="min-w-0 space-y-4">
            <div className="flex items-start gap-2 rounded-lg border border-indigo-200 bg-ai-soft/60 p-3 text-[11px] leading-relaxed text-foreground">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-accent" />
              <span>
                {isError
                  ? "Backend configuration is unavailable, so no generated answer is shown."
                  : config?.gemini_configured
                    ? "Gemini credentials are configured, but grounded RAG answers are not enabled in this phase. No generated answer is shown."
                    : "Gemini is not configured. Suggested questions are shown for architecture preview only; no generated answer is shown."}
              </span>
            </div>
            <div>
              <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Suggested questions</p>
              <ul className="mt-2 space-y-2">
                {questions.map((question) => (
                  <li key={question} className="rounded-lg border border-border bg-muted/30 p-3 text-xs leading-relaxed text-foreground">
                    {question}
                  </li>
                ))}
              </ul>
            </div>
            <Badge variant="ai">AI integration pending · no fake answers</Badge>
          </div>
        </SheetBody>
      </SheetContent>
    </Sheet>
  );
}

export function SettlementDetailSections({ settlementId, detail, refetching = false, refetchInterval = false }: SettlementDetailSectionsProps) {
  return (
    <Tabs defaultValue="overview" className="min-w-0">
      <TabsList className="flex h-auto w-full flex-wrap justify-start gap-1">
        <TabsTrigger value="overview">Overview</TabsTrigger>
        <TabsTrigger value="transactions">Transactions</TabsTrigger>
        <TabsTrigger value="refunds">Refunds</TabsTrigger>
        <TabsTrigger value="fees">Fees &amp; Taxes</TabsTrigger>
        <TabsTrigger value="adjustments">Adjustments</TabsTrigger>
        <TabsTrigger value="timeline">Timeline</TabsTrigger>
        <TabsTrigger value="evidence">Financial Evidence</TabsTrigger>
      </TabsList>
      {refetching ? <p className="mt-2 text-[11px] text-muted-foreground" role="status">Refreshing authoritative settlement data…</p> : null}
      <TabsContent value="overview" className="min-w-0"><SettlementOverview detail={detail} /></TabsContent>
      <TabsContent value="transactions" className="min-w-0"><SettlementTransactionsSection settlementId={settlementId} refetchInterval={refetchInterval} /></TabsContent>
      <TabsContent value="refunds" className="min-w-0"><SettlementRefundsSection settlementId={settlementId} refetchInterval={refetchInterval} /></TabsContent>
      <TabsContent value="fees" className="min-w-0"><SettlementFeesTaxesSection settlementId={settlementId} detail={detail} /></TabsContent>
      <TabsContent value="adjustments" className="min-w-0"><SettlementAdjustmentsSection settlementId={settlementId} refetchInterval={refetchInterval} /></TabsContent>
      <TabsContent value="timeline" className="min-w-0"><TimelineSection settlementId={settlementId} refetchInterval={refetchInterval} /></TabsContent>
      <TabsContent value="evidence" className="min-w-0"><EvidenceSection settlementId={settlementId} refetchInterval={refetchInterval} /></TabsContent>
    </Tabs>
  );
}
