"use client";

import { Download, LoaderCircle, X } from "lucide-react";
import { FilterBar } from "@/components/shared/filter-bar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import type {
  SettlementDiscrepancyValue,
  SettlementReconciliationValue,
  SettlementScheduledValue,
  SettlementStatusValue,
} from "@/lib/api/client";
import {
  SETTLEMENT_DISCREPANCY_OPTIONS,
  SETTLEMENT_RECONCILIATION_OPTIONS,
  SETTLEMENT_SCHEDULED_OPTIONS,
  SETTLEMENT_STATUS_OPTIONS,
  settlementActiveFilters,
  type SettlementUrlState,
} from "@/lib/data/settlements";

type SettlementFilterBarProps = {
  state: SettlementUrlState;
  busy?: boolean;
  validationError?: string | null;
  onChange: (patch: Partial<SettlementUrlState>) => void;
  onApply: () => void;
  onClear: () => void;
};

export function SettlementFilterBar({
  state,
  busy = false,
  validationError = null,
  onChange,
  onApply,
  onClear,
}: SettlementFilterBarProps) {
  const clearFilter = (key: string) => {
    if (key === "status") onChange({ status: "all", page: 1 });
    else if (key === "reconciliation") onChange({ reconciliation: "all", page: 1 });
    else if (key === "discrepancy") onChange({ discrepancy: "all", page: 1 });
    else if (key === "scheduled") onChange({ scheduled: "all", page: 1 });
    else if (key === "search") onChange({ search: "", page: 1 });
    else if (key === "minAmount") onChange({ minAmount: "", page: 1 });
    else if (key === "maxAmount") onChange({ maxAmount: "", page: 1 });
  };

  const activeFilters = settlementActiveFilters(state);

  return (
    <div className="min-w-0">
      <FilterBar
        placeholder="Search settlement ID, reference or UTR"
        value={state.search}
        onChange={(value) => onChange({ search: value.slice(0, 120), page: 1 })}
      >
        <NativeSelect
          aria-label="Filter by settlement status"
          value={state.status}
          onChange={(event) => onChange({ status: event.target.value as SettlementStatusValue, page: 1 })}
        >
          {SETTLEMENT_STATUS_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </NativeSelect>
        <NativeSelect
          aria-label="Filter by reconciliation status"
          value={state.reconciliation}
          onChange={(event) => onChange({ reconciliation: event.target.value as SettlementReconciliationValue, page: 1 })}
        >
          {SETTLEMENT_RECONCILIATION_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </NativeSelect>
        <NativeSelect
          aria-label="Filter by discrepancy"
          value={state.discrepancy}
          onChange={(event) => onChange({ discrepancy: event.target.value as SettlementDiscrepancyValue, page: 1 })}
        >
          {SETTLEMENT_DISCREPANCY_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </NativeSelect>
        <NativeSelect
          aria-label="Filter by scheduled status"
          value={state.scheduled}
          onChange={(event) => onChange({ scheduled: event.target.value as SettlementScheduledValue, page: 1 })}
        >
          {SETTLEMENT_SCHEDULED_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </NativeSelect>
        <div className="flex items-center gap-1.5">
          <Input
            type="text"
            inputMode="decimal"
            aria-label="Minimum payout amount in rupees"
            placeholder="Min ₹"
            value={state.minAmount}
            onChange={(event) => onChange({ minAmount: event.target.value, page: 1 })}
            className="h-9 w-24"
          />
          <span className="text-[11px] text-muted-foreground">to</span>
          <Input
            type="text"
            inputMode="decimal"
            aria-label="Maximum payout amount in rupees"
            placeholder="Max ₹"
            value={state.maxAmount}
            onChange={(event) => onChange({ maxAmount: event.target.value, page: 1 })}
            className="h-9 w-24"
          />
        </div>
        <Button type="button" size="sm" onClick={onApply} disabled={busy}>
          Apply
        </Button>
        <Button type="button" size="sm" variant="ghost" onClick={onClear} disabled={busy}>
          Clear
        </Button>
      </FilterBar>

      {validationError ? (
        <p role="alert" className="border-b border-border px-4 py-2 text-[11px] font-medium text-destructive">
          {validationError}
        </p>
      ) : null}

      {activeFilters.length > 0 ? (
        <div className="flex flex-wrap items-center gap-1.5 border-b border-border px-4 py-2.5">
          <span className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Active</span>
          {activeFilters.map((filter) => (
            <Badge key={filter.key} variant="primary" className="max-w-[220px]">
              <span className="truncate">{filter.label}</span>
              <button
                type="button"
                aria-label={`Clear ${filter.label} filter`}
                onClick={() => clearFilter(filter.key)}
                className="rounded-sm text-primary/70 transition-colors hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/30"
              >
                <X className="h-3 w-3" />
              </button>
            </Badge>
          ))}
        </div>
      ) : null}
    </div>
  );
}

type SettlementExportButtonProps = {
  onClick: () => void;
  label?: string;
  loading?: boolean;
  disabled?: boolean;
  error?: string | null;
};

export function SettlementExportButton({
  onClick,
  label = "Export CSV",
  loading = false,
  disabled = false,
  error = null,
}: SettlementExportButtonProps) {
  return (
    <span className="inline-flex min-w-0 flex-col items-end gap-1">
      <Button type="button" size="sm" variant="secondary" onClick={onClick} disabled={disabled || loading}>
        {loading ? <LoaderCircle className="h-3.5 w-3.5 animate-spin" /> : <Download className="h-3.5 w-3.5" />}
        {label}
      </Button>
      {error ? (
        <span role="alert" className="max-w-[220px] text-right text-[10px] font-medium text-destructive">
          {error}
        </span>
      ) : null}
    </span>
  );
}
