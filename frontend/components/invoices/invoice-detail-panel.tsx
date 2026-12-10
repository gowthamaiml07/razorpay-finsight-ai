"use client";

import { useState } from "react";
import Link from "next/link";
import { useQueryClient } from "@tanstack/react-query";
import { AlertCircle, BellRing, CheckCircle2, FileText, Send, Wallet } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { FinancialAmount } from "@/components/shared/financial-amount";
import { StatusBadge } from "@/components/shared/status-badge";
import {
  cancelInvoice,
  createInvoiceReminder,
  invoicePdfUrl,
  issueInvoice,
  reminderFormSchema,
  simulateInvoicePayment,
  simulatePaymentFormSchema,
  INVOICE_PAYMENT_METHODS,
  type InvoiceDetail,
  type InvoiceEvidence,
  type InvoiceLineItem,
  type InvoicePaymentRow,
  type InvoiceReminder,
  type InvoiceTimelineEntry,
} from "@/lib/api/invoices";
import { invoiceKeys } from "@/lib/api/queries";
import { formatPaiseAsRupeeInput } from "@/lib/data/transactions";
import { parseRupeesInputToPaise } from "@/lib/invoice-math";
import { formatBps, formatDateIST, formatDateTimeIST } from "@/lib/format";

function SectionError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return <ErrorState title="Section unavailable" message={message} onRetry={onRetry} />;
}

