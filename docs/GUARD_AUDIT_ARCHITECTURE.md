# Guard audit architecture

Application version: `1.0.0-phase22`. Migration: `a22b1c2d3e4f` (down revision `f21a1b2c3d4e`). Outbox events include the exact Phase 22 notice.

Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.

## Tables

- `guard_validation_runs`: merchant, source, source reference, answer status, decision, coverage, amounts/citations/conflicts counts, issue codes, critical flag, limitations, question, summary/detailed explanation, repaired response, policy version and metrics.
- `guard_claims`: one claim per run with type, status, reason, severity, integer values, evidence/citation refs, period and detail.
- `guard_citation_checks`: one citation result per run with status, reason and detail.
- `guard_conflicts`: conflicts with severity, expected/actual integer paise and diagnostic detail.
- `guard_audit_events`: bounded merchant-scoped audit trail with event name and summary.
- `guard_policies`: versioned limits and activation state.
- `guard_evaluation_runs` / `guard_evaluation_cases`: deterministic dataset results with checkpoint and per-case outcomes.

Every merchant-owned table has `merchant_id`; all reads are filtered by server-controlled merchant context.

## Lifecycle events

| Event | Trigger |
| --- | --- |
| `guard.validation.completed` | A validation run completes, including manual and provider-integrated runs. |
| `guard.evidence.conflict.detected` | One or more conflicts are found. |
| `guard.response.blocked` | Decision is `BLOCK_UNAUTHORIZED` or `BLOCK_INVALID_RESPONSE`. |
| `guard.response.repaired` | Unsupported claims were removed or a clarification was inserted. |
| `guard.policy.updated` | A new active policy version is created. |
| `guard.evaluation.completed` | A deterministic evaluation run completes. |

Events are written to the committed outbox in the same database transaction as the guard records and published only after commit. SSE consumers receive authoritative invalidation signals, not generated financial answers.

## UI evidence trail

The validation detail route `guard-validation` has tabs for Overview, Claims, Evidence, Citations, Conflicts, Repaired response, Metrics and Audit. `GET /guard/validation/{validationId}/evidence` returns a timeline with audit rows, evidence rows and outbox publication state. Foreign validation IDs return 404.

## Review boundaries

Audit records never contain API keys, database credentials, Redis credentials, hidden prompts, raw stack traces or browser-supplied merchant identity. Events are demonstrations for review, not confirmed fraud, compliance or financial-loss findings. Browser DOM verification of the audit tabs remains pending.
