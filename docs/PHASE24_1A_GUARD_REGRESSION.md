# Phase 24.1A Guard regression

Regression coverage includes signed integer paise in plain paise, INR and rupee-symbol formats, complete calendar dates, exact amount mismatches, cross-merchant evidence, malformed or fabricated fact IDs, unsupported model conclusions, and a bounded correction with deterministic fallback. The structured candidate and the fallback each require a current Guard decision. Legacy Guard checks continue to run.

See the final sign-off for observed suite counts.

The signed paise and date checks ran in the full backend suite of 324 passing tests. A real persistence regression additionally verifies valid structured prose, a linked citation and the Guard decision through the Assistant API.
