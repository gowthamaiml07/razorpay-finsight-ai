# Assistant financial facts contract

The assistant-financial-facts-v1 contract binds each fact to a server-created evidence ID, named metric, exact integer paise amount, INR currency, date window, calculation reference and cutoff. Comparison facts carry both date windows, and settlement facts can carry a record link.

Gemini selects supplied fact IDs and provides a brief explanation of scope or limitations. The backend renders the amounts and citations and passes the entire assembled answer through the Guard. Prose numbers, unsupported causal or directional assertions, repeated or unknown fact IDs, and missing primary facts fail the draft checks. Validation feedback contains reason codes.

One correction is allowed within the original provider deadline. Each candidate presented for acceptance must receive ALLOW_SUPPORTED. If it cannot, the Assistant independently submits a deterministic fact rendering for validation. The response metadata exposes gemini_generated, gemini_repaired, or deterministic_fallback. Missing or invalid authorized facts lead to abstention.

The existing RAG response schema carries citations, Guard metadata and retrieval diagnostics. The existing Assistant workspace displays an origin badge. The configured merchant model is validated strictly.

The financial draft receives only facts already selected by server-side context resolution and calculation. The raw user question stays in the Assistant and Guard paths. The model receives the exact ID array and a length-limited scope-writing task. All calculations, comparisons and money formatting remain server-owned.
