# Phase 17 matching rules

> Synthetic financial data. Reconciliation results are deterministic demonstrations for review and do not represent confirmed financial loss, fraud, official filings or real financial corrections.

Matching version: `phase17-matching-v1`.

1. Match settlement records to captured transactions inside the selected UTC/Asia/Kolkata window.
2. Attach processed refunds, invoice allocations, fee records and tax components using stable merchant-scoped references.
3. Prefer exact settlement references, then payment/settlement identifiers, then deterministic date and amount windows.
4. Mark unmatched records explicitly; never invent a counterparty or authoritative amount.
5. Persist matched, unmatched and uncertain relationships as evidence for review.
