# Phase 18 document-to-financial matching

> Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice.

Matching version is `phase18-matching-v1`. It connects extracted document fields to existing authoritative financial records without changing those records. PostgreSQL remains the source of truth; payments, settlements, invoices, refunds, tax records and reconciliation results are read-only inputs to this stage.

## Matching order

1. **Exact identifiers first.** Normalized invoice numbers, settlement IDs, payout IDs, refund IDs, payment references and GST identifiers are looked up within the authenticated merchant's records. Exact identifier matches are ranked above all heuristics.
2. **Composite candidates.** When no exact identifier is found, candidates are searched using amount plus date, amount plus reference, or date plus reference. Amounts are compared as integer paise, never floats.
3. **Deterministic ranking.** Candidate score, rule name and tie-break order are persisted. Ambiguous or equal-ranked candidates remain multiple candidates for human review rather than being forced into a single match.
4. **Evidence classification.** Each relationship records why it is trusted or uncertain using the shared Phase 17 classifications.

Cross-tenant matching is impossible because queries are scoped by server-controlled `merchant_id`. A guess for another merchant's identifier cannot produce a candidate. Untrusted document text cannot add identifiers to the server's authorization context or request external services.

## Stored output

Matching stores candidate records, chosen candidate if unambiguous, deterministic score, rule path, source field citations and evidence classification. It also stores unmatched fields and reconciliation differences as findings. The `/documents/{documentId}/financial-matches` endpoint exposes these outputs; the detail UI shows candidates beside the extracted field and the original record summary.

Evidence classifications reused from Phase 17 are exactly:

| Classification | Meaning in matching |
| --- | --- |
| `recorded_financial_value` | Value copied from an authoritative financial record |
| `deterministically_calculated_value` | Value calculated by a versioned Phase 18 or Phase 17 rule |
| `historical_comparison` | Comparison against prior-period records |
| `statistical_estimate` | Statistical estimate; limited use and labeled as such |
| `missing_evidence` | Required evidence absent; not inferred |
| `explicit_assumption` | Assumption stated explicitly for review |

Matching never writes to a financial table, never creates a payment/refund/settlement, never changes tax records and never issues bank or Razorpay instructions. A review decision changes only document review state, notes and audit records.

Final verification must prove repeat-run determinism, exact-identifier precedence, correct integer-paise comparison, ambiguity handling, tenant isolation, complete evidence classification coverage and zero financial-record mutations after processing or review.
