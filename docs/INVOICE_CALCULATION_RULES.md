# Invoice calculation rules

Phase 10 invoice figures are database-backed and returned through versioned APIs. No browser-side floating-point arithmetic is used for financial figures.

## Money and ratios

- Monetary values are integer paise.
- Ratios are integer basis points.
- No float money math is used.

Summary KPI keys are `total_invoices`, `billed_paise`, `collected_paise`, `outstanding_paise` and `overdue_paise`. Metric keys are `paid_invoices`, `issued_invoices`, `overdue_invoices`, `cancelled_invoices`, `collection_rate_bps` and `average_invoice_paise`.

## GST and line totals

```text
item net = quantity*unit_price_paise - discount_paise
tax = round_half_up(net*tax_rate_bps/10000)
line total = net + tax
invoice billed = sum line totals
```

`round_half_up` is deterministic. Full tax compliance is not implemented.

## Derived collection

```text
derived collection = linked payment allocations net of linked processed refunds and credit adjustments
```

The evidence view shows linked records and honest limitations. There is no gateway integration.

## Aging

- Aging buckets are based on the Asia/Kolkata due date; storage is UTC.
- Overdue covers only unpaid/partial invoices past due.
- Paid and cancelled invoices are excluded.
- There is no `collection_status` filter, no `min_outstanding_paise` filter and no `overdue=yes|no|all` filter.

## PDF boundary

The PDF endpoint renders deterministic development output using `reportlab==4.4.4`. It is labelled synthetic/demo and is not a tax invoice or legally compliant document.
