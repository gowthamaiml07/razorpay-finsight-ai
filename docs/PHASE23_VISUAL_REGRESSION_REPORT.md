# Phase 23 visual regression report

Application version: `1.0.0-phase22`. No migration was added in Phase 23.

## Method

Visual regression is based on a deterministic before/after browser matrix, DOM assertions and screenshot inventory. Pixel-level image diffing was not used because text rendering is unstable in this environment; the executable assertions cover page identity, required headings, exact notices, horizontal overflow, page errors, console errors and failed network requests.

## Matrix

- 14 authenticated surfaces.
- 1 unauthenticated login surface.
- 7 viewports: `1920x1080`, `1440x900`, `1280x800`, `1024x768`, `768x1024`, `390x844`, `360x800`.
- 2 Playwright projects: `desktop` and `mobile`.
- Final current captures: `(14 x 7 x 2) + (1 x 7 x 2) = 210`.

## Screenshot inventory

| Location | Count | Meaning |
| --- | --- | --- |
| `storage/screenshots/phase23/before/` | 105 | Pre-refinement baseline: 15 surfaces x 7 viewports, unprefixed filenames |
| `storage/screenshots/phase23/after/` | 315 | Total after directory |
| Current prefixed after captures | 210 | Final `desktop-*` and `mobile-*` spec output |
| Earlier unprefixed after captures | 105 | Retained baseline-compatible captures for comparison |

Filename convention for the final run:

```text
desktop-<surface>-<width>x<height>.png
mobile-<surface>-<width>x<height>.png
```

Examples: `desktop-dashboard-1440x900.png`, `mobile-tax-390x844.png`, `desktop-login-1024x768.png`.

## Executed result

```text
npx playwright test --config tests/playwright.config.ts --reporter=list tests/e2e/phase23-ui-audit.spec.ts
4 passed (7.7m)
```

Checks enforced on each capture:

- A visible first `h1`.
- The exact surface notice where one is required.
- `document.documentElement.scrollWidth - window.innerWidth <= 1`.
- No page errors.
- No console errors.
- No failed requests except ignored `ERR_ABORTED` navigations.
- Login notice visible in a fresh browser context.

Evidence: `storage/logs/phase23_ui_audit_final.log`.

## Visual changes covered

- Darker, calmer sidebar and active navigation treatment.
- Refined page-header spacing and action alignment.
- More consistent KPI/card hierarchy and financial typography.
- Consistent filter toolbar, table, badge and state presentation.
- Improved responsive tables and stacked mobile content.
- Better focus states and semantic labels for audited custom controls.
- Exact notice visibility on tax, reports, alerts, reconciliation, documents, knowledge, assistant, guard, settings and login.
- Chart palette and tooltip consistency.

## What was not proven

- No pixel-by-pixel before/after similarity threshold is claimed.
- The retained 105 unprefixed after-folder screenshots are comparison artifacts, not additional final-run coverage.
- Screenshot inspection cannot prove every possible double-scrollbar or browser-specific text-clipping case.
- Visual coverage of every dynamic detail route is supplied by the full Playwright suite rather than the 15-surface screenshot matrix.

## Verdict

`PASS` for the defined DOM, exact-text, overflow, console, network and screenshot-inventory checks.
