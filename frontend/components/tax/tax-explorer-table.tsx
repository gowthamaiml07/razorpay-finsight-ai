"use client";

import { useMemo } from "react";
import Link from "next/link";
import { ArrowDown, ArrowUp } from "lucide-react";
import type { ColumnDef } from "@tanstack/react-table";
import { DataTable } from "@/components/shared/data-table";
import { ErrorState } from "@/components/shared/error-state";
import { FinancialAmount } from "@/components/shared/financial-amount";
import { StatusBadge } from "@/components/shared/status-badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { TaxPage, TaxRow, TaxSortBy } from "@/lib/api/tax";
import type { TaxUrlState } from "@/lib/data/tax";
import { formatDateTimeIST, formatReference } from "@/lib/format";

function SortHeader({
  label,
  field,
  state,
  onPatch,
}: {
  label: string;
  field: TaxSortBy;
  state: TaxUrlState;
  onPatch: (patch: Partial<TaxUrlState>) => void;
}) {
  const active = state.sortBy === field;
  const nextOrder = active && state.sortOrder === "desc" ? "asc" : "desc";
  return (
    <button
      type="button"
      className="inline-flex items-center gap-1 font-semibold uppercase tracking-wide transition-colors hover:text-foreground"
      aria-label={`Sort by ${label}`}
      data-testid={`tax-sort-${field}`}
      onClick={() => onPatch({ sortBy: field, sortOrder: nextOrder, page: 1 })}
    >
      {label}
      {active ? (
        state.sortOrder === "asc" ? <ArrowUp className="h-3 w-3" /> : <ArrowDown className="h-3 w-3" />
      ) : null}
    </button>
  );
}

export function TaxExplorer({
  state,
  page,
  loading = false,
  error = null,
  validationError = null,
  onPatch,
  onRetry,
}: {
  state: TaxUrlState;
  page?: TaxPage;
  loading?: boolean;
  error?: Error | null;
  validationError?: string | null;
  onPatch: (patch: Partial<TaxUrlState>) => void;
  onRetry: () => void;
}) {
  const columns = useMemo<ColumnDef<TaxRow>[]>(
    () => [
      {
        id: "tax_period",
        header: () => <SortHeader label="Period" field="tax_period" state={state} onPatch={onPatch} />,
        cell: ({ row }) => <span className="font-medium">{row.original.tax_period}</span>,
      },
      {
        id: "reference_type",
        header: () => <SortHeader label="Source" field="reference_type" state={state} onPatch={onPatch} />,
        cell: ({ row }) => (
          <span className="text-xs text-foreground">{row.original.reference_type.replaceAll("_", " ")}</span>
        ),
      },
      {
        id: "reference_id",
        header: () => <SortHeader label="Reference" field="reference_id" state={state} onPatch={onPatch} />,
        cell: ({ row }) => (
          <Link
            href={`/tax/${encodeURIComponent(row.original.id)}`}
            className="font-semibold text-primary hover:underline"
            data-testid="tax-detail-link"
          >
            {formatReference(row.original.reference_id)}
          </Link>
        ),
      },
      {
        id: "taxable_amount_paise",
        header: () => <SortHeader label="Taxable value" field="taxable_amount_paise" state={state} onPatch={onPatch} />,
        cell: ({ row }) => <FinancialAmount value={row.original.taxable_amount_paise} />,
      },
      {
        id: "tax_breakup",
        header: "GST breakup",
        cell: ({ row }) => (
          <div className="flex flex-col text-xs text-muted-foreground">
            <span>
              CGST <FinancialAmount value={row.original.cgst_paise} /> · SGST <FinancialAmount value={row.original.sgst_paise} />
            </span>
            <span>IGST <FinancialAmount value={row.original.igst_paise} /></span>
          </div>
        ),
      },
      {
        id: "total_tax_paise",
        header: () => <SortHeader label="Total tax" field="total_tax_paise" state={state} onPatch={onPatch} />,
        cell: ({ row }) => <FinancialAmount value={row.original.total_tax_paise} className="font-semibold" />,
      },
      {
        id: "adjustment",
        header: "Signed adjustment",
        cell: ({ row }) => (
          <div className="flex flex-col">
            <FinancialAmount value={row.original.signed_adjustment_paise} signed />
            <span className="text-[11px] text-muted-foreground">
              Adjusted <FinancialAmount value={row.original.adjusted_tax_paise} compact />
            </span>
          </div>
        ),
      },
      {
        id: "reconciliation_status",
        header: "Reconciliation",
        cell: ({ row }) => <StatusBadge status={row.original.reconciliation_status} />,
      },
      {
        id: "linked_reference",
        header: "Linked source",
        cell: ({ row }) => <span className="text-xs text-muted-foreground">{formatReference(row.original.linked_reference)}</span>,
      },
      {
        id: "created_at",
        header: () => <SortHeader label="Recorded" field="created_at" state={state} onPatch={onPatch} />,
        cell: ({ row }) => <span className="text-xs text-muted-foreground">{formatDateTimeIST(row.original.created_at)}</span>,
      },
    ],
    [onPatch, state],
  );

  return (
    <Card className="min-w-0" data-testid="tax-explorer">
      <CardHeader>
        <CardTitle>Tax explorer</CardTitle>
        <CardDescription className="mt-1">
          Server-side filtering, sorting and pagination from PostgreSQL · {page?.total.toLocaleString("en-IN") ?? 0} records
        </CardDescription>
      </CardHeader>
      <CardContent className="px-0 pb-0">
        {validationError ? (
          <ErrorState title="Invalid tax filters" message={validationError} />
        ) : error ? (
          <ErrorState title="Tax explorer unavailable" message={error.message} onRetry={onRetry} />
        ) : (
          <DataTable
            columns={columns}
            data={page?.items ?? []}
            getRowId={(row) => row.id}
            emptyMessage="No tax records match these filters"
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
