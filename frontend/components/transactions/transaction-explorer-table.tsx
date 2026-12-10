"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import type { ColumnDef } from "@tanstack/react-table";
import { ArrowDown, ArrowUp, ArrowUpDown, ArrowUpRight, Check, Eye, SlidersHorizontal } from "lucide-react";
import { DataTable } from "@/components/shared/data-table";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { FinancialAmount } from "@/components/shared/financial-amount";
import { StatusBadge } from "@/components/shared/status-badge";
import { CopyReferenceButton } from "@/components/shared/copy-reference-button";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import type { TransactionExplorerRow, TransactionSortBy, TransactionSortOrder } from "@/lib/api/client";
import { formatDateTimeIST } from "@/lib/format";
import { cn } from "@/lib/utils";

type TransactionExplorerTableProps = {
  rows: TransactionExplorerRow[];
  loading: boolean;
  error?: Error | null;
  onRetry: () => void;
  page: number;
  pageSize: number;
  total?: number;
  totalPages?: number;
  sortBy: TransactionSortBy;
  sortOrder: TransactionSortOrder;
  onPageChange: (page: number) => void;
  onSortChange: (sortBy: TransactionSortBy, sortOrder: TransactionSortOrder) => void;
  onQuickView: (row: TransactionExplorerRow) => void;
};

type ColumnKey =
  | "payment"
  | "createdAt"
  | "capturedAt"
  | "amount"
  | "net"
  | "fee"
  | "gst"
  | "status"
  | "method"
  | "customer"
  | "order"
  | "refund"
  | "settlement"
  | "contribution"
  | "evidence"
  | "failure"
  | "updatedAt"
  | "action"
  | "invoice";

const COLUMN_OPTIONS: { key: ColumnKey; label: string; optional: boolean }[] = [
  { key: "payment", label: "Payment", optional: false },
  { key: "createdAt", label: "Created", optional: false },
  { key: "amount", label: "Amount", optional: false },
  { key: "net", label: "Net", optional: false },
  { key: "status", label: "Status", optional: false },
  { key: "method", label: "Method", optional: false },
  { key: "action", label: "Detail", optional: false },
  { key: "capturedAt", label: "Captured", optional: true },
  { key: "fee", label: "Fee", optional: true },
  { key: "gst", label: "GST", optional: true },
  { key: "customer", label: "Customer", optional: true },
  { key: "order", label: "Order", optional: true },
  { key: "refund", label: "Refund", optional: true },
  { key: "settlement", label: "Settlement", optional: true },
  { key: "contribution", label: "Net contribution", optional: true },
  { key: "evidence", label: "Discrepancy", optional: true },
  { key: "failure", label: "Failure", optional: true },
  { key: "updatedAt", label: "Updated", optional: true },
  { key: "invoice", label: "Invoice", optional: true },
];

function SortableHeader({
  label,
  sortKey,
  sortBy,
  sortOrder,
  onSortChange,
}: {
  label: string;
  sortKey: TransactionSortBy;
  sortBy: TransactionSortBy;
  sortOrder: TransactionSortOrder;
  onSortChange: TransactionExplorerTableProps["onSortChange"];
}) {
  const active = sortBy === sortKey;
  const Icon = active ? (sortOrder === "asc" ? ArrowUp : ArrowDown) : ArrowUpDown;
  return (
    <button
      type="button"
      onClick={() => onSortChange(sortKey, active && sortOrder === "desc" ? "asc" : "desc")}
      aria-label={`Sort by ${label}${active ? `, currently ${sortOrder}` : ""}`}
      className={cn(
        "inline-flex items-center gap-1 transition-colors hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/30",
        active && "text-foreground",
      )}
    >
      {label}
      <Icon className="h-3 w-3" aria-hidden="true" />
    </button>
  );
}

