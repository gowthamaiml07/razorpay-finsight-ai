# Phase 20 evaluation and performance

> Synthetic financial data. RAG evidence and Gemini answers are review-only demonstrations, do not create official records or execute transactions, and must never replace authoritative financial calculations.

Application version: `1.0.0-phase20`.

## Deterministic evaluation dataset

Source: `data/evaluation/rag_phase20.json`. Checksum: `c29a61d673423a892aca89ec645b4a3c54ec6d2fc6d1016673405e832fe3e4db`. Cases: `24`.

The dataset covers exact settlement references, payout and processing-fee explanations, reconciliation evidence, refund references, document evidence, intentionally ambiguous requests and negative cases. It uses stable seeded refs including `SET-2026-09-01`, `SET-2026-09-02`, `SET-2026-10-01` and `RFND-SEED-001`.

Final live verification reported:

```json
{"check":"evaluation","status":"PASS","run_id":"5676105f-d8d3-418a-aca7-92a64eac9b3f","question_count":24,"pass_rate":1.0,"checksum":"c29a61d673423a892aca89ec645b4a3c54ec6d2fc6d1016673405e832fe3e4db"}
```

## Live retrieval and answer evidence

- Indexed source: `2c81acdc-5a0a-4373-bdad-08e2b41f8b4b`; job: `457a3dc6-ccde-405f-a6c7-b361ba80d0df`; chunks: `25`; settlement refs: `25`.
- Exact retrieval request: `834f1386-5532-445d-9d78-4db39e046554`; strategy `exact`; evidence count `1`; exact count `1`.
- Grounded answer request: `019d27c5-4c1d-43cc-89d9-4eeed8db3c1d`; status `supported`; citations `1`; model `gemini-3.1-flash-lite`; citation valid `true`.
- Committed outbox events: `rag.evaluation.completed=ed07fcad-813b-4cc9-b93d-5d65cab9a39b`, `rag.answer.generated=c37c4e5b-1341-4c98-b66f-60bb9da9d8ed`, `knowledge.source.indexed=9b65d6d6-db41-41e0-8415-c4ec5098c134`.

Earlier verification runs also produced `provider_unavailable` with valid citations when Gemini generation timed out. That result was explicitly treated as PASS only because citations were evidence-backed and no fabricated answer was returned.

## Performance

Script: `scripts/measure_phase20_rag.py`. Final result:

```json
{"verdict":"PHASE 20 PERFORMANCE PASS","report":"C:\\Users\\gowth\\razorpay-finsight-ai\\storage\\reports\\phase20_performance.json","manifest":"C:\\Users\\gowth\\razorpay-finsight-ai\\data\\manifests\\phase20_rag_performance.json","measurements":16}
```

The script is bounded and GET-only/synthetic; it does not start, pause or stop the simulator and does not change authoritative financial records. `storage/reports/phase20_performance.json` is the final source of truth.

## Transient provider behavior

Live embedding verification initially returned `429 RESOURCE_EXHAUSTED` for queued indexing jobs. Failed jobs `09388c17-c208-4d24-a3c1-e1dbb3aeb85a` and `e5fce491-7ac3-42f0-8cbc-704e81e71b05` were retried and completed. This was transient free-tier quota behavior, not a code path that fabricates embeddings. Final verification and performance runs passed.
