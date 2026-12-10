# Semantic claim support

Application version: `1.0.0-phase22`. Migration: `a22b1c2d3e4f` (down revision `f21a1b2c3d4e`). Guard version: `phase22-guard-v1`.

Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.

## Meaning of support

The guard does not create new semantic embeddings. "Support" means that a claim's normalized value, identifier, count, status, period or causal cue can be matched to authorized evidence supplied with the same response, under deterministic rules. The semantic support layer is a small set of lexical and structural checks in `_validate_claims`, not a second RAG engine.

## Evidence selection

A claim first uses its explicit `evidence_refs`. If references are present but unresolved, no evidence is selected. If no references are present, all supplied evidence is considered. Unauthorized evidence is never selected as support; its presence downgrades the claim to `UNAUTHORIZED_EVIDENCE`.

## Support classes

- **Direct support:** an integer-paise value, count, status, percentage or identifier matches an authorized evidence field, signal or text.
- **Contextual support:** a period or recorded status is present in authorized evidence and matches the requested window.
- **Unsupported:** financial text has no matching authoritative value, identifier or causal cue.
- **Contradicted:** a value or currency directly conflicts with authoritative evidence.
- **Not applicable:** general explanations and recommendations are outside authoritative financial fact checking.

## Coverage relationship

`evidence_coverage_bps` is `supported financial claims / all non-NOT_APPLICABLE financial claims * 10000`, or 10000 when there are no financial claims but evidence exists. Low coverage with unsupported claims can produce `ABSTAIN`. Coverage is a review signal, not a universal accuracy percentage.

## Boundaries

Because support is lexical and evidence-bound, a false claim can remain `SUPPORTED` if the supplied evidence itself is false, incomplete or cleverly phrased. The exact Phase 22 notice accompanies every surface to make that limitation explicit. Browser DOM verification of the assistant trust panel remains pending.