function valueText(value: unknown): string {
  if (value === null || value === undefined) return "—";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

export function InvoiceDetailPanel({
  invoiceId,
  detail,
  lineItems,
  payments,
  timeline,
  evidence,
  reminders,
  detailError,
  onRefresh,
}: {
  invoiceId: string;
  detail?: InvoiceDetail;
  lineItems?: InvoiceLineItem[];
  payments?: { items: InvoicePaymentRow[]; note: string };
  timeline?: InvoiceTimelineEntry[];
  evidence?: InvoiceEvidence[];
  reminders?: InvoiceReminder[];
  detailError?: Error | null;
  onRefresh: () => void;
}) {
  const queryClient = useQueryClient();
  const [reminderOpen, setReminderOpen] = useState(false);
  const [reminderMessage, setReminderMessage] = useState("");
  const [reminderChannel, setReminderChannel] = useState<"email" | "sms" | "manual">("email");
  const [paymentAmount, setPaymentAmount] = useState("");
  const [paymentMethod, setPaymentMethod] = useState<(typeof INVOICE_PAYMENT_METHODS)[number]>("UPI");
  const [paymentReference, setPaymentReference] = useState("");
  const [actionError, setActionError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [showPaymentDialog, setShowPaymentDialog] = useState(false);

  if (detailError || !detail) {
    return (
      <SectionError
        message={detailError?.message ?? "Invoice detail is unavailable."}
        onRetry={onRefresh}
      />
    );
  }

  const canIssue = detail.invoice_status === "draft";
  const canCancel = detail.invoice_status !== "paid" && detail.invoice_status !== "cancelled";
  const canSimulate = detail.outstanding_paise > 0 && detail.invoice_status !== "cancelled";

  async function refreshAll() {
    await queryClient.invalidateQueries({ queryKey: invoiceKeys.all });
    onRefresh();
  }

  async function runAction(action: () => Promise<unknown>, successMessage: string) {
    setBusy(true);
    setActionError(null);
    try {
      await action();
      await refreshAll();
      toast.success(successMessage);
    } catch (error) {
      const message = error instanceof Error ? error.message : "The action failed.";
      setActionError(message);
      toast.error(message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4" data-testid="invoice-detail">
      <Card>
        <CardHeader className="gap-3">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <CardTitle className="text-base">{detail.invoice_number}</CardTitle>
                <StatusBadge status={detail.invoice_status} />
                <Badge variant="ai">Synthetic</Badge>
              </div>
              <CardDescription className="mt-1">
                {detail.customer_reference} · issued {formatDateIST(detail.issued_at)} · due {formatDateIST(detail.due_at)}
              </CardDescription>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <a href={invoicePdfUrl(invoiceId)} target="_blank" rel="noreferrer" className="inline-flex">
                <Button variant="secondary" size="sm" data-testid="invoice-pdf-link">
                  <FileText className="h-3.5 w-3.5" />
                  PDF
                </Button>
              </a>
              {canIssue ? (
                <Button
                  size="sm"
                  variant="outline"
                  disabled={busy}
                  onClick={() => void runAction(() => issueInvoice(invoiceId), "Invoice issued")}
                >
                  <Send className="h-3.5 w-3.5" />
                  Issue
                </Button>
              ) : null}
              {canCancel ? (
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={busy}
                  onClick={() => void runAction(() => cancelInvoice(invoiceId), "Invoice cancelled")}
                >
                  Cancel
                </Button>
              ) : null}
              <Button size="sm" variant="secondary" disabled={busy} data-testid="invoice-reminder-button" onClick={() => setReminderOpen(true)}>
                <BellRing className="h-3.5 w-3.5" />
                Remind
              </Button>
              {canSimulate ? (
                <Button
                  size="sm"
                  disabled={busy}
                  data-testid="invoice-simulate-payment"
                  onClick={() => {
                    setPaymentAmount(formatPaiseAsRupeeInput(detail.outstanding_paise));
                    setShowPaymentDialog(true);
                  }}
                >
                  <Wallet className="h-3.5 w-3.5" />
                  Simulate payment
                </Button>
              ) : null}
            </div>
          </div>
          {actionError ? <p className="text-xs text-destructive">{actionError}</p> : null}
        </CardHeader>
        <CardContent className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <div className="rounded-control bg-secondary/50 p-3">
            <p className="text-[11px] uppercase tracking-wide text-muted-foreground">Invoice value</p>
            <FinancialAmount value={detail.total_amount_paise} className="text-base font-semibold" />
          </div>
          <div className="rounded-control bg-secondary/50 p-3">
            <p className="text-[11px] uppercase tracking-wide text-muted-foreground">Collected</p>
            <FinancialAmount value={detail.collected_paise} className="text-base font-semibold text-success" />
          </div>
          <div className="rounded-control bg-secondary/50 p-3">
            <p className="text-[11px] uppercase tracking-wide text-muted-foreground">Outstanding</p>
            <FinancialAmount value={detail.outstanding_paise} className="text-base font-semibold text-warning" />
          </div>
          <div className="rounded-control bg-secondary/50 p-3">
            <p className="text-[11px] uppercase tracking-wide text-muted-foreground">Days overdue</p>
            <p className="financial-number text-base font-semibold">{detail.days_overdue}</p>
          </div>
        </CardContent>
      </Card>

      <Tabs defaultValue="line-items">
        <TabsList className="flex h-auto w-full flex-wrap justify-start gap-1">
          <TabsTrigger value="line-items">Line items</TabsTrigger>
          <TabsTrigger value="payments">Payments</TabsTrigger>
          <TabsTrigger value="timeline">Timeline</TabsTrigger>
          <TabsTrigger value="evidence">Evidence</TabsTrigger>
          <TabsTrigger value="reminders">Reminders</TabsTrigger>
        </TabsList>

        <TabsContent value="line-items">
          <Card data-testid="invoice-line-items">
            <CardHeader>
              <CardTitle>Line items</CardTitle>
              <CardDescription>Computed from integer paise; tax uses round-half-up at the line level.</CardDescription>
            </CardHeader>
            <CardContent className="min-w-0">
              {lineItems?.length ? (
                <div className="thin-scrollbar overflow-x-auto">
                  <table className="w-full min-w-[700px] border-collapse text-left text-sm">
                    <thead>
                      <tr className="border-b border-border text-[11px] uppercase tracking-wide text-muted-foreground">
                        <th className="px-2 py-2 font-semibold">Description</th>
                        <th className="px-2 py-2 text-right font-semibold">Qty</th>
                        <th className="px-2 py-2 text-right font-semibold">Unit price</th>
                        <th className="px-2 py-2 text-right font-semibold">Discount</th>
                        <th className="px-2 py-2 text-right font-semibold">Tax</th>
                        <th className="px-2 py-2 text-right font-semibold">Total</th>
                      </tr>
                    </thead>
                    <tbody>
                      {lineItems.map((item) => (
                        <tr key={item.id} className="border-b border-border/70 last:border-0">
                          <td className="max-w-[260px] truncate px-2 py-2.5">{item.description}</td>
                          <td className="px-2 py-2.5 text-right text-muted-foreground">{item.quantity}</td>
                          <td className="px-2 py-2.5 text-right"><FinancialAmount value={item.unit_price_paise} /></td>
                          <td className="px-2 py-2.5 text-right"><FinancialAmount value={item.discount_paise} /></td>
                          <td className="px-2 py-2.5 text-right text-muted-foreground">
                            {formatBps(item.tax_rate_bps)} · <FinancialAmount value={item.tax_amount_paise} />
                          </td>
                          <td className="px-2 py-2.5 text-right font-semibold"><FinancialAmount value={item.total_amount_paise} /></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <EmptyState title="No line items" description="This invoice does not expose line item records." />
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="payments">
          <Card data-testid="invoice-payments">
            <CardHeader>
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="min-w-0">
                  <CardTitle>Payment allocation</CardTitle>
                  <CardDescription>{payments?.note ?? "Allocations and credits recorded against this invoice."}</CardDescription>
                </div>
                <Link
                  href={`/refunds?invoice_reference=${encodeURIComponent(detail?.invoice_number ?? "")}`}
                  className="text-[11px] font-medium text-primary hover:underline"
                  data-testid="invoice-refunds-link"
                >
                  Related refunds
                </Link>
              </div>
            </CardHeader>
            <CardContent className="min-w-0">
              {payments?.items.length ? (
                <div className="thin-scrollbar overflow-x-auto">
                  <table className="w-full min-w-[700px] border-collapse text-left text-sm">
                    <thead>
                      <tr className="border-b border-border text-[11px] uppercase tracking-wide text-muted-foreground">
                        <th className="px-2 py-2 font-semibold">Reference</th>
                        <th className="px-2 py-2 font-semibold">Type</th>
                        <th className="px-2 py-2 font-semibold">Method</th>
                        <th className="px-2 py-2 font-semibold">Status</th>
                        <th className="px-2 py-2 text-right font-semibold">Amount</th>
                        <th className="px-2 py-2 font-semibold">Recorded</th>
                      </tr>
                    </thead>
                    <tbody>
                      {payments.items.map((item) => (
                        <tr key={item.id} className="border-b border-border/70 last:border-0">
                          <td className="px-2 py-2.5 font-medium">{item.reference}</td>
                          <td className="px-2 py-2.5"><StatusBadge status={item.allocation_type} /></td>
                          <td className="px-2 py-2.5 text-muted-foreground">{item.payment_method ?? "—"}</td>
                          <td className="px-2 py-2.5">
                            {item.payment_status ? <StatusBadge status={item.payment_status} /> : <span className="text-muted-foreground">—</span>}
                          </td>
                          <td className="px-2 py-2.5 text-right"><FinancialAmount value={item.amount_paise} /></td>
                          <td className="px-2 py-2.5 text-xs text-muted-foreground">{formatDateTimeIST(item.created_at)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <EmptyState title="No payments yet" description="Record a simulated payment to see allocation evidence." />
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="timeline">
          <Card data-testid="invoice-timeline">
            <CardHeader>
              <CardTitle>Invoice timeline</CardTitle>
              <CardDescription>Persisted events are distinguished from recorded timestamps.</CardDescription>
            </CardHeader>
            <CardContent>
              {timeline?.length ? (
                <ol className="space-y-3">
                  {timeline.map((entry) => (
                    <li key={`${entry.id}-${entry.event_type}`} className="flex gap-3 border-l border-border pl-4">
                      <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-primary" />
                      <div className="min-w-0">
                        <p className="text-sm font-medium">{entry.title}</p>
                        <p className="text-xs text-muted-foreground">{entry.description}</p>
                        <p className="mt-1 text-[11px] text-muted-foreground">
                          {entry.occurred_at ? formatDateTimeIST(entry.occurred_at) : "Recorded at invoice timestamp"} ·{" "}
                          {entry.source === "persisted_event" ? "Persisted event" : "Recorded timestamp"}
                        </p>
                      </div>
                    </li>
                  ))}
                </ol>
              ) : (
                <EmptyState title="No timeline events" description="Invoice activity will appear here as events are recorded." />
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="evidence">
          <Card data-testid="invoice-evidence">
            <CardHeader>
              <CardTitle>Evidence pack</CardTitle>
              <CardDescription>Backing references used for reconciliation and investigation.</CardDescription>
            </CardHeader>
            <CardContent>
              {evidence?.length ? (
                <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                  {evidence.map((item, index) => (
                    <div key={`${item.type}-${item.field}-${index}`} className="rounded-control border border-border p-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <StatusBadge status={item.type} />
                        <span className="text-[11px] text-muted-foreground">{item.source}</span>
                      </div>
                      <p className="mt-2 text-xs font-medium text-foreground">{item.field}</p>
                      <p className="financial-number mt-1 break-all text-sm">{valueText(item.value)}</p>
                      <p className="mt-1 text-[11px] text-muted-foreground">
                        {item.timestamp ? formatDateTimeIST(item.timestamp) : "No timestamp"} · {item.navigation}
                      </p>
                    </div>
                  ))}
                </div>
              ) : (
                <EmptyState title="No evidence records" description="This invoice has no linked evidence in the selected view." />
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="reminders">
          <Card data-testid="invoice-reminders">
            <CardHeader>
              <CardTitle>Reminder history</CardTitle>
              <CardDescription>Manual, email and SMS reminders recorded for this invoice.</CardDescription>
            </CardHeader>
            <CardContent>
              {reminders?.length ? (
                <div className="space-y-3">
                  {reminders.map((reminder) => (
                    <div key={reminder.id} className="rounded-control border border-border p-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <StatusBadge status={reminder.status} />
                          <span className="text-xs text-muted-foreground">{reminder.channel}</span>
                        </div>
                        <span className="text-[11px] text-muted-foreground">{formatDateTimeIST(reminder.created_at)}</span>
                      </div>
                      <p className="mt-2 text-sm">{reminder.message}</p>
                    </div>
                  ))}
                </div>
              ) : (
                <EmptyState title="No reminders" description="Send a reminder to create a recorded message." />
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>

      <Dialog open={reminderOpen} onOpenChange={setReminderOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Send payment reminder</DialogTitle>
            <DialogDescription>Records a synthetic reminder against this invoice.</DialogDescription>
          </DialogHeader>
          <form
            className="space-y-3"
            onSubmit={(event) => {
              event.preventDefault();
              const parsed = reminderFormSchema.safeParse({ channel: reminderChannel, message: reminderMessage });
              if (!parsed.success) {
                setActionError(parsed.error.issues[0]?.message ?? "Enter a reminder message.");
                return;
              }
              void runAction(
                () =>
                  createInvoiceReminder(invoiceId, {
                    channel: parsed.data.channel,
                    message: parsed.data.message,
                    idempotency_key: crypto.randomUUID(),
                  }),
                "Reminder recorded",
              ).then(() => setReminderOpen(false));
            }}
          >
            <label className="block space-y-1.5">
              <span className="text-xs font-medium">Channel</span>
              <NativeSelect
                aria-label="Reminder channel"
                value={reminderChannel}
                onChange={(event) => setReminderChannel(event.target.value as "email" | "sms" | "manual")}
              >
                <option value="email">Email</option>
                <option value="sms">SMS</option>
                <option value="manual">Manual</option>
              </NativeSelect>
            </label>
            <label className="block space-y-1.5">
              <span className="text-xs font-medium">Message</span>
              <Input
                aria-label="Reminder message"
                value={reminderMessage}
                onChange={(event) => setReminderMessage(event.target.value)}
                placeholder="Payment reminder for invoice"
              />
            </label>
            {actionError ? <p className="text-xs text-destructive">{actionError}</p> : null}
            <Button type="submit" disabled={busy} className="w-full">
              <BellRing className="h-3.5 w-3.5" />
              Record reminder
            </Button>
          </form>
        </DialogContent>
      </Dialog>

      <Dialog open={showPaymentDialog} onOpenChange={setShowPaymentDialog}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Simulate payment</DialogTitle>
            <DialogDescription>
              Creates a synthetic payment and allocation recorded in PostgreSQL, never a real charge.
            </DialogDescription>
          </DialogHeader>
          <form
            className="space-y-3"
            onSubmit={(event) => {
              event.preventDefault();
              const parsed = simulatePaymentFormSchema.safeParse({
                amount: paymentAmount,
                paymentMethod,
                paymentReference: paymentReference,
                note: "",
              });
              if (!parsed.success) {
                setActionError(parsed.error.issues[0]?.message ?? "Enter a valid amount.");
                return;
              }
              const amountPaise = parsed.data.amount ? parseRupeesInputToPaise(parsed.data.amount) : detail.outstanding_paise;
              if (amountPaise === null || amountPaise <= 0) {
                setActionError("Enter a valid payment amount in rupees.");
                return;
              }
              void runAction(
                () =>
                  simulateInvoicePayment(invoiceId, {
                    amount_paise: amountPaise,
                    payment_method: paymentMethod,
                    payment_reference: parsed.data.paymentReference || null,
                    idempotency_key: crypto.randomUUID(),
                    note: "Simulated from invoice detail",
                  }),
                "Simulated payment recorded",
              ).then(() => setShowPaymentDialog(false));
            }}
          >
            <label className="block space-y-1.5">
              <span className="text-xs font-medium">Amount (₹)</span>
              <Input
                aria-label="Simulated payment amount"
                inputMode="decimal"
                value={paymentAmount}
                onChange={(event) => setPaymentAmount(event.target.value)}
              />
            </label>
            <label className="block space-y-1.5">
              <span className="text-xs font-medium">Payment method</span>
              <NativeSelect
                aria-label="Simulated payment method"
                value={paymentMethod}
                onChange={(event) => setPaymentMethod(event.target.value as (typeof INVOICE_PAYMENT_METHODS)[number])}
              >
                {INVOICE_PAYMENT_METHODS.map((method) => (
                  <option key={method} value={method}>
                    {method}
                  </option>
                ))}
              </NativeSelect>
            </label>
            <label className="block space-y-1.5">
              <span className="text-xs font-medium">Reference (optional)</span>
              <Input
                aria-label="Simulated payment reference"
                value={paymentReference}
                onChange={(event) => setPaymentReference(event.target.value)}
              />
            </label>
            {actionError ? <p className="text-xs text-destructive">{actionError}</p> : null}
            <div className="flex items-start gap-2 rounded-control bg-accent-soft p-3 text-xs text-accent">
              <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              This action is labelled simulated and uses the server-controlled demo merchant.
            </div>
            <Button type="submit" disabled={busy} className="w-full">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Record simulated payment
            </Button>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
