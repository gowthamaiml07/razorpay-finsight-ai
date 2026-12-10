export type DateRange = "today" | "7d" | "30d" | "90d" | "365d";

export const DATE_RANGE_OPTIONS: { value: DateRange; label: string }[] = [
  { value: "today", label: "Today" },
  { value: "7d", label: "Last 7 days" },
  { value: "30d", label: "Last 30 days" },
  { value: "90d", label: "Last 90 days" },
  { value: "365d", label: "Last 365 days" },
];

export const DATE_RANGE_DAYS: Record<DateRange, number> = {
  today: 1,
  "7d": 7,
  "30d": 30,
  "90d": 90,
  "365d": 365,
};

export type MerchantProfile = {
  id: string;
  name: string;
  legalName: string;
  accountLabel: string;
  environment: string;
};

export const MERCHANT_FALLBACK: MerchantProfile = {
  id: "",
  name: "Merchant workspace",
  legalName: "Sign in to load your merchant profile",
  accountLabel: "Merchant ID · unavailable",
  environment: "Sandbox simulation",
};
