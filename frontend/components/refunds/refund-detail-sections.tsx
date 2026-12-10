"use client";

import Link from "next/link";
import { useState, type ReactNode } from "react";
import { AlertTriangle, CheckCircle2, Clock3, FileText, Link2 } from "lucide-react";
import { RefundAssistantAction } from "@/components/refunds/refund-assistant-action";
import { FinancialAmount } from "@/components/shared/financial-amount";
import { StatusBadge } from "@/components/shared/status-badge";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import type {
  RefundDetail,
  RefundEvidence,
  RefundFinancialImpact,
  RefundInvoice,
  RefundSettlements,
  RefundTimeline,
} from "@/lib/api/refunds";
import { formatDateIST, formatDateTimeIST, formatReference } from "@/lib/format";

const FAILURE_FALLBACK = "Failure reason not recorded";

const TABS = [
  { value: "overview", label: "Overview" },
  { value: "timeline", label: "Timeline" },
  { value: "payment", label: "Original Payment" },
  { value: "impact", label: "Financial Impact" },
  { value: "settlements", label: "Settlement Deductions" },
  { value: "invoice", label: "Invoice Impact" },
  { value: "evidence", label: "Financial Evidence" },
] as const;

type TabValue = (typeof TABS)[number]["value"];

function Section({ title, description, children, testId }: { title: string; description?: string; children: ReactNode; testId: string }) {
  return (
    <Card className="min-w-0" data-testid={testId}>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        {description ? <CardDescription className="mt-1">{description}</CardDescription> : null}
      </CardHeader>
      <CardContent className="space-y-3">{children}</CardContent>
    </Card>
  );
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1 border-b border-border/60 py-2 last:border-0 sm:flex-row sm:items-start sm:justify-between sm:gap-4">
      <span className="text-xs text-muted-foreground">{label}</span>
      <div className="min-w-0 text-sm font-medium text-foreground">{children}</div>
    </div>
  );
}

function deductionLabel(value: string): string {
  if (value === "deducted_current") return "Deducted in current settlement";
  if (value === "deducted_other") return "Deducted in another settlement";
  if (value === "requires_review") return "Requires review";
  return "Not deducted";
}

export function navigationHref(action: string): { href: string | null; label: string } {
  const match = action.match(/^\/api\/v1\/(refunds|transactions|settlements|invoices)\/([^/]+)/);
  if (match) {
    const [, entity, id] = match;
    const base = entity === "refunds" ? "refunds" : entity === "transactions" ? "transactions" : entity === "settlements" ? "settlements" : "invoices";
    return { href: `/${base}/${encodeURIComponent(id)}`, label: `Open ${base.slice(0, -1)}` };
  }
  if (action === "/api/v1/events/recent") return { href: "/settings", label: "Event stream settings" };
  return { href: null, label: "No linked view" };
}

function EvidenceValue({ value }: { value: unknown }) {
  if (typeof value === "number" && Number.isInteger(value)) {
    const text = String(value);
    if (text.length >= 6) return <FinancialAmount value={value} />;
    return <span className="financial-number">{value.toLocaleString("en-IN")}</span>;
  }
  if (value === null || value === undefined || value === "") return <span className="text-muted-foreground">Not recorded</span>;
  if (typeof value === "boolean") return <span>{value ? "Yes" : "No"}</span>;
  return <span className="break-words">{String(value)}</span>;
}

