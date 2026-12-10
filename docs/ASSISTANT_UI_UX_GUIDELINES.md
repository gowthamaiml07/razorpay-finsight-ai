# Assistant UI/UX guidelines

> Synthetic financial data. Assistant responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase21`. Routes: `/assistant` and `/assistant/{conversation_id}`.

## Visual system

Use the existing semantic tokens: sidebar `#0B1428`, primary `#2563EB`, text `#0F172A`, secondary text `#64748B`, background `#F5F7FB`, surface/border `#FFFFFF`/`#E2E8F0`, AI accent `#6366F1`, success `#059669`, warning `#D97706`, error `#DC2626`. Keep 8px spacing, 10–12px radii, thin borders, restrained shadows, and tabular numbers for all money.

The exact Phase 21 notice appears in a `role="note"` block with `data-testid="assistant-synthetic-notice"` on every persistent assistant view. Never replace it with a shorter disclaimer.

## Workspace layout

- Top: four mini KPI cards from `/assistant/summary` with tabular values.
- Navigation: Conversation, Activity, Saved, Diagnostics buttons driven by `?view=...`.
- Main grid: conversation list (240px), chat/middle pane (`minmax(0,1fr)`), response evidence (320px) at `xl`.
- `lg` hides the left list behind a Conversations sheet; below `xl` the evidence panel moves to a Details sheet.
- Mobile uses stacked layout, scrollable panes, and no horizontal overflow at 390px.
- Tablet `1024x768` keeps the main pane bounded and moves side panels into sheets.

## Role-aware behavior

| Capability | Permission | UI rule |
| --- | --- | --- |
| Read conversations/evidence | `assistant:read` | Without it, show “Assistant access is restricted” and no transcripts. |
| New/send/stream/regenerate/feedback/save/cancel | `assistant:converse` | Disable inputs and actions; explain read-only role in placeholder. |
| Pin/archive/delete | `assistant:manage` | Only show controls for Owner/Admin. |
| Summary/diagnostics | `assistant:diagnostics` | Hide/disable diagnostics tab for Viewer. |

Backend denials remain authoritative; disabled controls are only a usability layer. Failed requests surface errors/toasts and never show local fake answers.

## Conversation view

- User messages are primary-tinted bubbles with IST timestamps.
- Assistant cards show status badge, version, review-only content, answer summary, findings with signed paise, integer-paise calculation trace, citation chips, missing evidence/conflicts, follow-ups, and model/cutoff metadata when available.
- Status colors: `supported` success; `partially_supported`, `insufficient_evidence`, `clarification_required` warning; `conflicting_evidence`, `provider_unavailable`, `validation_failed` danger; `processing` AI accent; `cancelled` neutral.
- Actions: Helpful, Not helpful, Save/Unsave, Regenerate, Evidence.
- Empty state offers three deterministic suggested questions and an explicit evidence-grounded explanation.

## Streaming and cancellation

Default mode is `stream`; single-response mode remains available. While streaming, show the live stage with underscores replaced by spaces and a truncated request ID. Stages are the six backend stage names. Cancel calls the request cancellation endpoint and aborts the browser fetch; terminal `cancelled` and `error` states are visible as toasts/status.

Do not render token-level progress as verified financial data. Only committed messages and authoritative calculations are displayed as records.

## Evidence panel

Use tabs: Evidence, Math, Charts, Context.

- Evidence shows merchant-scoped citations with verification badges and internal source links; unverified evidence is labelled Review.
- Math shows `calculation_version`, authority, each signed paise entry, formulas, and residual.
- Charts use `AssistantChartCard` with deterministic Recharts bars, tabular data tables, and limitations; never invent missing series.
- Context shows active anchors, backend-controlled version, provider model, mutation-tool state, hidden-reasoning state, and capabilities.

## Activity, saved, diagnostics

Activity presents append-only audit rows for action, conversation, message, and IST timestamp. Saved responses are review-only retained records with message ID and timestamp. Diagnostics shows counts, latency averages, prompt/calculation versions, bounds, limitations, and advertised tool badges. Empty states are explicit; no placeholder totals are generated client-side.

## Legacy playground

`/assistant` preserves the Phase 19 `AssistantPanel` behind `data-testid="legacy-assistant-playground"`. Keep its Phase 19 notice, AI status badge, suggested questions, citation architecture, refund/alert/anomaly context, RAG status, and “development/not configured” behavior when Gemini is unavailable. Do not remove it in favor of the new workspace.

## Accessibility and responsive checks

- Use semantic buttons, labels, `aria-label` for textarea/selects, and `role="note"` for notices.
- Keep touch targets usable on mobile; sheets close with Escape and expose dialog semantics.
- Use `break-all`/`truncate` for IDs and references; use `min-w-0` in grid children to avoid clipping.
- Verify `/assistant?view=...` at 1440x900, 390x844, and 1024x768 with no horizontal overflow, console errors, page errors, or failed requests.

## Accuracy caveats

- The documented view IDs are `conversation`, `activity`, `saved`, and `diagnostics`; no `chat`, `history`, or `feedback` view IDs exist in the current view-state module.
- The literal `ctx=refund:...` URL token is not parsed; legacy refund context uses `refund_id` and `reference` query parameters.
- Screenshot pixel inspection is unreliable in this environment; DOM assertions and bounded-layout checks are the recorded verification method.
