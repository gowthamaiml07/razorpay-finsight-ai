# Financial claim schema

Application version: `1.0.0-phase22`. Migration: `a22b1c2d3e4f` (down revision `f21a1b2c3d4e`). Schema: `backend/app/schemas/guard.py`.

Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.

## Claim object

`GuardClaimOut` stores one persisted claim per validation run:

| Field | Meaning |
| --- | --- |
| `id` | Stable claim identifier. |
| `claim_type` | One of the 13 declared claim types below. |
| `text` | Bounded source sentence, finding label or monetary statement. |
| `status` | Evidence-support outcome from the declared status literals. |
| `reason_code` | Machine-readable cause such as `fabricated_amount`, `wrong_period` or `unsupported_causal_claim`. |
| `severity` | `info`, `warning` or `critical`. |
| `value_paise` | Parsed claim amount as an integer, when applicable. |
| `expected_paise` | Authoritative integer-paise value from evidence, when a comparison was possible. |
| `currency` | Currency token; INR is the only accepted currency for financial claims. |
| `evidence_refs` | Supplied evidence IDs linked to the claim. |
| `citation_refs` | Citation IDs resolved from evidence references or claim text. |
| `period` | Requested financial period as a bounded JSON object. |
| `detail` | Non-authoritative diagnostic fields such as parsed count, status or identifier. |

All `*_paise` fields are integers by schema and database constraint. Timestamps are stored in UTC and displayed in Asia/Kolkata by the frontend.

## Claim types

`monetary_amount`, `transaction_count`, `percentage`, `financial_identifier`, `date`, `financial_period`, `recorded_status`, `financial_comparison`, `derived_calculation`, `document_statement`, `causal_explanation`, `recommendation`, `general_explanation`.

Explicit `kind` values from findings are honored when they are in this set. Otherwise classification follows a deterministic precedence: money, financial identifier, percentage, count, financial period, calendar date, recorded status, comparison, document statement, causal explanation, recommendation, derived calculation, then general explanation. The default `max_claims` limit is 64 and is bounded to 8–128 by policy.

## Claim statuses

`SUPPORTED`, `PARTIALLY_SUPPORTED`, `UNSUPPORTED`, `CONTRADICTED`, `INSUFFICIENT_EVIDENCE`, `STALE_EVIDENCE`, `INVALID_CITATION`, `INVALID_CALCULATION`, `UNAUTHORIZED_EVIDENCE`, `NOT_APPLICABLE`.

`PARTIALLY_SUPPORTED` is part of the declared contract for compatibility. The current deterministic engine does not assign it; partial support is surfaced as `ALLOW_WITH_LIMITATIONS` with removed unsupported claims and explicit limitations. Recommendations and general explanations are marked `NOT_APPLICABLE` because they are not authoritative financial facts.

## Evidence and citation inputs

Evidence objects carry `evidence_id`, optional source metadata, excerpt/assertion, optional `merchant_id`, integer `amount_paise`, currency, period bounds, verification status, authority label, financial references and an `untrusted` flag. Citation objects carry `citation_id`, `evidence_id`, source reference, assertion and optional merchant context. Browser-supplied merchant IDs are ignored during authorization; they are used only to detect forgery attempts.

The schema is intentionally bounded: answers, explanations, findings, monetary values, evidence, citations and chart arrays have explicit maximum lengths. This keeps validation deterministic and prevents unbounded payloads from exhausting the request path.
