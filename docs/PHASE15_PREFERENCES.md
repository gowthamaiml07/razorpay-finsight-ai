# Phase 15 preferences and formatting

> Synthetic financial data. Settings and simulation controls are local demonstrations and do not create real payments, refunds, settlements, tax filings or external notifications.

## Authoritative model

Preferences are stored in merchant-scoped PostgreSQL JSONB columns added by migration `f15a1b2c3d4e`. `SettingsService` merges stored values with deterministic defaults using `merge_preferences`; updates are validated by strict Pydantic models on the backend and loose-but-safe Zod schemas on the frontend. Category updates are partial, but unknown fields are rejected server-side.

| Category | Representative fields | Defaults |
| --- | --- | --- |
| `general` | landing page, date range, page size, chart aggregation, export format, comparison, notification display, table density, sidebar, preferred financial period | `/dashboard`, `30d`, `25`, `auto`, `csv`, `previous_period`, `toast`, `comfortable`, expanded, `Apr-Mar` |
| `appearance` | theme, compact layout, reduced motion, sidebar, table density | `light` only, `false`, `false`, expanded, comfortable |
| `financial` | currency, grouping, amount format, date/time format, FY, percentage precision, negative format, timezone | `INR`, Indian grouping, `full`, `DD MMM YYYY`, `12h`, `Apr-Mar`, `1`, minus, `Asia/Kolkata` |
| `notifications` | in-app toggle, eight category switches, minimum severity, grouping, unread-only, quiet hours | enabled, all categories on, `info`, no grouping, no unread filter, quiet hours off at `22:00`–`08:00` |
| `reports` | default template/format/period, comparison, retention | `settlement_summary`, `csv`, `30d`, off, `90` days |
| `anomaly-detection` | enabled categories, statistical window, minimum sample, evaluation/cooldown intervals, ML flag | all eight categories, `30 d`, `5`, `15 min`, `60 min`, ML on |
| `merchant` | mutable name, business name/category, email, currency, timezone | authoritative merchant row; id/slug/merchant code are immutable |

Notification preferences affect display only: detection and alert creation remain active. Anomaly scores are not fraud probabilities. Dark theme is not enabled because not all financial modules have verified dark tokens.

## Optimistic concurrency and audit

Every patch accepts optional `expected_version`. `SettingsService._check_version` compares it with `merchant_settings.configuration_version` and returns `409 configuration_version_conflict` with `expected_version` and `current_version` when stale. A changed field increments the version, sets `last_configured_by="local_demo"` and `last_configured_at`, writes per-field audit rows and publishes `settings.updated` or `notification.preferences_updated`. No-op patches do not bump the version.

## Browser propagation

1. `SettingsWorkspace` reads `GET /api/v1/settings` through `phase15Queries.settingsAggregate()`.
2. The payload is parsed with `settingsAggregateSchema`; valid appearance, financial and general values are passed to `applySettingsAggregate`.
3. `PreferencesProvider` uses React `useSyncExternalStore` over the preferences module, persists under `finsight-phase15-preferences-v1`, initializes once on mount and listens for cross-tab `storage` events.
4. `getFormattingPreferences()` exposes the current financial and general values to shared formatting helpers.
5. A committed preference SSE event invalidates the aggregate/category/activity/health queries; active refetching reapplies the authoritative values to the store.

The provider wrapper exposes `data-preferences-version`, and `appearanceClassNames` maps compact/motion/density preferences to shell, card, table and transition classes. Server rendering uses the default snapshot to avoid hydration-dependent financial values.

## Formatting contract

`frontend/lib/format.ts` keeps money as integer paise and converts through `BigInt` (`value / 100n`, `value % 100n`). Preference-aware helpers are:

- `formatPaiseWithPreferences`: Indian or US grouping, compact/full amounts, paise display and minus or parenthesized negatives.
- `formatPercentWithPreferences`: percentage precision from `0` to `4`.
- `formatDateWithPreferences` and `formatDateTimeWithPreferences`: `DD MMM YYYY`, `DD/MM/YYYY` or `YYYY-MM-DD`, plus `12h`/`24h` time, with display in `Asia/Kolkata`.
- Legacy helpers `formatINR`, `formatPaise`, `formatSignedPaise`, `formatBps` and IST date/time formatters remain available for Phase 05–14 surfaces.

UTC remains the storage timezone. Rendering defaults to Asia/Kolkata and does not change stored timestamps. Compact display is presentation only; it never alters persisted amounts or formulas.
