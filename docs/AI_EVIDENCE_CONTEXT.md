# AI evidence context

> Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase19`.

## Evidence shape

Each evidence ref contains `ref`, `kind`, `label`, `source_path`, `record_id`, `verified`, `amount_paise` and `description`. Authoritative evidence comes from allowlisted PostgreSQL reads and is marked verified. Document-derived evidence is marked unverified and untrusted.

## Assembly

- Evidence is selected before generation based on category and optional document ID.
- Evidence refs are deduplicated by `ref`.
- The gateway cap is the merchant `evidence_limit` (1–20; default 8) during preparation.
- The answer prompt receives at most 12000 characters of evidence metadata.
- Returned responses include at most 12 evidence refs.
- Claim evidence refs must be present in the assembled set.

## Financial claims and trace

Financial claims are emitted only with exact evidence refs and integer-paise amounts that match authoritative values. `calculation_trace` lists recorded amounts, PostgreSQL authority and source refs. No generated arithmetic is accepted as authoritative.

## Evidence status

| Status | Meaning |
| --- | --- |
| `verified` | At least one authoritative verified evidence ref is present. |
| `insufficient` | No verified evidence was available. |
| `unverified` | Document-analysis category with evidence present but requiring human review. |

## Assistant context

The assistant panel reads URL anchors such as `payment_id`, `refund_id`, `alert_id` and `anomaly_id` and appends them as evidence-anchor instructions. It never sends a browser merchant ID. Alert and anomaly evidence comes from authoritative assistant-context APIs.

See `docs/DOCUMENT_CITATION_ARCHITECTURE.md`, `docs/DOCUMENT_EVIDENCE_SCHEMA.md` and `docs/AI_STRUCTURED_OUTPUT.md`.
