"use client";

import { Badge } from "@/components/ui/badge";
import { DATE_RANGE_DAYS } from "@/lib/data/merchant";
import { NativeSelect } from "@/components/ui/native-select";
import { DATE_RANGE_OPTIONS, type DateRange } from "@/lib/data/merchant";

type DateRangeSelectorProps = {
  value: DateRange;
  onChange: (value: DateRange) => void;
};

export function DateRangeSelector({ value, onChange }: DateRangeSelectorProps) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <Badge variant="ai" title={`Synthetic PostgreSQL dataset · ${DATE_RANGE_DAYS[value]} day window`}>
        Synthetic data
      </Badge>
      <NativeSelect
        aria-label="Select date range"
        value={value}
        onChange={(event) => onChange(event.target.value as DateRange)}
      >
        {DATE_RANGE_OPTIONS.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </NativeSelect>
    </div>
  );
}
