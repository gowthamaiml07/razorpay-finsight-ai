# Phase 24.1B response architecture

The Assistant resolves intent and filters, retrieves evidence, calculates values, and asks the existing Gemini path for a draft where applicable. The planner runs after Guard verification and joins approved claims to display blocks for persistence. The existing JSON column stores the envelope alongside the legacy fields. The streaming completion carries the same message representation as the synchronous endpoint.

