# Phase 24.1B response quality evaluation

The isolated matrix records block choices, model origin, validation decision, timings and envelope size for representative conversational and financial scenarios. See the test report for observed outcomes and the live report for generated and fallback responses.


## Reproduce

Run the isolated runner with phase24-1b.spec.ts. The fixture restores a copy of the development dataset, verifies both loopback listener identities, and uses an independent read-only SQL amount check. The browser suite checks the same monthly amount at each depth and verifies that the persisted earlier envelope retains its original cutoff and value.

| Scenario | Expected presentation |
| --- | --- |
| Greeting and settlement definition | One natural paragraph and zero model requests |
| Current revenue and follow-up period comparison | Citation-linked metric and ordered comparison table |
| Lower payout and selected settlement | Signed calculation inputs and payout formula |
| Thirty-day revenue trend | Valid line-chart specification and accessible table fallback |
| Failed transactions | Bounded table and payment-detail navigation |
| Refunds by payment method | Processed totals grouped into a comparison table |
| Unknown amount and executable markup | Safe, deterministic explanation |
| Selected invoice | Qualitative, document-grounded Gemini explanation and authorized citation |
| Unavailable document reference | HTTP 422 before financial retrieval |
| Malformed blocks | Rejected by the typed contract or withheld as a safe fallback |
