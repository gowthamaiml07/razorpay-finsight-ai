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
import type { SettlementExplorerRow, SettlementSortBy, SettlementSortOrder } from "@/lib/api/client";
import { formatDateIST, formatDateTimeIST, formatReference } from "@/lib/format";
import { cn } from "@/lib/utils";

type SettlementExplorerTableProps = {
  rows: SettlementExplorerRow[];
  loading: boolean;
  error?: Error | null;
  onRetry: () => void;
  page: number;
  pageSize: number;
  total?: number;
  totalPages?: number;
  sortBy: SettlementSortBy;
  sortOrder: SettlementSortOrder;
  onPageChange: (page: number) => void;
  onSortChange: (sortBy: SettlementSortBy, sortOrder: SettlementSortOrder) => void;
};

type ColumnKey =
  | "reference"
  | "settlementDate"
  | "expectedPayout"
  | "actualPayout"
  | "discrepancy"
  | "status"
  | "reconciliation"
  | "transactionCount"
  | "scheduled"
  | "action"
  | "utr"
  | "gross"
  | "fees"
  | "refunds"
  | "adjustments"
  | "createdAt"
  | "completionProxy"
  | "evidence";

const COLUMN_OPTIONS: { key: ColumnKey; label: string; optional: boolean }[] = [
  { key: "reference", label: "Settlement", optional: false },
  { key: "settlementDate", label: "Settlement date", optional: false },
  { key: "expectedPayout", label: "Expected payout", optional: false },
  { key: "actualPayout", label: "Actual payout", optional: false },
  { key: "discrepancy", label: "Discrepancy", optional: false },
  { key: "status", label: "Status", optional: false },
  { key: "reconciliation", label: "Reconciliation", optional: false },
  { key: "transactionCount", label: "Transactions", optional: false },
  { key: "scheduled", label: "Schedule", optional: false },
  { key: "action", label: "Detail", optional: false },
  { key: "utr", label: "UTR", optional: true },
  { key: "gross", label: "Gross", optional: true },
  { key: "fees", label: "Fees", optional: true },
  { key: "refunds", label: "Refunds", optional: true },
  { key: "adjustments", label: "Adjustments", optional: true },
  { key: "createdAt", label: "Created", optional: true },
  { key: "completionProxy", label: "Completion proxy", optional: true },
  { key: "evidence", label: "Evidence", optional: true },
];

