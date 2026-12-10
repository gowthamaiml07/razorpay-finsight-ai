# Final design system

Phase 23 finalized the local prototype's enterprise fintech design system without adding a migration or changing the application version. `APP_VERSION` remains `1.0.0-phase22`; Alembic remains at `a22b1c2d3e4f (head)`.

## Product character

The interface is a dense but calm financial operations product. It uses a dark navy navigation rail, restrained blue actions, off-white page backgrounds, white working surfaces, thin borders, tabular financial figures and a single indigo AI accent. Decorative gradients, oversized marketing typography, ornamental charts and unnecessary motion are excluded.

## Color tokens

| Token | Value | Use |
| --- | --- | --- |
| Sidebar base | `#0B1428` | Primary navigation rail |
| Sidebar secondary | `#111C32` | Active group, hover and nested surfaces |
| Primary blue | `#2563EB` | Primary action, selected control and focus emphasis |
| Primary hover | `#1D4ED8` | Primary action hover |
| App background | `#F5F7FB` | Page canvas |
| Surface | `#FFFFFF` | Cards, tables, sheets and dialogs |
| Primary text | `#0F172A` | Headings, values and primary labels |
| Secondary text | `#64748B` | Supporting copy, metadata and labels |
| Muted text | `#94A3B8` | Disabled and low-priority metadata |
| Border | `#E2E8F0` | Dividers, table rules and input outlines |
| AI accent | `#6366F1` | AI, RAG, assistant and guard emphasis |
| Success | `#059669` | Captured, settled, healthy and completed |
| Warning | `#D97706` | Pending, review, attention and degraded |
| Error | `#DC2626` | Failed, denied, discrepancy and destructive actions |

Status is never communicated by color alone. Every badge and alert keeps a readable text label, and financial values use tabular numerals.

## Typography

- Inter or Geist with system fallbacks.
- Page title: compact enterprise scale, not a marketing hero.
- Section title: clear hierarchy above cards and tables.
- Body and controls: consistent compact sizes for operational density.
- Money, counts, percentages and identifiers: tabular numerals.
- Long identifiers, references and evidence paths wrap or truncate with an accessible title.

## Spacing and geometry

| Element | Target |
| --- | --- |
| Base grid | `8px` |
| Sidebar | `232px` to `248px` expanded; `64px` to `72px` collapsed |
| Header | `64px` |
| Page padding | `24px` desktop, reduced on narrow screens |
| Card padding | `20px` to `24px` |
| Grid gaps | `16px` to `24px` |
| Card radius | `10px` to `12px` |
| Control radius | `6px` to `8px` |
| Borders | `1px` restrained neutral rules |
| Shadows | Thin, low-opacity elevation only |

## Shell

- The persistent shell retains working sidebar and header navigation, account context, simulation status and backend connection status.
- Active navigation is obvious through background, text and shape rather than a single decorative line.
- The sidebar remains usable at desktop and tablet widths and collapses into the existing mobile navigation pattern.
- Headers keep breadcrumbs, page actions, filters and status from colliding.
- Every authenticated route uses the same page-header, notice, content and table/card rhythm.

## Components

### Buttons and controls

- One primary action per local surface; secondary and ghost actions use restrained outlines.
- Destructive actions are visually distinct and require an existing confirmation flow.
- Focus-visible rings remain clear on white, tinted and dark surfaces.
- Disabled controls preserve readable labels and explain unavailable actions through surrounding copy.

### Cards and KPIs

- KPI cards prioritize label, integer-paise-derived value, comparison and context.
- Values align consistently and never overflow the card.
- Supporting trend or status text is secondary to the actual financial figure.
- Cards use the same radius, border and padding conventions across dashboard, settlements, transactions, invoices, refunds, tax, reports, alerts, reconciliation, documents, knowledge, assistant, guard and settings.

### Tables

- Tables are the primary operational surface, not a secondary decoration.
- Headers, filter toolbars, result counts, sorting, pagination, empty states and export actions follow one pattern.
- Financial columns stay tabular and right-aligned where appropriate.
- Narrow screens use the existing responsive table/card treatment instead of horizontal page overflow.
- Server-side filters, sorting and pagination retain URL state.

### Charts

- Charts use the shared chart theme and a limited semantic palette.
- Axis labels, tooltip figures and legends remain legible against white surfaces.
- Charts support the KPI story and do not replace authoritative table or API figures.
- Money remains integer-paise at the source and is formatted only for display.

### States and notices

- Loading, empty, error and permission-denied states are explicit.
- Errors surface the backend failure instead of showing fabricated success.
- Synthetic-data notices are visible, exact and surface-specific.
- Long notices wrap naturally without clipping or becoming the dominant visual element.

## Exact notice preservation

Phase 23 did not replace any Phase 05-22 financial notice. The audited exact notices remain:

- Tax: `Synthetic financial data. Tax summaries are informational and intended for accountant review. They are not official GST returns or tax advice.`
- Reports: `Synthetic financial data. Reports are informational demonstrations and are not official financial statements, tax returns or accounting advice.`
- Alerts: `Synthetic financial data. Alerts and anomaly detections are deterministic demonstrations for review and are not confirmed fraud, financial loss or compliance findings.`
- Reconciliation: `Synthetic financial data. Reconciliation results are deterministic demonstrations for review and do not represent confirmed financial loss, fraud, official filings or real financial corrections.`
- Documents: `Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.`
- Knowledge/RAG: `Synthetic financial data. RAG evidence and Gemini answers are review-only demonstrations, do not create official records or execute transactions, and must never replace authoritative financial calculations.`
- Assistant: `Synthetic financial data. Assistant responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.`
- Guard: `Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.`
- Settings: `Synthetic financial data. Settings and simulation controls are local demonstrations and do not create real payments, refunds, settlements, tax filings or external notifications.`
- Login: `Synthetic financial data. This prototype uses local demo accounts; no real payments, bank links or merchant credentials are involved. MFA is not enabled.`

## Responsive behavior

The system is audited at `1920x1080`, `1440x900`, `1280x800`, `1024x768`, `768x1024`, `390x844` and `360x800`. The final UI audit asserted no horizontal page overflow greater than `1px` across the 14 audited authenticated surfaces and login. Desktop tables, tablet toolbars and mobile stacked content preserve readable values and reachable actions.

## Accessibility

- Page headings remain present and ordered.
- Interactive controls keep accessible names.
- Filters, tabs, dialogs, drawers and tables use semantic controls or explicit ARIA relationships where custom behavior requires it.
- Focus-visible styling is retained.
- Status text accompanies semantic color.
- Exact notices remain exposed as text rather than inaccessible imagery.

This is a prototype design-system audit, not a claim of complete WCAG conformance. See `docs/PHASE23_ACCESSIBILITY_REPORT.md`.

## Motion and interaction

Motion is limited to short state transitions, loading feedback, drawer/dialog entry and chart updates. Delays do not block financial reading. Reduced-motion preferences are respected by the existing interface conventions where implemented.

## Boundaries

- No new component framework, chart library or design dependency was introduced.
- No backend migration, financial formula, merchant-scoping rule or exact notice was changed for visual convenience.
- Production authentication hardening, real gateway/bank operations, official filings, Gemini configuration exposure and public deployment remain out of scope.
