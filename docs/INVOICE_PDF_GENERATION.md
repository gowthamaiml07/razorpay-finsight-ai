# Invoice PDF generation

Phase 10 exposes `GET /api/v1/invoices/{invoice_id}/pdf`. The invoice is resolved by server-controlled invoice ID; the merchant comes from `settings.demo_merchant_id`.

The endpoint renders a deterministic development PDF using `reportlab==4.4.4`. It is labelled synthetic/demo and is not a tax invoice or legally compliant document.

## Boundaries

- Full tax compliance is not implemented.
- No email or SMS delivery is performed.
- No gateway integration is performed.
- Reminders are recorded locally only; no email or SMS is sent.
- No production authentication or public deployment is added.
