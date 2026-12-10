import { getFormattingPreferences, type FinancialPreferences } from "@/lib/settings/preferences";

const RUPEE_FORMATTER = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });
const IST = "Asia/Kolkata";

function toBigIntPaise(value: number | bigint): bigint {
  return typeof value === "bigint" ? value : BigInt(Math.trunc(value));
}

function splitPaise(value: number | bigint): { negative: boolean; rupees: bigint; paise: bigint } {
  const amount = toBigIntPaise(value);
  const negative = amount < 0n;
  const absolute = negative ? -amount : amount;
  return { negative, rupees: absolute / 100n, paise: absolute % 100n };
}

export function formatINR(value: number | bigint, options: { showPaise?: boolean } = {}): string {
  const { negative, rupees, paise } = splitPaise(value);
  const base = RUPEE_FORMATTER.format(rupees);
  const withPaise = options.showPaise || paise !== 0n ? `${base}.${paise.toString().padStart(2, "0")}` : base;
  return `${negative ? "-" : ""}₹${withPaise}`;
}

export function formatCompactINR(value: number | bigint): string {
  const { negative, rupees } = splitPaise(value);
  const abs = Number(rupees);
  let formatted: string;
  if (abs >= 10_000_000) formatted = `${(abs / 10_000_000).toFixed(abs >= 100_000_000 ? 1 : 2).replace(/\.?0+$/, "")}Cr`;
  else if (abs >= 100_000) formatted = `${(abs / 100_000).toFixed(abs >= 10_000_000 ? 1 : 2).replace(/\.?0+$/, "")}L`;
  else formatted = RUPEE_FORMATTER.format(rupees);
  return `${negative ? "-" : ""}₹${formatted}`;
}

export function formatPaise(
  value: number | bigint,
  options: { compact?: boolean; showPaise?: boolean; signed?: boolean } = {},
): string {
  const amount = toBigIntPaise(value);
  const formatted = options.compact ? formatCompactINR(amount < 0n ? -amount : amount) : formatINR(amount < 0n ? -amount : amount, { showPaise: options.showPaise });
  const sign = amount < 0n ? "-" : options.signed && amount > 0n ? "+" : "";
  return `${sign}${formatted.replace(/^-/, "")}`;
}

export function formatSignedPaise(value: number | bigint, options: { showPaise?: boolean; compact?: boolean } = {}): string {
  const amount = toBigIntPaise(value);
  return formatPaise(amount, { ...options, signed: true });
}

export function formatPercent(value: number, options: { digits?: number; signed?: boolean } = {}): string {
  const digits = options.digits ?? 1;
  const sign = options.signed && value > 0 ? "+" : "";
  return `${sign}${value.toFixed(digits)}%`;
}

export function formatBps(value: number | bigint, options: { digits?: number; signed?: boolean } = {}): string {
  const bps = toBigIntPaise(value);
  const negative = bps < 0n;
  const absolute = negative ? -bps : bps;
  const formatted = (Number(absolute) / 100).toFixed(options.digits ?? 2);
  const sign = negative ? "-" : options.signed && absolute > 0n ? "+" : "";
  return `${sign}${formatted}%`;
}

function toDate(value: string | Date | null | undefined): Date | null {
  if (!value) return null;
  const date = value instanceof Date ? value : new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

export function formatDateTimeIST(value: string | Date | null | undefined, includeSeconds = false): string {
  const date = toDate(value);
  if (!date) return "—";
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: IST,
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    second: includeSeconds ? "2-digit" : undefined,
    hour12: true,
  }).format(date);
}

export function formatTimeIST(value: string | Date | null | undefined): string {
  const date = toDate(value);
  if (!date) return "—";
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: IST,
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
  }).format(date);
}

export function formatDateIST(value: string | Date | null | undefined): string {
  const date = toDate(value);
  if (!date) return "—";
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: IST,
    day: "2-digit",
    month: "short",
    year: "numeric",
  }).format(date);
}

export function formatRelativeTime(value: string | Date | null | undefined, now = Date.now()): string {
  const date = toDate(value);
  if (!date) return "—";
  const diffMs = date.getTime() - now;
  const absMs = Math.abs(diffMs);
  const rtf = new Intl.RelativeTimeFormat("en-IN", { numeric: "auto" });
  const units: [Intl.RelativeTimeFormatUnit, number][] = [["day", 86400000], ["hour", 3600000], ["minute", 60000], ["second", 1000]];
  for (const [unit, ms] of units) {
    if (absMs >= ms || unit === "second") return rtf.format(Math.round(diffMs / ms), unit);
  }
  return "just now";
}

