import { z } from "zod";
import { DARK_THEME_REASON, DETECTION_INDEPENDENT_NOTICE, MODEL_THRESHOLD_NOTE } from "@/lib/settings/constants";

export const generalPreferencesSchema = z.looseObject({
  landing_page: z.string().default("/dashboard"),
  date_range: z.string().default("30d"),
  page_size: z.number().int().min(5).max(200).default(25),
  chart_aggregation: z.string().default("auto"),
  report_export_format: z.string().default("csv"),
  comparison_period: z.string().default("previous_period"),
  notification_display: z.string().default("toast"),
  table_density: z.enum(["comfortable", "compact"]).default("comfortable"),
  sidebar_expanded: z.boolean().default(true),
  preferred_financial_period: z.enum(["Apr-Mar", "Jan-Dec"]).default("Apr-Mar"),
  configuration_version: z.number().int().optional(),
});

export const appearancePreferencesSchema = z.looseObject({
  theme: z.literal("light").default("light"),
  available_themes: z.array(z.literal("light")).default(["light"]),
  theme_unavailable_reason: z.string().default(DARK_THEME_REASON),
  compact_layout: z.boolean().default(false),
  reduced_motion: z.boolean().default(false),
  sidebar: z.enum(["expanded", "collapsed"]).default("expanded"),
  table_density: z.enum(["comfortable", "compact"]).default("comfortable"),
  configuration_version: z.number().int().optional(),
});

export const financialPreferencesSchema = z.looseObject({
  currency: z.literal("INR").default("INR"),
  digit_grouping: z.literal("indian").default("indian"),
  amount_format: z.enum(["full", "compact"]).default("full"),
  date_format: z.enum(["DD MMM YYYY", "DD/MM/YYYY", "YYYY-MM-DD"]).default("DD MMM YYYY"),
  time_format: z.enum(["12h", "24h"]).default("12h"),
  financial_year: z.enum(["Apr-Mar", "Jan-Dec"]).default("Apr-Mar"),
  percentage_precision: z.number().int().min(0).max(4).default(1),
  negative_amount_format: z.enum(["minus", "parentheses"]).default("minus"),
  timezone: z.literal("Asia/Kolkata").default("Asia/Kolkata"),
  configuration_version: z.number().int().optional(),
});

export const merchantSettingsSchema = z.looseObject({
  id: z.string(),
  name: z.string(),
  slug: z.string(),
  merchant_code: z.string(),
  business_name: z.string(),
  business_category: z.string(),
  email: z.string(),
  currency: z.literal("INR"),
  timezone: z.literal("Asia/Kolkata"),
  status: z.string(),
  configuration_version: z.number().int().optional(),
});

export const notificationPreferencesSchema = z.looseObject({
  in_app_enabled: z.boolean().default(true),
  categories: z.looseObject({
    payments: z.boolean(),
    settlements: z.boolean(),
    refunds: z.boolean(),
    invoices: z.boolean(),
    tax: z.boolean(),
    reporting: z.boolean(),
    integrity: z.boolean(),
    anomaly: z.boolean(),
  }),
  minimum_severity: z.enum(["critical", "high", "medium", "low", "info"]).default("info"),
  group_similar: z.boolean().default(false),
  unread_only: z.boolean().default(false),
  quiet_hours: z.looseObject({
    enabled: z.boolean(),
    start: z.string(),
    end: z.string(),
  }),
  detection_independent_notice: z.string().default(DETECTION_INDEPENDENT_NOTICE),
  configuration_version: z.number().int().optional(),
});

export const reportPreferencesSchema = z.looseObject({
  default_template_id: z.string().default("settlement_summary"),
  default_export_format: z.enum(["csv", "xlsx", "pdf"]).default("csv"),
  default_period: z.string().default("30d"),
  comparison: z.boolean().default(false),
  retention_days: z.number().int().min(7).max(365).default(90),
  saved_configuration_count: z.number().int().optional(),
  scheduled_report_count: z.number().int().optional(),
  configuration_version: z.number().int().optional(),
});

export const anomalyPreferencesSchema = z.looseObject({
  enabled_categories: z.array(z.string()).default([
    "payments",
    "settlements",
    "refunds",
    "invoices",
    "tax",
    "reporting",
    "integrity",
    "anomaly",
  ]),
  statistical_window_days: z.number().int().min(7).max(180).default(30),
  min_sample_size: z.number().int().min(1).max(100).default(5),
  evaluation_interval_minutes: z.number().int().min(5).max(1440).default(15),
  detection_cooldown_minutes: z.number().int().min(0).max(1440).default(60),
  include_ml: z.boolean().default(true),
  model_threshold_note: z.string().default(MODEL_THRESHOLD_NOTE),
  active_rules_count: z.number().int().optional(),
  configuration_version: z.number().int().optional(),
});

