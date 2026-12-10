"use client";

import { useState } from "react";
import { ArrowUpRight, Clock3 } from "lucide-react";
import {
  Sheet,
  SheetBody,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { Badge } from "@/components/ui/badge";
import { StatusBadge } from "@/components/shared/status-badge";
import type { TransactionRecord } from "@/lib/api/client";
import { formatDateTimeIST, formatPaise } from "@/lib/format";

type FeedStatus = "captured" | "pending" | "failed" | "refunded";

function toFeedStatus(status: string): FeedStatus {
  if (status.includes("Refunded")) return "refunded";
  if (status === "Failed") return "failed";
  if (status === "Captured") return "captured";
  return "pending";
}

function initials(name: string): string {
  return name
    .split(" ")
    .map((part) => part[0])
    .join("")
    .slice(0, 2);
}

export function RecentTransactionsFeed({ transactions }: { transactions: TransactionRecord[] }) {
  const [selected, setSelected] = useState<TransactionRecord | null>(null);

  return (
    <>
      <div className="divide-y divide-border">
        {transactions.map((transaction) => (
          <button
            key={transaction.id}
            type="button"
            onClick={() => setSelected(transaction)}
            className="flex w-full items-center gap-3 px-5 py-3 text-left transition-colors hover:bg-muted/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-primary/30"
          >
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-muted text-[10px] font-semibold text-muted-foreground">
              {initials(transaction.customer_reference)}
            </span>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-xs font-medium text-foreground">{transaction.customer_reference}</span>
              <span className="flex items-center gap-1 text-[10px] text-muted-foreground">
                <Clock3 className="h-3 w-3" />
                {formatDateTimeIST(transaction.captured_at ?? transaction.created_at)}
              </span>
            </span>
            <span className="hidden w-24 shrink-0 sm:block">
              <Badge variant="neutral">{transaction.payment_method}</Badge>
            </span>
            <span className="hidden w-24 shrink-0 sm:block">
              <StatusBadge status={toFeedStatus(transaction.payment_status)} />
            </span>
            <span className="financial-number shrink-0 text-right text-xs font-semibold text-foreground">
              {formatPaise(transaction.amount_paise)}
            </span>
            <ArrowUpRight className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
          </button>
        ))}
      </div>

      <Sheet open={selected !== null} onOpenChange={(open) => !open && setSelected(null)}>
        <SheetContent>
          <SheetHeader>
            <SheetTitle>Transaction detail</SheetTitle>
            <SheetDescription>PostgreSQL-backed seeded payment record. Data source: {selected?.data_source ?? "unknown"}.</SheetDescription>
          </SheetHeader>
          <SheetBody className="space-y-5">
            {selected ? (
              <>
                <div className="rounded-card border border-border bg-muted/40 p-4">
                  <p className="text-xs text-muted-foreground">Gross amount</p>
                  <p className="financial-number mt-1 text-2xl font-semibold text-foreground">
                    {formatPaise(selected.amount_paise, { showPaise: true })}
                  </p>
                  <div className="mt-3 flex flex-wrap gap-2">
                    <StatusBadge status={toFeedStatus(selected.payment_status)} />
                    <Badge variant="ai">Seeded data</Badge>
                  </div>
                </div>
                <dl className="divide-y divide-border rounded-card border border-border">
                  {[
                    ["Transaction ID", selected.id],
                    ["Payment ID", selected.payment_id],
                    ["Order ID", selected.order_id],
                    ["Merchant ID", selected.merchant_id],
                    ["Customer", selected.customer_reference],
                    ["Payment method", selected.payment_method],
                    ["Fee", formatPaise(selected.fee_paise, { showPaise: true })],
                    ["Processing GST", formatPaise(selected.gst_paise, { showPaise: true })],
                    ["Net amount", formatPaise(selected.net_paise, { showPaise: true })],
                    ["Occurred at", `${formatDateTimeIST(selected.captured_at ?? selected.created_at, true)} IST`],
                  ].map(([label, value]) => (
                    <div key={label} className="flex items-start justify-between gap-4 px-4 py-3 text-xs">
                      <dt className="text-muted-foreground">{label}</dt>
                      <dd className="financial-number max-w-[60%] break-words text-right font-medium text-foreground">{value}</dd>
                    </div>
                  ))}
                </dl>
                <p className="text-[11px] leading-relaxed text-muted-foreground">
                  Amounts are stored as integer paise. Display timestamps use Asia/Kolkata; storage uses UTC.
                </p>
              </>
            ) : null}
          </SheetBody>
        </SheetContent>
      </Sheet>
    </>
  );
}
