# Phase 24.1A reference and period resolution

Follow-ups carry the previous financial intent, period, comparison window, filters and validated identifiers when the routing rules identify the same topic. A new topic starts a new context. Missing or multiple record candidates produce a short clarification. The existing merchant-scoped reference lookups revalidate inherited IDs before use.

Calendar periods resolve from the current Asia/Kolkata date. The financial year starts on 1 April. Rolling windows include the current local day. SQL uses inclusive start and exclusive next-day end converted to UTC. A default data-backed settlement window is used for an unspecified period when the recent window has no recorded settlement, with that choice disclosed.

The language layer recognizes selected Tamil and Tanglish period and financial terms. It preserves the original messages and record identifiers.
