# UI component library

## Primitives

Primitives live in `frontend/components/ui`:

- `Button`: primary, outline, ghost, destructive and sidebar variants, with consistent focus behavior.
- `Badge`: neutral, primary, success, warning, danger, info, dark and AI variants.
- `Card`, `Input`, `NativeSelect`, `Tabs`, `Tooltip`, `Dialog`, `Sheet`, `DropdownMenu`, `Skeleton` and `Separator`.
- All overlays use semantic surface, border and shadow tokens.

## Shared application components

Shared components live in `frontend/components/shared`:

- `PageHeader`: consistent eyebrow, title, description, badge and actions.
- `KpiCard`: metric value, icon accent, deterministic change and caption.
- `FinancialAmount`: integer-paise amount rendering with exact, compact and signed modes.
- `PercentageChange`: signed percentage with semantic success, warning and destructive tone.
- `StatusBadge` and `status-map.ts`: one status label/tone map for payment, settlement, refund, invoice, alert and stream states.
- `DataTable`: TanStack Table rendering, loading skeletons, empty state and server pagination.
- `EmptyState` and `ErrorState`: explicit non-success states; API failures never become fake data.
- `DemoNotice`: persistent synthetic-data labelling.
- `CopyReferenceButton`: accessible copy affordance for stable identifiers.
- `FilterBar` and `DateRangeSelector`: authoritative server-driven filters.

## Shell

- `AppShell` owns the persistent sidebar, header and scroll container.
- Sidebar groups are Overview, Financial operations, Intelligence & compliance and Administration.
- Sidebar collapse state is persisted in local storage and exposes an accessible toggle.
- Mobile navigation uses a sheet with the same navigation configuration.
- `GlobalSearch` is keyboard-driven and searches the single navigation source in `frontend/lib/nav.ts`.
- Backend connection, stream state and synthetic simulation status remain visible in the shell.

## Usage rules

- Prefer shared components over ad hoc card, badge or table markup.
- Use deterministic values from the API and PostgreSQL; never invent client-side totals.
- Use `ErrorState` for failed queries and `EmptyState` for valid empty results.
- Use `StatusBadge` for all status names.
- Use `FinancialAmount` or `formatPaise` for money; never use `Number.toFixed` on paise.
