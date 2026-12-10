# Guard limitations

Application version: `1.0.0-phase22`. Migration: `a22b1c2d3e4f` (down revision `f21a1b2c3d4e`). Guard version: `phase22-guard-v1`.

Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations.

## Detection limits

- The guard checks only claims and evidence supplied with a response. Missing evidence outside that payload cannot be discovered.
- Support is lexical and structural; it does not use embeddings or semantic retrieval and does not add a second RAG engine.
- A false claim can be marked supported if the supplied authoritative-looking evidence is itself false.
- `PARTIALLY_SUPPORTED` is declared in the schema but is not currently emitted; partial support appears as limitations plus removed claims.
- `invalid_citation` can be detected without blocking when other claims remain supported by authoritative evidence.
- Presentation calculation traces are excluded from residual-sum enforcement because their rows can display opposite-sign repeats.
- `max_stale_evidence_days` is exposed as a policy limit; current stale classification uses explicit period overlap rather than the day count.
- Repair uses exact-text removal; paraphrases not extracted as claims can remain.

## Product boundaries

The guard does not implement official filings, real payment/refund/settlement/bank operations, production authentication hardening, MFA, real external notifications, Gemini credential exposure, embeddings, vector retrieval, a second RAG engine or public deployment. It does not confirm fraud, financial loss or compliance findings.

## Data boundaries

The 225-case dataset is deterministic and synthetic. Its offline metrics are specific to the pinned checksum, default policy and current engine. A separate bounded 12-case live Gemini evaluation was historically executed, but neither result represents universal accuracy or Gemini correctness beyond that sample. A later Phase 23 bounded retry returned `provider_unavailable` / `Live evaluation failed (timeout).`, so current provider availability is unverified.

## Verification boundaries

The historical Phase 22 full Playwright E2E completed with 256 passed, 52 skipped and 0 failed, including live browser screenshots, console/failed-network checks and committed-outbox SSE observations. The standalone Python verifier was run with `--skip-browser`; browser evidence was supplied separately by Playwright. The simulator was observed stopped by the verifier and performance script; it must remain stopped at handoff.

## Language requirement

Every Phase 22 surface description carries the exact notice shown at the top of this document. No surface should claim verified correctness, official status or final completion.