export const settingsAggregateSchema = z.looseObject({
  merchant: merchantSettingsSchema,
  general: generalPreferencesSchema,
  appearance: appearancePreferencesSchema,
  financial: financialPreferencesSchema,
  notifications: notificationPreferencesSchema,
  reports: reportPreferencesSchema,
  anomaly_detection: anomalyPreferencesSchema,
  configuration_version: z.number().int(),
  last_configured_by: z.string().optional(),
  last_configured_at: z.string().optional(),
  currency: z.literal("INR").optional(),
  timezone: z.literal("Asia/Kolkata").optional(),
  data_mode: z.literal("synthetic"),
  synthetic_data_notice: z.string(),
});

export type GeneralPreferences = z.infer<typeof generalPreferencesSchema>;
export type AppearancePreferences = z.infer<typeof appearancePreferencesSchema>;
export type FinancialPreferences = z.infer<typeof financialPreferencesSchema>;
export type MerchantSettings = z.infer<typeof merchantSettingsSchema>;
export type NotificationPreferences = z.infer<typeof notificationPreferencesSchema>;
export type ReportPreferences = z.infer<typeof reportPreferencesSchema>;
export type AnomalyPreferences = z.infer<typeof anomalyPreferencesSchema>;
export type SettingsAggregate = z.infer<typeof settingsAggregateSchema>;

export type PreferencesSnapshot = {
  appearance: AppearancePreferences;
  financial: FinancialPreferences;
  general: GeneralPreferences;
  version: number;
};

export const PREFERENCES_STORAGE_KEY = "finsight-phase15-preferences-v1";

export const DEFAULT_PREFERENCES_SNAPSHOT: PreferencesSnapshot = {
  appearance: appearancePreferencesSchema.parse({}),
  financial: financialPreferencesSchema.parse({}),
  general: generalPreferencesSchema.parse({}),
  version: 1,
};

const listeners = new Set<() => void>();
let snapshot: PreferencesSnapshot = DEFAULT_PREFERENCES_SNAPSHOT;

function storage(): Storage | null {
  try {
    return globalThis.window?.localStorage ?? null;
  } catch {
    return null;
  }
}

export function parseStoredPreferences(raw: string | null | undefined): PreferencesSnapshot {
  if (!raw) return DEFAULT_PREFERENCES_SNAPSHOT;
  try {
    const value = JSON.parse(raw) as Record<string, unknown>;
    const parsed = z
      .object({
        appearance: appearancePreferencesSchema.partial(),
        financial: financialPreferencesSchema.partial(),
        general: generalPreferencesSchema.partial(),
        version: z.number().int().default(1),
      })
      .safeParse(value);
    if (!parsed.success) return DEFAULT_PREFERENCES_SNAPSHOT;
    return {
      appearance: { ...DEFAULT_PREFERENCES_SNAPSHOT.appearance, ...parsed.data.appearance },
      financial: { ...DEFAULT_PREFERENCES_SNAPSHOT.financial, ...parsed.data.financial },
      general: { ...DEFAULT_PREFERENCES_SNAPSHOT.general, ...parsed.data.general },
      version: parsed.data.version,
    };
  } catch {
    return DEFAULT_PREFERENCES_SNAPSHOT;
  }
}

export function initializePreferences(): void {
  if (snapshot !== DEFAULT_PREFERENCES_SNAPSHOT) return;
  const stored = parseStoredPreferences(storage()?.getItem(PREFERENCES_STORAGE_KEY));
  snapshot = stored;
}

function commit(next: PreferencesSnapshot, persist = true): void {
  snapshot = next;
  if (persist) {
    storage()?.setItem(PREFERENCES_STORAGE_KEY, JSON.stringify(next));
  }
  for (const listener of listeners) listener();
}

export function subscribePreferences(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function getPreferencesSnapshot(): PreferencesSnapshot {
  return snapshot;
}

export function getServerPreferencesSnapshot(): PreferencesSnapshot {
  return DEFAULT_PREFERENCES_SNAPSHOT;
}

export function applySettingsAggregate(payload: unknown): void {
  const parsed = settingsAggregateSchema.safeParse(payload);
  if (!parsed.success) return;
  commit({
    appearance: parsed.data.appearance,
    financial: parsed.data.financial,
    general: parsed.data.general,
    version: parsed.data.configuration_version,
  });
}

export function applyPreferencesPatch(patch: {
  appearance?: Partial<AppearancePreferences>;
  financial?: Partial<FinancialPreferences>;
  general?: Partial<GeneralPreferences>;
  version?: number;
}): void {
  commit({
    appearance: { ...snapshot.appearance, ...patch.appearance },
    financial: { ...snapshot.financial, ...patch.financial },
    general: { ...snapshot.general, ...patch.general },
    version: patch.version ?? snapshot.version,
  });
}

export function applyStoredPreferences(raw: string | null): void {
  commit(parseStoredPreferences(raw), false);
}

export function resetPreferences(): void {
  commit(DEFAULT_PREFERENCES_SNAPSHOT);
}

export function getFormattingPreferences(): FinancialPreferences & { enableCompactAmounts: boolean; percentagePrecision: number } {
  return {
    ...snapshot.financial,
    enableCompactAmounts: snapshot.financial.amount_format === "compact",
    percentagePrecision: snapshot.financial.percentage_precision,
    financial_year: snapshot.general.preferred_financial_period,
  };
}
