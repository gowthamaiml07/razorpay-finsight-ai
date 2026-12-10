# Tax compliance limitations

Phase 12 is an accountant-review readiness workspace built on synthetic PostgreSQL data. It does not perform statutory computation, verification or submission.

> Synthetic financial data. Tax summaries are informational and intended for accountant review. They are not official GST returns or tax advice.

## Product boundaries

- No GST return is prepared, validated against a tax authority, signed or submitted. `filing_submission` remains `unavailable` in the legacy filing checklist.
- No official e-invoice or e-waybill is generated, cancelled or transmitted.
- Place of supply, reverse charge, input tax credit eligibility, HS/SAC classification, taxpayer registration status and jurisdiction are not modelled.
- Anomalies, reconciliation checks, data-quality checks and insights are deterministic rules, not AI findings or human verification.
- Credit adjustments are read-only; no tax effect is inferred from them.
- Settlement header GST is authoritative and item GST is evidence only; the two are never summed into a double-counted total.
- All money is integer paise; rates and readiness are integer basis points. No floating-point money arithmetic is used.

## Data boundaries

- Records are labelled synthetic. Simulated payments, refunds, settlements and invoices are clearly distinguished from deterministic seed data.
- The assistant remains explicitly development/not configured; no Gemini answer or RAG citation is presented as verified.
- Evidence links cite persisted rows and committed `financial_events`; they are not external proofs.
- The live development database had no multi-allocation payment at handoff, so that no-double-count rule was verified by backend regression tests and uniqueness checks rather than claimed as a live-browser scenario.
- `design-references/` had no reference screenshots; screenshot pixels were not read by this model, so human visual review remains recommended.

## Technical boundaries

- The legacy `/summary`, `/trends`, `/breakdown`, `/reconciliation` and `/filing-checklist` endpoints remain for backwards compatibility and are slower than the new SQL-backed workspace sections. `filing_checklist` is the documented bottleneck with local p95 `11573.57 ms`.
- A local FastAPI baseline contributes roughly two seconds of request overhead, so the measured p95 values are not production-grade latency guarantees.
- The hidden alias `/api/v1/tax/compliance/...` exists for compatibility and is excluded from OpenAPI.
- Pytest emits a non-fatal Starlette deprecation warning; unit-test tooling may emit a non-fatal configuration warning.
- PostgreSQL credentials, Redis credentials and `GEMINI_API_KEY` are backend-only and never placed in `NEXT_PUBLIC_*` variables or browser bundles.

## Explicitly out of scope

No production authentication, public deployment, real Razorpay/gateway/bank operations, real refund payouts, real GST filing/submission, official e-invoice/e-waybill integration, legal or tax advice, Gemini/RAG answers, or Phase 13 implementation. Phase 13 was not started.
