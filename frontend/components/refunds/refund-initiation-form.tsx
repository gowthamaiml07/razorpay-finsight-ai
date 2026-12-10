"use client";

import { useMemo, useState, type ReactNode } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, CheckCircle2, CircleAlert } from "lucide-react";
import { toast } from "sonner";
import { FinancialAmount } from "@/components/shared/financial-amount";
import { StatusBadge } from "@/components/shared/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { createRefundWithInvalidation, failRefundWithInvalidation, processRefundWithInvalidation, refundQueries, transactionQueries } from "@/lib/api/queries";
import type { RefundCreateRequest, RefundCreated, RefundEligibility, RefundTypeValue } from "@/lib/api/refunds";
import type { TransactionExplorerParams } from "@/lib/api/client";
import { formatDateTimeIST, formatReference } from "@/lib/format";

const REASONS = ["Customer request", "Duplicate payment", "Order cancelled", "Product issue", "Amount correction"];

function makeIdempotencyKey(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) return `refund-${crypto.randomUUID()}`;
  return `refund-${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

function rupeesToPaise(value: string): number | null {
  const match = value.trim().match(/^(\d+)(?:\.(\d{1,2}))?$/);
  if (!match) return null;
  const rupees = Number(match[1]);
  const paise = match[2] ? Number(match[2].padEnd(2, "0")) : 0;
  const total = rupees * 100 + paise;
  return Number.isSafeInteger(total) ? total : null;
}

function newReference(): string {
  return `RFD-SYN-${Date.now().toString(36).toUpperCase()}`;
}

function PreviewRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-3 border-b border-border/60 py-2 text-xs last:border-0">
      <span className="text-muted-foreground">{label}</span>
      <span className="min-w-0 text-right font-medium text-foreground">{children}</span>
    </div>
  );
}

export function RefundInitiationForm() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [selectedPaymentId, setSelectedPaymentId] = useState("");
  const [refundType, setRefundType] = useState<RefundTypeValue>("partial");
  const [amountInput, setAmountInput] = useState("");
  const [reason, setReason] = useState(REASONS[0]);
  const [idempotencyKey, setIdempotencyKey] = useState(makeIdempotencyKey);
  const [dialogAction, setDialogAction] = useState<"create" | "process" | "fail" | null>(null);
  const [failureReason, setFailureReason] = useState("");
  const [created, setCreated] = useState<RefundCreated | null>(null);

  const paymentParams: TransactionExplorerParams = useMemo(
    () => ({
      search: search.trim() || undefined,
      status: "Captured",
      pageSize: 10,
      sortBy: "created_at",
      sortOrder: "desc",
    }),
    [search],
  );
  const paymentsQuery = useQuery({
    ...transactionQueries.explorer(paymentParams),
    enabled: !created,
  });
  const eligibilityQuery = useQuery({
    ...refundQueries.eligibility(selectedPaymentId),
    enabled: !created && selectedPaymentId.trim().length > 0,
  });
  const eligibility = eligibilityQuery.data as RefundEligibility | undefined;

  const availablePaise = eligibility?.available_refund_amount_paise ?? 0;
  const eligible = Boolean(eligibility?.eligible);
  const amountPaise =
    refundType === "full" && !created && eligible ? availablePaise : rupeesToPaise(amountInput);
  const amountDisplay = refundType === "full" && !created && eligible ? (availablePaise / 100).toFixed(2) : amountInput;
  const validationMessage = (() => {
    if (!selectedPaymentId) return "Select a captured payment first.";
    if (!eligibility?.eligible) return eligibility?.reason ?? "This payment is not eligible for a synthetic refund.";
    if (amountPaise === null || amountPaise <= 0) return "Enter a valid amount in rupees.";
    if (amountPaise > availablePaise) return "Amount exceeds the available refundable balance.";
    if (refundType === "full" && amountPaise !== availablePaise) {
      return `A full refund must equal the available balance (${String(availablePaise)} paise).`;
    }
    if (refundType === "partial" && amountPaise === availablePaise) return "Use full refund to return the entire available balance.";
    if (!reason.trim()) return "Select a refund reason.";
    return null;
  })();

  const createMutation = useMutation({
    mutationFn: (body: RefundCreateRequest) => createRefundWithInvalidation(queryClient, body),
    onSuccess: (result) => {
      setCreated(result);
      setDialogAction(null);
      toast.success("Synthetic refund request persisted", { description: result.refund_reference });
    },
  });
  const processMutation = useMutation({
    mutationFn: (refundId: string) => processRefundWithInvalidation(queryClient, refundId),
    onSuccess: (result) => {
      setCreated((current) => (current ? { ...current, refund_status: result.refund_status } : current));
      setDialogAction(null);
      toast.success("Synthetic refund processed");
    },
  });
  const failMutation = useMutation({
    mutationFn: ({ refundId, reasonText }: { refundId: string; reasonText: string }) =>
      failRefundWithInvalidation(queryClient, refundId, { failure_reason: reasonText }),
    onSuccess: (result) => {
      setCreated((current) => (current ? { ...current, refund_status: result.refund_status } : current));
      setDialogAction(null);
      toast.success("Synthetic refund marked failed");
    },
  });

  const mutationError = createMutation.error ?? processMutation.error ?? failMutation.error;

  const selectPayment = (paymentId: string) => {
    setSelectedPaymentId(paymentId);
    setAmountInput("");
    setCreated(null);
  };

  const buildPayload = (): RefundCreateRequest => ({
    transaction_id: eligibility?.transaction_id ?? "",
    refund_reference: newReference(),
    amount_paise: amountPaise ?? 0,
    refund_reason: reason,
    refund_status: "pending",
    initiated_at: new Date().toISOString(),
    processed_at: null,
    data_source: "synthetic",
    idempotency_key: idempotencyKey,
    currency: "INR",
    refund_type: refundType,
  });

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-3" data-testid="refund-initiation-form">
      <Card className="min-w-0 lg:col-span-2">
        <CardHeader>
          <CardTitle>1. Select a captured payment</CardTitle>
          <CardDescription className="mt-1">
            Eligibility is calculated from persisted payments, processed refunds and pending reservations.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <Input
            aria-label="Search captured payments"
            data-testid="refund-payment-search"
            placeholder="Search payment ID, order or customer"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
          <div className="thin-scrollbar max-h-[280px] space-y-2 overflow-y-auto" data-testid="refund-payment-list">
            {paymentsQuery.isLoading ? <p className="py-6 text-center text-sm text-muted-foreground">Loading captured payments…</p> : null}
            {paymentsQuery.error ? <p className="py-6 text-center text-sm text-destructive">{paymentsQuery.error.message}</p> : null}
            {!paymentsQuery.isLoading && !paymentsQuery.error && (paymentsQuery.data?.items.length ?? 0) === 0 ? (
              <p className="py-6 text-center text-sm text-muted-foreground">No captured payments match this search.</p>
            ) : null}
            {paymentsQuery.data?.items.map((item) => (
              <button
                key={item.id}
                type="button"
                data-testid="refund-payment-option"
                className={`flex w-full flex-wrap items-center justify-between gap-2 rounded-lg border p-3 text-left transition-colors ${
                  selectedPaymentId === item.payment_id ? "border-primary bg-primary-soft/40" : "border-border hover:bg-muted/40"
                }`}
                onClick={() => selectPayment(item.payment_id)}
              >
                <span className="flex flex-col">
                  <span className="font-medium text-foreground">{formatReference(item.payment_id)}</span>
                  <span className="text-xs text-muted-foreground">{formatReference(typeof item.order_reference === "string" ? item.order_reference : null)} · {item.payment_method}</span>
                </span>
                <span className="flex items-center gap-2">
                  <StatusBadge status={item.payment_status} />
                  <FinancialAmount value={item.amount_paise} />
                </span>
              </button>
            ))}
          </div>
        </CardContent>
      </Card>

      <Card className="min-w-0">
        <CardHeader>
          <CardTitle>Eligibility</CardTitle>
          <CardDescription className="mt-1">Derived from authoritative payment and refund records.</CardDescription>
        </CardHeader>
        <CardContent>
          {!selectedPaymentId ? (
            <p className="py-8 text-center text-sm text-muted-foreground">Select a payment to check eligibility.</p>
          ) : eligibilityQuery.isLoading ? (
            <p className="py-8 text-center text-sm text-muted-foreground">Checking eligibility…</p>
          ) : eligibilityQuery.error ? (
            <p className="py-8 text-center text-sm text-destructive">{eligibilityQuery.error.message}</p>
          ) : eligibility ? (
            <>
              <PreviewRow label="Payment"><span className="font-mono text-[11px]">{formatReference(eligibility.payment_id)}</span></PreviewRow>
              <PreviewRow label="Captured"><FinancialAmount value={eligibility.captured_amount_paise} /></PreviewRow>
              <PreviewRow label="Processed refunds"><FinancialAmount value={eligibility.processed_refund_amount_paise} /></PreviewRow>
              <PreviewRow label="Pending reservations"><FinancialAmount value={eligibility.active_pending_reservation_paise} /></PreviewRow>
              <PreviewRow label="Available"><FinancialAmount value={eligibility.available_refund_amount_paise} /></PreviewRow>
              <PreviewRow label="Eligibility"><Badge variant={eligibility.eligible ? "success" : "neutral"}>{eligibility.eligible ? "Eligible" : "Not eligible"}</Badge></PreviewRow>
              <PreviewRow label="Invoice"><span className="text-xs">{formatReference(eligibility.related_invoice_reference)}</span></PreviewRow>
              <PreviewRow label="Settlements">{eligibility.settlement_allocations.length ? eligibility.settlement_allocations.map((ref) => formatReference(ref)).join(", ") : "Not allocated"}</PreviewRow>
              <p className="mt-3 text-xs text-muted-foreground">{eligibility.reason}</p>
            </>
          ) : null}
        </CardContent>
      </Card>

      <Card className="min-w-0 lg:col-span-3">
        <CardHeader>
          <CardTitle>2. Configure synthetic refund</CardTitle>
          <CardDescription className="mt-1">
            This creates a persisted synthetic request only. No gateway or bank operation is performed.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <label className="flex flex-col gap-1.5">
            <span className="text-xs font-medium text-muted-foreground">Refund type</span>
            <NativeSelect
              aria-label="Refund type"
              data-testid="refund-initiation-type"
              value={refundType}
              onChange={(event) => {
                const next = event.target.value as RefundTypeValue;
                setRefundType(next);
              }}
            >
              <option value="partial">Partial</option>
              <option value="full">Full available balance</option>
            </NativeSelect>
          </label>
          <label className="flex flex-col gap-1.5">
            <span className="text-xs font-medium text-muted-foreground">Amount (₹)</span>
            <Input
              type="number"
              min="0.01"
              step="0.01"
              inputMode="decimal"
              aria-label="Refund amount in rupees"
              data-testid="refund-amount"
              value={amountDisplay}
              disabled={refundType === "full"}
              onChange={(event) => setAmountInput(event.target.value)}
            />
          </label>
          <label className="flex flex-col gap-1.5">
            <span className="text-xs font-medium text-muted-foreground">Reason</span>
            <NativeSelect
              aria-label="Refund reason"
              data-testid="refund-initiation-reason"
              value={reason}
              onChange={(event) => setReason(event.target.value)}
            >
              {REASONS.map((value) => (
                <option key={value} value={value}>{value}</option>
              ))}
            </NativeSelect>
          </label>
          <div className="flex flex-col justify-end gap-1.5">
            <Button
              data-testid="refund-submit"
              disabled={Boolean(validationMessage) || createMutation.isPending}
              onClick={() => setDialogAction("create")}
            >
              Review synthetic refund
              <ArrowRight className="h-4 w-4" />
            </Button>
          </div>
          <div className="sm:col-span-2 xl:col-span-4">
            <p className="text-xs text-muted-foreground" data-testid="refund-initiation-validation">
              {validationMessage ?? `Ready to request ${amountPaise === null ? "—" : String(amountPaise)} paise as a pending reservation.`}
            </p>
            {mutationError ? <p className="mt-1 text-xs text-destructive" data-testid="refund-initiation-error">{mutationError.message}</p> : null}
          </div>
        </CardContent>
      </Card>

      {created ? (
        <Card className="min-w-0 lg:col-span-3" data-testid="refund-created-panel">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 text-success" />
              Synthetic refund request persisted
            </CardTitle>
            <CardDescription className="mt-1">
              {created.refund_status === "pending"
                ? "Status: pending reservation. Completion or failure must be demonstrated explicitly."
                : `Status: ${created.refund_status}. The lifecycle transition is persisted and labelled synthetic.`}
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap items-center gap-3">
            <Link href={`/refunds/${encodeURIComponent(created.id)}`} className="font-semibold text-primary hover:underline" data-testid="refund-created-reference">
              {formatReference(created.refund_reference)}
            </Link>
            <StatusBadge status={created.refund_status} />
            <Badge variant="neutral">{formatReference(created.id)}</Badge>
            <Button size="sm" data-testid="refund-process" onClick={() => setDialogAction("process")} disabled={processMutation.isPending || created.refund_status !== "pending"}>
              Process synthetic refund
            </Button>
            <Button size="sm" variant="secondary" data-testid="refund-fail" onClick={() => setDialogAction("fail")} disabled={failMutation.isPending || created.refund_status !== "pending"}>
              Mark failed
            </Button>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => {
                setCreated(null);
                setSelectedPaymentId("");
                setAmountInput("");
                setRefundType("partial");
                setReason(REASONS[0]);
                setFailureReason("");
                setIdempotencyKey(makeIdempotencyKey());
              }}
            >
              Start another
            </Button>
          </CardContent>
        </Card>
      ) : null}

      <Dialog open={dialogAction !== null} onOpenChange={(open) => !open && setDialogAction(null)}>
        <DialogContent data-testid="refund-confirm-dialog">
          <DialogHeader>
            <DialogTitle>
              {dialogAction === "create"
                ? "Confirm synthetic refund request"
                : dialogAction === "process"
                  ? "Process synthetic refund"
                  : "Mark synthetic refund failed"}
            </DialogTitle>
            <DialogDescription>
              {dialogAction === "create"
                ? `This will persist a pending reservation of ${amountPaise === null ? "—" : String(amountPaise)} paise against ${formatReference(selectedPaymentId)}. No real money moves.`
                : dialogAction === "process"
                  ? "This records a synthetic processed refund and publishes refund events after the database commit."
                  : "This records a synthetic failure and releases the reservation. Provide a failure reason."}
            </DialogDescription>
          </DialogHeader>
          {dialogAction === "fail" ? (
            <label className="flex flex-col gap-1.5">
              <span className="text-xs font-medium text-muted-foreground">Failure reason</span>
              <Input
                aria-label="Synthetic refund failure reason"
                data-testid="refund-fail-reason"
                value={failureReason}
                onChange={(event) => setFailureReason(event.target.value)}
                placeholder="e.g. Synthetic gateway failure"
              />
            </label>
          ) : null}
          <div className="flex flex-wrap justify-end gap-2 pt-2">
            <DialogClose asChild>
              <Button variant="secondary" size="sm">Cancel</Button>
            </DialogClose>
            <Button
              size="sm"
              data-testid="refund-confirm"
              disabled={
                dialogAction === "fail"
                  ? !failureReason.trim() || failMutation.isPending
                  : dialogAction === "process"
                    ? processMutation.isPending
                    : createMutation.isPending || Boolean(validationMessage)
              }
              onClick={() => {
                if (dialogAction === "create") createMutation.mutate(buildPayload());
                else if (dialogAction === "process" && created) processMutation.mutate(created.id);
                else if (dialogAction === "fail" && created) {
                  failMutation.mutate({ refundId: created.id, reasonText: failureReason.trim() });
                  setFailureReason("");
                }
              }}
            >
              Confirm
            </Button>
          </div>
        </DialogContent>
      </Dialog>

      <Card className="min-w-0 lg:col-span-3">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <CircleAlert className="h-4 w-4 text-warning" />
            Integrity notes
          </CardTitle>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-2 text-xs text-muted-foreground sm:grid-cols-2 lg:grid-cols-4">
          <p>Refund references are locally generated and clearly labelled synthetic.</p>
          <p>Pending amounts are reservations, not processed refunds.</p>
          <p>Processed refunds do not imply settlement deduction allocation.</p>
          <p>Idempotency key: <span className="font-mono">{idempotencyKey}</span></p>
          <p>Last eligibility check: {formatDateTimeIST(eligibilityQuery.dataUpdatedAt ? new Date(eligibilityQuery.dataUpdatedAt).toISOString() : null)}</p>
        </CardContent>
      </Card>
    </div>
  );
}
