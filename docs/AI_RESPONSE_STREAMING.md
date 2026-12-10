# AI response streaming

> Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations.

Status: `COMPLETE — VERIFIED`.

Application version: `1.0.0-phase19`.

## Endpoint

`POST /api/v1/ai/stream` returns `text/event-stream` frames with `Cache-Control: no-cache`, `Connection: keep-alive` and `X-Accel-Buffering: no`.

The stream uses a detached session context: unsafe request origin validation, session resolution, CSRF verification, active user/merchant checks and `ai:generate` permission are completed before the response starts.

## Frame contract

| Event | Meaning |
| --- | --- |
| `started` | Request ID created and deterministic evidence prepared. |
| `delta` | Sanitized generated text chunk. |
| `completed` | Stream completed or cancelled; authoritative figures remain separate. |
| `error` | Provider failure with sanitized error category. |

Every frame carries the exact notice and one request ID. The frontend Zod schema validates every frame before rendering.

## Numeric boundary

The service strips numeric characters and currency punctuation from each delta. The UI displays a deterministic financial breakdown separately from the streamed explanation. No stream token is treated as an authoritative financial value.

## Cancellation

`POST /api/v1/ai/requests/{request_id}/cancel` sets an in-process cancellation event and updates the merchant-owned request row to `cancelled`. The browser also aborts its `AbortController`. A completed cancellation is finalized with estimated token usage and a committed request event.

## Verification

Live verification parsed the SSE body and observed `started`, at least one `delta`, `completed`, one shared request ID and the exact notice on every frame.

See `docs/GEMINI_API_REFERENCE.md`, `docs/AI_RESPONSE_STREAMING.md` and `docs/PHASE19_TEST_REPORT.md`.
