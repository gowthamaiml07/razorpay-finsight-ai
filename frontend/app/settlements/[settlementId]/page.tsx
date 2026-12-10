"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, RefreshCw } from "lucide-react";
import { useFallbackPolling } from "@/components/events/event-stream-provider";
import {
  SettlementAssistantAction,
  SettlementDetailSections,
} from "@/components/settlements/settlement-detail-sections";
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
import { settlementQueries } from "@/lib/api/queries";
import { useActiveMerchant } from "@/components/auth/auth-provider";
import { formatDateIST, formatDateTimeIST, formatReference } from "@/lib/format";
import { cn } from "@/lib/utils";

function decodeParam(value: string | string[] | undefined): string {
  const raw = Array.isArray(value) ? value[0] : value ?? "";
  try {
    return decodeURIComponent(raw);
  } catch {
    return raw;
  }
}

export default function SettlementDetailPage() {
  const activeMerchant = useActiveMerchant();
  const params = useParams<{ settlementId: string }>();
  const settlementId = decodeParam(params?.settlementId);
  const fallbackPolling = useFallbackPolling();
  const query = useQuery({
    ...settlementQueries.detail(settlementId),
    enabled: Boolean(settlementId),
    refetchInterval: fallbackPolling ? 15_000 : false,
  });

  if (!settlementId) {
    return (
      <ErrorState
        title="Settlement not identified"
        message="Open this page from the Settlement Explorer to provide a valid settlement identifier."
      />
    );
  }

  if (query.isLoading) {
    return (
      <div className="space-y-6">
        <PageHeader
          eyebrow="Settlement explorer"
          title="Settlement detail"
          description={`Loading authoritative settlement detail for ${activeMerchant.name} (${activeMerchant.accountLabel}).`}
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
          eyebrow="Settlement explorer"
          title="Settlement detail"
          description="The requested settlement could not be loaded."
          badge={<DemoNotice />}
        />
        <ErrorState
          title={notFound ? "Settlement not found" : "Settlement detail unavailable"}
          message={
            error instanceof Error
              ? error.message
              : "The backend did not return an authoritative settlement detail response."
          }
          onRetry={() => void query.refetch()}
        />
        <Link href="/settlements" className={buttonVariants({ variant: "secondary", size: "sm" })}>
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Settlement Explorer
        </Link>
      </div>
    );
  }

  const detail = query.data;
  const settlement = detail.settlement;
  const counts = [
    { label: "Transactions", value: detail.transaction_count },
    { label: "Refunds", value: detail.refund_count },
    { label: "Adjustments", value: detail.adjustment_count },
    { label: "Evidence records", value: detail.evidence_count },
    { label: "Timeline entries", value: detail.timeline_count },
  ];

  return (
    <div className="min-w-0 space-y-6">
      <PageHeader
        eyebrow="Settlement explorer"
        title={formatReference(settlement.settlement_reference)}
        description={`Authoritative payout detail for ${activeMerchant.name} (${activeMerchant.accountLabel}) on ${formatDateIST(settlement.settlement_date)} IST. All figures are simulated merchant data.`}
        badge={
          <>
            <DemoNotice />
            <Badge variant="ai">Synthetic data</Badge>
            <StatusBadge status={settlement.settlement_status} />
            <StatusBadge status={detail.reconciliation_status} />
          </>
        }
        actions={
          <>
            <Link href="/settlements" className={buttonVariants({ variant: "secondary", size: "sm" })}>
              <ArrowLeft className="h-3.5 w-3.5" />
              Explorer
            </Link>
            <SettlementAssistantAction settlementId={settlementId} />
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => void query.refetch()}
              disabled={query.isFetching}
            >
              <RefreshCw className={cn("h-3.5 w-3.5", query.isFetching && "animate-spin")} />
              Refresh
            </Button>
            <Badge variant="neutral">Updated {formatDateTimeIST(detail.generated_at)} IST</Badge>
          </>
        }
      />

      <Card className="min-w-0">
        <CardContent className="grid min-w-0 grid-cols-2 gap-4 lg:grid-cols-6">
          <div className="min-w-0">
            <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Expected payout</p>
            <FinancialAmount value={settlement.expected_payout_paise} className="mt-1 text-sm font-semibold" />
          </div>
          <div className="min-w-0">
            <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Actual payout</p>
            <FinancialAmount value={settlement.actual_payout_paise} className="mt-1 text-sm font-semibold" />
          </div>
          <div className="min-w-0">
            <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Discrepancy</p>
            <FinancialAmount value={settlement.difference_paise} signed className="mt-1 text-sm font-semibold" />
          </div>
          {counts.map((item) => (
            <div key={item.label} className="min-w-0">
              <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">{item.label}</p>
              <p className="financial-number mt-1 text-sm font-semibold text-foreground">
                {item.value.toLocaleString("en-IN")}
              </p>
            </div>
          ))}
        </CardContent>
      </Card>

      <SettlementDetailSections
        settlementId={settlementId}
        detail={detail}
        refetching={query.isFetching && !query.isLoading}
        refetchInterval={fallbackPolling ? 15_000 : false}
      />
    </div>
  );
}
