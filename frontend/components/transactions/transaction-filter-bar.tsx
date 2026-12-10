"use client";

import { Download, LoaderCircle, X } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { FilterBar } from "@/components/shared/filter-bar";
import {
  TRANSACTION_DISCREPANCY_OPTIONS,
  TRANSACTION_PAYMENT_METHOD_OPTIONS,
  TRANSACTION_REFUND_STATUS_OPTIONS,
  TRANSACTION_SETTLEMENT_STATUS_OPTIONS,
  TRANSACTION_STATUS_OPTIONS,
  transactionActiveFilters,
  transactionClearState,
  type TransactionUrlState,
} from "@/lib/data/transactions";

type TransactionFilterBarProps = {
  state: TransactionUrlState;
  busy?: boolean;
  validationError?: string | null;
  onChange: (patch: Partial<TransactionUrlState>) => void;
  onApply: () => void;
  onClear: () => void;
};

export function TransactionFilterBar({
  state,
  busy = false,
  validationError = null,
  onChange,
  onApply,
  onClear,
}: TransactionFilterBarProps) {
  const clearFilter = (key: string) => {
    const defaults: Partial<TransactionUrlState> = {
      search: "",
      paymentId: "",
      orderId: "",
      customerReference: "",
      invoiceReference: "",
      settlementReference: "",
      paymentMethod: "all",
      status: "all",
      refundStatus: "all",
      settlementStatus: "all",
      minAmount: "",
      maxAmount: "",
      failureCategory: "",
      discrepancy: "all",
    };
    if (key in defaults) onChange({ ...defaults, page: 1 } as Partial<TransactionUrlState>);
  };

  const activeFilters = transactionActiveFilters(state);

  return (
    <div className="min-w-0" data-testid="transaction-filters">
      <FilterBar
        placeholder="Search payment, order or customer"
        value={state.search}
        onChange={(value) => onChange({ search: value.slice(0, 120), page: 1 })}
      >
        <NativeSelect
          aria-label="Filter by transaction status"
          value={state.status}
          onChange={(event) => onChange({ status: event.target.value, page: 1 })}
        >
          {TRANSACTION_STATUS_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </NativeSelect>
        <NativeSelect
          aria-label="Filter by payment method"
          value={state.paymentMethod}
          onChange={(event) => onChange({ paymentMethod: event.target.value, page: 1 })}
        >
          {TRANSACTION_PAYMENT_METHOD_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </NativeSelect>
        <NativeSelect
          aria-label="Filter by refund status"
          value={state.refundStatus}
          onChange={(event) => onChange({ refundStatus: event.target.value, page: 1 })}
        >
          {TRANSACTION_REFUND_STATUS_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </NativeSelect>
        <NativeSelect
          aria-label="Filter by settlement status"
          value={state.settlementStatus}
          onChange={(event) => onChange({ settlementStatus: event.target.value, page: 1 })}
        >
          {TRANSACTION_SETTLEMENT_STATUS_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </NativeSelect>
        <Button type="button" size="sm" onClick={onApply} disabled={busy}>
          Apply
        </Button>
        <Button type="button" size="sm" variant="ghost" onClick={onClear} disabled={busy}>
          Clear
        </Button>
      </FilterBar>

      <details className="border-b border-border px-4 py-2.5">
        <summary className="cursor-pointer text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
          Advanced filters
        </summary>
        <div className="mt-3 grid min-w-0 grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          <Input
            aria-label="Filter by payment ID"
            placeholder="Payment ID"
            value={state.paymentId}
            onChange={(event) => onChange({ paymentId: event.target.value.slice(0, 160), page: 1 })}
          />
          <Input
            aria-label="Filter by order ID"
            placeholder="Order ID"
            value={state.orderId}
            onChange={(event) => onChange({ orderId: event.target.value.slice(0, 160), page: 1 })}
          />
          <Input
            aria-label="Filter by customer reference"
            placeholder="Customer reference"
            value={state.customerReference}
            onChange={(event) => onChange({ customerReference: event.target.value.slice(0, 160), page: 1 })}
          />
          <Input
            aria-label="Filter by invoice reference"
            placeholder="Invoice reference"
            value={state.invoiceReference}
            onChange={(event) => onChange({ invoiceReference: event.target.value.slice(0, 160), page: 1 })}
          />
          <Input
            aria-label="Filter by settlement reference"
            placeholder="Settlement reference"
            value={state.settlementReference}
            onChange={(event) => onChange({ settlementReference: event.target.value.slice(0, 160), page: 1 })}
          />
          <Input
            aria-label="Filter by failure category"
            placeholder="Failure category"
            value={state.failureCategory}
            onChange={(event) => onChange({ failureCategory: event.target.value.slice(0, 80), page: 1 })}
          />
          <div className="flex items-center gap-1.5">
            <Input
              type="text"
              inputMode="decimal"
              aria-label="Minimum transaction amount in rupees"
              placeholder="Min ₹"
              value={state.minAmount}
              onChange={(event) => onChange({ minAmount: event.target.value, page: 1 })}
              className="w-24"
            />
            <span className="text-[11px] text-muted-foreground">to</span>
            <Input
              type="text"
              inputMode="decimal"
              aria-label="Maximum transaction amount in rupees"
              placeholder="Max ₹"
              value={state.maxAmount}
              onChange={(event) => onChange({ maxAmount: event.target.value, page: 1 })}
              className="w-24"
            />
          </div>
          <NativeSelect
            aria-label="Filter by discrepancy association"
            value={state.discrepancy}
            onChange={(event) => onChange({ discrepancy: event.target.value as TransactionUrlState["discrepancy"], page: 1 })}
          >
            {TRANSACTION_DISCREPANCY_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </NativeSelect>
        </div>
      </details>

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

type TransactionExportButtonProps = {
  onClick: () => void;
  loading?: boolean;
  disabled?: boolean;
  error?: string | null;
};

export function TransactionExportButton({
  onClick,
  loading = false,
  disabled = false,
  error = null,
}: TransactionExportButtonProps) {
  return (
    <span className="inline-flex min-w-0 flex-col items-end gap-1">
      <Button type="button" size="sm" variant="secondary" onClick={onClick} disabled={disabled || loading}>
        {loading ? <LoaderCircle className="h-3.5 w-3.5 animate-spin" /> : <Download className="h-3.5 w-3.5" />}
        Export CSV
      </Button>
      {error ? (
        <span role="alert" className="max-w-[220px] text-right text-[10px] font-medium text-destructive">
          {error}
        </span>
      ) : null}
    </span>
  );
}

export function transactionFilterDefaults(): Partial<TransactionUrlState> {
  const defaults = transactionClearState();
  return {
    search: defaults.search,
    paymentId: defaults.paymentId,
    orderId: defaults.orderId,
    customerReference: defaults.customerReference,
    invoiceReference: defaults.invoiceReference,
    settlementReference: defaults.settlementReference,
    paymentMethod: defaults.paymentMethod,
    status: defaults.status,
    refundStatus: defaults.refundStatus,
    settlementStatus: defaults.settlementStatus,
    minAmount: defaults.minAmount,
    maxAmount: defaults.maxAmount,
    failureCategory: defaults.failureCategory,
    discrepancy: defaults.discrepancy,
  };
}
