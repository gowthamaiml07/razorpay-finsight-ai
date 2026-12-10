# Phase 17 permissions

> Synthetic financial data. Reconciliation results are deterministic demonstrations for review and do not represent confirmed financial loss, fraud, official filings or real financial corrections.

Authorization is deny-by-default and merchant-scoped. Owners/admins may run reconciliation, review results, add notes and export. Analysts may read reconciliation data and exports where explicitly granted. Viewers cannot access the reconciliation workspace or API and receive `403`. Browser-supplied merchant identifiers are ignored; tenant context comes from the authenticated session. All unsafe methods require first-party CSRF and origin checks.
