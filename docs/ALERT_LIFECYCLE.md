# Alert lifecycle

> Synthetic financial data. Alerts and anomaly detections are deterministic demonstrations for review and are not confirmed fraud, financial loss or compliance findings.

Alert statuses are `open`, `acknowledged`, `under_review`, `resolved`, `dismissed` and `snoozed`. Severity levels are `critical`, `high`, `medium`, `low` and `info`.

## Allowed transitions

- `open -> acknowledged`
- `acknowledged -> under_review`
- `under_review -> resolved | dismissed`
- `resolved -> reopened as open`
- `dismissed -> reopened as open`
- `open -> snoozed` until a stored `snooze_until` timestamp

Every transition writes a merchant-scoped lifecycle event and a committed-outbox domain event. Review notes are append-only and show authoring time in Asia/Kolkata while storage remains UTC.

## Notifications

A new alert creates one unread notification. Read and read-all actions change only notification state. A bounded `trigger_type="test"` detection reuses an existing alert when the entity is already represented and marks its notification unread; it does not insert a duplicate financial alert.

## Integrity

Lifecycle actions never change transaction, settlement, refund, invoice, tax, report or simulation records. Reopening preserves the original detection evidence and adds a new lifecycle event. CSV exports reflect the current authoritative explorer query and include the exact synthetic-data notice.
