"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { ArrowDown, ArrowUp, Columns3, Copy } from "lucide-react";
import { toast } from "sonner";
import type { ColumnDef } from "@tanstack/react-table";
import { DataTable } from "@/components/shared/data-table";
import { ErrorState } from "@/components/shared/error-state";
import { FinancialAmount } from "@/components/shared/financial-amount";
import { StatusBadge } from "@/components/shared/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import type { RefundPage, RefundRow, RefundSortBy } from "@/lib/api/refunds";
import type { RefundState } from "@/lib/data/refunds";
import { formatDateTimeIST, formatReference } from "@/lib/format";

const COLUMN_OPTIONS = [
  { key: "reference", label: "Reference" },
  { key: "status", label: "Status" },
  { key: "amount", label: "Amount" },
  { key: "type", label: "Type" },
  { key: "reason", label: "Reason" },
  { key: "payment", label: "Payment" },
  { key: "captured", label: "Recorded" },
  { key: "initiated", label: "Initiated" },
  { key: "deduction", label: "Deduction" },
] as const;

type ColumnKey = (typeof COLUMN_OPTIONS)[number]["key"];
const DEFAULT_VISIBLE: Record<ColumnKey, boolean> = {
  reference: true,
  status: true,
  amount: true,
  type: true,
  reason: true,
  payment: true,
  captured: true,
  initiated: true,
  deduction: true,
};

function SortHeader({
  label,
  field,
  state,
  onPatch,
}: {
  label: string;
  field: RefundSortBy;
  state: RefundState;
  onPatch: (patch: Partial<RefundState>) => void;
}) {
  const active = state.sortBy === field;
  const nextOrder = active && state.sortOrder === "desc" ? "asc" : "desc";
  return (
    <button
      type="button"
      className="inline-flex items-center gap-1 font-semibold uppercase tracking-wide transition-colors hover:text-foreground"
      aria-label={`Sort by ${label}`}
      data-testid={`refund-sort-${field}`}
      onClick={() => onPatch({ sortBy: field, sortOrder: nextOrder, page: 1 })}
    >
      {label}
      {active ? (
        state.sortOrder === "asc" ? <ArrowUp className="h-3 w-3" /> : <ArrowDown className="h-3 w-3" />
      ) : null}
    </button>
  );
}

