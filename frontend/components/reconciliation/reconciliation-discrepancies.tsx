"use client";

import Link from "next/link";
import { Filter, RotateCcw } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { NativeSelect } from "@/components/ui/native-select";
import { DataTable } from "@/components/shared/data-table";
import { FinancialAmount } from "@/components/shared/financial-amount";
import { StatusBadge } from "@/components/shared/status-badge";
import { EmptyState } from "@/components/shared/empty-state";
import { classificationVariant, EvaluationTime, humanize, ReconciliationDifference } from "@/components/reconciliation/reconciliation-shared";
import {
  RECONCILIATION_CATEGORIES,
  RECONCILIATION_EVIDENCE_STATUSES,
  RECONCILIATION_PAGE_SIZES,
  RECONCILIATION_PRIORITIES,
  RECONCILIATION_SORT_FIELDS,
  RECONCILIATION_STATUSES,
  type ReconciliationUrlState,
} from "@/lib/data/reconciliation";
import type { ReconciliationDiscrepancies } from "@/lib/api/reconciliation";

function AllOption({ label }: { label: string }) {
  return <option value="">{label}</option>;
}

export function DiscrepancyFilters({ state, onStateChange }: { state: ReconciliationUrlState; onStateChange: (patch: Partial<ReconciliationUrlState>) => void }) {
  return (
    <Card data-testid="discrepancy-filters">
      <CardHeader className="pb-3">
        <CardTitle className="flex items-center gap-2">
          <Filter className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
          Discrepancy filters
        </CardTitle>
        <CardDescription>Every filter is persisted in the URL and sent to the authoritative API.</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <label className="space-y-1">
          <span className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Status</span>
          <NativeSelect
            aria-label="Filter by reconciliation status"
            className="w-full"
            value={state.status}
            onChange={(event) => onStateChange({ status: event.target.value, page: 1 })}
          >
            <AllOption label="All statuses" />
            {RECONCILIATION_STATUSES.map((status) => <option key={status} value={status}>{humanize(status)}</option>)}
          </NativeSelect>
        </label>
        <label className="space-y-1">
          <span className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Category</span>
          <NativeSelect
            aria-label="Filter by discrepancy category"
            className="w-full"
            value={state.category}
            onChange={(event) => onStateChange({ category: event.target.value, page: 1 })}
          >
            <AllOption label="All categories" />
            {RECONCILIATION_CATEGORIES.map((category) => <option key={category} value={category}>{humanize(category)}</option>)}
          </NativeSelect>
        </label>
        <label className="space-y-1">
          <span className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Priority</span>
          <NativeSelect
            aria-label="Filter by review priority"
            className="w-full"
            value={state.priority}
            onChange={(event) => onStateChange({ priority: event.target.value, page: 1 })}
          >
            <AllOption label="All priorities" />
            {RECONCILIATION_PRIORITIES.map((priority) => <option key={priority} value={priority}>{humanize(priority)}</option>)}
          </NativeSelect>
        </label>
        <label className="space-y-1">
          <span className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Evidence</span>
          <NativeSelect
            aria-label="Filter by evidence status"
            className="w-full"
            value={state.evidenceStatus}
            onChange={(event) => onStateChange({ evidenceStatus: event.target.value, page: 1 })}
          >
            <AllOption label="All evidence classifications" />
            {RECONCILIATION_EVIDENCE_STATUSES.map((status) => <option key={status} value={status}>{humanize(status)}</option>)}
          </NativeSelect>
        </label>
        <label className="space-y-1">
          <span className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Minimum amount (₹)</span>
          <input
            aria-label="Minimum absolute difference in rupees"
            className="h-9 w-full rounded-lg border border-border bg-card px-3 text-sm outline-none focus:border-primary focus:ring-2 focus:ring-primary/10"
            inputMode="decimal"
            value={state.minAmount}
            placeholder="0"
            onChange={(event) => onStateChange({ minAmount: event.target.value, page: 1 })}
          />
        </label>
        <label className="space-y-1">
          <span className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Maximum amount (₹)</span>
          <input
            aria-label="Maximum absolute difference in rupees"
            className="h-9 w-full rounded-lg border border-border bg-card px-3 text-sm outline-none focus:border-primary focus:ring-2 focus:ring-primary/10"
            inputMode="decimal"
            value={state.maxAmount}
            placeholder="No limit"
            onChange={(event) => onStateChange({ maxAmount: event.target.value, page: 1 })}
          />
        </label>
        <label className="space-y-1">
          <span className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Sort by</span>
          <NativeSelect
            aria-label="Sort discrepancies"
            className="w-full"
            value={state.sortBy}
            onChange={(event) => onStateChange({ sortBy: event.target.value, page: 1 })}
          >
            {RECONCILIATION_SORT_FIELDS.map((field) => <option key={field} value={field}>{humanize(field)}</option>)}
          </NativeSelect>
        </label>
        <label className="space-y-1">
          <span className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Rows per page</span>
          <NativeSelect
            aria-label="Discrepancies per page"
            className="w-full"
            value={state.pageSize}
            onChange={(event) => onStateChange({ pageSize: Number(event.target.value), page: 1 })}
          >
            {RECONCILIATION_PAGE_SIZES.map((size) => <option key={size} value={size}>{size}</option>)}
          </NativeSelect>
        </label>
        <div className="flex items-end gap-2 sm:col-span-2 xl:col-span-4">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => onStateChange({
              status: "",
              category: "",
              priority: "",
              evidenceStatus: "",
              minAmount: "",
              maxAmount: "",
              search: "",
              page: 1,
            })}
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Clear filters
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => onStateChange({ sortOrder: state.sortOrder === "asc" ? "desc" : "asc", page: 1 })}
          >
            Sort {state.sortOrder === "asc" ? "descending" : "ascending"}
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}

