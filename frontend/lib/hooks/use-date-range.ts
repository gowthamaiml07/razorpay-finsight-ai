import { DATE_RANGE_DAYS, type DateRange } from "@/lib/data/merchant";

const IST_OFFSET_MS = 5.5 * 60 * 60 * 1000;

export function dateRangeQuery(range: DateRange): DateRange {
  return range;
}

export function dateRangeParams(range: DateRange, now: Date = new Date()): { startDate: string; endDate: string } {
  const end = now;
  let start: Date;

  if (range === "today") {
    const istNow = new Date(now.getTime() + IST_OFFSET_MS);
    const istMidnightUtc = Date.UTC(istNow.getUTCFullYear(), istNow.getUTCMonth(), istNow.getUTCDate())
      - IST_OFFSET_MS;
    start = new Date(istMidnightUtc);
  } else {
    start = new Date(now.getTime() - DATE_RANGE_DAYS[range] * 24 * 60 * 60 * 1000);
  }

  return { startDate: start.toISOString(), endDate: end.toISOString() };
}
