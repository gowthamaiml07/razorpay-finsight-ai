# Phase 24.1A generated answer root cause

The isolated pre-fix replay reproduced BLOCK_INVALID_RESPONSE on both desktop and mobile, for initial revenue and the comparison follow-up. The sanitized rejected claims had no evidence references. The Guard extracted 202,600 paise in all four responses, 500 paise in one response, and a positive 2,061,300 paise in the mobile comparison. The recorded totals were 1,868,628,400 paise and 1,870,689,700 paise. Their subtraction yields negative 2,061,300 paise.

The legacy answer schema allowed dates and amounts to coexist as free prose. The old extractor accepted any number as money before checking date syntax. Its currency regular expression discarded minus signs. Deterministic regressions reproduce date-as-money and signed-change parsing independently. The numeric evidence is consistent with a date day and year. The replay retained sanitized claim codes and values.

The fix checks complete date tokens against the exact requested boundaries, preserves signs in rupee and paise parsing, and moves financial amounts and citations out of generated prose. Checks that reject fabricated amounts, unsupported causal explanations, and cross-merchant evidence remain active.

[Sanitized isolated reproduction log](../storage/logs/phase24_isolated_29cd4e3f6138/initial.log)

The first corrected integration run also surfaced three request-path failures in the new path. Runtime evidence needed its nullable document field, the cancellation callback required a private factory to avoid method binding, and Guard event persistence needed JSON-compatible dates. The disposable API regression exercises all three with normal request handling, persistence and a Guard-approved result.
