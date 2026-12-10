"use client";

import Link from "next/link";
import type { ColumnDef } from "@tanstack/react-table";
import { Download, ExternalLink, Plus, SlidersHorizontal } from "lucide-react";
import { Button } from "@/components/ui/button";
import { NativeSelect } from "@/components/ui/native-select";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DataTable } from "@/components/shared/data-table";
import { ErrorState } from "@/components/shared/error-state";
import { FilterBar } from "@/components/shared/filter-bar";
import { FinancialAmount } from "@/components/shared/financial-amount";
import { StatusBadge } from "@/components/shared/status-badge";
import { invoiceExportUrl, type InvoiceExplorerRow, type InvoicePage } from "@/lib/api/invoices";
import {
  invoiceApiParams,
  INVOICE_DATE_BASIS_OPTIONS,
  INVOICE_DATE_RANGE_OPTIONS,
  INVOICE_PAGE_SIZES,
  INVOICE_SORT_OPTIONS,
  INVOICE_STATUS_OPTIONS,
  type InvoiceUrlState,
} from "@/lib/data/invoices";
import { formatDateIST, formatDateTimeIST } from "@/lib/format";
import { cn } from "@/lib/utils";

function ReferenceCell({ row }: { row: InvoiceExplorerRow }) {
  return (
    <div className="max-w-[240px]" data-testid="invoice-row">
      <Link
        href={`/invoices/${encodeURIComponent(row.id)}`}
        className="flex items-center gap-1 truncate font-semibold text-primary hover:underline"
      >
        <span className="truncate">{row.invoice_number}</span>
        <ExternalLink className="h-3 w-3 shrink-0" aria-hidden="true" />
      </Link>
      <p className="truncate text-[11px] text-muted-foreground">{row.customer_reference}</p>
    </div>
  );
}

const columns: ColumnDef<InvoiceExplorerRow>[] = [
  {
    id: "invoice",
    header: "Invoice",
    cell: ({ row }) => <ReferenceCell row={row.original} />,
  },
  {
    accessorKey: "invoice_status",
    header: "Status",
    cell: ({ row }) => (
      <div className="flex flex-col gap-1">
        <StatusBadge status={row.original.invoice_status} />
        {row.original.days_overdue > 0 ? (
          <span className="text-[11px] text-destructive">{row.original.days_overdue}d overdue</span>
        ) : null}
      </div>
    ),
  },
  {
    accessorKey: "issued_at",
    header: "Issued",
    cell: ({ row }) => (
      <div className="flex flex-col">
        <span>{formatDateIST(row.original.issued_at)}</span>
        <span className="text-[11px] text-muted-foreground">Due {formatDateIST(row.original.due_at)}</span>
      </div>
    ),
  },
  {
    accessorKey: "total_amount_paise",
    header: () => <span className="block text-right">Invoice value</span>,
    cell: ({ row }) => (
      <div className="text-right">
        <FinancialAmount value={row.original.total_amount_paise} className="font-semibold" />
        <p className="text-[11px] text-muted-foreground">
          Tax <FinancialAmount value={row.original.tax_amount_paise} />
        </p>
      </div>
    ),
  },
  {
    accessorKey: "collected_paise",
    header: () => <span className="block text-right">Collected</span>,
    cell: ({ row }) => (
      <div className="text-right">
        <FinancialAmount value={row.original.collected_paise} className="text-success" />
        <p className="text-[11px] text-muted-foreground">
          Credit <FinancialAmount value={row.original.credited_paise} />
        </p>
      </div>
    ),
  },
  {
    accessorKey: "outstanding_paise",
    header: () => <span className="block text-right">Outstanding</span>,
    cell: ({ row }) => (
      <FinancialAmount
        value={row.original.outstanding_paise}
        className={cn("font-semibold", row.original.outstanding_paise > 0 ? "text-warning" : "text-success")}
      />
    ),
  },
  {
    accessorKey: "updated_at",
    header: "Last updated",
    cell: ({ row }) => <span className="text-xs text-muted-foreground">{formatDateTimeIST(row.original.updated_at)}</span>,
  },
];

