# Hallucination guard architecture

Application version: `1.0.0-phase22`. Migration: `a22b1c2d3e4f` (down revision `f21a1b2c3d4e`). Guard version: `phase22-guard-v1`.

Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.

## Purpose

Phase 22 adds a deterministic, merchant-scoped verification layer that inspects already-generated financial explanations. It does not generate answers, retrieve new evidence, calculate new financial totals, or modify authoritative records. The assistant, RAG and Gemini components from Phases 19–21 remain the only generation, retrieval and calculation paths; the guard is a reviewer of their structured output.

The guard answers one question: can each financial claim in a response be supported by the evidence and calculation trace supplied with that response? It can remove or block unsupported text, but it cannot prove that all evidence was supplied or that a generated explanation is universally correct.

## Pipeline

1. A structured response arrives from `assistant.complete_message`, `rag.answer`, `ai.generate` or `ai.stream` integration points, or from an authorized manual `POST /api/v1/guard/validate`.
2. `GuardValidationIn` normalizes bounded input. Merchant context comes from the authenticated session; a browser-supplied `merchant_id` is ignored.
3. `_extract_claims` converts findings, monetary values, chart values and answer sentences into claims with integer-paise values and evidence references.
4. `_prepare_evidence` normalizes evidence text, tokens and integer-paise amounts, and marks evidence authorized only when its merchant matches the server context.
5. `_check_citations` resolves each citation against supplied evidence and records validity, relevance, authority, verification status and period status.
6. `_find_conflicts` detects critical integrity conflicts such as cross-merchant evidence, prompt injection, duplicate deductions, reversed adjustment signs, invalid calculation traces and conflicting authoritative values.
7. `_validate_claims` assigns claim statuses, expected/actual paise, reason codes and severities using authoritative evidence and immutable rules.
8. `_validate_core` computes coverage, decision, answer status, limitations, repaired response and metrics.
9. `GuardService.validate` persists merchant-scoped runs, claims, citations, conflicts and audit events, then records committed-outbox events after commit.
10. The UI shows a review-only trust panel on assistant responses and a `/guard` workspace with URL-persisted views.

## Persistence

Migration `a22b1c2d3e4f` adds `guard_validation_runs`, `guard_claims`, `guard_citation_checks`, `guard_conflicts`, `guard_audit_events`, `guard_policies`, `guard_evaluation_runs` and `guard_evaluation_cases`. Every merchant-owned table carries `merchant_id`. Foreign validation IDs resolve to HTTP 404 rather than another tenant's data.

## Integrity model

- Monetary amounts are integers in paise. Text amounts are parsed with `Decimal` and `ROUND_HALF_UP`; floats are never the authoritative storage type.
- Critical integrity rules are immutable: integer-paise exactness, INR currency integrity, no cross-merchant evidence, citation relevance, no double counting, no fabricated records, prompt-injection containment and authoritative calculation primacy.
- Only explicitly bounded policy limits are editable by owner/admin roles, and each creates a new active policy version.
- Evidence from unverified, rejected, review or explicitly untrusted sources cannot support a claim.
- The final decision is advisory: `ALLOW_SUPPORTED`, `ALLOW_WITH_LIMITATIONS`, `REQUIRE_CLARIFICATION`, `REQUIRE_CONFLICT_DISCLOSURE`, `ABSTAIN`, `BLOCK_UNAUTHORIZED` or `BLOCK_INVALID_RESPONSE`.

## Boundaries

The guard does not implement embeddings, a second RAG engine, real payment/refund/settlement operations, official filings, production authentication hardening, Gemini credential exposure or public deployment. Browser screenshots and full Playwright verification were completed separately with 256 passed, 52 skipped and 0 failed; evidence is in `storage/logs/phase22_full_e2e_final_retry.log` and `storage/screenshots/phase22/`.