export function RefundExplorer({
  state,
  page,
  loading = false,
  error = null,
  validationError = null,
  onPatch,
  onRetry,
}: {
  state: RefundState;
  page?: RefundPage;
  loading?: boolean;
  error?: Error | null;
  validationError?: string | null;
  onPatch: (patch: Partial<RefundState>) => void;
  onRetry: () => void;
}) {
  const [visible, setVisible] = useState<Record<ColumnKey, boolean>>(DEFAULT_VISIBLE);

  const columns = useMemo<ColumnDef<RefundRow>[]>(() => {
    const all: { key: ColumnKey; column: ColumnDef<RefundRow> }[] = [
      {
        key: "reference",
        column: {
          id: "reference",
          header: () => <SortHeader label="Refund" field="refund_reference" state={state} onPatch={onPatch} />,
          cell: ({ row }) => (
            <div className="flex flex-col gap-0.5">
              <Link
                href={`/refunds/${encodeURIComponent(row.original.id)}`}
                className="font-semibold text-primary hover:underline"
                data-testid="refund-detail-link"
              >
                {formatReference(row.original.refund_reference)}
              </Link>
              <div className="flex items-center gap-1">
                <span className="text-[11px] font-mono text-muted-foreground">{row.original.id}</span>
                <button
                  type="button"
                  aria-label={`Copy refund ID ${row.original.id}`}
                  data-testid="refund-copy-id"
                  className="rounded p-0.5 text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
                  onClick={() => {
                    void navigator.clipboard.writeText(row.original.id).then(
                      () => toast.success("Refund ID copied"),
                      () => toast.error("Could not copy refund ID"),
                    );
                  }}
                >
                  <Copy className="h-3 w-3" />
                </button>
              </div>
            </div>
          ),
        },
      },
      {
        key: "status",
        column: {
          id: "status",
          header: () => <SortHeader label="Status" field="refund_status" state={state} onPatch={onPatch} />,
          cell: ({ row }) => <StatusBadge status={row.original.refund_status} />,
        },
      },
      {
        key: "amount",
        column: {
          id: "amount",
          header: () => <SortHeader label="Amount" field="amount_paise" state={state} onPatch={onPatch} />,
          cell: ({ row }) => (
            <div className="flex flex-col">
              <FinancialAmount value={row.original.amount_paise} />
              <span className="text-[11px] text-muted-foreground">
                of <FinancialAmount value={row.original.captured_amount_paise} compact />
              </span>
            </div>
          ),
        },
      },
      {
        key: "type",
        column: {
          id: "type",
          header: () => <SortHeader label="Type" field="refund_type" state={state} onPatch={onPatch} />,
          cell: ({ row }) => <Badge variant="neutral">{row.original.refund_type ?? "unrecorded"}</Badge>,
        },
      },
      {
        key: "reason",
        column: {
          id: "reason",
          header: "Reason",
          cell: ({ row }) => <span className="text-xs text-muted-foreground">{row.original.refund_reason}</span>,
        },
      },
      {
        key: "payment",
        column: {
          id: "payment",
          header: () => <SortHeader label="Payment" field="payment_id" state={state} onPatch={onPatch} />,
          cell: ({ row }) => (
            <div className="flex flex-col">
              <Link href={`/transactions/${encodeURIComponent(row.original.transaction_id)}`} className="text-primary hover:underline">
                {formatReference(row.original.payment_id)}
              </Link>
              <span className="text-[11px] text-muted-foreground">{formatReference(row.original.order_reference)}</span>
            </div>
          ),
        },
      },
      {
        key: "captured",
        column: {
          id: "captured",
          header: "Captured",
          cell: ({ row }) => (
            <span className="text-xs text-muted-foreground">{formatDateTimeIST(row.original.created_at)}</span>
          ),
        },
      },
      {
        key: "initiated",
        column: {
          id: "initiated",
          header: () => <SortHeader label="Initiated" field="initiated_at" state={state} onPatch={onPatch} />,
          cell: ({ row }) => (
            <div className="flex flex-col text-xs text-muted-foreground">
              <span>{formatDateTimeIST(row.original.initiated_at)}</span>
              <span>{formatDateTimeIST(row.original.processed_at)}</span>
            </div>
          ),
        },
      },
      {
        key: "deduction",
        column: {
          id: "deduction",
          header: () => <SortHeader label="Deduction" field="deduction_status" state={state} onPatch={onPatch} />,
          cell: ({ row }) => (
            <div className="flex flex-col">
              <span className="text-xs text-foreground">{row.original.deduction_status.replace(/_/g, " ")}</span>
              <span className="financial-number text-[11px] text-muted-foreground">
                <FinancialAmount value={row.original.deducted_amount_paise} compact />
              </span>
            </div>
          ),
        },
      },
    ];
    return all.filter(({ key }) => visible[key]).map(({ column }) => column);
  }, [onPatch, state, visible]);

  return (
    <Card className="min-w-0" data-testid="refund-explorer">
      <CardHeader className="gap-3">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <CardTitle>Refund explorer</CardTitle>
            <CardDescription className="mt-1">
              Server-side filtering, sorting and pagination from PostgreSQL · {page?.total.toLocaleString("en-IN") ?? 0} records
            </CardDescription>
          </div>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="secondary" size="sm" data-testid="refund-columns">
                <Columns3 className="h-3.5 w-3.5" />
                Columns
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuLabel>Visible columns</DropdownMenuLabel>
              {COLUMN_OPTIONS.map((option) => (
                <DropdownMenuItem
                  key={option.key}
                  role="menuitemcheckbox"
                  aria-checked={visible[option.key]}
                  data-testid={`refund-column-${option.key}`}
                  onSelect={(event) => {
                    event.preventDefault();
                    setVisible((current) => ({ ...current, [option.key]: !current[option.key] }));
                  }}
                >
                  <span className={visible[option.key] ? "text-foreground" : "text-muted-foreground"}>{option.label}</span>
                </DropdownMenuItem>
              ))}
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </CardHeader>
      <CardContent className="px-0 pb-0">
        {validationError ? (
          <ErrorState title="Invalid refund filters" message={validationError} />
        ) : error ? (
          <ErrorState title="Refund explorer unavailable" message={error.message} onRetry={onRetry} />
        ) : (
          <DataTable
            columns={columns}
            data={page?.items ?? []}
            getRowId={(row) => row.id}
            emptyMessage="No refunds match these filters"
            isLoading={loading}
            page={state.page}
            pageSize={state.pageSize}
            total={page?.total}
            onPageChange={(next) => onPatch({ page: next })}
            maxHeight="560px"
          />
        )}
      </CardContent>
    </Card>
  );
}
