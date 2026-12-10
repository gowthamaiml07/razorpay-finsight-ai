"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { ArrowUpRight, Clock3 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { NativeSelect } from "@/components/ui/native-select";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/shared/empty-state";
import { StatusBadge } from "@/components/shared/status-badge";
import type { TransactionRecord } from "@/lib/api/client";
import { formatDateTimeIST, formatPaise } from "@/lib/format";

type RecentTransactionsCardProps = {
  transactions: TransactionRecord[];
  loading?: boolean;
};

export function RecentTransactionsCard({ transactions, loading = false }: RecentTransactionsCardProps) {
  const [status, setStatus] = useState("all");
  const [method, setMethod] = useState("all");

  const statuses = useMemo(
    () => Array.from(new Set(transactions.map((item) => item.payment_status))).sort(),
    [transactions],
  );
  const methods = useMemo(
    () => Array.from(new Set(transactions.map((item) => item.payment_method))).sort(),
    [transactions],
  );
  const rows = useMemo(
    () =>
      transactions.filter(
        (item) => (status === "all" || item.payment_status === status) && (method === "all" || item.payment_method === method),
      ),
    [transactions, status, method],
  );

  return (
    <Card className="min-w-0 overflow-hidden">
      <CardHeader className="gap-3">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <CardTitle>Recent transactions</CardTitle>
            <CardDescription className="mt-1">Newest records in this range · displayed in Asia/Kolkata</CardDescription>
          </div>
          <Badge variant="ai">PostgreSQL</Badge>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <NativeSelect
            aria-label="Filter by transaction status"
            value={status}
            onChange={(event) => setStatus(event.target.value)}
            className="h-8 text-xs"
          >
            <option value="all">All statuses</option>
            {statuses.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </NativeSelect>
          <NativeSelect
            aria-label="Filter by payment method"
            value={method}
            onChange={(event) => setMethod(event.target.value)}
            className="h-8 text-xs"
          >
            <option value="all">All methods</option>
            {methods.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </NativeSelect>
          <span className="text-[10px] text-muted-foreground">
            {rows.length} of {transactions.length}
          </span>
        </div>
      </CardHeader>
      <CardContent className="p-0">
        {loading && transactions.length === 0 ? (
          <div className="space-y-2 p-4">
            {Array.from({ length: 4 }).map((_, index) => (
              <Skeleton key={index} className="h-10 w-full" />
            ))}
          </div>
        ) : rows.length === 0 ? (
          <EmptyState
            title="No matching transactions"
            description="No records match these filters for the selected range."
          />
        ) : (
          <ul className="divide-y divide-border">
            {rows.map((transaction) => (
              <li key={transaction.id} className="flex min-w-0 items-center gap-3 px-4 py-3">
                <div className="min-w-0 flex-1">
                  <p className="truncate text-xs font-medium text-foreground">{transaction.customer_reference}</p>
                  <p className="flex items-center gap-1 truncate text-[10px] text-muted-foreground">
                    <Clock3 className="h-3 w-3 shrink-0" aria-hidden="true" />
                    <span className="truncate">
                      {formatDateTimeIST(transaction.captured_at ?? transaction.created_at)} IST ·{" "}
                      {transaction.payment_method} · {transaction.payment_status}
                    </span>
                  </p>
                </div>
                <div className="hidden w-24 shrink-0 sm:block">
                  <StatusBadge status={transaction.payment_status} />
                </div>
                <div className="hidden w-24 shrink-0 md:block">
                  <Badge variant="neutral" className="max-w-full truncate">
                    {transaction.payment_method}
                  </Badge>
                </div>
                <span className="financial-number shrink-0 text-right text-xs font-semibold text-foreground">
                  {formatPaise(transaction.amount_paise)}
                </span>
                <Link
                  href={`/transactions?payment_id=${encodeURIComponent(transaction.payment_id)}`}
                  aria-label={`View transaction ${transaction.payment_id}`}
                  className="inline-flex shrink-0 items-center gap-1 text-[11px] font-medium text-primary hover:underline"
                >
                  <span className="hidden sm:inline">View</span>
                  <ArrowUpRight className="h-3.5 w-3.5" />
                </Link>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