export function RefundDetailSections({
  detail,
  timeline,
  impact,
  settlements,
  invoice,
  evidence,
}: {
  detail: RefundDetail;
  timeline?: RefundTimeline;
  impact?: RefundFinancialImpact;
  settlements?: RefundSettlements;
  invoice?: RefundInvoice;
  evidence?: RefundEvidence[];
}) {
  const [tab, setTab] = useState<TabValue>("overview");
  const failureReason = detail.failure_reason || FAILURE_FALLBACK;

  return (
    <div className="space-y-4">
      <Tabs value={tab} onValueChange={(value) => setTab(value as TabValue)} data-testid="refund-detail-tabs">
        <div className="thin-scrollbar overflow-x-auto pb-1">
          <TabsList>
            {TABS.map((item) => (
              <TabsTrigger key={item.value} value={item.value} data-testid={`refund-tab-${item.value}`}>
                {item.label}
              </TabsTrigger>
            ))}
          </TabsList>
        </div>

        <TabsContent value="overview" className="min-w-0">
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <Section title="Refund record" description="Persisted refund fields from PostgreSQL." testId="refund-overview-record">
              <Row label="Reference">{formatReference(detail.refund_reference)}</Row>
              <Row label="Status"><StatusBadge status={detail.refund_status} /></Row>
              <Row label="Type"><Badge variant="neutral">{detail.refund_type ?? "unrecorded"}</Badge></Row>
              <Row label="Amount"><FinancialAmount value={detail.amount_paise} /></Row>
              <Row label="Reason">{detail.refund_reason}</Row>
              <Row label="Failure reason">{failureReason}</Row>
              <Row label="Data source">{detail.data_source}</Row>
              <Row label="Refund ID"><span className="font-mono text-xs">{detail.id}</span></Row>
            </Section>
            <Section title="Dates" description="Displayed in Asia/Kolkata; stored in UTC." testId="refund-overview-dates">
              <Row label="Initiated">{formatDateTimeIST(detail.initiated_at)}</Row>
              <Row label="Processed">{formatDateTimeIST(detail.processed_at)}</Row>
              <Row label="Status updated">{formatDateTimeIST(detail.status_updated_at)}</Row>
              <Row label="Recorded">{formatDateTimeIST(detail.created_at)}</Row>
              <Row label="Captured">{formatDateTimeIST(detail.captured_at)}</Row>
              <Row label="Payment"><Link className="text-primary hover:underline" href={`/transactions/${encodeURIComponent(detail.transaction_id)}`}>{formatReference(detail.payment_id)}</Link></Row>
              <Row label="Order">{formatReference(detail.order_reference)}</Row>
              <Row label="Customer">{formatReference(detail.customer_reference)}</Row>
            </Section>
            <Section title="Deduction context" description="A processed refund does not imply a settlement deduction." testId="refund-overview-deduction">
              <Row label="Deduction status">{deductionLabel(detail.deduction_status)}</Row>
              <Row label="Deducted amount"><FinancialAmount value={detail.deducted_amount_paise} /></Row>
              <Row label="Captured amount"><FinancialAmount value={detail.captured_amount_paise} /></Row>
              <Row label="Previously refunded"><FinancialAmount value={detail.previously_refunded_paise} /></Row>
              <Row label="Remaining refundable"><FinancialAmount value={detail.remaining_refundable_paise} /></Row>
              <Row label="Processing duration">{detail.processing_duration_seconds === null ? "Not recorded" : `${detail.processing_duration_seconds}s`}</Row>
              <Row label="Invoiced">{formatReference(detail.invoice_reference)}</Row>
            </Section>
          </div>
        </TabsContent>

        <TabsContent value="timeline" className="min-w-0">
          <Section title="Refund timeline" description={timeline?.note ?? "Loading persisted events and recorded timestamps."} testId="refund-timeline">
            {(timeline?.items ?? []).length === 0 ? (
              <p className="py-8 text-center text-sm text-muted-foreground">No timeline entries recorded.</p>
            ) : (
              <ol className="space-y-3">
                {timeline?.items.map((item) => (
                  <li key={item.id} className="flex gap-3 border-l border-border pl-4" data-testid="refund-timeline-item">
                    <span className="mt-1 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-primary-soft text-primary">
                      {item.recorded ? <CheckCircle2 className="h-3.5 w-3.5" /> : <Clock3 className="h-3.5 w-3.5" />}
                    </span>
                    <div className="min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="text-sm font-semibold text-foreground">{item.title}</p>
                        <Badge variant="neutral">{item.source === "persisted_event" ? "Persisted event" : "Recorded timestamp"}</Badge>
                      </div>
                      <p className="text-xs text-muted-foreground">{item.description}</p>
                      <p className="text-[11px] text-muted-foreground">
                        {formatDateTimeIST(item.occurred_at, true)} · {item.event_type} · {item.data_source}
                      </p>
                    </div>
                  </li>
                ))}
              </ol>
            )}
          </Section>
        </TabsContent>

        <TabsContent value="payment" className="min-w-0">
          <Section title="Original payment" description="Captured payment linked to this refund." testId="refund-original-payment">
            <Row label="Payment ID"><Link className="text-primary hover:underline" href={`/transactions/${encodeURIComponent(detail.transaction_id)}`}>{formatReference(detail.payment_id)}</Link></Row>
            <Row label="Order reference">{formatReference(detail.order_reference)}</Row>
            <Row label="Payment method"><Badge variant="neutral">{detail.payment_method}</Badge></Row>
            <Row label="Payment status"><StatusBadge status={detail.payment_status} /></Row>
            <Row label="Payment status after refund"><StatusBadge status={detail.current_refund_status} /></Row>
            <Row label="Captured amount"><FinancialAmount value={detail.captured_amount_paise} /></Row>
            <Row label="Processing fee"><FinancialAmount value={detail.fee_paise} /></Row>
            <Row label="GST"><FinancialAmount value={detail.gst_paise} /></Row>
            <Row label="Net contribution"><FinancialAmount value={detail.net_paise} /></Row>
            <Row label="Associated refunds">{detail.associated_refund_count}</Row>
            <Row label="Customer GSTIN">{formatReference(detail.customer_context.gstin)}</Row>
            <Row label="Customer email">{formatReference(detail.customer_context.email)}</Row>
          </Section>
        </TabsContent>

        <TabsContent value="impact" className="min-w-0">
          <Section title="Financial impact" description="Deterministic amounts derived from the refund and original payment." testId="refund-financial-impact">
            {impact ? (
              <>
                <Row label="Original captured"><FinancialAmount value={impact.original_captured_paise} /></Row>
                <Row label="Processing fee"><FinancialAmount value={impact.processing_fee_paise} /></Row>
                <Row label="Processing GST"><FinancialAmount value={impact.processing_gst_paise} /></Row>
                <Row label="Current refund"><FinancialAmount value={impact.current_refund_amount_paise} /></Row>
                <Row label="Previously processed refunds"><FinancialAmount value={impact.previous_processed_refund_paise} /></Row>
                <Row label="Pending reservations"><FinancialAmount value={impact.current_pending_reservation_paise} /></Row>
                <Row label="Remaining refundable"><FinancialAmount value={impact.remaining_refundable_paise} /></Row>
                <Row label="Net captured"><FinancialAmount value={impact.net_captured_paise} /></Row>
                <Row label="Fee reversal">{impact.fee_reversal_available ? <FinancialAmount value={impact.fee_reversal_paise} /> : "Not recorded"}</Row>
                <Row label="Tax adjustment">{impact.tax_adjustment_available ? <FinancialAmount value={impact.tax_adjustment_paise} /> : "Not recorded"}</Row>
                <Row label="Settlement deduction"><FinancialAmount value={impact.settlement_deduction_paise} /></Row>
                <Row label="Estimated future deduction"><FinancialAmount value={impact.estimated_future_deduction_paise} /></Row>
                <Row label="Deduction status">{deductionLabel(impact.deduction_status)}</Row>
                <div className="rounded-lg bg-muted/40 p-3 text-xs text-muted-foreground">
                  {impact.notes.map((note) => (
                    <p key={note}>{note}</p>
                  ))}
                </div>
              </>
            ) : (
              <p className="py-8 text-center text-sm text-muted-foreground">Financial impact unavailable.</p>
            )}
          </Section>
        </TabsContent>

        <TabsContent value="settlements" className="min-w-0">
          <Section title="Settlement deductions" description={settlements?.note ?? "Loading settlement allocation evidence."} testId="refund-settlement-deductions">
            {!settlements || settlements.items.length === 0 ? (
              <p className="py-8 text-center text-sm text-muted-foreground">No settlement deduction is linked to this refund.</p>
            ) : (
              <>
                <Row label="Deducted total"><FinancialAmount value={settlements.deducted_amount_paise} /></Row>
                <Row label="Remaining unallocated"><FinancialAmount value={settlements.remaining_unallocated_paise} /></Row>
                <div className="space-y-2">
                  {settlements.items.map((item) => (
                    <div key={`${item.settlement_id}-${item.item_id}`} className="rounded-lg border border-border p-3 text-sm" data-testid="refund-settlement-item">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <Link href={navigationHref(item.detail_url).href ?? "#"} className="font-semibold text-primary hover:underline">
                          {formatReference(item.settlement_reference)}
                        </Link>
                        <StatusBadge status={item.settlement_status} />
                      </div>
                      <div className="mt-2 grid grid-cols-1 gap-2 text-xs text-muted-foreground sm:grid-cols-2">
                        <span>Payment refund allocation: <FinancialAmount value={item.payment_allocation_refund_paise} /></span>
                        <span>Deduction: <FinancialAmount value={item.deduction_amount_paise} /></span>
                        <span>Recorded: {formatDateTimeIST(item.deduction_timestamp)}</span>
                        <span>Payout: {formatDateIST(item.payout_date)}</span>
                        <span>UTR: {formatReference(item.utr_reference)}</span>
                        <span>Duplicate evidence: {item.duplicate_prevention_evidence ? "Present" : "Not recorded"}</span>
                      </div>
                    </div>
                  ))}
                </div>
              </>
            )}
          </Section>
        </TabsContent>

        <TabsContent value="invoice" className="min-w-0">
          <Section title="Invoice impact" description={invoice?.note ?? "Loading invoice reference and credit adjustments."} testId="refund-invoice-impact">
            {!invoice?.invoice ? (
              <p className="py-8 text-center text-sm text-muted-foreground">No invoice is linked to the original payment.</p>
            ) : (
              <>
                <Row label="Invoice"><Link className="text-primary hover:underline" href={`/invoices/${encodeURIComponent(invoice.invoice.id)}`}>{formatReference(invoice.invoice.invoice_number)}</Link></Row>
                <Row label="Customer">{formatReference(invoice.invoice.customer_reference)}</Row>
                <Row label="Status"><StatusBadge status={invoice.invoice.invoice_status} /></Row>
                <Row label="Invoice total"><FinancialAmount value={invoice.invoice.total_amount_paise} /></Row>
                <Row label="Collected"><FinancialAmount value={invoice.invoice.collected_paise} /></Row>
                <Row label="Credited"><FinancialAmount value={invoice.invoice.credited_paise} /></Row>
                <Row label="Refunded"><FinancialAmount value={invoice.invoice.refunded_amount_paise} /></Row>
                <Row label="Outstanding"><FinancialAmount value={invoice.invoice.outstanding_paise} /></Row>
              </>
            )}
            <div className="pt-2">
              <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Allocations</p>
              {invoice?.allocations.length ? (
                invoice.allocations.map((item) => (
                  <Row key={item.id} label={`${formatReference(item.id)} · ${formatDateIST(item.created_at)}`}>
                    <FinancialAmount value={item.amount_paise} /> · refunded <FinancialAmount value={item.refunded_amount_paise} />
                  </Row>
                ))
              ) : (
                <p className="text-xs text-muted-foreground">No invoice allocation recorded.</p>
              )}
            </div>
            <div className="pt-2">
              <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Credits</p>
              {invoice?.credits.length ? (
                invoice.credits.map((item) => (
                  <Row key={item.id} label={`${item.reason} · ${formatDateIST(item.created_at)}`}>
                    <FinancialAmount value={item.amount_paise} />
                  </Row>
                ))
              ) : (
                <p className="text-xs text-muted-foreground">No credit adjustment recorded.</p>
              )}
            </div>
          </Section>
        </TabsContent>

        <TabsContent value="evidence" className="min-w-0">
          <Section title="Financial evidence" description="Recorded fields, persisted events and linked source records." testId="refund-evidence">
            {!evidence || evidence.length === 0 ? (
              <p className="py-8 text-center text-sm text-muted-foreground">No evidence recorded.</p>
            ) : (
              <div className="thin-scrollbar max-h-[560px] overflow-auto">
                <table className="w-full min-w-[640px] border-collapse text-left text-xs">
                  <thead className="sticky top-0 bg-secondary/95">
                    <tr>
                      <th className="border-b border-border px-3 py-2 font-semibold uppercase tracking-wide text-muted-foreground">Type</th>
                      <th className="border-b border-border px-3 py-2 font-semibold uppercase tracking-wide text-muted-foreground">Field</th>
                      <th className="border-b border-border px-3 py-2 font-semibold uppercase tracking-wide text-muted-foreground">Value</th>
                      <th className="border-b border-border px-3 py-2 font-semibold uppercase tracking-wide text-muted-foreground">Recorded</th>
                      <th className="border-b border-border px-3 py-2 font-semibold uppercase tracking-wide text-muted-foreground">Link</th>
                    </tr>
                  </thead>
                  <tbody>
                    {evidence.map((item, index) => {
                      const navigation = navigationHref(item.navigation_action);
                      return (
                        <tr key={`${item.type}-${item.reference}-${item.field}-${index}`} className="border-b border-border/70" data-testid="refund-evidence-row">
                          <td className="px-3 py-2">
                            <div className="flex items-center gap-1.5"><FileText className="h-3 w-3 text-muted-foreground" />{item.type}</div>
                            <p className="mt-0.5 font-mono text-[10px] text-muted-foreground">{formatReference(item.reference)}</p>
                          </td>
                          <td className="px-3 py-2 font-medium text-foreground">{item.field}</td>
                          <td className="px-3 py-2"><EvidenceValue value={item.value} /></td>
                          <td className="px-3 py-2 text-muted-foreground">{formatDateTimeIST(item.timestamp, true)}</td>
                          <td className="px-3 py-2">
                            {navigation.href ? (
                              <Link className="inline-flex items-center gap-1 text-primary hover:underline" href={navigation.href}>
                                <Link2 className="h-3 w-3" /> {navigation.label}
                              </Link>
                            ) : (
                              <span className="inline-flex items-center gap-1 text-muted-foreground">
                                <AlertTriangle className="h-3 w-3" /> {navigation.label}
                              </span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </Section>
        </TabsContent>
      </Tabs>
      <div className="mt-4">
        <RefundAssistantAction refundId={detail.id} reference={detail.refund_reference} />
      </div>
    </div>
  );
}
