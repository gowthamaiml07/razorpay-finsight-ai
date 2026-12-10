# Phase 24.1B execution checkpoint

## Recovery and source manifest

Phase 24.1A evidence establishes the guarded Gemini and isolated database baseline. No Git metadata is available. The existing Assistant persists responses in JSON, uses one provider workflow, and already exposes evidence, calculations and streaming. The composition layer will reuse those boundaries.

Pre-edit SHA-256 hashes for existing files in the implementation batch follow. Credentials, environment files, dependencies and storage are excluded.

- backend/app/schemas/assistant.py 82E7A9F0F8FA0E5EBC30328BE83B54313C82C20CF5E8BDC708CE291739A49CC6
- backend/app/services/assistant.py 75867F1B140006EA3DD99B92901D3C3A775D71D1483CD3F85320298295DE9675
- frontend/lib/api/assistant.ts 53315645BFF0A46F31E60ADE20A5E9931F18A6B9B8FD5424097E376F756473FB
- frontend/components/assistant/assistant-message-card.tsx 287B76668E94D5BA4475F341EF92C350D8F9E11FBF42FB228CEE1D9CD13DEB35
- AGENTS.md 55FC00E14061797A468E0F4AB8895DCAF7B743C39602B86C261E9751A1FA010A
- README.md 3D77145308BE0C334384CB21B027CBAD91FE16CB2F7E7EABF138665D43C0F7F2
- docs/IMPLEMENTATION_STATUS.md 6FDF89280718627008C04FD7E6D70B38AED6ED980A3C478483CADE9A7CF58F2E

## Schema and persistence

Added versioned Pydantic blocks, typed cells and fact-bound datasets. The Assistant composes presentation from the authorized facts and existing Guard decision at its completion boundary and persists it in the existing structured JSON. Simple turns produce a single paragraph.

- scripts/run_phase24_isolated_e2e.py pre-edit SHA-256 2BE7B69FFD43BB4B31F4E111908BB16A850F23C12EFDD7054E8E7915ADCA551C

## Financial layout and renderer

Added bounded tenant-filtered trend, failed transaction and processed refund projections. The layout resolves cells and datasets from guarded fact IDs. The renderer provides accessible table fallbacks and preserves existing evidence and submission actions. Unknown versions use the previous message representation.

## First browser run

The mobile scenario passed with seven screenshots. The desktop stream returned a validated metric, and the period comparison and payout breakdown passed on its first attempt. The revenue trend write failed because PostgreSQL returned an aggregate as Decimal and the retrieval evidence JSON needs an integer. The database projection now persists the contract's validated integer paise value. The desktop retry encountered a local connection reset. Scoped development fingerprints matched.
- Full backend rerun passed 359 tests. The grouped trend regression is part of that run.
- The second browser run confirmed the chart dataset, transaction table, signed comparison, settlement calculations, refund comparison and all four modes on desktop. Mobile passed. The uploaded invoice answer received REQUIRE_CLARIFICATION. Exact-document explanations now use the document evidence scope and ask Gemini for a qualitative cited answer while preserving the original Guard rules. A final disposable run verifies the invoice separately.

- Updated the exact-document RAG path to reject free-text figures before publication and to allow one qualitative structured correction within the original provider deadline. The previous isolated Guard audit recorded monetary_amount claims with missing_evidence. No Guard policy thresholds were changed. The existing RAG gateway and strict persisted model remain in use. The RAG source SHA-256 before the bounded correction was 99DA29F6BD1355E868242455A60AE2292748CDBE30A156161828481887010173.
