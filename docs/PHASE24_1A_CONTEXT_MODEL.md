# Phase 24.1A conversation context model

The existing JSONB conversation context holds a typed `conversation_state`. The state contains a version, timestamp, current objective and intent, periods, response depth, complexity, filters, entity references and a bounded list of evidence IDs. The existing conversation row supplies its authenticated owner and merchant scope.

Assistant history reads are bounded by `assistant_context_turns`. Prior verified references can be selected for the immediately relevant context version. Raw historical prose stays outside the provider prompt. The structured state is a compact deterministic summary. A separate generative summarizer was not introduced.

Use existing conversation PATCH with `reset_context: true` to clear the state while preserving messages. The optional `response_depth` preference applies when a message omits its override. Completion metadata is written only when the saved version and timestamp still match the prepared turn.
