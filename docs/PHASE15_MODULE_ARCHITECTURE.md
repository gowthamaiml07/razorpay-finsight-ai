# Phase 15 settings and control-center architecture

> Synthetic financial data. Settings and simulation controls are local demonstrations and do not create real payments, refunds, settlements, tax filings or external notifications.

## Purpose

Phase 15 turns `/settings` into a canonical control center for merchant preferences, local simulation, monitoring, audit activity and diagnostics. PostgreSQL remains the source of truth. Browser actions call typed FastAPI endpoints; committed financial events feed the existing single SSE connection, which invalidates React Query families without changing the active URL view.

The canonical route is `/settings`. Deep links use `?view=<view>`; an unknown or missing value falls back to `simulation`. `parseSettingsViewFromSearch`, `settingsViewHref` and `replaceSettingsView` in `frontend/lib/settings/view-state.ts` normalize the value and preserve existing query parameters when replacing the view. There are 24 supported view ids: `overview`, `merchant`, `general`, `appearance`, `financial`, `simulation`, `transactions`, `payment-methods`, `settlement`, `refund`, `invoice`, `scenarios`, `sessions`, `live-monitor`, `notifications`, `anomaly-detection`, `model-management`, `reports`, `system`, `data`, `activity`, `about`, `restore-defaults` and `diagnostics`.

## Server-controlled merchant context

The browser never sends a merchant id. `app.api.v1.deps.DbSession` supplies the database session, and `SettingsService`, `MerchantService`, `simulation_config`, scenario workers and SSE subscriptions resolve the demo merchant from backend configuration (`settings.demo_merchant_id`). Every merchant-owned Phase 15 table carries `merchant_id`, and queries filter on the server-controlled value. Browser-supplied merchant identifiers are not accepted by any Phase 15 route.

## Data flow

```mermaid
flowchart LR
    A["Browser /settings?view=..."] --> B["SettingsWorkspace tabs"]
    B --> C["React Query phase15Queries"]
    B --> D["PreferencesProvider"]
    C --> E["Typed settings-phase15 API client"]
    E --> F["FastAPI /api/v1/settings/* and /simulation/*"]
    F --> G["SettingsService / simulation_config / scenarios"]
    G --> H[("PostgreSQL merchant-scoped rows")]
    G --> I["ConfigurationAuditEvent"]
    G --> J["Committed FinancialEvent + outbox"]
    J --> K["Existing /api/v1/events/stream"]
    K --> L["Shared event manager"]
    L --> M["Batched invalidateQueries"]
    M --> C
    D --> N["localStorage preferences snapshot"]
    D --> O["formatPaiseWithPreferences / formatDateWithPreferences"]
    O --> A
```

Committed events are invalidation signals only. No SSE frame carries authoritative money, and no browser code recomputes financial totals from event payloads.

## Module and component structure

```mermaid
flowchart TB
    subgraph Browser
        P["app/settings/page.tsx"]
        W["components/settings/settings-workspace.tsx"]
        T["Tabs + SETTINGS_NAV_GROUPS"]
        PP["panels/preferences-panels.tsx"]
        SP["panels/simulation-panels.tsx"]
        MP["panels/monitoring-panels.tsx"]
        PR["components/settings/preferences-provider.tsx"]
        Q["lib/settings/queries.ts + hooks.ts + simulation-hooks.ts"]
        API["lib/api/settings-phase15.ts"]
        FMT["lib/format.ts + lib/settings/preferences.ts"]
        EV["lib/events/query-invalidation.ts"]
    end
    subgraph Backend
        R1["api/v1/settings.py"]
        R2["api/v1/simulation.py"]
        S1["services/settings.py"]
        S2["services/simulation_config.py"]
        S3["services/simulation_scenarios.py"]
        M1["models/settings.py"]
        M2["models/simulation_engine.py"]
    end
    P --> W --> T
    T --> PP
    T --> SP
    T --> MP
    PP --> Q
    SP --> Q
    MP --> Q
    Q --> API --> R1
    API --> R2
    R1 --> S1
    R2 --> S2
    R2 --> S3
    S1 --> M1
    S2 --> M1
    S3 --> M1
    W --> PR --> FMT
    R1 --> EV
    R2 --> EV
```

## Preference propagation

`SettingsWorkspace` fetches the aggregate, parses it with Zod, and applies the validated appearance, financial and general preferences to the external-store snapshot. `PreferencesProvider` exposes that snapshot through `useSyncExternalStore`, initializes it from `finsight-phase15-preferences-v1`, and reacts to cross-tab `storage` events. `getFormattingPreferences` supplies amount grouping, compact/full display, negative-amount rendering, percentage precision and financial-year preference to the shared formatting helpers. Appearance preferences drive shell/card/table/motion classes. Dark theme remains unavailable because all financial modules do not yet have verified dark tokens.

## SSE invalidation

`lib/events/query-invalidation.ts` adds dedicated handlers for:

- `settings.updated` and `merchant.updated`: settings aggregate, category prefixes, activity prefix, system health and data summary.
- `notification.preferences_updated`: settings aggregate, category and activity prefixes, plus alert notifications.
- `simulation.config_updated`, `simulation.scenario_started`, `simulation.scenario_completed` and `simulation.scenario_failed`: Phase 15 simulation prefix, config/status/metrics/live monitor, session and scenario-execution prefixes, and legacy simulation status/metrics/events/runs/operations families.
- `model.status_updated`: Phase 15 model management plus Phase 14 model status and metrics.

Invalidations are batched through the existing one-stream manager and refetch active queries only. URL state, including the active `?view=`, remains browser routing state and is not overwritten by refetches.

## Persistence

Migration `f15a1b2c3d4e` revises `e6b1c2d3f4a5` and adds merchant-scoped preference columns, `simulation_configurations`, `scenario_executions` and `configuration_audit_events`, plus Phase 15 tracking columns on simulation runs. It is additive and preserves Phase 05–14 data and behavior. The verified Alembic head is `f15a1b2c3d4e (head)`.
