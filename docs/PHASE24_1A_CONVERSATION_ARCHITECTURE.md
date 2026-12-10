# Phase 24.1A conversation architecture

The Assistant normalizes the current turn, classifies intent and complexity, resolves references and periods, and selects response depth before its existing retrieval and generation path. Greeting, definition, unsupported action and clarification responses complete without financial retrieval or Gemini.

Financial turns use existing merchant-scoped retrieval and tool execution, plus a bounded payment aggregate for period and method comparisons. PostgreSQL supplies integer paise. Candidate evidence goes through the existing Hallucination Guard and response persistence. The frontend uses the existing message and activity surfaces.

The workspace has no Git metadata. No database migration was required.
