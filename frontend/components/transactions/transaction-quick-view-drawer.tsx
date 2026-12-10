"use client";

import type { ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { ExternalLink } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Sheet, SheetBody, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { CopyReferenceButton } from "@/components/shared/copy-reference-button";
import { ErrorState } from "@/components/shared/error-state";
import { FinancialAmount } from "@/components/shared/financial-amount";
import { StatusBadge } from "@/components/shared/status-badge";
import { transactionQueries } from "@/lib/api/queries";
import type { TransactionExplorerRow } from "@/lib/api/client";
import { formatDateTimeIST } from "@/lib/format";

type TransactionQuickViewDrawerProps = {
  paymentId: string;
  row?: TransactionExplorerRow;
  onClose: () => void;
};

function DetailLine({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="min-w-0 border-b border-border/60 py-2 last:border-0">
      <dt className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">{label}</dt>
      <dd className="mt-1 break-words text-xs text-foreground">{children}</dd>
    </div>
  );
}

export function TransactionQuickViewDrawer({ paymentId, row, onClose }: TransactionQuickViewDrawerProps) {
  const needsDetail = !row;
  const detailQuery = useQuery({
    ...transactionQueries.detail(paymentId),
    enabled: needsDetail && paymentId.length > 0,
  });
  const payment = row ?? detailQuery.data?.payment;

  return (
    <Sheet open={paymentId.length > 0} onOpenChange={(open) => !open && onClose()}>
      <SheetContent className="max-w-lg" data-testid="transaction-quick-view">
        <SheetHeader>
          <SheetTitle className="flex min-w-0 items-center gap-2">
            <span className="financial-number truncate">Payment {paymentId}</span>
            {payment ? <CopyReferenceButton value={payment.payment_id} /> : null}
          </SheetTitle>
          <SheetDescription>
            Authoritative payment record from PostgreSQL. Timestamps display in Asia/Kolkata.
          </SheetDescription>
        </SheetHeader>
        <SheetBody className="min-w-0 space-y-4">
          {!payment && detailQuery.isLoading ? (
            <Card className="h-40 animate-pulse bg-muted/40" role="status" aria-label="Loading payment quick view" />
          ) : null}
          {!payment && detailQuery.isError ? (
            <ErrorState
              title="Payment quick view unavailable"
              message={detailQuery.error instanceof Error ? detailQuery.error.message : "The payment could not be loaded."}
              onRetry={() => void detailQuery.refetch()}
            />
          ) : null}
          {!payment && !detailQuery.isLoading && !detailQuery.isError ? (
            <ErrorState
              title="Payment not found"
              message="No authoritative payment row matched this payment ID."
              onRetry={onClose}
            />
          ) : null}
          {payment ? (
            <>
              <Card className="min-w-0 p-4">
                <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Gross amount</p>
                <FinancialAmount value={payment.amount_paise} className="mt-1 text-2xl font-semibold" />
                <div className="mt-3 flex flex-wrap gap-2">
                  <StatusBadge status={payment.payment_status} />
                  <StatusBadge status={payment.settlement_allocation_status} />
                  <Badge variant="ai">Synthetic data</Badge>
                  {payment.discrepancy_associated ? <Badge variant="danger">Discrepancy associated</Badge> : null}
                </div>
              </Card>
              <dl className="min-w-0 rounded-card border border-border px-4">
                <DetailLine label="Payment ID">
                  <span className="financial-number inline-flex items-center gap-1">
                    {payment.payment_id}
                    <CopyReferenceButton value={payment.payment_id} />
                  </span>
                </DetailLine>
                <DetailLine label="Order ID">{payment.order_id}</DetailLine>
                <DetailLine label="Customer">{payment.customer_reference}</DetailLine>
                <DetailLine label="Payment method">{payment.payment_method}</DetailLine>
                <DetailLine label="Captured">{formatDateTimeIST(payment.captured_at)} IST</DetailLine>
                <DetailLine label="Created">{formatDateTimeIST(payment.created_at)} IST</DetailLine>
                <DetailLine label="Fee"><FinancialAmount value={payment.fee_paise} /></DetailLine>
                <DetailLine label="GST"><FinancialAmount value={payment.gst_paise} /></DetailLine>
                <DetailLine label="Net"><FinancialAmount value={payment.net_paise} /></DetailLine>
                <DetailLine label="Net contribution"><FinancialAmount value={payment.net_contribution_paise} /></DetailLine>
                <DetailLine label="Refund"><FinancialAmount value={payment.refund_amount_paise} /></DetailLine>
                <DetailLine label="Allocated"><FinancialAmount value={payment.allocated_amount_paise} /></DetailLine>
                <DetailLine label="Failure">
                  {payment.failure_category ?? "—"}
                  {payment.failure_reason ? ` · ${payment.failure_reason}` : ""}
                </DetailLine>
              </dl>
              <Link
                href={`/transactions/${encodeURIComponent(payment.payment_id)}`}
                className={buttonVariants({ variant: "secondary", size: "sm" })}
              >
                Open full detail
                <ExternalLink className="h-3.5 w-3.5" />
              </Link>
            </>
          ) : null}
          <Button type="button" variant="ghost" size="sm" onClick={onClose}>
            Close quick view
          </Button>
        </SheetBody>
      </SheetContent>
    </Sheet>
  );
}
