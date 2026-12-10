# Phase 24.1A long conversation

The isolated PostgreSQL test submits 30 user turns through the Assistant API, persists 60 messages, cycles the four depth settings, and checks revenue comparisons, UPI carryover, invoice topic changes, settlement clarification, and refund routing. It checks the configured prompt length and creates another conversation to verify that context starts empty there.

The retrieval and provider responses in this exhaustive test are mocked. Cross-merchant access and fabricated or foreign fact rejection are covered separately. The live answer matrix exercises real Gemini multi-turn behavior without sending 30 provider requests.

The opt-in PostgreSQL run passed both live checkpoints after 30 mocked turns. Turn 31 retained the revenue period and filtered to UPI. Turn 32 resolved the reference to the same metric and filter. Both returned 3,526,800 paise, matched the independent query, included citations, and received ALLOW_SUPPORTED on gemini-3.1-flash-lite. The conversation persisted 64 messages. The same run passed the provider-stubbed real RAG and Guard regression.
