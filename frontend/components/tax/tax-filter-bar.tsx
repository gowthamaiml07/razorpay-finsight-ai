"use client";

import type { ReactNode } from "react";
import { RotateCcw } from "lucide-react";
import { FilterBar } from "@/components/shared/filter-bar";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import {
  TAX_COMPLIANCE_RECONCILIATION_STATUSES,
  TAX_DATA_QUALITY_STATUSES,
  TAX_DATE_BASIS,
  TAX_GRANULARITIES,
  TAX_QUARTERS,
  TAX_RANGES,
  TAX_REFERENCE_TYPES,
  TAX_REVIEW_STATUSES,
  TAX_SYNTHETIC_NOTICE,
  type TaxFinancialYears,
} from "@/lib/api/tax";
import {
  DEFAULT_TAX_STATE,
  isTaxStateFiltered,
  TAX_PAGE_SIZES,
  type TaxUrlState,
} from "@/lib/data/tax";

type Patch = Partial<TaxUrlState>;

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="flex flex-col gap-1">
      <span className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">{label}</span>
      {children}
    </label>
  );
}

export function TaxFilterBar({
  state,
  onPatch,
  onReset,
  financialYears,
}: {
  state: TaxUrlState;
  onPatch: (patch: Patch) => void;
  onReset: () => void;
  financialYears?: TaxFinancialYears;
}) {
  const pagePatch = (patch: Patch): Patch => ({ ...patch, page: 1 });
  const fiscalMode = Boolean(state.financialYear || state.quarter);
  return (
    <div data-testid="tax-filter-bar">
      <FilterBar
        placeholder="Search period, source or reference"
        value={state.search}
        inputTestId="tax-search"
        onChange={(search) => onPatch(pagePatch({ search }))}
      >
        <Field label="Financial year">
          <NativeSelect
            aria-label="Financial year"
            data-testid="tax-fy-select"
            value={state.financialYear}
            disabled={fiscalMode && !state.financialYear}
            onChange={(event) => onPatch(pagePatch({
              financialYear: event.target.value,
              quarter: "",
              period: "",
              range: DEFAULT_TAX_STATE.range,
              startDate: "",
              endDate: "",
            }))}
          >
            <option value="">All financial years</option>
            {(financialYears?.items ?? []).map((item) => (
              <option key={item.key} value={item.key}>
                {item.label}
              </option>
            ))}
          </NativeSelect>
        </Field>
        <Field label="Quarter">
          <NativeSelect
            aria-label="Financial year quarter"
            data-testid="tax-quarter-select"
            value={state.quarter}
            disabled={!state.financialYear}
            onChange={(event) => onPatch(pagePatch({ quarter: event.target.value as TaxUrlState["quarter"] }))}
          >
            <option value="">All quarters</option>
            {TAX_QUARTERS.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </NativeSelect>
        </Field>
        <Field label="Tax period">
          <Input
            aria-label="Tax period YYYY-MM"
            data-testid="tax-period"
            value={state.period}
            maxLength={7}
            placeholder="YYYY-MM"
            disabled={fiscalMode}
            onChange={(event) => onPatch(pagePatch({ period: event.target.value.trim() }))}
          />
        </Field>
        <Field label="Range">
          <NativeSelect
            aria-label="Tax range"
            data-testid="tax-range"
            value={state.range}
            disabled={fiscalMode}
            onChange={(event) => onPatch(pagePatch({ range: event.target.value as TaxUrlState["range"] }))}
          >
            {TAX_RANGES.map((value) => (
              <option key={value} value={value}>
                {value.replace(/_/g, " ")}
              </option>
            ))}
          </NativeSelect>
        </Field>
        {state.range === "custom" && !fiscalMode ? (
          <>
            <Field label="Start">
              <Input
                type="date"
                aria-label="Tax custom start date"
                data-testid="tax-start-date"
                value={state.startDate}
                onChange={(event) => onPatch(pagePatch({ startDate: event.target.value }))}
              />
            </Field>
            <Field label="End">
              <Input
                type="date"
                aria-label="Tax custom end date"
                data-testid="tax-end-date"
                value={state.endDate}
                onChange={(event) => onPatch(pagePatch({ endDate: event.target.value }))}
              />
            </Field>
          </>
        ) : null}
        <Field label="Date basis">
          <NativeSelect
            aria-label="Tax date basis"
            data-testid="tax-date-basis"
            value={state.dateBasis}
            onChange={(event) => onPatch(pagePatch({ dateBasis: event.target.value as TaxUrlState["dateBasis"] }))}
          >
            {TAX_DATE_BASIS.map((value) => (
              <option key={value} value={value}>
                {value.replace(/_/g, " ")}
              </option>
            ))}
          </NativeSelect>
        </Field>
        <Field label="Granularity">
          <NativeSelect
            aria-label="Tax trend granularity"
            data-testid="tax-granularity"
            value={state.granularity}
            onChange={(event) => onPatch(pagePatch({ granularity: event.target.value as TaxUrlState["granularity"] }))}
          >
            {TAX_GRANULARITIES.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </NativeSelect>
        </Field>
        <Field label="Source">
          <NativeSelect
            aria-label="Tax reference type"
            data-testid="tax-reference-type"
            value={state.referenceType}
            onChange={(event) => onPatch(pagePatch({ referenceType: event.target.value as TaxUrlState["referenceType"] }))}
          >
            <option value="all">all</option>
            {TAX_REFERENCE_TYPES.map((value) => (
              <option key={value} value={value}>
                {value.replace(/_/g, " ")}
              </option>
            ))}
          </NativeSelect>
        </Field>
        <Field label="Reference ID">
          <Input
            aria-label="Tax reference ID"
            data-testid="tax-reference-id"
            value={state.referenceId}
            placeholder="pay_... or INV-..."
            onChange={(event) => onPatch(pagePatch({ referenceId: event.target.value }))}
          />
        </Field>
        <Field label="Payment method">
          <Input
            aria-label="Tax payment method"
            data-testid="tax-payment-method"
            value={state.paymentMethod}
            placeholder="upi / card"
            onChange={(event) => onPatch(pagePatch({ paymentMethod: event.target.value }))}
          />
        </Field>
        <Field label="Invoice status">
          <Input
            aria-label="Tax invoice status"
            data-testid="tax-invoice-status"
            value={state.invoiceStatus}
            placeholder="paid / draft"
            onChange={(event) => onPatch(pagePatch({ invoiceStatus: event.target.value }))}
          />
        </Field>
        <Field label="Settlement ID">
          <Input
            aria-label="Tax settlement ID"
            data-testid="tax-settlement-id"
            value={state.settlementId}
            placeholder="set_..."
            onChange={(event) => onPatch(pagePatch({ settlementId: event.target.value }))}
          />
        </Field>
        <Field label="Refund ID">
          <Input
            aria-label="Tax refund ID"
            data-testid="tax-refund-id"
            value={state.refundId}
            placeholder="rfnd_..."
            onChange={(event) => onPatch(pagePatch({ refundId: event.target.value }))}
          />
        </Field>
        <Field label="Reconciliation">
          <NativeSelect
            aria-label="Tax reconciliation status"
            data-testid="tax-reconciliation-status-filter"
            value={state.reconciliationStatus}
            onChange={(event) => onPatch(pagePatch({
              reconciliationStatus: event.target.value as TaxUrlState["reconciliationStatus"],
            }))}
          >
            <option value="">all statuses</option>
            {TAX_COMPLIANCE_RECONCILIATION_STATUSES.map((value) => (
              <option key={value} value={value}>
                {value.replaceAll("_", " ")}
              </option>
            ))}
          </NativeSelect>
        </Field>
        <Field label="Data quality">
          <NativeSelect
            aria-label="Tax data quality status"
            data-testid="tax-data-quality-status-filter"
            value={state.dataQualityStatus}
            onChange={(event) => onPatch(pagePatch({
              dataQualityStatus: event.target.value as TaxUrlState["dataQualityStatus"],
            }))}
          >
            <option value="">all statuses</option>
            {TAX_DATA_QUALITY_STATUSES.map((value) => (
              <option key={value} value={value}>
                {value.replaceAll("_", " ")}
              </option>
            ))}
          </NativeSelect>
        </Field>
        <Field label="Review status">
          <NativeSelect
            aria-label="Tax review status"
            data-testid="tax-review-status-filter"
            value={state.reviewStatus}
            onChange={(event) => onPatch(pagePatch({ reviewStatus: event.target.value as TaxUrlState["reviewStatus"] }))}
          >
            <option value="">all statuses</option>
            {TAX_REVIEW_STATUSES.map((value) => (
              <option key={value} value={value}>
                {value.replaceAll("_", " ")}
              </option>
            ))}
          </NativeSelect>
        </Field>
        <Field label="Min (paise)">
          <Input
            type="number"
            min={0}
            inputMode="numeric"
            aria-label="Minimum tax amount in paise"
            data-testid="tax-min-amount"
            value={state.minAmountPaise ?? ""}
            onChange={(event) => onPatch(pagePatch({ minAmountPaise: event.target.value ? Number(event.target.value) : null }))}
          />
        </Field>
        <Field label="Max (paise)">
          <Input
            type="number"
            min={0}
            inputMode="numeric"
            aria-label="Maximum tax amount in paise"
            data-testid="tax-max-amount"
            value={state.maxAmountPaise ?? ""}
            onChange={(event) => onPatch(pagePatch({ maxAmountPaise: event.target.value ? Number(event.target.value) : null }))}
          />
        </Field>
        <Field label="Rows">
          <NativeSelect
            aria-label="Tax page size"
            data-testid="tax-page-size"
            value={state.pageSize}
            onChange={(event) => onPatch({ pageSize: Number(event.target.value) as TaxUrlState["pageSize"], page: 1 })}
          >
            {TAX_PAGE_SIZES.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </NativeSelect>
        </Field>
        <Button
          variant="ghost"
          size="sm"
          data-testid="tax-reset-filters"
          onClick={onReset}
          disabled={!isTaxStateFiltered(state)}
        >
          <RotateCcw className="h-3.5 w-3.5" />
          Reset
        </Button>
      </FilterBar>
      <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 px-4 pb-3 text-[11px] text-muted-foreground">
        <span>Start inclusive / end exclusive</span>
        <span>Times shown in Asia/Kolkata</span>
      </div>
      <p className="px-4 pb-3 text-[11px] text-muted-foreground" data-testid="tax-disclaimer">
        {TAX_SYNTHETIC_NOTICE}
      </p>
    </div>
  );
}
