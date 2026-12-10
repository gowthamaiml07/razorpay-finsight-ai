# Phase 24.1B performance report

The planner introduces zero provider calls. The existing response latency object includes the composition duration and existing timing stages. The isolated matrix records response bytes, provider generation duration and total latency. See the test report for measured results.


The initial isolated desktop stream delivered its first activity event in 170 ms, then its validated financial response in 7,461 ms. The retry delivered these in 317 ms and 1,932 ms. Metric envelopes were approximately 2.4 KB, the period comparison approximately 4.7 KB, and payout analysis approximately 7.5 KB. The planner added no provider calls.

The successful general matrix measured composition and schema checks between 0.425 and 15.666 ms, and envelope sizes from 609 to 8289 bytes. A read-only query of the disposable verification database observed persisted Guard durations of 0–15 ms with gemini-3.1-flash-lite. The planner added zero model calls.