export function formatReference(value: string | null | undefined): string {
  if (!value) return "—";
  return value;
}

export function formatPaiseWithPreferences(
  value: number | bigint,
  options: { compact?: boolean; showPaise?: boolean; preferences?: FinancialPreferences } = {},
): string {
  const preferences = options.preferences ?? getFormattingPreferences();
  const { negative, rupees, paise } = splitPaise(value);
  const grouping = preferences.digit_grouping === "indian" ? "en-IN" : "en-US";
  const compact = options.compact ?? preferences.amount_format === "compact";
  let formatted: string;
  if (compact) {
    const absolute = Number(rupees);
    if (absolute >= 10_000_000) {
      formatted = `${(absolute / 10_000_000).toFixed(absolute >= 100_000_000 ? 1 : 2).replace(/\.?0+$/, "")}Cr`;
    } else if (absolute >= 100_000) {
      formatted = `${(absolute / 100_000).toFixed(absolute >= 10_000_000 ? 1 : 2).replace(/\.?0+$/, "")}L`;
    } else {
      formatted = new Intl.NumberFormat(grouping, { maximumFractionDigits: 0 }).format(rupees);
    }
  } else {
    const base = new Intl.NumberFormat(grouping, { maximumFractionDigits: 0 }).format(rupees);
    formatted = options.showPaise || paise !== 0n ? `${base}.${paise.toString().padStart(2, "0")}` : base;
  }
  const sign = negative ? "-" : "";
  const body = `₹${formatted}`;
  return preferences.negative_amount_format === "parentheses" && negative ? `(${body})` : `${sign}${body}`;
}

export function formatPercentWithPreferences(
  value: number,
  options: { preferences?: FinancialPreferences; signed?: boolean } = {},
): string {
  const preferences = options.preferences ?? getFormattingPreferences();
  const sign = options.signed && value > 0 ? "+" : "";
  return `${sign}${value.toFixed(preferences.percentage_precision)}%`;
}

function dateParts(value: string | Date | null | undefined): { day: string; month: string; year: string; hour: string; minute: string } | null {
  const date = toDate(value);
  if (!date) return null;
  const parts = new Intl.DateTimeFormat("en-IN", {
    timeZone: IST,
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).formatToParts(date);
  const find = (type: Intl.DateTimeFormatPartTypes) => parts.find((part) => part.type === type)?.value ?? "";
  return { day: find("day"), month: find("month"), year: find("year"), hour: find("hour"), minute: find("minute") };
}

export function formatDateWithPreferences(
  value: string | Date | null | undefined,
  preferences: FinancialPreferences = getFormattingPreferences(),
): string {
  const parts = dateParts(value);
  if (!parts) return "—";
  if (preferences.date_format === "YYYY-MM-DD") return `${parts.year}-${parts.month}-${parts.day}`;
  if (preferences.date_format === "DD/MM/YYYY") return `${parts.day}/${parts.month}/${parts.year}`;
  return `${parts.day} ${parts.month} ${parts.year}`;
}

export function formatDateTimeWithPreferences(
  value: string | Date | null | undefined,
  preferences: FinancialPreferences = getFormattingPreferences(),
): string {
  const parts = dateParts(value);
  if (!parts) return "—";
  const time =
    preferences.time_format === "24h"
      ? `${parts.hour}:${parts.minute}`
      : new Intl.DateTimeFormat("en-IN", {
          timeZone: IST,
          hour: "2-digit",
          minute: "2-digit",
          hour12: true,
        }).format(toDate(value)!);
  return `${formatDateWithPreferences(value, preferences)} · ${time}`;
}

export function financialYearLabel(
  value: string | Date | null | undefined,
  period: "Apr-Mar" | "Jan-Dec" = getFormattingPreferences().financial_year,
): string {
  const date = toDate(value);
  if (!date) return "—";
  const year = Number(new Intl.DateTimeFormat("en-US", { timeZone: IST, year: "numeric" }).format(date));
  const month = new Intl.DateTimeFormat("en-US", { timeZone: IST, month: "numeric" }).format(date);
  if (period === "Jan-Dec") return String(year);
  return Number(month) >= 4 ? `FY ${year}-${String(year + 1).slice(-2)}` : `FY ${year - 1}-${String(year).slice(-2)}`;
}
