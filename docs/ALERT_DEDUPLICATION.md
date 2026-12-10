# Alert deduplication

> Synthetic financial data. Alerts and anomaly detections are deterministic demonstrations for review and are not confirmed fraud, financial loss or compliance findings.

Phase 14 deduplicates findings at two levels:

1. A stable fingerprint: `category | entity_type | entity_id | window_start`, with a model version suffix where applicable.
2. A legacy entity constraint `(merchant_id, alert_type, entity_id)` that prevents duplicate alerts for the same financial object.

When a fingerprint or legacy entity match exists, the service increments `occurrence_count`, updates `last_occurred_at`, records new evidence and applies the rule cooldown. It does not create a second alert row.

## Test triggers

`trigger_type="test"` appends a fresh token to the fingerprint so preview runs are distinguishable, but the legacy entity lookup still prevents duplicate alert rows. If the entity already has an alert, the test run marks the associated notification unread and emits an `alert.updated` invalidation event. This gives E2E a reliable unread-notification signal without changing financial records or violating the unique entity constraint.

## Cooldown

Cooldown is derived from the rule's configured minutes and the prior `last_occurred_at`. Suppressed detections are recorded as occurrences/events without extra notifications. This prevents repeated SSE-driven refetches from producing alert storms while preserving the audit trail.
