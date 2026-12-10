# Phase 06 design system

Phase 06 introduces a centralized semantic design system without changing the Phase 05 financial, API or SSE behavior.

## Foundations

- Semantic HSL tokens live in `frontend/app/globals.css`.
- Tailwind aliases live in `frontend/tailwind.config.ts`.
- Primary text is `#0F172A`, secondary text is `#64748B`, background is `#F5F7FB`, surfaces are white, borders are `#E2E8F0`.
- Sidebar is `#0B1428`, primary blue is `#2563EB`, AI accent is `#6366F1`.
- Success, warning and destructive states use `#059669`, `#D97706` and `#DC2626`.
- Cards use a 12px radius, controls use an 8px radius, and shadows are deliberately restrained.
- Layout uses a 64px header, a 240px expanded sidebar, a 72px collapsed sidebar and 16/24px content gaps.
- Inter is loaded locally. Monetary values use tabular numerals through `.financial-number`.
- Reduced-motion preferences disable animation and transition duration.

## Token usage

Application code should use semantic Tailwind classes such as `bg-background`, `bg-card`, `border-border`, `text-foreground`, `text-muted-foreground`, `bg-primary`, `bg-accent`, `text-success`, `text-warning` and `text-destructive`. Legacy aliases remain available only to avoid unrelated churn; new work should not introduce them.

Chart colors are centralized in `frontend/lib/chart-theme.ts`.

## Financial formatting

`frontend/lib/format.ts` is the single browser formatting layer:

- Amounts are integer paise and are formatted with `Intl.NumberFormat("en-IN")`.
- No financial formatting uses floating-point arithmetic.
- `formatCompactINR`, `formatPaise` and `formatSignedPaise` cover exact, compact and signed displays.
- Dates are stored in UTC and displayed in Asia/Kolkata by default.
- Nullish references consistently render as an em dash.

## Accessibility

- Every interactive control has an accessible name.
- Focus-visible outlines use the semantic ring token.
- Dialogs expose titles and descriptions.
- The global search supports Ctrl/Cmd+K, arrow keys, Enter and Escape.
- Loading tables expose `role="status"` and `aria-live="polite"`.
- Motion is reduced when requested by the operating system.

## Development preview

Run `npm run dev --prefix frontend` and open `/dev/design-system`. The route calls `notFound()` outside development and returned 404 from the production build during Phase 06 verification.
