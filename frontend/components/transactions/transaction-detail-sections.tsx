"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Bot, ExternalLink, Info, Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Sheet, SheetBody, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { CopyReferenceButton } from "@/components/shared/copy-reference-button";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { FinancialAmount } from "@/components/shared/financial-amount";
import { StatusBadge } from "@/components/shared/status-badge";
import { transactionQueries } from "@/lib/api/queries";
import type {
  TransactionDetail,
  TransactionEvidence,
  TransactionExplorerRow,
  TransactionFinancialBreakdown,
  TransactionInvoice,
  TransactionRefundRow,
  TransactionSettlementAllocation,
  TransactionTimelineEntry,
} from "@/lib/api/client";
import { useActiveMerchant } from "@/components/auth/auth-provider";
import { formatDateTimeIST } from "@/lib/format";
import { useBackendStatus } from "@/lib/hooks/use-backend-status";

type TransactionDetailSectionsProps = {
  paymentId: string;
  detail: TransactionDetail;
  refetchInterval?: number | false;
};

function SectionError({ error, onRetry, title }: { error: Error | null; onRetry: () => void; title: string }) {
  return <ErrorState title={title} message={error?.message ?? "This section could not be loaded."} onRetry={onRetry} />;
}

function DetailRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="min-w-0 border-b border-border/60 py-2 last:border-0">
      <dt className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">{label}</dt>
      <dd className="mt-1 break-words text-xs text-foreground">{children}</dd>
    </div>
  );
}

