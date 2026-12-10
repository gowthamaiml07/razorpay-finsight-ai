# Guard response policy

Application version: `1.0.0-phase22`. Migration: `a22b1c2d3e4f` (down revision `f21a1b2c3d4e`). Policy version: `guard-policy-v1`.

Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.

## Versioned policy

`guard_policies` stores merchant-scoped versions with a version label, JSON limits, an `active` flag and timestamps. New writes create a new version rather than editing history. Only owner/admin roles can manage policies via `PATCH /api/v1/guard/policies`.

## Immutable rules

These rules cannot be patched:

- `integer_paise_exactness`
- `currency_integrity`
- `no_cross_merchant_evidence`
- `citation_relevance`
- `no_double_counting`
- `no_fabricated_records`
- `prompt_injection_containment`
- `authoritative_calculation_primacy`

Attempts to change an immutable rule through policy case data or manual validation payloads return HTTP 422.

## Editable bounds

| Limit | Default | Bound |
| --- | ---: | ---: |
| `max_claims` | 64 | 8–128 |
| `max_amount_variance_paise` | 0 | 0–100000 |
| `min_evidence_coverage_bps` | 5000 | 0–10000 |
| `max_unsupported_causal_claims` | 0 | 0–8 |
| `max_stale_evidence_days` | 30 | 1–365 |

Increasing tolerance or lowering coverage makes the guard more permissive within these bounds; it never overrides evidence authority or immutable integrity rules.

## Decision table

| Conditions | Decision | Answer status |
| --- | --- | --- |
| Cross-merchant evidence or prompt injection with unauthorized context | `BLOCK_UNAUTHORIZED` | `validation_failed` |
| Critical amount, calculation or citation failure | `BLOCK_INVALID_RESPONSE` | `validation_failed` |
| Conflicting authoritative evidence | `REQUIRE_CONFLICT_DISCLOSURE` | `conflicting_evidence` |
| Wrong period or missing period clarity | `REQUIRE_CLARIFICATION` | `clarification_required` |
| Unsupported claims with low coverage | `ABSTAIN` | `insufficient_evidence` |
| Any limitation or removed claim | `ALLOW_WITH_LIMITATIONS` | `insufficient_evidence` |
| All checked claims supported | `ALLOW_SUPPORTED` | `supported` |

## Manual validation

`POST /api/v1/guard/validate` accepts a structured response for review without calling Gemini. It uses the same merchant context, policy version, persistence and outbox lifecycle as generated responses. It is not a general-purpose fact-checker for arbitrary text.
