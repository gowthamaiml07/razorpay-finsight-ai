# Invoice payment allocation

Phase 10 tracks payments against invoices from persisted records. There is no gateway integration.

## Collection rule

```text
derived collection = linked payment allocations net of linked processed refunds and credit adjustments
```

- Money is integer paise; ratios are integer basis points; no float money math is used.
- Evidence view shows linked records and honest limitations.
- A simulated allocation publishes `invoice.payment_allocated`.
- A credit adjustment publishes `invoice.credit_adjusted`.
- Events are committed after the database transaction and published through the existing outbox/SSE path.

## Controlled paid scenarios

Created on 2026-11-26:

| Scenario | State | Invoice ID | Invoice number | Linked transaction |
| --- | --- | --- | --- | --- |
| C | paid | `5ac40506-354a-4c46-b8ae-9817588c47ee` | `INV-P10B-170204-C` | — |
| D | paid with processed refund | `1836d47d-334f-4d7e-ba42-81ad6544a0cc` | `INV-P10B-170204-D` | `0d07808f-744a-4e07-877d-e51501eaf473` |

## Related routes

- `GET /api/v1/invoices/{invoice_id}/payments`
- `GET /api/v1/invoices/{invoice_id}/evidence`
- `POST /api/v1/invoices/{invoice_id}/simulate-payment`
