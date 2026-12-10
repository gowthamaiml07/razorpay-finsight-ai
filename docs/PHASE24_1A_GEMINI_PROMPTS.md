# Phase 24.1A Gemini prompts

The Assistant records `assistant-conversation-24.1a` in structured response validation metadata. Deterministic rules resolve the question, reference context, period, and depth. The Gemini RAG prompt receives the current question, bounded context, verified evidence and read-only tool output. It asks for direct prose, explicit uncertainty, and citation-backed claims. No extra model request is used for planning or historical summarization.

Assistant generation uses capability validation against the merchant-persisted model. An unavailable selected model surfaces a provider failure. The existing Guard remains the authority for accepting, repairing or withholding generated claims.
