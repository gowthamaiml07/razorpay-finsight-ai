"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import type { SettlementDateBasis, SettlementRangeKey } from "@/lib/api/client";
import {
  SETTLEMENT_DATE_BASIS_OPTIONS,
  SETTLEMENT_DATE_RANGE_OPTIONS,
  validateCustomRange,
} from "@/lib/data/settlements";

export type SettlementDateRangeChange = {
  range: SettlementRangeKey;
  startDate?: string;
  endDate?: string;
};

type SettlementDateRangeControlProps = {
  range: SettlementRangeKey;
  startDate: string;
  endDate: string;
  dateBasis: SettlementDateBasis;
  onRangeChange: (next: SettlementDateRangeChange) => void;
  onDateBasisChange: (value: SettlementDateBasis) => void;
};

export function SettlementDateRangeControl({
  range,
  startDate,
  endDate,
  dateBasis,
  onRangeChange,
  onDateBasisChange,
}: SettlementDateRangeControlProps) {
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
          aria-label="Settlement date range"
          value={range}
          onChange={(event) => {
            const next = event.target.value as SettlementRangeKey;
            setError(null);
            onRangeChange(
              next === "custom"
                ? { range: next, startDate: draftStart || undefined, endDate: draftEnd || undefined }
                : { range: next },
            );
          }}
        >
          {SETTLEMENT_DATE_RANGE_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </NativeSelect>
        <NativeSelect
          aria-label="Settlement date basis"
          value={dateBasis}
          onChange={(event) => onDateBasisChange(event.target.value as SettlementDateBasis)}
        >
          {SETTLEMENT_DATE_BASIS_OPTIONS.map((option) => (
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
            aria-label="Custom settlement range start"
            value={draftStart}
            onChange={(event) => setDraftStart(event.target.value)}
            className="h-9 w-full sm:w-[150px]"
          />
          <span className="hidden text-[11px] text-muted-foreground sm:inline">to</span>
          <Input
            type="date"
            aria-label="Custom settlement range end"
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
