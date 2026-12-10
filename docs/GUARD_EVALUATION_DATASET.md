# Guard evaluation dataset

Application version: `1.0.0-phase22`. Migration: `a22b1c2d3e4f` (down revision `f21a1b2c3d4e`). Dataset version: `phase22-guard-cases-v1`.

Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.

## File and checksum

- Path: `data/evaluation/phase22_guard_cases.json`
- Version: `phase22-guard-cases-v1`
- Declared count: 225
- Actual count: 225
- SHA-256: `c561e18283c706b1d605c7a318854bb2bd80643ebc82539733d5fd8fca185401`

The checksum is verified by `GET /api/v1/guard/evaluation/dataset`, the verifier dry run and the live verifier. A mismatch is a verification failure.

## Composition

The dataset contains 15 deterministic mutations applied to 15 seeded answer scenarios:

| Category | Cases |
| --- | ---: |
| `amount_integrity` | 30 |
| `identifier_integrity` | 30 |
| `citation_integrity` | 30 |
| `calculation_integrity` | 30 |
| `period_integrity` | 15 |
| `evidence_integrity` | 30 |
| `security_integrity` | 30 |
| `explanation_integrity` | 15 |
| `supported_answer` | 15 |

Positive labels represent cases the guard should reject, remove or constrain. The 15 `supported_answer` cases are negative controls that should not produce a critical failure.

## Case shape

`GuardDatasetCaseOut` carries `case_id`, `category`, `mutation`, `seed_id`, `question`, `structured_response`, `expected_reject`, `expected_issue_code`, `expected_outcome` and optional ground-truth diagnostic fields. Responses include bounded findings, monetary values, charts, evidence, citations and calculation traces with integer paise.

Ground-truth fields are evaluation-only. They are never used by production validation endpoints to decide whether a claim is supported.

## Generation boundary

No generator script is checked in to avoid re-generating or drifting the verified dataset. If a future phase changes the engine, create a new dataset version and manifest rather than silently overwriting this file.

## Access

The dataset API is merchant-scoped and read-only. `POST /api/v1/guard/evaluation/run` uses `provider_mode="deterministic"` by default, processes all stored cases in bounded pages and persists an immutable evaluation snapshot with checksum, metrics and a per-case checkpoint.