function SortableHeader({
  label,
  sortKey,
  sortBy,
  sortOrder,
  onSortChange,
}: {
  label: string;
  sortKey: SettlementSortBy;
  sortBy: SettlementSortBy;
  sortOrder: SettlementSortOrder;
  onSortChange: SettlementExplorerTableProps["onSortChange"];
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

export function SettlementExplorerTable({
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
}: SettlementExplorerTableProps) {
  const [hiddenColumns, setHiddenColumns] = useState<Set<ColumnKey>>(new Set());

  const columns = useMemo<ColumnDef<SettlementExplorerRow>[]>(() => {
    const definitions: Record<ColumnKey, ColumnDef<SettlementExplorerRow>> = {
      reference: {
        accessorKey: "settlement_reference",
        header: "Settlement",
        cell: ({ row }) => (
          <div className="flex min-w-0 items-center gap-0.5">
            <div className="min-w-0">
              <p className="financial-number truncate text-xs font-medium text-foreground" title={row.original.settlement_reference}>
                {formatReference(row.original.settlement_reference)}
              </p>
              <p className="financial-number truncate text-[10px] text-muted-foreground" title={row.original.id}>
                ID {row.original.id}
              </p>
            </div>
            <CopyReferenceButton value={row.original.settlement_reference} />
            <CopyReferenceButton value={row.original.id} />
          </div>
        ),
      },
      settlementDate: {
        accessorKey: "settlement_date",
        header: () => (
          <SortableHeader label="Settlement date" sortKey="settlement_date" sortBy={sortBy} sortOrder={sortOrder} onSortChange={onSortChange} />
        ),
        cell: ({ row }) => <span className="text-xs text-muted-foreground">{formatDateIST(row.original.settlement_date)}</span>,
      },
      expectedPayout: {
        accessorKey: "expected_payout_paise",
        header: () => (
          <SortableHeader label="Expected payout" sortKey="expected_payout_paise" sortBy={sortBy} sortOrder={sortOrder} onSortChange={onSortChange} />
        ),
        cell: ({ row }) => <FinancialAmount value={row.original.expected_payout_paise} className="text-xs" />,
      },
      actualPayout: {
        accessorKey: "actual_payout_paise",
        header: () => (
          <SortableHeader label="Actual payout" sortKey="actual_payout_paise" sortBy={sortBy} sortOrder={sortOrder} onSortChange={onSortChange} />
        ),
        cell: ({ row }) => <FinancialAmount value={row.original.actual_payout_paise} className="text-xs font-semibold" />,
      },
      discrepancy: {
        accessorKey: "discrepancy_paise",
        header: "Discrepancy",
        cell: ({ row }) => {
          const value = row.original.discrepancy_paise;
          return (
            <span className="inline-flex items-center gap-1">
              <FinancialAmount
                value={value}
                signed
                className={cn("text-xs", value === 0 ? "text-muted-foreground" : "font-medium text-destructive")}
              />
              {row.original.absolute_discrepancy_paise > 0 ? <Badge variant="danger">Review</Badge> : null}
            </span>
          );
        },
      },
      status: {
        accessorKey: "settlement_status",
        header: "Status",
        cell: ({ row }) => <StatusBadge status={row.original.settlement_status} />,
      },
      reconciliation: {
        accessorKey: "reconciliation_status",
        header: "Reconciliation",
        cell: ({ row }) => <StatusBadge status={row.original.reconciliation_status} />,
      },
      transactionCount: {
        accessorKey: "transaction_count",
        header: "Transactions",
        cell: ({ row }) => <span className="financial-number text-xs">{row.original.transaction_count.toLocaleString("en-IN")}</span>,
      },
      scheduled: {
        accessorKey: "scheduled_status",
        header: "Schedule",
        cell: ({ row }) => (
          <Badge variant={row.original.scheduled_status === "upcoming" ? "warning" : "neutral"}>
            {row.original.scheduled_status === "upcoming" ? "Upcoming" : "Not upcoming"}
          </Badge>
        ),
      },
      action: {
        id: "action",
        header: "Detail",
        cell: ({ row }) => (
          <Link
            href={`/settlements/${encodeURIComponent(row.original.id)}`}
            aria-label={`Open settlement ${formatReference(row.original.settlement_reference)}`}
            className="inline-flex h-7 w-7 items-center justify-center rounded-md border border-border text-muted-foreground transition-colors hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/30"
          >
            <ArrowUpRight className="h-3.5 w-3.5" />
          </Link>
        ),
      },
      utr: {
        accessorKey: "utr_reference",
        header: "UTR",
        cell: ({ row }) => <span className="financial-number text-xs text-muted-foreground">{formatReference(row.original.utr_reference)}</span>,
      },
      gross: {
        accessorKey: "gross_amount_paise",
        header: "Gross",
        cell: ({ row }) => <FinancialAmount value={row.original.gross_amount_paise} className="text-xs" />,
      },
      fees: {
        accessorKey: "fee_amount_paise",
        header: "Fees",
        cell: ({ row }) => <FinancialAmount value={row.original.fee_amount_paise} className="text-xs text-muted-foreground" />,
      },
      refunds: {
        accessorKey: "refund_amount_paise",
        header: "Refunds",
        cell: ({ row }) => <FinancialAmount value={row.original.refund_amount_paise} className="text-xs text-muted-foreground" />,
      },
      adjustments: {
        accessorKey: "adjustment_amount_paise",
        header: "Adjustments",
        cell: ({ row }) => <FinancialAmount value={row.original.adjustment_amount_paise} signed className="text-xs text-muted-foreground" />,
      },
      createdAt: {
        accessorKey: "created_at",
        header: () => (
          <SortableHeader label="Created" sortKey="created_at" sortBy={sortBy} sortOrder={sortOrder} onSortChange={onSortChange} />
        ),
        cell: ({ row }) => <span className="text-xs text-muted-foreground">{formatDateTimeIST(row.original.created_at)}</span>,
      },
      completionProxy: {
        accessorKey: "completion_proxy_minutes",
        header: "Completion proxy",
        cell: ({ row }) => (
          <span className="financial-number text-xs text-muted-foreground">
            {row.original.completion_proxy_minutes === null ? "—" : `${row.original.completion_proxy_minutes.toLocaleString("en-IN")} min`}
          </span>
        ),
      },
      evidence: {
        accessorKey: "evidence_complete",
        header: "Evidence",
        cell: ({ row }) => (
          <Badge variant={row.original.evidence_complete ? "success" : "warning"}>
            {row.original.evidence_complete ? "Complete" : "Incomplete"}
          </Badge>
        ),
      },
    };
    return COLUMN_OPTIONS.filter((option) => !hiddenColumns.has(option.key)).map((option) => definitions[option.key]);
  }, [hiddenColumns, sortBy, sortOrder, onSortChange]);

  const toggleColumn = (key: ColumnKey) => {
    setHiddenColumns((current) => {
      const next = new Set(current);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  };

  return (
    <div className="min-w-0">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border px-4 py-2.5">
        <div className="flex items-center gap-2 text-[11px] text-muted-foreground">
          <Eye className="h-3.5 w-3.5" />
          Server-side pagination and sorting
          {totalPages ? <Badge variant="neutral">{totalPages.toLocaleString("en-IN")} pages</Badge> : null}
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
          <ErrorState
            title="Settlement rows unavailable"
            message={error.message}
            onRetry={onRetry}
          />
        </div>
      ) : rows.length === 0 && !loading ? (
        <EmptyState
          title="No settlements match these filters"
          description="Clear a filter or widen the date range to see more settlement records."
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
