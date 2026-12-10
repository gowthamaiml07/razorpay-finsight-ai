"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { DASHBOARD_DATE_RANGE_OPTIONS, validateCustomRange, type DashboardDateRange } from "@/lib/data/dashboard";

export type DashboardDateRangeChange = {
  range: DashboardDateRange;
  startDate?: string;
  endDate?: string;
};

type DashboardDateRangeControlProps = {
  range: DashboardDateRange;
  startDate: string;
  endDate: string;
  onChange: (next: DashboardDateRangeChange) => void;
};

export function DashboardDateRangeControl({ range, startDate, endDate, onChange }: DashboardDateRangeControlProps) {
  const [draftStart, setDraftStart] = useState(startDate);
  const [draftEnd, setDraftEnd] = useState(endDate);
  const [error, setError] = useState<string | null>(null);

  const applyCustomRange = () => {
    const validationError = validateCustomRange(draftStart, draftEnd);
    if (validationError) {
      setError(validationError);
      return;
    }
    setError(null);
    onChange({ range: "custom", startDate: draftStart, endDate: draftEnd });
  };

  return (
    <div className="flex min-w-0 flex-col items-stretch gap-2 sm:flex-row sm:items-center">
      <NativeSelect
        aria-label="Select date range"
        value={range}
        onChange={(event) => {
          const next = event.target.value as DashboardDateRange;
          setError(null);
          if (next === "custom") {
            onChange({ range: next, startDate: draftStart || undefined, endDate: draftEnd || undefined });
          } else {
            onChange({ range: next });
          }
        }}
      >
        {DASHBOARD_DATE_RANGE_OPTIONS.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </NativeSelect>

      {range === "custom" ? (
        <div className="flex min-w-0 flex-col gap-2 rounded-lg border border-border bg-muted/30 p-2 sm:flex-row sm:items-center">
          <Input
            type="date"
            aria-label="Custom range start"
            value={draftStart}
            onChange={(event) => setDraftStart(event.target.value)}
            className="h-9 w-full sm:w-[150px]"
          />
          <span className="hidden text-[11px] text-muted-foreground sm:inline">to</span>
          <Input
            type="date"
            aria-label="Custom range end"
            value={draftEnd}
            onChange={(event) => setDraftEnd(event.target.value)}
            className="h-9 w-full sm:w-[150px]"
          />
          <Button type="button" size="sm" onClick={applyCustomRange}>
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
