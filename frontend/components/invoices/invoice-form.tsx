"use client";

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Plus, Save, Send, Trash2 } from "lucide-react";
import { toast } from "sonner";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { FinancialAmount } from "@/components/shared/financial-amount";
import { PageHeader } from "@/components/shared/page-header";
import {
  createInvoice,
  invoiceCreateRequestSchema,
  invoiceFormSchema,
  invoiceUpdateRequestSchema,
  updateInvoice,
  type InvoiceDetail,
  type InvoiceFormInput,
  type InvoiceLineFormInput,
} from "@/lib/api/invoices";
import { invoiceKeys } from "@/lib/api/queries";
import { formatPaiseAsRupeeInput } from "@/lib/data/transactions";
import { computeInvoicePreview, invoiceFormToApiItems, parsePercentToBps, parseRupeesInputToPaise, toApiTimestamp } from "@/lib/invoice-math";

function toLocalInput(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  const offset = date.getTimezoneOffset() * 60_000;
  return new Date(date.getTime() - offset).toISOString().slice(0, 16);
}

function defaultLocalInput(daysFromNow: number): string {
  const date = new Date();
  date.setDate(date.getDate() + daysFromNow);
  const offset = date.getTimezoneOffset() * 60_000;
  return new Date(date.getTime() - offset).toISOString().slice(0, 16);
}

function emptyLine(): InvoiceLineFormInput {
  return { description: "", quantity: "1", unitPrice: "", discount: "0", taxRate: "18" };
}

function initialForm(invoice?: InvoiceDetail): InvoiceFormInput {
  if (!invoice) {
    return {
      invoiceNumber: "",
      customerReference: "",
      customerEmail: "",
      billingAddress: "",
      gstin: "",
      notes: "",
      terms: "",
      issuedAt: defaultLocalInput(0),
      dueAt: defaultLocalInput(14),
      items: [emptyLine()],
    };
  }
  return {
    invoiceNumber: invoice.invoice_number,
    customerReference: invoice.customer_reference,
    customerEmail: invoice.customer_email ?? "",
    billingAddress: invoice.billing_address ?? "",
    gstin: invoice.gstin ?? "",
    notes: invoice.notes ?? "",
    terms: invoice.terms ?? "",
    issuedAt: toLocalInput(invoice.issued_at),
    dueAt: toLocalInput(invoice.due_at),
    items: invoice.line_items.map((item) => ({
      id: item.id,
      description: item.description,
      quantity: String(item.quantity),
      unitPrice: formatPaiseAsRupeeInput(item.unit_price_paise),
      discount: formatPaiseAsRupeeInput(item.discount_paise),
      taxRate: String(item.tax_rate_bps / 100),
    })),
  };
}

function FieldError({ message }: { message?: string }) {
  if (!message) return null;
  return <p className="text-[11px] font-medium text-destructive">{message}</p>;
}

