# Payment failure analytics

Phase 09 failure analytics are intentionally limited to data that actually exists in PostgreSQL.

## Persisted failure data

- The transaction record stores `payment_status = Failed`.
- No gateway failure reason, decline code, issuer code or failure category column is persisted.
- API responses therefore expose `failure_reason = null` for every failed row.
- The only exposed category is `Failure reason not recorded`.
- The failures response includes the note: `Failure reasons are not persisted in the database; only the Failed status is recorded.`

## Explicit non-behavior

- No gateway reason is inferred from amount, method, customer or settlement status.
- No synthetic reason is generated for display, filtering or export.
- Anomaly records are not reinterpreted as payment decline causes.
- The UI does not claim AI verification of any failure explanation.
- Filter chips and selectable options expose only the honest `Failure reason not recorded` category.

## Supported analysis

- Failed count and failure rate in basis points for the selected range and date basis.
- Failed count by payment method.
- Recent failed transactions with payment ID, order ID, customer, amount and timestamp.
- Association with settlement discrepancies through `discrepancy=associated`; this is an association flag, not a cause.
- CSV export of the exact filtered rows with empty `failure_reason` and the literal `Failure reason not recorded` category.

## Interactive behavior

- Clicking a failure category or method card writes the corresponding filter to the URL and refetches authoritative rows.
- Filters, pagination and sorting persist across refresh and browser history.
- Failed subrequests show explicit error states; no fallback success data is substituted.
