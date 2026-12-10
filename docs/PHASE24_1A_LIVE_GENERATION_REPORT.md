# Phase 24.1A live generation

The isolated browser suite records the provider model, response origin, Guard decision and bounded correction codes for each live scenario. Generated and repaired answers are tracked separately from deterministic fallback. The live financial matrix compares current and prior figures to independent PostgreSQL aggregates where applicable. Desktop and mobile captures require Guard-approved generation.

See the final sign-off for observed live outcomes.

## December 5 verification

The corrected backend passed 324 tests with two existing warnings. The new integration regression uses the real Assistant, retrieval, PostgreSQL persistence, and Guard path with only the model call stubbed. It verifies a supported generated response with a citation.

The desktop browser retry recorded two live ALLOW_SUPPORTED decisions with no Guard issue codes. The streamed comparison reached its first activity frame in 87 ms. The first attempt experienced a provider HTTP 503 and timed out. Its fallback was excluded from live generation acceptance.

The initial December 5 matrix observed upstream timeouts, missing fact IDs, rejected prose and drafts that the Guard classified as requiring more evidence. The revised prompt supplies the exact required ID array and asks Gemini for neutral calculation scope. It preserves the merchant model, deadline and one-correction limit.

In clone b292cf4c777a, real Gemini passed current revenue, the comparison, the largest payment-method contribution, the UPI-only follow-up, last week's payout, the settlement deductions after one correction, and total refunds across the two matrix attempts. Independent SQL matched 36,110,600 paise revenue, 16,048,500 paise UPI revenue, 1,195,749,233 paise payout, 22,396,762 paise refunds, and all eight signed settlement components. The matrix still failed because several detailed and deep-analysis drafts used the deterministic fallback. The narrower final prompt asks Gemini to explain the resolved facts without the original question or any independent financial assertions.

[Matrix, simulator and browser evidence](../storage/logs/phase24_isolated_b292cf4c777a/initial.log)

## Final prompt acceptance

Clone db10f9ebf3a6 completed the desktop matrix on retry with one intended mobile skip and zero unresolved failures. All 11 answers in the successful attempt came from gemini-3.1-flash-lite, received ALLOW_SUPPORTED and contained citations. This included all eight requested scenarios and the same monthly revenue question in Auto, Concise, Detailed and Deep analysis. Independent PostgreSQL checks matched the scoped amounts, signed changes, payment-method contributions and settlement components.

Successful answer latencies ranged from 1,250 to 3,327 ms. The first attempt fell back only on the settlement explanation after both drafts failed prose validation. The fallback matched the calculation and remained separate from the generated verification count.

[Final isolated matrix](../storage/logs/phase24_isolated_db10f9ebf3a6/initial.log) · [Development fingerprint comparison](../storage/logs/phase24_isolated_db10f9ebf3a6/data-protection.json)