export function InvoiceForm({ invoice, mode }: { invoice?: InvoiceDetail; mode: "create" | "edit" }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [form, setForm] = useState<InvoiceFormInput>(() => initialForm(invoice));
  const [submitted, setSubmitted] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const parsed = useMemo(() => invoiceFormSchema.safeParse(form), [form]);
  const errors = useMemo(() => {
    if (parsed.success) return {} as Record<string, string>;
    const result: Record<string, string> = {};
    for (const issue of parsed.error.issues) {
      const key = issue.path.join(".");
      if (!result[key]) result[key] = issue.message;
    }
    return result;
  }, [parsed]);

  const preview = useMemo(() => {
    const items = form.items.map((item) => ({
      description: item.description.trim(),
      quantity: Number(item.quantity),
      unitPricePaise: parseRupeesInputToPaise(item.unitPrice) ?? 0,
      discountPaise: parseRupeesInputToPaise(item.discount || "0") ?? 0,
      taxRateBps: parsePercentToBps(item.taxRate || "0") ?? 0,
    }));
    return computeInvoicePreview(items);
  }, [form.items]);

  const mutation = useMutation({
    mutationFn: async (status: "draft" | "sent") => {
      if (!parsed.success) throw new Error("Review the highlighted fields before continuing.");
      const items = invoiceFormToApiItems(parsed.data.items);
      const issuedAt = toApiTimestamp(parsed.data.issuedAt);
      const dueAt = toApiTimestamp(parsed.data.dueAt);
      if (!items || !issuedAt || !dueAt) throw new Error("Enter valid line items and dates.");

      if (mode === "create") {
        const body = invoiceCreateRequestSchema.parse({
          invoice_number: parsed.data.invoiceNumber,
          customer_reference: parsed.data.customerReference,
          customer_email: parsed.data.customerEmail || null,
          billing_address: parsed.data.billingAddress || null,
          gstin: parsed.data.gstin || null,
          notes: parsed.data.notes || null,
          terms: parsed.data.terms || null,
          currency: "INR",
          items,
          invoice_status: status,
          issued_at: issuedAt,
          due_at: dueAt,
          idempotency_key: crypto.randomUUID(),
        });
        return createInvoice(body);
      }
      if (!invoice) throw new Error("Invoice is unavailable.");
      const updateItems = parsed.data.items.map((item, index) => {
        const id = item.id ?? invoice.line_items[index]?.id;
        if (!id) throw new Error("A line item is missing its identifier.");
        return {
          id,
          description: items[index].description,
          quantity: items[index].quantity,
          unit_price_paise: items[index].unit_price_paise,
          discount_paise: items[index].discount_paise,
          tax_rate_bps: items[index].tax_rate_bps,
        };
      });
      const body = invoiceUpdateRequestSchema.parse({
        customer_reference: parsed.data.customerReference,
        customer_email: parsed.data.customerEmail || null,
        billing_address: parsed.data.billingAddress || null,
        gstin: parsed.data.gstin || null,
        notes: parsed.data.notes || null,
        terms: parsed.data.terms || null,
        due_at: dueAt,
        items: updateItems,
      });
      return updateInvoice(invoice.id, body);
    },
    onSuccess: async (result) => {
      await queryClient.invalidateQueries({ queryKey: invoiceKeys.all });
      toast.success(mode === "create" ? "Invoice created" : "Invoice updated");
      router.push(`/invoices/${encodeURIComponent(result.invoice.id)}`);
    },
    onError: (error) => {
      setFormError(error instanceof Error ? error.message : "Unable to save this invoice.");
      toast.error("Unable to save invoice");
    },
  });

  function patch(patchValue: Partial<InvoiceFormInput>) {
    setForm((current) => ({ ...current, ...patchValue }));
  }

  function patchLine(index: number, patchValue: Partial<InvoiceLineFormInput>) {
    setForm((current) => ({
      ...current,
      items: current.items.map((item, itemIndex) => (itemIndex === index ? { ...item, ...patchValue } : item)),
    }));
  }

  const isEdit = mode === "edit";
  const title = isEdit ? `Edit ${invoice?.invoice_number ?? "invoice"}` : "Create invoice";
  const description = isEdit
    ? "Update draft-only billing details. All totals recalculate deterministically in paise."
    : "Build a synthetic invoice with deterministic paise calculations and an authoritative preview.";

  return (
    <div className="space-y-6">
      <PageHeader
        title={title}
        description={description}
        eyebrow="Invoice intelligence"
        badge={<span className="text-xs text-muted-foreground">Draft-safe editing</span>}
        actions={
          <Link href={invoice ? `/invoices/${encodeURIComponent(invoice.id)}` : "/invoices"}>
            <Button variant="secondary" size="sm">
              <ArrowLeft className="h-3.5 w-3.5" />
              Back
            </Button>
          </Link>
        }
      />
      <form
        className="grid grid-cols-1 gap-6 xl:grid-cols-[minmax(0,1fr)_340px]"
        data-testid={isEdit ? "invoice-edit-form" : "invoice-new-form"}
        onSubmit={(event) => {
          event.preventDefault();
          setSubmitted(true);
          setFormError(null);
          if (!parsed.success) return;
          void mutation.mutateAsync(isEdit ? "draft" : "draft");
        }}
      >
        <div className="min-w-0 space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Invoice details</CardTitle>
              <CardDescription>Customer references and billing dates are stored merchant-scoped.</CardDescription>
            </CardHeader>
            <CardContent className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <label className="space-y-1.5">
                <span className="text-xs font-medium text-foreground">Invoice number</span>
                <Input
                  aria-label="Invoice number"
                  value={form.invoiceNumber}
                  disabled={isEdit}
                  onChange={(event) => patch({ invoiceNumber: event.target.value })}
                />
                {submitted ? <FieldError message={errors.invoiceNumber} /> : null}
              </label>
              <label className="space-y-1.5">
                <span className="text-xs font-medium text-foreground">Customer reference</span>
                <Input
                  aria-label="Customer reference"
                  value={form.customerReference}
                  onChange={(event) => patch({ customerReference: event.target.value })}
                />
                {submitted ? <FieldError message={errors.customerReference} /> : null}
              </label>
              <label className="space-y-1.5">
                <span className="text-xs font-medium text-foreground">Customer email</span>
                <Input
                  aria-label="Customer email"
                  type="email"
                  value={form.customerEmail}
                  onChange={(event) => patch({ customerEmail: event.target.value })}
                />
              </label>
              <label className="space-y-1.5">
                <span className="text-xs font-medium text-foreground">GSTIN</span>
                <Input aria-label="GSTIN" value={form.gstin} onChange={(event) => patch({ gstin: event.target.value })} />
              </label>
              <label className="space-y-1.5 sm:col-span-2">
                <span className="text-xs font-medium text-foreground">Billing address</span>
                <Input
                  aria-label="Billing address"
                  value={form.billingAddress}
                  onChange={(event) => patch({ billingAddress: event.target.value })}
                />
              </label>
              <label className="space-y-1.5">
                <span className="text-xs font-medium text-foreground">Issue date</span>
                <Input
                  aria-label="Issue date"
                  type="datetime-local"
                  value={form.issuedAt}
                  disabled={isEdit}
                  onChange={(event) => patch({ issuedAt: event.target.value })}
                />
                {submitted ? <FieldError message={errors.issuedAt} /> : null}
              </label>
              <label className="space-y-1.5">
                <span className="text-xs font-medium text-foreground">Due date</span>
                <Input
                  aria-label="Due date"
                  type="datetime-local"
                  value={form.dueAt}
                  onChange={(event) => patch({ dueAt: event.target.value })}
                />
                {submitted ? <FieldError message={errors.dueAt} /> : null}
              </label>
              <label className="space-y-1.5">
                <span className="text-xs font-medium text-foreground">Notes</span>
                <Input aria-label="Notes" value={form.notes} onChange={(event) => patch({ notes: event.target.value })} />
              </label>
              <label className="space-y-1.5">
                <span className="text-xs font-medium text-foreground">Terms</span>
                <Input aria-label="Terms" value={form.terms} onChange={(event) => patch({ terms: event.target.value })} />
              </label>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-start justify-between gap-3">
              <div>
                <CardTitle>Line items</CardTitle>
                <CardDescription>Enter rupee values; the client converts them to integer paise.</CardDescription>
              </div>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => setForm((current) => ({ ...current, items: [...current.items, emptyLine()] }))}
              >
                <Plus className="h-3.5 w-3.5" />
                Add item
              </Button>
            </CardHeader>
            <CardContent className="space-y-4">
              {form.items.map((item, index) => (
                <div key={item.id ?? `line-${index}`} className="rounded-control border border-border p-4">
                  <div className="mb-3 flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                      Item {index + 1}
                    </span>
                    {form.items.length > 1 ? (
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon-sm"
                        aria-label={`Remove item ${index + 1}`}
                        onClick={() =>
                          setForm((current) => ({
                            ...current,
                            items: current.items.filter((_, itemIndex) => itemIndex !== index),
                          }))
                        }
                      >
                        <Trash2 className="h-3.5 w-3.5 text-destructive" />
                      </Button>
                    ) : null}
                  </div>
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
                    <label className="space-y-1.5 lg:col-span-2">
                      <span className="text-xs font-medium text-foreground">Description</span>
                      <Input
                        aria-label={`Description ${index + 1}`}
                        value={item.description}
                        onChange={(event) => patchLine(index, { description: event.target.value })}
                      />
                      {submitted ? <FieldError message={errors[`items.${index}.description`]} /> : null}
                    </label>
                    <label className="space-y-1.5">
                      <span className="text-xs font-medium text-foreground">Quantity</span>
                      <Input
                        aria-label={`Quantity ${index + 1}`}
                        inputMode="numeric"
                        value={item.quantity}
                        onChange={(event) => patchLine(index, { quantity: event.target.value })}
                      />
                      {submitted ? <FieldError message={errors[`items.${index}.quantity`]} /> : null}
                    </label>
                    <label className="space-y-1.5">
                      <span className="text-xs font-medium text-foreground">Unit price (₹)</span>
                      <Input
                        aria-label={`Unit price ${index + 1}`}
                        inputMode="decimal"
                        value={item.unitPrice}
                        onChange={(event) => patchLine(index, { unitPrice: event.target.value })}
                      />
                      {submitted ? <FieldError message={errors[`items.${index}.unitPrice`]} /> : null}
                    </label>
                    <label className="space-y-1.5">
                      <span className="text-xs font-medium text-foreground">Discount (₹)</span>
                      <Input
                        aria-label={`Discount ${index + 1}`}
                        inputMode="decimal"
                        value={item.discount}
                        onChange={(event) => patchLine(index, { discount: event.target.value })}
                      />
                      {submitted ? <FieldError message={errors[`items.${index}.discount`]} /> : null}
                    </label>
                    <label className="space-y-1.5">
                      <span className="text-xs font-medium text-foreground">Tax rate (%)</span>
                      <Input
                        aria-label={`Tax rate ${index + 1}`}
                        inputMode="decimal"
                        value={item.taxRate}
                        onChange={(event) => patchLine(index, { taxRate: event.target.value })}
                      />
                      {submitted ? <FieldError message={errors[`items.${index}.taxRate`]} /> : null}
                    </label>
                  </div>
                </div>
              ))}
              {submitted ? <FieldError message={errors.items} /> : null}
            </CardContent>
          </Card>
        </div>

        <div className="space-y-4 xl:sticky xl:top-20 xl:self-start">
          <Card data-testid="invoice-preview">
            <CardHeader>
              <CardTitle>Deterministic preview</CardTitle>
              <CardDescription>Calculated from integer paise using round-half-up tax.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {preview ? (
                <>
                  <div className="flex items-center justify-between text-sm">
                    <span className="text-muted-foreground">Subtotal</span>
                    <FinancialAmount value={preview.subtotalPaise} className="font-semibold" />
                  </div>
                  <div className="flex items-center justify-between text-sm">
                    <span className="text-muted-foreground">Discount</span>
                    <FinancialAmount value={preview.discountPaise} className="text-muted-foreground" />
                  </div>
                  <div className="flex items-center justify-between text-sm">
                    <span className="text-muted-foreground">Tax</span>
                    <FinancialAmount value={preview.taxPaise} />
                  </div>
                  <div className="flex items-center justify-between border-t border-border pt-3 text-sm font-semibold">
                    <span>Total</span>
                    <FinancialAmount value={preview.totalPaise} className="text-lg font-semibold text-primary" />
                  </div>
                  <p className="text-[11px] text-muted-foreground">
                    {preview.lines.length} line item{preview.lines.length === 1 ? "" : "s"} · values shown in INR
                  </p>
                </>
              ) : (
                <p className="text-sm text-muted-foreground">Enter valid line items to preview totals.</p>
              )}
              {formError ? <p className="rounded-control bg-destructive/10 p-3 text-xs text-destructive">{formError}</p> : null}
              <div className="flex flex-col gap-2">
                {isEdit ? (
                  <Button type="submit" disabled={mutation.isPending}>
                    <Save className="h-3.5 w-3.5" />
                    {mutation.isPending ? "Saving..." : "Save changes"}
                  </Button>
                ) : (
                  <>
                    <Button
                      type="button"
                      variant="secondary"
                      disabled={mutation.isPending}
                      onClick={() => {
                        setSubmitted(true);
                        if (parsed.success) void mutation.mutateAsync("draft");
                      }}
                    >
                      <Save className="h-3.5 w-3.5" />
                      Create draft
                    </Button>
                    <Button
                      type="button"
                      disabled={mutation.isPending}
                      onClick={() => {
                        setSubmitted(true);
                        if (parsed.success) void mutation.mutateAsync("sent");
                      }}
                    >
                      <Send className="h-3.5 w-3.5" />
                      Create and send
                    </Button>
                  </>
                )}
              </div>
            </CardContent>
          </Card>
        </div>
      </form>
    </div>
  );
}