export function TransactionExplorerTable({
  rows,
  loading,
  error = null,
  onRetry,
  page,
  pageSize,
  total,
  totalPages,
  sortBy,
  sortOrder,
  onPageChange,
  onSortChange,
  onQuickView,
}: TransactionExplorerTableProps) {
  const [hiddenColumns, setHiddenColumns] = useState<Set<ColumnKey>>(new Set());

  const columns = useMemo<ColumnDef<TransactionExplorerRow>[]>(() => {
    const definitions: Record<ColumnKey, ColumnDef<TransactionExplorerRow>> = {
      payment: {
        accessorKey: "payment_id",
        header: () => (
          <SortableHeader label="Payment" sortKey="payment_id" sortBy={sortBy} sortOrder={sortOrder} onSortChange={onSortChange} />
        ),
        cell: ({ row }) => (
          <div className="flex min-w-0 items-center gap-0.5">
            <Link
              href={`/transactions/${encodeURIComponent(row.original.payment_id)}`}
              className="financial-number truncate text-xs font-medium text-foreground hover:text-primary hover:underline"
              aria-label={`Open payment ${row.original.payment_id}`}
            >
              {row.original.payment_id}
            </Link>
            <CopyReferenceButton value={row.original.payment_id} />
          </div>
        ),
      },
      createdAt: {
        accessorKey: "created_at",
        header: () => (
          <SortableHeader label="Created" sortKey="created_at" sortBy={sortBy} sortOrder={sortOrder} onSortChange={onSortChange} />
        ),
        cell: ({ row }) => <span className="text-xs text-muted-foreground">{formatDateTimeIST(row.original.created_at)}</span>,
      },
      capturedAt: {
        accessorKey: "captured_at",
        header: () => (
          <SortableHeader label="Captured" sortKey="captured_at" sortBy={sortBy} sortOrder={sortOrder} onSortChange={onSortChange} />
        ),
        cell: ({ row }) => <span className="text-xs text-muted-foreground">{formatDateTimeIST(row.original.captured_at)}</span>,
      },
      amount: {
        accessorKey: "amount_paise",
        header: () => (
          <SortableHeader label="Amount" sortKey="amount_paise" sortBy={sortBy} sortOrder={sortOrder} onSortChange={onSortChange} />
        ),
        cell: ({ row }) => <FinancialAmount value={row.original.amount_paise} className="text-xs font-semibold" />,
      },
      net: {
        accessorKey: "net_paise",
        header: () => (
          <SortableHeader label="Net" sortKey="net_paise" sortBy={sortBy} sortOrder={sortOrder} onSortChange={onSortChange} />
        ),
        cell: ({ row }) => <FinancialAmount value={row.original.net_paise} className="text-xs" />,
      },
      fee: {
        accessorKey: "fee_paise",
        header: "Fee",
        cell: ({ row }) => <FinancialAmount value={row.original.fee_paise} className="text-xs text-muted-foreground" />,
      },
      gst: {
        accessorKey: "gst_paise",
        header: "GST",
        cell: ({ row }) => <FinancialAmount value={row.original.gst_paise} className="text-xs text-muted-foreground" />,
      },
      status: {
        accessorKey: "payment_status",
        header: "Status",
        cell: ({ row }) => <StatusBadge status={row.original.payment_status} />,
      },
      method: {
        accessorKey: "payment_method",
        header: "Method",
        cell: ({ row }) => <Badge variant="neutral">{row.original.payment_method}</Badge>,
      },
      customer: {
        accessorKey: "customer_reference",
        header: "Customer",
        cell: ({ row }) => <span className="text-xs text-muted-foreground">{row.original.customer_reference}</span>,
      },
      order: {
        accessorKey: "order_id",
        header: "Order",
        cell: ({ row }) => <span className="financial-number text-xs text-muted-foreground">{row.original.order_id}</span>,
      },
      refund: {
        accessorKey: "refund_amount_paise",
        header: "Refund",
        cell: ({ row }) => (
          <div className="flex min-w-0 items-center gap-1">
            <FinancialAmount value={row.original.refund_amount_paise} className="text-xs" />
            {row.original.refund_status ? <StatusBadge status={row.original.refund_status} /> : null}
          </div>
        ),
      },
      settlement: {
        accessorKey: "settlement_allocation_status",
        header: "Settlement",
        cell: ({ row }) => (
          <div className="flex min-w-0 flex-col gap-1">
            <StatusBadge status={row.original.settlement_allocation_status} />
            {row.original.settlement_statuses.length > 0 ? (
              <span className="financial-number text-[10px] text-muted-foreground">
                {row.original.settlement_statuses.join(", ")}
              </span>
            ) : null}
          </div>
        ),
      },
      contribution: {
        accessorKey: "net_contribution_paise",
        header: "Net contribution",
        cell: ({ row }) => <FinancialAmount value={row.original.net_contribution_paise} className="text-xs font-semibold" />,
      },
      evidence: {
        accessorKey: "discrepancy_associated",
        header: "Discrepancy",
        cell: ({ row }) => (
          <Badge variant={row.original.discrepancy_associated ? "danger" : "success"}>
            {row.original.discrepancy_associated ? "Associated" : "None"}
          </Badge>
        ),
      },
      failure: {
        accessorKey: "failure_category",
        header: "Failure",
        cell: ({ row }) => (
          <div className="min-w-0">
            <span className="text-xs text-foreground">{row.original.failure_category ?? "—"}</span>
            {row.original.failure_reason ? (
              <span className="block max-w-[220px] truncate text-[10px] text-muted-foreground" title={row.original.failure_reason}>
                {row.original.failure_reason}
              </span>
            ) : null}
          </div>
        ),
      },
      updatedAt: {
        accessorKey: "updated_at",
        header: "Updated",
        cell: ({ row }) => <span className="text-xs text-muted-foreground">{formatDateTimeIST(row.original.updated_at)}</span>,
      },
      invoice: {
        accessorKey: "invoice_reference",
        header: "Invoice",
        cell: ({ row }) => <span className="financial-number text-xs text-muted-foreground">{row.original.invoice_reference ?? "—"}</span>,
      },
      action: {
        id: "action",
        header: "Detail",
        cell: ({ row }) => (
          <div className="flex items-center gap-1">
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              aria-label={`Quick view ${row.original.payment_id}`}
              onClick={() => onQuickView(row.original)}
            >
              <Eye className="h-3.5 w-3.5" />
            </Button>
            <Link
              href={`/transactions/${encodeURIComponent(row.original.payment_id)}`}
              aria-label={`Open detail for ${row.original.payment_id}`}
              className="inline-flex h-7 w-7 items-center justify-center rounded-md border border-border text-muted-foreground transition-colors hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/30"
            >
              <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        ),
      },
    };
    return COLUMN_OPTIONS.filter((option) => !hiddenColumns.has(option.key)).map((option) => definitions[option.key]);
  }, [hiddenColumns, onQuickView, onSortChange, sortBy, sortOrder]);

  const toggleColumn = (key: ColumnKey) => {
    setHiddenColumns((current) => {
      const next = new Set(current);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  };

  return (
    <div className="min-w-0" data-testid="transaction-explorer-table">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border px-4 py-2.5">
        <div className="flex items-center gap-2 text-[11px] text-muted-foreground">
          <Eye className="h-3.5 w-3.5" />
          Server-side sorting and pagination
          {totalPages ? <Badge variant="neutral">{totalPages.toLocaleString("en-IN")} pages</Badge> : null}
          <span>Sorted by {sortBy} · {sortOrder}</span>
        </div>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button type="button" variant="ghost" size="sm">
              <SlidersHorizontal className="h-3.5 w-3.5" />
              Columns
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuLabel>Visible columns</DropdownMenuLabel>
            <DropdownMenuSeparator />
            {COLUMN_OPTIONS.filter((option) => option.optional).map((option) => {
              const visible = !hiddenColumns.has(option.key);
              return (
                <DropdownMenuItem
                  key={option.key}
                  role="menuitemcheckbox"
                  aria-checked={visible}
                  onSelect={(event) => {
                    event.preventDefault();
                    toggleColumn(option.key);
                  }}
                >
                  <span className={cn("flex h-3.5 w-3.5 items-center justify-center rounded border border-border", visible && "border-primary bg-primary text-primary-foreground")}>
                    {visible ? <Check className="h-3 w-3" /> : null}
                  </span>
                  {option.label}
                </DropdownMenuItem>
              );
            })}
          </DropdownMenuContent>
        </DropdownMenu>
      </div>

      {error ? (
        <div className="p-4">
          <ErrorState title="Transaction rows unavailable" message={error.message} onRetry={onRetry} />
        </div>
      ) : rows.length === 0 && !loading ? (
        <EmptyState
          title="No transactions match these filters"
          description="Clear a filter or widen the date range to see more payment records."
        />
      ) : (
        <DataTable
          columns={columns}
          data={rows}
          getRowId={(row) => row.id}
          isLoading={loading}
          page={page}
          pageSize={pageSize}
          total={total}
          onPageChange={onPageChange}
        />
      )}
    </div>
  );
}
