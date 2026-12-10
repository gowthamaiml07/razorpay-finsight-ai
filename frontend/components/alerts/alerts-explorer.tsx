"use client";

import { useMemo, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { ColumnDef } from "@tanstack/react-table";
import { Check, Download, EllipsisVertical, ExternalLink, RefreshCw } from "lucide-react";
import Link from "next/link";
import { toast } from "sonner";
import { AlertNotice, RelatedRecordLink, SeverityDot, humanize } from "@/components/alerts/alerts-primitives";
import { DataTable } from "@/components/shared/data-table";
import { ErrorState } from "@/components/shared/error-state";
import { FilterBar } from "@/components/shared/filter-bar";
import { StatusBadge } from "@/components/shared/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { ApiError } from "@/lib/api/client";
import {
  alertExportUrl,
  type AlertPage,
  type AlertQueryParams,
  type AlertRecord,
} from "@/lib/api/alerts";
import {
  alertApiParams,
  alertAmountBoundsValid,
  alertPageCount,
  ALERT_CATEGORIES,
  ALERT_DETECTION_METHODS,
  ALERT_PAGE_SIZES,
  ALERT_SEVERITIES,
  ALERT_SORT_KEYS,
  ALERT_STATUSES,
  type AlertUrlState,
} from "@/lib/data/alerts";
import {
  alertLifecycleWithInvalidation,
} from "@/lib/api/queries";
import { formatDateTimeIST, formatPaise } from "@/lib/format";

const ACTOR = "demo-reviewer";

type ColumnKey = "title" | "severity" | "status" | "category" | "method" | "amount" | "detected" | "linked";

const COLUMN_OPTIONS: { key: ColumnKey; label: string }[] = [
  { key: "title", label: "Alert" },
  { key: "severity", label: "Severity" },
  { key: "status", label: "Status" },
  { key: "category", label: "Category" },
  { key: "method", label: "Detection" },
  { key: "amount", label: "Observed" },
  { key: "detected", label: "Detected" },
  { key: "linked", label: "Linked record" },
];

type AlertExplorerProps = {
  state: AlertUrlState;
  onStateChange: (patch: Partial<AlertUrlState>) => void;
  data?: AlertPage;
  isLoading: boolean;
  isError: boolean;
  error: unknown;
  onRetry: () => void;
};

export function AlertExplorer({ state, onStateChange, data, isLoading, isError, error, onRetry }: AlertExplorerProps) {
  const queryClient = useQueryClient();
  const [visibleColumns, setVisibleColumns] = useState<ColumnKey[]>(COLUMN_OPTIONS.map((option) => option.key));
  const validAmounts = alertAmountBoundsValid(state);

  const update = (patch: Partial<AlertUrlState>) => onStateChange({ ...patch, page: patch.page ?? 1 });

  const lifecycle = useMutation({
    mutationFn: ({ alertId, action }: { alertId: string; action: "acknowledge" | "resolve" }) =>
      alertLifecycleWithInvalidation(queryClient, alertId, action, { actor: ACTOR, note: `${humanize(action)} from alert explorer` }),
    onSuccess: (_result, variables) => toast.success(`Alert ${variables.action}ed`, { description: "Authoritative alert state refreshed from PostgreSQL." }),
    onError: (mutationError) =>
      toast.error("Alert action failed", { description: mutationError instanceof ApiError ? mutationError.message : "The alert API could not be reached." }),
  });

  const columns = useMemo<ColumnDef<AlertRecord>[]>(() => {
    const all: Record<ColumnKey, ColumnDef<AlertRecord>> = {
      title: {
        id: "title",
        header: "Alert",
        cell: ({ row }) => (
          <div className="min-w-0 max-w-sm">
            <Link href={`/alerts/${encodeURIComponent(row.original.id)}`} className="block truncate text-xs font-semibold text-foreground hover:text-primary hover:underline">
              {row.original.title}
            </Link>
            <span className="block truncate text-[11px] text-muted-foreground">{row.original.description}</span>
          </div>
        ),
      },
      severity: {
        id: "severity",
        header: "Severity",
        cell: ({ row }) => (
          <span className="inline-flex items-center gap-1.5">
            <SeverityDot severity={row.original.severity} />
            <StatusBadge status={row.original.severity} />
          </span>
        ),
      },
      status: {
        id: "status",
        header: "Status",
        cell: ({ row }) => <StatusBadge status={row.original.alert_status} />,
      },
      category: {
        id: "category",
        header: "Category",
        cell: ({ row }) => <span className="text-xs text-muted-foreground">{humanize(row.original.category)}</span>,
      },
      method: {
        id: "method",
        header: "Detection",
        cell: ({ row }) => (
          <span className="inline-flex items-center gap-1.5 text-xs text-muted-foreground">
            <SeverityDot severity={row.original.detection_method} />
            {humanize(row.original.detection_method)}
          </span>
        ),
      },
      amount: {
        id: "amount",
        header: "Observed",
        cell: ({ row }) => (
          <span className="financial-number text-xs text-foreground">
            {row.original.observed_value_paise === null || row.original.observed_value_paise === undefined
              ? "—"
              : formatPaise(row.original.observed_value_paise, { compact: true })}
          </span>
        ),
      },
      detected: {
        id: "detected",
        header: "Detected",
        cell: ({ row }) => <span className="text-xs text-muted-foreground">{formatDateTimeIST(row.original.created_at)}</span>,
      },
      linked: {
        id: "linked",
        header: "Linked record",
        cell: ({ row }) => <RelatedRecordLink entityType={row.original.entity_type} entityId={row.original.entity_id} />,
      },
    };
    const actionColumn: ColumnDef<AlertRecord> = {
      id: "actions",
      header: "Actions",
      cell: ({ row }) => (
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" size="icon-sm" aria-label={`Actions for ${row.original.title}`}>
              <EllipsisVertical className="h-4 w-4" />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem asChild>
              <Link href={`/alerts/${encodeURIComponent(row.original.id)}`}>
                <ExternalLink className="h-4 w-4" />
                Open detail
              </Link>
            </DropdownMenuItem>
            <DropdownMenuItem
              disabled={row.original.alert_status !== "open"}
              onClick={() => lifecycle.mutate({ alertId: row.original.id, action: "acknowledge" })}
            >
              Acknowledge
            </DropdownMenuItem>
            <DropdownMenuItem
              disabled={row.original.alert_status === "resolved" || row.original.alert_status === "dismissed"}
              onClick={() => lifecycle.mutate({ alertId: row.original.id, action: "resolve" })}
            >
              Resolve
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      ),
    };
    return [...COLUMN_OPTIONS.filter((option) => visibleColumns.includes(option.key)).map((option) => all[option.key]), actionColumn];
  }, [lifecycle, visibleColumns]);

  const exportParams: AlertQueryParams = alertApiParams(state);
  const pageCount = alertPageCount(data?.total, state.pageSize);

  return (
    <Card className="overflow-hidden">
      <FilterBar placeholder="Search alerts" value={state.search} onChange={(search) => update({ search })} inputTestId="alert-search">
        <NativeSelect aria-label="Filter by category" value={state.category} onChange={(event) => update({ category: event.target.value })}>
          <option value="all">All categories</option>
          {ALERT_CATEGORIES.map((category) => <option key={category} value={category}>{humanize(category)}</option>)}
        </NativeSelect>
        <NativeSelect aria-label="Filter by severity" value={state.severity} onChange={(event) => update({ severity: event.target.value })}>
          <option value="all">All severities</option>
          {ALERT_SEVERITIES.map((severity) => <option key={severity} value={severity}>{humanize(severity)}</option>)}
        </NativeSelect>
        <NativeSelect aria-label="Filter by status" value={state.status} onChange={(event) => update({ status: event.target.value })}>
          <option value="all">All statuses</option>
          {ALERT_STATUSES.map((status) => <option key={status} value={status}>{humanize(status)}</option>)}
        </NativeSelect>
        <NativeSelect aria-label="Filter by detection method" value={state.detectionMethod} onChange={(event) => update({ detectionMethod: event.target.value })}>
          <option value="all">All methods</option>
          {ALERT_DETECTION_METHODS.map((method) => <option key={method} value={method}>{humanize(method)}</option>)}
        </NativeSelect>
        <Input
          aria-label="Minimum observed amount in paise"
          type="number"
          min={0}
          placeholder="Min paise"
          value={state.minAmount}
          onChange={(event) => update({ minAmount: event.target.value })}
          className="w-28"
        />
        <Input
          aria-label="Maximum observed amount in paise"
          type="number"
          min={0}
          placeholder="Max paise"
          value={state.maxAmount}
          onChange={(event) => update({ maxAmount: event.target.value })}
          className="w-28"
        />
        <NativeSelect aria-label="Sort alerts by" value={state.sortBy} onChange={(event) => update({ sortBy: event.target.value as AlertUrlState["sortBy"] })}>
          {ALERT_SORT_KEYS.map((key) => <option key={key} value={key}>{humanize(key)}</option>)}
        </NativeSelect>
        <NativeSelect aria-label="Sort order" value={state.sortOrder} onChange={(event) => update({ sortOrder: event.target.value as "asc" | "desc" })}>
          <option value="desc">Descending</option>
          <option value="asc">Ascending</option>
        </NativeSelect>
        <NativeSelect aria-label="Alert page size" value={state.pageSize} onChange={(event) => update({ pageSize: Number(event.target.value) })}>
          {ALERT_PAGE_SIZES.map((size) => <option key={size} value={size}>{size} / page</option>)}
        </NativeSelect>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="secondary" size="sm">Columns</Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuLabel>Visible columns</DropdownMenuLabel>
            <DropdownMenuSeparator />
            {COLUMN_OPTIONS.map((option) => {
              const active = visibleColumns.includes(option.key);
              return (
                <DropdownMenuItem
                  key={option.key}
                  onSelect={(event) => {
                    event.preventDefault();
                    setVisibleColumns((current) =>
                      active ? current.filter((key) => key !== option.key) : [...current, option.key],
                    );
                  }}
                >
                  <Check className={`h-4 w-4 ${active ? "text-primary" : "text-transparent"}`} />
                  {option.label}
                </DropdownMenuItem>
              );
            })}
          </DropdownMenuContent>
        </DropdownMenu>
        <a
          href={alertExportUrl(exportParams)}
          className="inline-flex h-8 items-center gap-2 rounded-control border border-border bg-card px-3 text-xs font-medium text-foreground transition-colors hover:bg-muted"
          data-testid="alert-export-link"
        >
          <Download className="h-3.5 w-3.5" />
          Export CSV
        </a>
        <Button variant="ghost" size="icon-sm" aria-label="Refresh alerts" onClick={onRetry} disabled={isLoading}>
          <RefreshCw className={`h-3.5 w-3.5 ${isLoading ? "animate-spin" : ""}`} />
        </Button>
      </FilterBar>

      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border px-4 py-2 text-[11px] text-muted-foreground">
        <Badge variant="neutral">{data?.total ?? 0} matching alerts</Badge>
        <span>Page {state.page} of {pageCount} · server-side filtering</span>
      </div>
      {!validAmounts ? (
        <div className="px-4 pt-3">
          <AlertNotice className="border-destructive/20 bg-destructive/5 text-destructive">
            Minimum amount must not exceed maximum amount. The explorer is paused until the range is corrected.
          </AlertNotice>
        </div>
      ) : null}
      {isError ? (
        <div className="p-4">
          <ErrorState
            title="Alerts unavailable"
            message={error instanceof ApiError ? error.message : "The alert API could not be reached."}
            onRetry={onRetry}
          />
        </div>
      ) : (
        <DataTable
          columns={columns}
          data={data?.items ?? []}
          getRowId={(row) => row.id}
          isLoading={isLoading}
          page={state.page}
          pageSize={state.pageSize}
          total={data?.total}
          onPageChange={(page) => update({ page })}
          emptyMessage="No alerts match these filters"
        />
      )}
    </Card>
  );
}