export function InvoiceExplorer({
  state,
  page,
  loading = false,
  error = null,
  validationError = null,
  onPatch,
  onRetry,
}: {
  state: InvoiceUrlState;
  page?: InvoicePage;
  loading?: boolean;
  error?: Error | null;
  validationError?: string | null;
  onPatch: (patch: Partial<InvoiceUrlState>) => void;
  onRetry: () => void;
}) {
  const exportUrl = invoiceExportUrl(invoiceApiParams(state));
  return (
    <Card className="min-w-0" data-testid="invoice-explorer">
      <CardHeader className="gap-2">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <CardTitle>Invoice explorer</CardTitle>
            <CardDescription className="mt-1">
              Server-side filters, sorting and pagination over authoritative invoice records.
            </CardDescription>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <a href={exportUrl} download className="inline-flex" aria-label="Export invoices to CSV">
              <Button variant="secondary" size="sm" data-testid="invoice-export-link">
                <Download className="h-3.5 w-3.5" />
                Export CSV
              </Button>
            </a>
            <Link href="/invoices/new" className="inline-flex">
              <Button size="sm">
                <Plus className="h-3.5 w-3.5" />
                New invoice
              </Button>
            </Link>
          </div>
        </div>
      </CardHeader>
      <FilterBar
        placeholder="Search invoice or customer"
        value={state.search}
        inputTestId="invoice-search"
        onChange={(value) => onPatch({ search: value, page: 1 })}
      >
        <NativeSelect
          aria-label="Filter invoice status"
          data-testid="invoice-status-filter"
          value={state.status}
          onChange={(event) => onPatch({ status: event.target.value, page: 1 })}
        >
          {INVOICE_STATUS_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </NativeSelect>
        <NativeSelect
          aria-label="Invoice date basis"
          value={state.dateBasis}
          onChange={(event) => onPatch({ dateBasis: event.target.value as InvoiceUrlState["dateBasis"], page: 1 })}
        >
          {INVOICE_DATE_BASIS_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </NativeSelect>
        <NativeSelect
          aria-label="Invoice date range"
          value={state.range}
          onChange={(event) => onPatch({ range: event.target.value as InvoiceUrlState["range"], page: 1 })}
        >
          {INVOICE_DATE_RANGE_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </NativeSelect>
        {state.range === "custom" ? (
          <>
            <input
              aria-label="Invoice start date"
              type="date"
              value={state.startDate}
              onChange={(event) => onPatch({ startDate: event.target.value, page: 1 })}
              className="h-9 rounded-lg border border-border bg-card px-3 text-sm"
            />
            <input
              aria-label="Invoice end date"
              type="date"
              value={state.endDate}
              onChange={(event) => onPatch({ endDate: event.target.value, page: 1 })}
              className="h-9 rounded-lg border border-border bg-card px-3 text-sm"
            />
          </>
        ) : null}
        <input
          aria-label="Minimum invoice amount"
          inputMode="decimal"
          placeholder="Min ₹"
          value={state.minAmount}
          onChange={(event) => onPatch({ minAmount: event.target.value, page: 1 })}
          className="h-9 w-24 rounded-lg border border-border bg-card px-3 text-sm"
        />
        <input
          aria-label="Maximum invoice amount"
          inputMode="decimal"
          placeholder="Max ₹"
          value={state.maxAmount}
          onChange={(event) => onPatch({ maxAmount: event.target.value, page: 1 })}
          className="h-9 w-24 rounded-lg border border-border bg-card px-3 text-sm"
        />
        <NativeSelect
          aria-label="Invoice sort field"
          value={state.sortBy}
          onChange={(event) => onPatch({ sortBy: event.target.value as InvoiceUrlState["sortBy"], page: 1 })}
        >
          {INVOICE_SORT_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </NativeSelect>
        <NativeSelect
          aria-label="Invoice sort order"
          value={state.sortOrder}
          onChange={(event) => onPatch({ sortOrder: event.target.value as InvoiceUrlState["sortOrder"], page: 1 })}
        >
          <option value="desc">Descending</option>
          <option value="asc">Ascending</option>
        </NativeSelect>
        <NativeSelect
          aria-label="Invoice page size"
          value={state.pageSize}
          onChange={(event) => onPatch({ pageSize: Number(event.target.value), page: 1 })}
        >
          {INVOICE_PAGE_SIZES.map((size) => (
            <option key={size} value={size}>
              {size} / page
            </option>
          ))}
        </NativeSelect>
      </FilterBar>
      <CardContent className="min-w-0">
        {validationError ? (
          <div className="mb-3 flex items-center gap-2 rounded-control border border-warning/30 bg-warning/10 p-3 text-xs text-warning">
            <SlidersHorizontal className="h-3.5 w-3.5 shrink-0" />
            {validationError}
          </div>
        ) : null}
        {error ? (
          <ErrorState title="Invoice explorer unavailable" message={error.message} onRetry={onRetry} />
        ) : (
          <DataTable
            columns={columns}
            data={page?.items ?? []}
            getRowId={(row) => row.id}
            isLoading={loading}
            emptyMessage="No invoices match these filters"
            page={state.page}
            pageSize={state.pageSize}
            total={page?.total}
            onPageChange={(nextPage) => onPatch({ page: nextPage })}
          />
        )}
        {page ? (
          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
            <span>{page.total.toLocaleString("en-IN")} matching invoices</span>
            <Badge variant="neutral">Page {page.page} of {page.total_pages}</Badge>
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
