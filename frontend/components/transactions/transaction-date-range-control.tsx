"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import type { TransactionDateBasis, TransactionRangeKey } from "@/lib/api/client";
import {
  TRANSACTION_DATE_BASIS_OPTIONS,
  TRANSACTION_DATE_RANGE_OPTIONS,
  validateCustomRange,
} from "@/lib/data/transactions";

export type TransactionDateRangeChange = {
  range: TransactionRangeKey;
  startDate?: string;
  endDate?: string;
};

type TransactionDateRangeControlProps = {
  range: TransactionRangeKey;
  startDate: string;
  endDate: string;
  dateBasis: TransactionDateBasis;
  onRangeChange: (next: TransactionDateRangeChange) => void;
  onDateBasisChange: (value: TransactionDateBasis) => void;
};

export function TransactionDateRangeControl({
  range,
  startDate,
  endDate,
  dateBasis,
  onRangeChange,
  onDateBasisChange,
}: TransactionDateRangeControlProps) {
  const [draftStart, setDraftStart] = useState(startDate);
  const [draftEnd, setDraftEnd] = useState(endDate);
  const [error, setError] = useState<string | null>(null);

  const applyCustom = () => {
    const validationError = validateCustomRange(draftStart, draftEnd);
    if (validationError) {
      setError(validationError);
      return;
    }
    setError(null);
    onRangeChange({ range: "custom", startDate: draftStart, endDate: draftEnd });
  };

  return (
    <div className="flex min-w-0 flex-col items-stretch gap-2 lg:flex-row lg:items-center">
      <div className="flex min-w-0 flex-wrap items-center gap-2">
        <NativeSelect
          aria-label="Transaction date range"
          value={range}
          onChange={(event) => {
            const next = event.target.value as TransactionRangeKey;
            setError(null);
            onRangeChange(
              next === "custom"
                ? { range: next, startDate: draftStart || undefined, endDate: draftEnd || undefined }
                : { range: next },
            );
          }}
        >
          {TRANSACTION_DATE_RANGE_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </NativeSelect>
        <NativeSelect
          aria-label="Transaction date basis"
          value={dateBasis}
          onChange={(event) => onDateBasisChange(event.target.value as TransactionDateBasis)}
        >
          {TRANSACTION_DATE_BASIS_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </NativeSelect>
      </div>
      {range === "custom" ? (
        <div className="flex min-w-0 flex-col gap-2 rounded-lg border border-border bg-muted/30 p-2 sm:flex-row sm:items-center">
          <Input
            type="date"
            aria-label="Custom transaction range start"
            value={draftStart}
            onChange={(event) => setDraftStart(event.target.value)}
            className="h-9 w-full sm:w-[150px]"
          />
          <span className="hidden text-[11px] text-muted-foreground sm:inline">to</span>
          <Input
            type="date"
            aria-label="Custom transaction range end"
            value={draftEnd}
            onChange={(event) => setDraftEnd(event.target.value)}
            className="h-9 w-full sm:w-[150px]"
          />
          <Button type="button" size="sm" onClick={applyCustom}>
            Apply
          </Button>
        </div>
      ) : null}
      {error ? (
        <p role="alert" className="text-[11px] font-medium text-destructive">
          {error}
        </p>
      ) : null}
    </div>
  );
}