export function DiscrepancyTable({
  data,
  state,
  isLoading,
  onStateChange,
  onRefresh,
}: {
  data: ReconciliationDiscrepancies | null | undefined;
  state: ReconciliationUrlState;
  isLoading: boolean;
  onStateChange: (patch: Partial<ReconciliationUrlState>) => void;
  onRefresh: () => void;
}) {
  const items = data?.items ?? [];
  return (
    <Card data-testid="discrepancy-table">
      <CardHeader className="flex flex-row items-start justify-between gap-3">
        <div>
          <CardTitle>Discrepancy explorer</CardTitle>
          <CardDescription>
            {data ? `${data.total.toLocaleString("en-IN")} deterministic findings · sorted by ${humanize(data.sort_by)}` : "Authoritative reconciliation findings."}
          </CardDescription>
        </div>
        <Button variant="secondary" size="sm" onClick={onRefresh} disabled={isLoading}>
          <RotateCcw className="h-3.5 w-3.5" />
          Refresh
        </Button>
      </CardHeader>
      {items.length === 0 && !isLoading ? (
        <div data-testid="reconciliation-empty-state">
          <EmptyState
            title="No discrepancies found"
            description="No records matched the current filters. Adjust the range or clear filters to widen the review set."
          />
        </div>
      ) : (
        <DataTable
          columns={[
            {
              id: "reference",
              header: "Reference",
              cell: ({ row }) => (
                <Link
                  href={`/reconciliation/${encodeURIComponent(row.original.id)}`}
                  className="font-mono text-xs font-medium text-primary hover:underline"
                >
                  {row.original.reconciliation_reference}
                </Link>
              ),
            },
            {
              id: "entity",
              header: "Entity",
              cell: ({ row }) => (
                <div className="max-w-[220px]">
                  <p className="text-xs font-medium">{row.original.entity_reference}</p>
                  <p className="text-[10px] uppercase tracking-wide text-muted-foreground">{humanize(row.original.entity_type)}</p>
                </div>
              ),
            },
            { id: "category", header: "Category", cell: ({ row }) => <Badge variant="neutral">{humanize(row.original.discrepancy_category)}</Badge> },
            { id: "expected", header: "Expected", cell: ({ row }) => <FinancialAmount value={row.original.expected_amount_paise} compact /> },
            { id: "actual", header: "Actual", cell: ({ row }) => <FinancialAmount value={row.original.actual_amount_paise} compact /> },
            {
              id: "difference",
              header: "Difference",
              cell: ({ row }) => <ReconciliationDifference value={row.original.signed_difference_paise} />,
            },
            {
              id: "status",
              header: "Status",
              cell: ({ row }) => <StatusBadge status={row.original.reconciliation_status} />,
            },
            {
              id: "evidence",
              header: "Evidence",
              cell: ({ row }) => <Badge variant={classificationVariant(row.original.evidence_status)}>{humanize(row.original.evidence_status)}</Badge>,
            },
            { id: "priority", header: "Priority", cell: ({ row }) => <StatusBadge status={row.original.review_priority} /> },
            {
              id: "evaluated",
              header: "Evaluated",
              cell: ({ row }) => <EvaluationTime value={row.original.evaluated_at} />,
            },
          ]}
          data={items}
          getRowId={(row) => row.id}
          isLoading={isLoading}
          page={state.page}
          pageSize={state.pageSize}
          total={data?.total}
          onPageChange={(page) => onStateChange({ page })}
        />
      )}
    </Card>
  );
}
