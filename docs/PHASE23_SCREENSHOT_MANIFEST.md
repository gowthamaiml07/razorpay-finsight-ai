# Phase 23 screenshot manifest

Application version: `1.0.0-phase22`. Date: 2026-12-02.

## Locations

| Path | Files | Purpose |
| --- | --- | --- |
| `storage/screenshots/phase23/before/` | 105 | Baseline: 15 surfaces x 7 viewports |
| `storage/screenshots/phase23/after/` | 315 | After directory total |
| Current prefixed after captures | 210 | Final `desktop-*` and `mobile-*` output |
| Earlier unprefixed after captures | 105 | Retained comparison copies |

## Final capture matrix

Fourteen authenticated surfaces plus login, seven viewports, two Playwright projects.

| Surface | Path |
| --- | --- |
| Dashboard | `/dashboard` |
| Transactions | `/transactions` |
| Settlements | `/settlements` |
| Refunds | `/refunds` |
| Invoices | `/invoices` |
| Tax | `/tax/overview` |
| Reports | `/reports?view=history` |
| Alerts | `/alerts?view=overview` |
| Reconciliation | `/reconciliation?view=overview` |
| Documents | `/documents?view=library` |
| Knowledge | `/knowledge?view=overview` |
| Assistant | `/assistant?view=conversation` |
| Guard | `/guard?view=overview` |
| Settings | `/settings?view=overview` |
| Login | `/login` |

Viewports:

```text
1920x1080
1440x900
1280x800
1024x768
768x1024
390x844
360x800
```

## Naming

Final captures use:

```text
desktop-<surface>-<width>x<height>.png
mobile-<surface>-<width>x<height>.png
```

Examples:

```text
storage/screenshots/phase23/after/desktop-dashboard-1440x900.png
storage/screenshots/phase23/after/mobile-tax-390x844.png
storage/screenshots/phase23/after/desktop-login-1024x768.png
storage/screenshots/phase23/after/mobile-settings-360x800.png
```

The earlier 105 after-folder files and all 105 before-folder files use unprefixed names such as `dashboard-1440x900.png`. They are retained for baseline comparison and are not counted as current final-run coverage.

## Checks represented

- Visible first `h1`.
- Exact required notice text.
- No horizontal page overflow above `1px`.
- No page errors.
- No console errors.
- No failed requests except ignored `ERR_ABORTED` navigation.
- Login notice in a fresh unauthenticated context.

Evidence: `storage/logs/phase23_ui_audit_final.log`.

## Limits

- PNG inventory proves capture coverage, not pixel-perfect UI identity.
- Text rendering can vary by local font environment; DOM and exact-text assertions are authoritative.
- Not every dynamic detail route is in the 15-surface matrix; dynamic flows are covered by the full Playwright suite.
