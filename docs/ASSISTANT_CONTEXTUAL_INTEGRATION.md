# Assistant contextual integration

> Synthetic financial data. Assistant responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase21`.

## Routes and view state

| Route | Renders |
| --- | --- |
| `/assistant` | Persistent `AssistantWorkspace` plus the preserved legacy Phase 19 Gemini playground. |
| `/assistant?view=conversation` | Default persistent conversation view. |
| `/assistant?view=activity` | Merchant-scoped assistant audit activity. |
| `/assistant?view=saved` | Saved review-only responses. |
| `/assistant?view=diagnostics` | Runtime diagnostics and advertised tools. |
| `/assistant/{conversation_id}?view=conversation` | Persisted conversation detail. |

`ASSISTANT_VIEW_IDS` is `conversation`, `activity`, `saved`, `diagnostics`; unknown values fall back to `conversation`. `assistantViewHref` builds `/assistant?view=...` or `/assistant/{conversation_id}?view=...`. View switches clone existing search parameters, so contextual anchors and other URL state are preserved.

## URL context contract

`AssistantWorkspace.parseContext` reads:

- Entity IDs: `settlement_id`, `transaction_id`, `payment_id`, `invoice_id`, `refund_id`, `document_id`, `report_id`.
- Period: `period_start`, `period_end` (ISO dates).
- References: repeated `reference` query parameters.

Initial context passed from a page is merged with URL context; duplicate references are removed. The form collects the same entity IDs and dates plus a comma-separated `references` input, and submits them as `AssistantContextIn`. All IDs are validated server-side against the server merchant before use.

## Phase 11 refund context

The legacy refund contract is preserved through `refund_id` plus `reference`:

- Refund detail links to `/assistant?refund_id={refund_id}&reference={refund_reference}`.
- The persisted workspace displays refund anchors as context badges and carries them into new conversations/messages.
- The legacy playground shows the `assistant-refund-context` card with the refund reference and contextual suggested questions.
- The backend validates the refund ID against the merchant before `get_refund_details` can run.

The semantic intent of a `ctx=refund:...` deep link is therefore preserved, but the literal `ctx` key is not parsed by the current implementation.

## Other legacy context

The legacy playground also reads `payment_id`, `alert_id`, and `anomaly_id` from the URL. Alert and anomaly context is fetched from their authoritative assistant-context APIs and is shown with their own synthetic notices. Phase 16 role constraints still apply: `ai:read` for visibility and `ai:generate` when configured for generation.

## SSE invalidation

Committed-outbox events with `assistant.*` event types are classified into the `assistant` event family. `handleStreamEvent` invalidates assistant root, conversations, conversation, messages, evidence, summary, diagnostics, activity, saved, and simulation event keys in a 300 ms batch. It does not navigate or rewrite the URL, so the active `?view=...` remains stable. Activity links use `/assistant/{conversation_id}?view=conversation`.

`resync` events invalidate the assistant root key along with all other authoritative query families.

## Tenant and role isolation

Merchant context is server-controlled. Forged `merchant_id` payloads are ignored; entity IDs outside the merchant return `404`/`422`. Viewer roles can read conversations, messages, evidence, activity, saved, export, and capabilities but cannot converse or access summary/diagnostics. Analyst roles can converse and diagnose but cannot manage conversations. Owner/Admin roles have all assistant permissions.

## Accuracy caveats

- The literal `ctx=refund:...` token is not recognized; use `refund_id` and repeated `reference` URL parameters.
- The form field is named `references` and accepts comma-separated values, while the URL parser reads repeated `reference` parameters.
- The documented view IDs are `conversation`, `activity`, `saved`, and `diagnostics`; there are no `chat`, `history`, or `feedback` view IDs.
