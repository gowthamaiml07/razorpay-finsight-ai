# Settlement evidence model

Phase 08 evidence is deterministic and authoritative. It is not Gemini verification and never claims AI-validated accuracy.

## Evidence sources

- Settlement record: reference, UTR, status, dates, amounts and data source.
- Breakdown: gross, refunds, fees, GST and signed adjustments.
- Allocated transactions: merchant-scoped transaction rows and settlement items.
- Refunds: refund rows deducted from allocated captured transactions.
- Adjustments: signed correction records.
- Timeline: authoritative lifecycle timestamps from settlement and linked records.
- Committed financial events: outbox-derived events keyed by settlement ID or settlement reference.

## Linking rules

- Event evidence matches `entity_id == settlement.id` OR `entity_id == settlement.settlement_reference`.
- All linked records carry the server-controlled `merchant_id`.
- Missing evidence lowers the reconciliation class to `insufficient_evidence` or `requires_review`; it does not trigger fake totals.
- Simulated evidence retains `data_source=simulation` and is labelled in the UI.

## Presentation rules

- The `Financial Evidence` tab shows discrepancy analysis, evidence citations, verification state and source metadata.
- Citation-style rows identify record type, identifier, timestamp and source; they do not imply human or AI approval.
- Generated explanations remain out of scope for Phase 08.
- Failed subrequests show explicit error states; no synthetic evidence is substituted.

## Live updates

- Settlement evidence queries share the single SSE stream with the rest of the app.
- A committed settlement or anomaly event invalidates relevant evidence/detail query families after the debounce window.
- The browser refetches authoritative evidence rows; event payloads are never rendered as evidence themselves.
