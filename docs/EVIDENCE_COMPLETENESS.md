# Evidence completeness

Application version: `1.0.0-phase22`. Migration: `a22b1c2d3e4f` (down revision `f21a1b2c3d4e`). Default minimum coverage: 5000 basis points.

Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.

## Coverage formula

Financial claims are claims whose status is not `NOT_APPLICABLE`.

`evidence_coverage_bps = supported_financial_claims * 10000 / financial_claims`

When there are no financial claims, coverage is 10000 if evidence was supplied and 0 otherwise. The value is constrained to `0..10000` by database check constraint and returned as an integer basis-point value.

## Completeness signals

The guard records:

- `claims_total` and `claims_by_status`;
- `unsupported_claims_removed`;
- `amounts_checked` and `citations_checked`;
- `conflicts_detected`;
- `invalid_citation_count`;
- `issue_codes`;
- `min_evidence_coverage_bps` from the active policy.

Limitations are added when evidence conflicts, evidence is stale, unsupported claims were removed, no evidence was supplied for financial claims, or recommendations are present.

## Abstention threshold

If unsupported claims exist and coverage is below the policy minimum, the decision is `ABSTAIN`. The default minimum is 5000 bps and is bounded to 0–10000 by owner/admin policy updates. Lowering the threshold makes abstention less likely; it does not make unsupported claims authoritative.

## Dashboard rollups

`GET /guard/summary` reports `average_coverage_bps`, `unsupported_claims_removed`, `conflicts_detected`, `critical_failures` and period-aware trend buckets. These are derived from persisted guard validation rows, not from independent generated totals.

## Boundaries

Coverage measures the share of claims matched to supplied evidence. It does not measure whether the supplied evidence set is complete, current beyond the checks described elsewhere, or correct in an external system.