function evidenceValue(item: TransactionEvidence): string {
  const value = item.value ?? item.recorded_value;
  if (value === null || value === undefined) return "—";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function evidenceType(item: TransactionEvidence): string {
  return item.type ?? item.evidence_type ?? "record";
}

function evidenceReference(item: TransactionEvidence): string {
  return item.reference ?? item.entity_id ?? "—";
}

function evidenceSource(item: TransactionEvidence): string {
  return item.source ?? item.source_table_or_api ?? "—";
}

function evidenceNavigation(item: TransactionEvidence): string | null {
  const href = item.navigation ?? item.navigation_href;
  return href && (href.startsWith("/") || href.startsWith("#")) ? href : null;
}

function OverviewSection({ payment }: { payment?: TransactionExplorerRow }) {
  const activeMerchant = useActiveMerchant();
  if (!payment) {
    return <EmptyState title="Payment record unavailable" description="The detail response did not include an authoritative payment row." />;
  }
  return (
    <div className="grid min-w-0 grid-cols-1 gap-4 2xl:grid-cols-[minmax(0,1fr)_minmax(360px,1fr)]">
      <Card className="min-w-0">
        <CardHeader>
          <CardTitle>Payment ledger</CardTitle>
          <CardDescription className="mt-1">Authoritative record with Asia/Kolkata display timestamps.</CardDescription>
        </CardHeader>
        <CardContent>
          <dl className="grid min-w-0 grid-cols-1 gap-x-6 sm:grid-cols-2">
            <DetailRow label="Payment ID">
              <span className="financial-number inline-flex items-center gap-1">
                {payment.payment_id}
                <CopyReferenceButton value={payment.payment_id} />
              </span>
            </DetailRow>
            <DetailRow label="Record ID">{payment.id}</DetailRow>
            <DetailRow label="Order ID">{payment.order_id}</DetailRow>
            <DetailRow label="Customer">{payment.customer_reference}</DetailRow>
            <DetailRow label="Merchant">{activeMerchant.name} · {activeMerchant.accountLabel}</DetailRow>
            <DetailRow label="Payment method">{payment.payment_method}</DetailRow>
            <DetailRow label="Status"><StatusBadge status={payment.payment_status} /></DetailRow>
            <DetailRow label="Refund status">
              {payment.refund_status ? <StatusBadge status={payment.refund_status} /> : "—"}
            </DetailRow>
            <DetailRow label="Settlement allocation"><StatusBadge status={payment.settlement_allocation_status} /></DetailRow>
            <DetailRow label="Settlement statuses">
              {payment.settlement_statuses.length > 0 ? payment.settlement_statuses.map((value) => <StatusBadge key={value} status={value} />) : "—"}
            </DetailRow>
            <DetailRow label="Settlement references">
              <span className="financial-number">{payment.settlement_references.join(", ") || "—"}</span>
            </DetailRow>
            <DetailRow label="Invoice reference"><span className="financial-number">{payment.invoice_reference ?? "—"}</span></DetailRow>
            <DetailRow label="Captured">{formatDateTimeIST(payment.captured_at)} IST</DetailRow>
            <DetailRow label="Created">{formatDateTimeIST(payment.created_at)} IST</DetailRow>
            <DetailRow label="Updated">{formatDateTimeIST(payment.updated_at)} IST</DetailRow>
            <DetailRow label="Data source"><Badge variant="ai">{payment.data_source}</Badge></DetailRow>
          </dl>
        </CardContent>
      </Card>
      <div className="min-w-0 space-y-4">
        <Card className="min-w-0">
          <CardHeader>
            <CardTitle>Payment value</CardTitle>
            <CardDescription className="mt-1">Integer-paise amounts supplied by the authoritative detail API.</CardDescription>
          </CardHeader>
          <CardContent className="grid min-w-0 grid-cols-2 gap-3 sm:grid-cols-3">
            {[
              { label: "Gross", value: payment.amount_paise },
              { label: "Fee", value: payment.fee_paise },
              { label: "GST", value: payment.gst_paise },
              { label: "Net", value: payment.net_paise },
              { label: "Refunded", value: payment.refund_amount_paise },
              { label: "Allocated", value: payment.allocated_amount_paise },
            ].map((item) => (
              <div key={item.label} className="rounded-lg border border-border bg-muted/30 p-3">
                <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">{item.label}</p>
                <FinancialAmount value={item.value} className="mt-1 text-sm font-semibold" />
              </div>
            ))}
          </CardContent>
        </Card>
        <Card className="min-w-0">
          <CardHeader>
            <CardTitle>Failure and discrepancy context</CardTitle>
            <CardDescription className="mt-1">Deterministic record fields; no generated explanations.</CardDescription>
          </CardHeader>
          <CardContent className="min-w-0 space-y-2 text-xs">
            <p><span className="text-muted-foreground">Failure category: </span>{payment.failure_category ?? "—"}</p>
            <p><span className="text-muted-foreground">Failure reason: </span>{payment.failure_reason ?? "—"}</p>
            <div className="flex flex-wrap gap-2">
              <Badge variant={payment.discrepancy_associated ? "danger" : "success"}>
                {payment.discrepancy_associated ? "Discrepancy associated" : "No discrepancy"}
              </Badge>
              <StatusBadge status={payment.settlement_allocation_status} />
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

function TimelineSection({ paymentId, refetchInterval }: { paymentId: string; refetchInterval?: number | false }) {
  const query = useQuery({ ...transactionQueries.timeline(paymentId), refetchInterval });
  if (query.isError) return <SectionError error={query.error} onRetry={() => void query.refetch()} title="Timeline unavailable" />;
  if (query.isLoading) return <Card className="h-56 animate-pulse bg-muted/40" role="status" aria-label="Loading payment timeline" />;
  if (!query.data?.length) return <EmptyState title="No timeline entries" description="No persisted events are available for this payment." />;
  return (
    <Card className="min-w-0">
      <CardHeader>
        <CardTitle>Payment timeline</CardTitle>
        <CardDescription className="mt-1">Persisted events and recorded payment timestamps.</CardDescription>
      </CardHeader>
      <CardContent>
        <ol className="relative space-y-4 border-l border-border pl-5">
          {query.data.map((entry: TransactionTimelineEntry, index) => (
            <li key={entry.id ?? `${entry.event_type}-${index}`} className="relative min-w-0">
              <span className="absolute -left-[25px] top-1 h-2.5 w-2.5 rounded-full border-2 border-card bg-primary" aria-hidden="true" />
              <div className="flex flex-wrap items-center gap-2">
                <p className="text-xs font-semibold text-foreground">{entry.title ?? entry.label ?? entry.event_type ?? "Payment event"}</p>
                {entry.source ? <Badge variant="neutral">{entry.source.replace(/_/g, " ")}</Badge> : null}
                {entry.data_source ? <Badge variant="ai">{entry.data_source}</Badge> : null}
              </div>
              {entry.description ?? entry.detail ? (
                <p className="mt-1 text-[11px] leading-relaxed text-muted-foreground">
                  {entry.description ?? entry.detail}
                </p>
              ) : null}
              <p className="mt-1 text-[10px] text-muted-foreground">
                {formatDateTimeIST(entry.occurred_at ?? entry.created_at ?? entry.scheduled_for)} IST
                {entry.event_type ? ` · ${entry.event_type}` : ""}
              </p>
            </li>
          ))}
        </ol>
      </CardContent>
    </Card>
  );
}

function BreakdownSection({
  paymentId,
  payment,
  refetchInterval,
}: {
  paymentId: string;
  payment?: TransactionExplorerRow;
  refetchInterval?: number | false;
}) {
  const query = useQuery({ ...transactionQueries.breakdown(paymentId), refetchInterval });
  const breakdown: TransactionFinancialBreakdown | null = query.data ?? null;
  const rows: { label: string; value?: number }[] = [
    { label: "Gross captured", value: breakdown?.gross_captured_paise ?? payment?.amount_paise },
    { label: "Processing fees", value: breakdown?.processing_fees_paise ?? payment?.fee_paise },
    { label: "Processing GST", value: breakdown?.processing_gst_paise ?? payment?.gst_paise },
    { label: "Processed refunds", value: breakdown?.processed_refund_paise ?? payment?.refund_amount_paise },
    { label: "Pending refunds", value: breakdown?.pending_refund_paise },
    { label: "Eligible settlement refund deduction", value: breakdown?.eligible_settlement_refund_deduction_paise },
    { label: "Signed adjustment", value: breakdown?.signed_adjustment_paise },
    { label: "Expected net contribution", value: breakdown?.expected_net_contribution_paise },
    { label: "Allocated settlement contribution", value: breakdown?.total_allocated_settlement_contribution_paise ?? payment?.allocated_amount_paise },
    { label: "Remaining unallocated", value: breakdown?.remaining_unallocated_paise },
  ];
  return (
    <Card className="min-w-0">
      <CardHeader>
        <CardTitle>Financial breakdown</CardTitle>
        <CardDescription className="mt-1">Exact authoritative amounts in integer paise. No browser-side recalculation.</CardDescription>
      </CardHeader>
      <CardContent className="min-w-0">
        {query.isError ? (
          <SectionError error={query.error} onRetry={() => void query.refetch()} title="Financial breakdown unavailable" />
        ) : query.isLoading ? (
          <div className="space-y-2"><Skeleton className="h-8 w-full" /><Skeleton className="h-8 w-full" /></div>
        ) : (
          <div className="space-y-3">
            {rows.some((row) => row.value !== undefined) ? (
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
                    {rows.filter((row) => row.value !== undefined).map((row) => (
                      <tr key={row.label} className="border-b border-border/60 last:border-0">
                        <th scope="row" className="py-2 font-medium text-foreground">{row.label}</th>
                        <td className="py-2 text-right"><FinancialAmount value={row.value} className="font-medium" /></td>
                        <td className="financial-number py-2 text-right text-muted-foreground">{row.value?.toLocaleString("en-IN")}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <EmptyState title="No breakdown available" description="The breakdown API did not return financial fields for this payment." />
            )}
            {breakdown?.notes?.length ? (
              <ul className="space-y-1 text-[11px] leading-relaxed text-muted-foreground">
                {breakdown.notes.map((note) => <li key={note}>{note}</li>)}
              </ul>
            ) : null}
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function SettlementsSection({ paymentId, refetchInterval }: { paymentId: string; refetchInterval?: number | false }) {
  const query = useQuery({ ...transactionQueries.settlements(paymentId), refetchInterval });
  return (
    <Card className="min-w-0">
      <CardHeader>
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <CardTitle>Settlement allocations</CardTitle>
            <CardDescription className="mt-1">Payout cycles and allocation shares linked to this payment.</CardDescription>
          </div>
          <Link href="/settlements" className={buttonVariants({ variant: "secondary", size: "sm" })}>
            Settlement explorer
            <ExternalLink className="h-3.5 w-3.5" />
          </Link>
        </div>
      </CardHeader>
      <CardContent className="p-0">
        {query.isError ? (
          <div className="p-4"><SectionError error={query.error} onRetry={() => void query.refetch()} title="Settlement allocations unavailable" /></div>
        ) : query.isLoading ? (
          <div className="space-y-2 p-4"><Skeleton className="h-8 w-full" /><Skeleton className="h-8 w-full" /></div>
        ) : !query.data?.length ? (
          <EmptyState title="No settlement allocations" description="This payment has not been allocated to a settlement cycle." />
        ) : (
          <div className="thin-scrollbar overflow-x-auto">
            <table className="w-full min-w-[820px] border-collapse text-left text-xs">
              <thead className="bg-muted/40">
                <tr>
                  <th scope="col" className="px-4 py-2 text-[10px] font-semibold uppercase text-muted-foreground">Settlement</th>
                  <th scope="col" className="px-4 py-2 text-[10px] font-semibold uppercase text-muted-foreground">Status</th>
                  <th scope="col" className="px-4 py-2 text-right text-[10px] font-semibold uppercase text-muted-foreground">Allocated</th>
                  <th scope="col" className="px-4 py-2 text-right text-[10px] font-semibold uppercase text-muted-foreground">Fee</th>
                  <th scope="col" className="px-4 py-2 text-right text-[10px] font-semibold uppercase text-muted-foreground">GST</th>
                  <th scope="col" className="px-4 py-2 text-right text-[10px] font-semibold uppercase text-muted-foreground">Refund</th>
                  <th scope="col" className="px-4 py-2 text-right text-[10px] font-semibold uppercase text-muted-foreground">Contribution</th>
                </tr>
              </thead>
              <tbody>
                {query.data.map((item: TransactionSettlementAllocation, index) => {
                  const settlementId = item.settlement_id ?? item.id;
                  const detailHref = item.detail_url?.startsWith("/settlements/")
                    ? item.detail_url
                    : settlementId
                      ? `/settlements/${encodeURIComponent(settlementId)}`
                      : null;
                  return (
                    <tr key={item.item_id ?? settlementId ?? index} className="border-b border-border/60 last:border-0">
                      <td className="px-4 py-3">
                        {detailHref ? (
                          <Link href={detailHref} className="financial-number text-primary hover:underline">
                            {item.settlement_reference ?? settlementId}
                          </Link>
                        ) : (
                          <span className="financial-number">{item.settlement_reference ?? "—"}</span>
                        )}
                      </td>
                      <td className="px-4 py-3"><StatusBadge status={item.settlement_status ?? item.reconciliation_status ?? "pending"} /></td>
                      <td className="px-4 py-3 text-right"><FinancialAmount value={item.allocated_amount_paise} /></td>
                      <td className="px-4 py-3 text-right"><FinancialAmount value={item.fee_paise} /></td>
                      <td className="px-4 py-3 text-right"><FinancialAmount value={item.gst_paise} /></td>
                      <td className="px-4 py-3 text-right"><FinancialAmount value={item.refund_paise} /></td>
                      <td className="px-4 py-3 text-right"><FinancialAmount value={item.net_contribution_paise} /></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function RefundsSection({ paymentId, refetchInterval }: { paymentId: string; refetchInterval?: number | false }) {
  const query = useQuery({ ...transactionQueries.refunds(paymentId), refetchInterval });
  return (
    <Card className="min-w-0">
      <CardHeader>
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <CardTitle>Refunds</CardTitle>
            <CardDescription className="mt-1">Refund records linked to this payment and their deduction state.</CardDescription>
          </div>
          <Link href="/refunds" className={buttonVariants({ variant: "secondary", size: "sm" })}>
            Refunds workspace
            <ExternalLink className="h-3.5 w-3.5" />
          </Link>
        </div>
      </CardHeader>
      <CardContent className="p-0">
        {query.isError ? (
          <div className="p-4"><SectionError error={query.error} onRetry={() => void query.refetch()} title="Refunds unavailable" /></div>
        ) : query.isLoading ? (
          <div className="space-y-2 p-4"><Skeleton className="h-8 w-full" /><Skeleton className="h-8 w-full" /></div>
        ) : !query.data?.length ? (
          <EmptyState title="No refunds" description="No refund records are linked to this payment." />
        ) : (
          <div className="thin-scrollbar overflow-x-auto">
            <table className="w-full min-w-[640px] border-collapse text-left text-xs">
              <thead className="bg-muted/40">
                <tr>
                  <th scope="col" className="px-4 py-2 text-[10px] font-semibold uppercase text-muted-foreground">Refund</th>
                  <th scope="col" className="px-4 py-2 text-[10px] font-semibold uppercase text-muted-foreground">Status</th>
                  <th scope="col" className="px-4 py-2 text-right text-[10px] font-semibold uppercase text-muted-foreground">Amount</th>
                  <th scope="col" className="px-4 py-2 text-right text-[10px] font-semibold uppercase text-muted-foreground">Deducted</th>
                  <th scope="col" className="px-4 py-2 text-[10px] font-semibold uppercase text-muted-foreground">Processed</th>
                </tr>
              </thead>
              <tbody>
                {query.data.map((item: TransactionRefundRow, index) => (
                  <tr key={item.id ?? item.refund_reference ?? index} className="border-b border-border/60 last:border-0">
                    <td className="financial-number px-4 py-3">
                      {item.id ? (
                        <Link href={`/refunds/${encodeURIComponent(item.id)}`} className="text-primary hover:underline" data-testid="transaction-refund-link">
                          {item.refund_reference ?? "—"}
                        </Link>
                      ) : (
                        item.refund_reference ?? "—"
                      )}
                    </td>
                    <td className="px-4 py-3"><StatusBadge status={item.refund_status ?? "pending"} /></td>
                    <td className="px-4 py-3 text-right"><FinancialAmount value={item.amount_paise} /></td>
                    <td className="px-4 py-3 text-right"><FinancialAmount value={item.settlement_deduction_paise ?? item.deducted_amount_paise} /></td>
                    <td className="px-4 py-3 text-muted-foreground">{formatDateTimeIST(item.processed_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function InvoiceSection({ paymentId, refetchInterval }: { paymentId: string; refetchInterval?: number | false }) {
  const query = useQuery({ ...transactionQueries.invoice(paymentId), refetchInterval });
  return (
    <Card className="min-w-0">
      <CardHeader>
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <CardTitle>Invoice</CardTitle>
            <CardDescription className="mt-1">Invoice linked to this payment, with authoritative tax totals.</CardDescription>
          </div>
          <Link href="/invoices" className={buttonVariants({ variant: "secondary", size: "sm" })}>
            Invoices workspace
            <ExternalLink className="h-3.5 w-3.5" />
          </Link>
        </div>
      </CardHeader>
      <CardContent className="min-w-0">
        {query.isError ? (
          <SectionError error={query.error} onRetry={() => void query.refetch()} title="Invoice unavailable" />
        ) : query.isLoading ? (
          <Skeleton className="h-40 w-full" />
        ) : !query.data ? (
          <EmptyState title="No invoice linked" description="This payment does not have an associated invoice record." />
        ) : (
          <InvoiceCard invoice={query.data} />
        )}
      </CardContent>
    </Card>
  );
}

function InvoiceCard({ invoice }: { invoice: TransactionInvoice }) {
  return (
    <div className="min-w-0 space-y-4">
      <dl className="grid min-w-0 grid-cols-1 gap-x-6 sm:grid-cols-2">
        <DetailRow label="Invoice number"><span className="financial-number">{invoice.invoice_number ?? "—"}</span></DetailRow>
        <DetailRow label="Customer">{invoice.customer_reference ?? "—"}</DetailRow>
        <DetailRow label="Status"><StatusBadge status={invoice.invoice_status ?? "draft"} /></DetailRow>
        <DetailRow label="Data source">{invoice.data_source ? <Badge variant="ai">{invoice.data_source}</Badge> : "—"}</DetailRow>
      </dl>
      <div className="grid min-w-0 grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          { label: "Subtotal", value: invoice.subtotal_paise },
          { label: "Tax", value: invoice.tax_amount_paise },
          { label: "Total", value: invoice.total_amount_paise },
        ].map((item) => (
          <div key={item.label} className="rounded-lg border border-border bg-muted/30 p-3">
            <p className="text-[10px] font-semibold uppercase text-muted-foreground">{item.label}</p>
            <FinancialAmount value={item.value} className="mt-1 text-sm font-semibold" />
          </div>
        ))}
      </div>
      <p className="text-[11px] text-muted-foreground">
        Issued {formatDateTimeIST(invoice.issued_at)} IST · Due {formatDateTimeIST(invoice.due_at)} IST · Paid {formatDateTimeIST(invoice.paid_at)} IST
      </p>
    </div>
  );
}

function EvidenceSection({ paymentId, refetchInterval }: { paymentId: string; refetchInterval?: number | false }) {
  const query = useQuery({ ...transactionQueries.evidence(paymentId), refetchInterval });
  return (
    <Card className="min-w-0">
      <CardHeader>
        <CardTitle>Financial evidence</CardTitle>
        <CardDescription className="mt-1">Recorded values and source references behind this payment.</CardDescription>
      </CardHeader>
      <CardContent className="p-0">
        {query.isError ? (
          <div className="p-4"><SectionError error={query.error} onRetry={() => void query.refetch()} title="Evidence unavailable" /></div>
        ) : query.isLoading ? (
          <div className="space-y-2 p-4"><Skeleton className="h-8 w-full" /><Skeleton className="h-8 w-full" /></div>
        ) : !query.data?.length ? (
          <EmptyState title="No evidence recorded" description="This payment has no linked evidence records." />
        ) : (
          <div className="thin-scrollbar overflow-x-auto">
            <table className="w-full min-w-[720px] border-collapse text-left text-xs">
              <thead className="bg-muted/40">
                <tr>
                  <th scope="col" className="px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Type</th>
                  <th scope="col" className="px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Entity</th>
                  <th scope="col" className="px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Field</th>
                  <th scope="col" className="px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Recorded value</th>
                  <th scope="col" className="px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Source</th>
                </tr>
              </thead>
              <tbody>
                {query.data.map((item: TransactionEvidence, index) => (
                  <tr key={`${evidenceType(item)}-${evidenceReference(item)}-${item.field ?? index}`} className="border-b border-border/60 last:border-0">
                    <td className="px-4 py-3"><Badge variant="neutral">{evidenceType(item)}</Badge></td>
                    <td className="financial-number px-4 py-3 text-muted-foreground">{evidenceReference(item)}</td>
                    <td className="px-4 py-3 text-foreground">{item.field ?? "—"}</td>
                    <td className="financial-number px-4 py-3 text-foreground" title={evidenceValue(item)}>{evidenceValue(item)}</td>
                    <td className="px-4 py-3">
                      {evidenceNavigation(item) ? (
                        <Link href={evidenceNavigation(item) as string} className="inline-flex items-center gap-1 text-[11px] font-medium text-primary hover:underline">
                          {evidenceSource(item)}
                          <ExternalLink className="h-3 w-3" />
                        </Link>
                      ) : (
                        <span className="text-[11px] text-muted-foreground">{evidenceSource(item)}</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

export function TransactionAssistantAction({ paymentId }: { paymentId: string }) {
  const { config, isError } = useBackendStatus();
  const questions = [
    `Why did payment ${paymentId} fail?`,
    `How was payment ${paymentId} settled?`,
    `What evidence verifies payment ${paymentId}?`,
  ];
  return (
    <Sheet>
      <SheetTrigger asChild>
        <Button type="button" variant="secondary" size="sm">
          <Sparkles className="h-3.5 w-3.5 text-accent" />
          Ask about payment
        </Button>
      </SheetTrigger>
      <SheetContent className="max-w-lg" data-testid="transaction-assistant-action">
        <SheetHeader>
          <SheetTitle className="flex items-center gap-2">
            <Bot className="h-4 w-4 text-accent" />
            FinSight Assistant
          </SheetTitle>
          <SheetDescription>
            Contextual questions for payment {paymentId}. Deterministic evidence is shown in the Financial Evidence tab.
          </SheetDescription>
        </SheetHeader>
        <SheetBody className="min-w-0 space-y-4">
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
          <ul className="space-y-2">
            {questions.map((question) => (
              <li key={question} className="rounded-lg border border-border bg-muted/30 p-3 text-xs leading-relaxed text-foreground">
                {question}
              </li>
            ))}
          </ul>
          <Link
            href={`/assistant?payment_id=${encodeURIComponent(paymentId)}`}
            className={buttonVariants({ variant: "secondary", size: "sm" })}
          >
            Open assistant context
            <ExternalLink className="h-3.5 w-3.5" />
          </Link>
          <Badge variant="ai">AI integration pending · no fake answers</Badge>
        </SheetBody>
      </SheetContent>
    </Sheet>
  );
}

export function TransactionDetailSections({ paymentId, detail, refetchInterval }: TransactionDetailSectionsProps) {
  const payment = detail.payment;
  return (
    <Tabs defaultValue="overview" className="min-w-0">
      <TabsList className="flex h-auto w-full flex-wrap justify-start gap-1">
        <TabsTrigger value="overview">Overview</TabsTrigger>
        <TabsTrigger value="timeline">Payment Timeline</TabsTrigger>
        <TabsTrigger value="breakdown">Financial Breakdown</TabsTrigger>
        <TabsTrigger value="settlements">Settlement Allocations</TabsTrigger>
        <TabsTrigger value="refunds">Refunds</TabsTrigger>
        <TabsTrigger value="invoice">Invoice</TabsTrigger>
        <TabsTrigger value="evidence">Financial Evidence</TabsTrigger>
      </TabsList>
      <TabsContent value="overview" className="min-w-0"><OverviewSection payment={payment} /></TabsContent>
      <TabsContent value="timeline" className="min-w-0"><TimelineSection paymentId={paymentId} refetchInterval={refetchInterval} /></TabsContent>
      <TabsContent value="breakdown" className="min-w-0">
        <BreakdownSection paymentId={paymentId} payment={payment} refetchInterval={refetchInterval} />
      </TabsContent>
      <TabsContent value="settlements" className="min-w-0"><SettlementsSection paymentId={paymentId} refetchInterval={refetchInterval} /></TabsContent>
      <TabsContent value="refunds" className="min-w-0"><RefundsSection paymentId={paymentId} refetchInterval={refetchInterval} /></TabsContent>
      <TabsContent value="invoice" className="min-w-0"><InvoiceSection paymentId={paymentId} refetchInterval={refetchInterval} /></TabsContent>
      <TabsContent value="evidence" className="min-w-0"><EvidenceSection paymentId={paymentId} refetchInterval={refetchInterval} /></TabsContent>
      <div className="mt-4">
        <Link href="/transactions" className={buttonVariants({ variant: "secondary", size: "sm" })}>
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to transactions
        </Link>
      </div>
    </Tabs>
  );
}
