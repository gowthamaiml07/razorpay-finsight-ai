# Phase 24.1A performance report

The December 5 correction and verification are recorded in the [final sign-off](PHASE24_1A_FINAL_SIGNOFF.md). This report records the earlier baseline.

Assistant message diagnostics expose context-read, planning, tool, evidence-retrieval, provider-generation and total processing times where available. Provider token usage is returned when reported by the SDK. The character budget is configurable through `assistant_context_chars`, and at most `assistant_context_turns` historical turns are consulted. No token savings or speedup against Phase 24 are claimed.

The conversational processing path adds no Gemini calls for classification, context selection, or summarization. Generation remains on the existing bounded provider path. SDK attempts and transport time can differ from application-level generation calls.

In the first isolated browser run, the four live revenue turns took 2,562 to 4,141 ms in the response handler. Reported provider generation took 2,405 to 3,969 ms, retrieval 30 to 77 ms, context reads 0 ms at integer resolution, and planning and tool execution 0 to 16 ms. Gemini reported total counts of 778, 3,224, 804, and 3,180 tokens. It did not report separate input and output counts in these responses. The Guard rejected the full generated answer on those turns. The timings do not include client time to first activity.

[First isolated browser log](../storage/logs/phase24_isolated_367e72a8fed7/initial.log)

The final isolated run measured 110 ms to the first SSE activity frame on desktop and 67 ms on mobile. The four response handlers took 1,797 to 4,265 ms. Context reads and planning recorded 0 ms at integer resolution, tools 15 to 30 ms, retrieval 47 to 94 ms, and provider generation 1,640 to 3,875 ms. Provider token totals were 1,023, 1,700, 1,012 and 1,827. The Guard rejected the full generated answer on all four turns. This small sample does not establish latency improvements.

[Final isolated browser log](../storage/logs/phase24_isolated_0554560c506e/initial.log)
