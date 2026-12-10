"use client";

import type { ReactNode } from "react";
import { RotateCcw } from "lucide-react";
import { FilterBar } from "@/components/shared/filter-bar";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import {
  REFUND_DATE_BASIS,
  REFUND_DEDUCTION_STATUSES,
  REFUND_PAYMENT_METHODS,
  REFUND_RANGES,
  REFUND_RATE_BASIS,
  REFUND_STATUSES,
  REFUND_TYPES,
} from "@/lib/api/refunds";
import { isRefundStateFiltered, type RefundState } from "@/lib/data/refunds";

type Patch = Partial<RefundState>;

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="flex flex-col gap-1">
      <span className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">{label}</span>
      {children}
    </label>
  );
}

export function RefundFilterBar({ state, onPatch, onReset }: { state: RefundState; onPatch: (patch: Patch) => void; onReset: () => void }) {
  const pagePatch = (patch: Patch): Patch => ({ ...patch, page: 1 });
  return (
    <div data-testid="refund-filter-bar">
      <FilterBar
        placeholder="Search refund, payment, order or reference"
        value={state.search}
        inputTestId="refund-search"
        onChange={(search) => onPatch(pagePatch({ search }))}
      >
        <Field label="Range">
          <NativeSelect
            aria-label="Refund range"
            data-testid="refund-range"
            value={state.range}
            onChange={(event) => onPatch(pagePatch({ range: event.target.value as RefundState["range"] }))}
          >
            {REFUND_RANGES.map((value) => (
              <option key={value} value={value}>
                {value.replace(/_/g, " ")}
              </option>
            ))}
          </NativeSelect>
        </Field>
        {state.range === "custom" ? (
          <>
            <Field label="Start">
              <Input
                type="date"
                aria-label="Refund custom start date"
                data-testid="refund-start-date"
                value={state.startDate}
                onChange={(event) => onPatch(pagePatch({ startDate: event.target.value }))}
              />
            </Field>
            <Field label="End">
              <Input
                type="date"
                aria-label="Refund custom end date"
                data-testid="refund-end-date"
                value={state.endDate}
                onChange={(event) => onPatch(pagePatch({ endDate: event.target.value }))}
              />
            </Field>
          </>
        ) : null}
        <Field label="Date basis">
          <NativeSelect
            aria-label="Refund date basis"
            data-testid="refund-date-basis"
            value={state.dateBasis}
            onChange={(event) => onPatch(pagePatch({ dateBasis: event.target.value as RefundState["dateBasis"] }))}
          >
            {REFUND_DATE_BASIS.map((value) => (
              <option key={value} value={value}>
                {value.replace(/_/g, " ")}
              </option>
            ))}
          </NativeSelect>
        </Field>
        <Field label="Rate basis">
          <NativeSelect
            aria-label="Refund rate basis"
            data-testid="refund-rate-basis"
            value={state.rateBasis}
            onChange={(event) => onPatch(pagePatch({ rateBasis: event.target.value as RefundState["rateBasis"] }))}
          >
            {REFUND_RATE_BASIS.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </NativeSelect>
        </Field>
        <Field label="Status">
          <NativeSelect
            aria-label="Refund status"
            data-testid="refund-status"
            value={state.status}
            onChange={(event) => onPatch(pagePatch({ status: event.target.value as RefundState["status"] }))}
          >
            <option value="all">all</option>
            {REFUND_STATUSES.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </NativeSelect>
        </Field>
        <Field label="Type">
          <NativeSelect
            aria-label="Refund type"
            data-testid="refund-type"
            value={state.refundType}
            onChange={(event) => onPatch(pagePatch({ refundType: event.target.value as RefundState["refundType"] }))}
          >
            <option value="all">all</option>
            {REFUND_TYPES.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </NativeSelect>
        </Field>
        <Field label="Payment method">
          <NativeSelect
            aria-label="Refund payment method"
            data-testid="refund-payment-method"
            value={state.paymentMethod}
            onChange={(event) => onPatch(pagePatch({ paymentMethod: event.target.value }))}
          >
            <option value="all">all</option>
            {REFUND_PAYMENT_METHODS.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </NativeSelect>
        </Field>
        <Field label="Deduction">
          <NativeSelect
            aria-label="Refund deduction status"
            data-testid="refund-deduction-status"
            value={state.deductionStatus}
            onChange={(event) => onPatch(pagePatch({ deductionStatus: event.target.value as RefundState["deductionStatus"] }))}
          >
            <option value="all">all</option>
            {REFUND_DEDUCTION_STATUSES.map((value) => (
              <option key={value} value={value}>
                {value.replace(/_/g, " ")}
              </option>
            ))}
          </NativeSelect>
        </Field>
        <Field label="Reason">
          <Input
            aria-label="Refund reason"
            data-testid="refund-reason-filter"
            value={state.reason}
            placeholder="exact reason"
            onChange={(event) => onPatch(pagePatch({ reason: event.target.value }))}
          />
        </Field>
        <Field label="Payment ID">
          <Input
            aria-label="Refund payment ID"
            data-testid="refund-payment-filter"
            value={state.paymentId}
            placeholder="pay_..."
            onChange={(event) => onPatch(pagePatch({ paymentId: event.target.value }))}
          />
        </Field>
        <Field label="Settlement reference">
          <Input
            aria-label="Refund settlement reference"
            data-testid="refund-settlement-filter"
            value={state.settlementReference}
            placeholder="set_..."
            onChange={(event) => onPatch(pagePatch({ settlementReference: event.target.value }))}
          />
        </Field>
        <Field label="Invoice reference">
          <Input
            aria-label="Refund invoice reference"
            data-testid="refund-invoice-filter"
            value={state.invoiceReference}
            placeholder="INV-..."
            onChange={(event) => onPatch(pagePatch({ invoiceReference: event.target.value }))}
          />
        </Field>
        <Field label="Min (paise)">
          <Input
            type="number"
            min={0}
            inputMode="numeric"
            aria-label="Minimum refund amount in paise"
            data-testid="refund-min-amount"
            value={state.minAmountPaise ?? ""}
            onChange={(event) => onPatch(pagePatch({ minAmountPaise: event.target.value ? Number(event.target.value) : null }))}
          />
        </Field>
        <Field label="Max (paise)">
          <Input
            type="number"
            min={0}
            inputMode="numeric"
            aria-label="Maximum refund amount in paise"
            data-testid="refund-max-amount"
            value={state.maxAmountPaise ?? ""}
            onChange={(event) => onPatch(pagePatch({ maxAmountPaise: event.target.value ? Number(event.target.value) : null }))}
          />
        </Field>
        <Field label="Rows">
          <NativeSelect
            aria-label="Refund page size"
            data-testid="refund-page-size"
            value={state.pageSize}
            onChange={(event) => onPatch({ pageSize: Number(event.target.value) as RefundState["pageSize"], page: 1 })}
          >
            {[10, 25, 50, 100].map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </NativeSelect>
        </Field>
        <Button
          variant="ghost"
          size="sm"
          data-testid="refund-reset-filters"
          onClick={onReset}
          disabled={!isRefundStateFiltered(state)}
        >
          <RotateCcw className="h-3.5 w-3.5" />
          Reset
        </Button>
      </FilterBar>
    </div>
  );
}
