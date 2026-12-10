# Phase 24 Gemini live verification

## Provider diagnosis

| Check | Observed result |
| --- | --- |
| Configuration | API key present. SDK 3.6.1. Application timeout 30 seconds and two configured retries for retryable failures |
| DNS, connectivity, authentication | DNS resolved. The authenticated provider model registry returned HTTP 200 in 187 ms |
| Model registry | Environment model `gemini-3.8-flash` and merchant-persisted `gemini-3.1-flash-lite` were both listed |
| Default-model structured probe | Timed out at 30,531 ms. No HTTP status was received for generation |
| Persisted-model basic text | Correct response in 2,782 ms |
| Persisted-model app gateway JSON | Valid response in 17,281 ms |
| Persisted-model SDK Models JSON | Valid response in 3,375 ms |
| Direct Models streaming with ten-second limit | SDK `ReadTimeout` |
| Application gateway stream on persisted model | Correct live text in one chunk in 14,172 ms with the existing 30-second budget |

The default-model timeout occurred after successful authentication and model discovery. The observations localize it to the generation request budget and do not establish the provider's internal cause. The probes did not observe HTTP 429. The persisted model and API key stayed unchanged.

The gateway reuses its SDK client and caches model discovery for five minutes. It uses an eight-slot provider pool, a request deadline, and bounded backoff for transient errors. The connection probe disables application retries. Cancelling a running Python future cannot interrupt an SDK call already on a worker. The finite transport timeout limits that work, and the Assistant streams status separately from its final validated response.

## Isolated application verification

- A synthetic financial question produced a real assistant stream with start, six progress stages and completion in 9,088 ms. Gemini generation took 7,766 ms. The response carried eight citations and a calculation trace. The Guard blocked the final answer.
- An exact settlement query generated in 1,688 ms and produced one valid citation. The Guard blocked it because it read the year from the settlement reference as a monetary claim and grouped distinct tool rows under the same amount field.
- The fix prioritizes explicit monetary units over reference digits, distinguishes missing amounts from zero, and uses the full location of monetary fields in deterministic tool results. After the fix, a new live query returned `supported` with one valid citation and a persisted `ALLOW_SUPPORTED` decision. Provider generation took 4,781 ms and the total request took 5,281 ms.

A post-fix isolated Assistant stream completed in 4,813 ms, including 4,516 ms of provider generation. It returned `partially_supported` with a persisted `ALLOW_SUPPORTED` Guard decision and zero citations. The separate exact RAG query supplied the positive citation evidence. These exercises used the disposable clone and real provider responses.

- [Initial live assistant evidence](../storage/logs/phase24_isolated_85854b07abf7/live-assistant.json)
- [Initial exact RAG evidence](../storage/logs/phase24_isolated_85854b07abf7/live-rag.json)
- [Post-fix exact RAG evidence](../storage/logs/phase24_isolated_85854b07abf7/live-rag-after-fix.json)
- [Post-fix Assistant stream evidence](../storage/logs/phase24_isolated_85854b07abf7/live-assistant-after-fix.json)
