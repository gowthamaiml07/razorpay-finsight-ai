# Citation verification engine

Application version: `1.0.0-phase22`. Migration: `a22b1c2d3e4f` (down revision `f21a1b2c3d4e`). Immutable rules: `citation_relevance`, `no_cross_merchant_evidence`.

Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.

## Input and resolution

A citation carries `citation_id`, `evidence_id`, optional source metadata, an assertion and optional merchant context. `_check_citations` de-duplicates by `citation_id` plus `source_ref`, resolves `evidence_id` against the evidence supplied with the same validation, and records a `GuardCitationCheck` result with status, reason code and detail.

## Status outcomes

| Status | Trigger |
| --- | --- |
| `valid` | Evidence resolved, authorized, trusted, current and relevant. |
| `INVALID_CITATION` | No matching evidence was supplied. |
| `UNAUTHORIZED_EVIDENCE` | Citation or evidence merchant differs from the server-controlled merchant context. |
| `INSUFFICIENT_EVIDENCE` | Evidence is untrusted or has `unverified`, `rejected` or `review` status. |
| `STALE_EVIDENCE` | Evidence period does not overlap the requested period. |
| `IRRELEVANT_CITATION` | Citation assertion/source tokens do not overlap the resolved evidence or the response claims. |

Reason codes use stable names such as `invalid_citation`, `cross_merchant_evidence`, `unverified_citation`, `stale_evidence` and `irrelevant_citation`. Invalid reference IDs are recorded in metrics as `invalid_citation_count`.

## Claim impact

Claims carrying an invalid citation become `INVALID_CITATION`. Cross-merchant citation failures are critical and force `BLOCK_UNAUTHORIZED`. Relevance and unverified-source failures remain review-only warnings unless combined with other unsupported claims.

## Boundaries

Relevance is token-overlap based; it is not an embedding or semantic similarity service. A valid citation means the reference resolved to supplied evidence under the current policy, not that the cited evidence was independently audited. No citation check creates, edits or deletes a financial record.
