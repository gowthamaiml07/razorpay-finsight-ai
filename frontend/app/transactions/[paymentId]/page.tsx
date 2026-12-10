"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, RefreshCw } from "lucide-react";
import { useFallbackPolling } from "@/components/events/event-stream-provider";
import {
  TransactionAssistantAction,
  TransactionDetailSections,
} from "@/components/transactions/transaction-detail-sections";
import { DemoNotice } from "@/components/shared/demo-notice";
import { ErrorState } from "@/components/shared/error-state";
import { FinancialAmount } from "@/components/shared/financial-amount";
import { LoadingState } from "@/components/shared/loading-state";
import { PageHeader } from "@/components/shared/page-header";
import { StatusBadge } from "@/components/shared/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { ApiError } from "@/lib/api/client";
import { transactionQueries } from "@/lib/api/queries";
import { useActiveMerchant } from "@/components/auth/auth-provider";
import { formatDateTimeIST } from "@/lib/format";
import { cn } from "@/lib/utils";

function decodeParam(value: string | string[] | undefined): string {
  const raw = Array.isArray(value) ? value[0] : value ?? "";
  try {
    return decodeURIComponent(raw);
  } catch {
    return raw;
  }
}

export default function TransactionDetailPage() {
  const activeMerchant = useActiveMerchant();
  const params = useParams<{ paymentId: string }>();
  const paymentId = decodeParam(params?.paymentId);
  const fallbackPolling = useFallbackPolling();
  const refetchInterval = fallbackPolling ? 15_000 : false;
  const query = useQuery({
    ...transactionQueries.detail(paymentId),
    enabled: Boolean(paymentId),
    refetchInterval,
  });

  if (!paymentId) {
    return (
      <ErrorState
        title="Payment not identified"
        message="Open this page from the transaction explorer to provide a valid payment identifier."
      />
    );
  }

  if (query.isLoading) {
    return (
      <div className="space-y-6">
        <PageHeader
          eyebrow="Payments"
          title="Transaction detail"
          description={`Loading authoritative payment detail for ${activeMerchant.name} (${activeMerchant.accountLabel}).`}
          badge={<DemoNotice />}
        />
        <LoadingState cards={3} />
      </div>
    );
  }

  if (query.isError || !query.data) {
    const error = query.error;
    const notFound = error instanceof ApiError && error.status === 404;
    return (
      <div className="space-y-6">
        <PageHeader
          eyebrow="Payments"
          title="Transaction detail"
          description="The requested payment could not be loaded."
          badge={<DemoNotice />}
        />
        <ErrorState
          title={notFound ? "Payment not found" : "Transaction detail unavailable"}
          message={
            error instanceof Error
              ? error.message
              : "The backend did not return an authoritative transaction detail response."
          }
          onRetry={() => void query.refetch()}
        />
        <Link href="/transactions" className={buttonVariants({ variant: "secondary", size: "sm" })}>
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Transactions
        </Link>
      </div>
    );
  }

  const detail = query.data;
  const payment = detail.payment;

  return (
    <div className="min-w-0 space-y-6">
      <PageHeader
        eyebrow="Payments"
        title={payment?.payment_id ?? paymentId}
        description={`Authoritative payment detail for ${activeMerchant.name} (${activeMerchant.accountLabel}). Timestamps display in Asia/Kolkata; amounts are stored as integer paise.`}
        badge={
          <>
            <DemoNotice />
            <Badge variant="ai">Synthetic data</Badge>
            {payment ? <StatusBadge status={payment.payment_status} /> : null}
            {payment ? <StatusBadge status={payment.settlement_allocation_status} /> : null}
            {payment?.discrepancy_associated ? <Badge variant="danger">Discrepancy associated</Badge> : null}
          </>
        }
        actions={
          <>
            <Link href="/transactions" className={buttonVariants({ variant: "secondary", size: "sm" })}>
              <ArrowLeft className="h-3.5 w-3.5" />
              Explorer
            </Link>
            <TransactionAssistantAction paymentId={paymentId} />
            <Button type="button" variant="secondary" size="sm" onClick={() => void query.refetch()} disabled={query.isFetching}>
              <RefreshCw className={cn("h-3.5 w-3.5", query.isFetching && "animate-spin")} />
              Refresh
            </Button>
            <Badge variant="neutral">
              Updated {detail.generated_at ? formatDateTimeIST(detail.generated_at) : "—"} IST
            </Badge>
          </>
        }
      />

      <Card className="min-w-0">
        <CardContent className="grid min-w-0 grid-cols-2 gap-4 lg:grid-cols-6">
          <div className="min-w-0">
            <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Gross amount</p>
            <FinancialAmount value={payment?.amount_paise ?? null} className="mt-1 text-sm font-semibold" />
          </div>
          <div className="min-w-0">
            <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Net contribution</p>
            <FinancialAmount value={payment?.net_contribution_paise ?? null} className="mt-1 text-sm font-semibold" />
          </div>
          <div className="min-w-0">
            <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Refunded</p>
            <FinancialAmount value={payment?.refund_amount_paise ?? null} className="mt-1 text-sm font-semibold" />
          </div>
          <div className="min-w-0">
            <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Allocated</p>
            <FinancialAmount value={payment?.allocated_amount_paise ?? null} className="mt-1 text-sm font-semibold" />
          </div>
          <div className="min-w-0">
            <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Fee</p>
            <FinancialAmount value={payment?.fee_paise ?? null} className="mt-1 text-sm font-semibold" />
          </div>
          <div className="min-w-0">
            <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">GST</p>
            <FinancialAmount value={payment?.gst_paise ?? null} className="mt-1 text-sm font-semibold" />
          </div>
        </CardContent>
      </Card>

      <TransactionDetailSections paymentId={paymentId} detail={detail} refetchInterval={refetchInterval} />
    </div>
  );
}
