# Razorpay FinSight AI

An independent Razorpay AI Builders prototype: a financial intelligence platform for merchants combining simulated payment events, analytics, settlement reconciliation, document intelligence and Gemini-powered Q&A.

> Phase 08 builds a database-backed settlement explorer and payout investigation workspace on top of the Phase 07 dashboard, deterministic synthetic PostgreSQL dataset, real backend APIs, local simulation engine and committed-outbox SSE delivery. Simulated data is always labelled; no value is presented as live merchant data. Gemini/RAG remains out of scope.
> Phase 09 builds authoritative transaction intelligence and a live payment investigation workspace on top of the Phase 08 settlement platform, with range-aware KPIs, method/failure analytics, server-side explorer, payment detail evidence and one shared SSE connection. Failure reasons are never fabricated and Gemini/RAG remains out of scope.
> Phase 10 builds an authoritative invoice workspace and financial document flow on top of the Phase 09 transaction platform, with server-side filters, payments, credits, reminders, deterministic PDFs and one shared SSE connection. Simulated data remains labelled and Gemini/RAG, real email and production authentication remain out of scope.
> Phase 11 builds premium refund management and financial impact analysis on top of the Phase 10 platform, with range analytics, server-side explorer/export, synthetic eligibility and initiation, reservations, idempotency, safe lifecycle transitions, settlement deduction and invoice impact evidence, and one shared SSE connection. Real gateway/bank operations, Gemini/RAG, production authentication and public deployment remain out of scope.
> Phase 12 builds authoritative tax and compliance intelligence on top of the Phase 11 platform, with range/period-aware GST analytics, FY/quarter cohorts, CGST/SGST/IGST component analysis, processing-fee and invoice GST evidence, reconciliation v2, data-quality checks, deterministic insights, accountant review notes/reminders, server-side explorer/export, report generation, tax record evidence and signed refund-driven adjustments that never double-count across allocations. Synthetic financial data. Tax summaries are informational and intended for accountant review. They are not official GST returns or tax advice. Real GST filing/submission, official e-invoice/e-waybill, legal/tax advice, Gemini/RAG, production authentication, credential exposure, real gateway/bank operations and public deployment remain out of scope.
> Phase 13 builds premium database-backed financial reports and export intelligence on top of the Phase 12 platform, with 13 deterministic templates, live preview, saved configurations, schedules, generated report history, immutable evidence snapshots, CSV/XLSX/PDF exports, assistant-ready evidence context and committed-outbox lifecycle events. Synthetic financial data. Reports are informational demonstrations and are not official financial statements, tax returns or accounting advice. Gemini/RAG, production authentication, real gateway/bank operations and public deployment remain out of scope.
> Phase 14 builds premium database-backed alert intelligence and anomaly detection on top of the Phase 13 platform, with 12 versioned rules, deterministic/statistical/ML findings, bounded training/detection, lifecycle review, notifications, financial evidence, CSV export, URL-synchronized workspace/detail routes and committed-outbox SSE invalidation. Synthetic financial data. Alerts and anomaly detections are deterministic demonstrations for review and are not confirmed fraud, financial loss or compliance findings. Real fraud confirmation, law-enforcement workflows, Gemini/RAG, production authentication, credential exposure, real gateway/bank operations and public deployment remain out of scope.
> Phase 15 builds a premium database-backed settings and local simulation control center on top of the Phase 14 platform, with URL-synchronized views, versioned optimistic preferences, 11 bounded scenarios, session history, live monitoring, circuit-breaker handling, model/health/data diagnostics, audit activity, JSON/CSV exports and committed-outbox SSE invalidation. Synthetic financial data. Settings and simulation controls are local demonstrations and do not create real payments, refunds, settlements, tax filings or external notifications. Production authentication, Gemini/RAG, real gateway/bank operations and public deployment remain out of scope.
> Phase 16 adds first-party opaque cookie sessions, real local sign-in, Argon2 password verification, team membership management, security/session audit, deny-by-default API authorization, CSRF/origin checks, server-controlled merchant context and role-aware authenticated shell/settings controls. Synthetic financial data. This prototype uses local demo accounts; no real payments, bank links or merchant credentials are involved. MFA is not enabled. No real external email/notifications, production authentication hardening, Gemini/RAG, real gateway/bank operations or public deployment is implemented. Phase 17 requires explicit approval.
> Phase 17 adds deterministic settlement reconciliation intelligence with versioned matching, discrepancy findings, payout explanations, evidence/calculation traces, review workflows, exports, committed-outbox SSE events and URL-synchronized workspace/detail routes. Synthetic financial data. Reconciliation results are deterministic demonstrations for review and do not represent confirmed financial loss, fraud, official filings or real financial corrections.
> Phase 18 adds database-backed document processing with local upload/storage, PDF/image/CSV/XLSX/TXT ingestion, local OCR, deterministic classification/extraction/normalization/validation, read-only financial matching, citation evidence, human review, exports and committed-outbox SSE invalidation. Synthetic financial data. Document processing results are deterministic demonstrations for review and do not create real financial records, tax filings, bank instructions or accounting advice. Uploads are untrusted and cannot change configuration, authorization, merchant context, financial records or external requests. Gemini/RAG, AI-generated answers, real bank/Razorpay integration, production authentication and public deployment remain out of scope.
> Phase 19 adds a backend-only Gemini gateway for evidence-grounded financial Q&A, deterministic integer-paise breakdowns, structured output, read-only tool calling, streamed explanations, usage/diagnostics and review-only document candidates. Synthetic financial data. Gemini responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations. Secrets remain backend-only; embeddings, full RAG, official filings and real payment execution are not implemented.
> Phase 20 adds database-backed knowledge indexing, real local Gemini embeddings, deterministic chunking, exact/keyword/semantic/hybrid retrieval, citation-validated grounded RAG answers, a 24-case evaluation harness and a role-aware `/knowledge` workspace. Synthetic financial data. RAG evidence and Gemini answers are review-only demonstrations, do not create official records or execute transactions, and must never replace authoritative financial calculations. PostgreSQL remains authoritative; `python_cosine_fallback` is used where pgvector is unavailable. Official filings, real gateway/bank operations, production authentication hardening, credential exposure and public deployment remain out of scope.
> Phase 21 adds a premium evidence-grounded conversational financial assistant with persistent merchant-scoped conversations, bounded memory, versioned messages, deterministic read-only financial tools, Phase 19/20 reuse, citations, integer-paise calculation traces, review controls, exports, committed-outbox SSE invalidation and role-aware `/assistant` routes. Synthetic financial data. Assistant responses are AI-generated demonstrations for review, do not execute transactions or create official records, and must never replace authoritative financial calculations. No new embeddings, vector database, official filings, real gateway/bank operations, production authentication hardening, credential exposure or public deployment is implemented.
> Phase 22 adds a database-backed financial hallucination guard with versioned policies, claim extraction, amount/calculation/period/citation/evidence checks, safe abstention, bounded repair, conflict detection, deterministic and bounded live evaluations, an assistant trust panel, CSV export, committed-outbox SSE events and URL-synchronized `/guard` routes. Synthetic financial data. Hallucination guard results are review-only demonstrations, do not guarantee accuracy or prevent every unsupported claim, and must never replace authoritative financial calculations. No embeddings, second RAG engine, official filings, real gateway/bank operations, production authentication hardening, credential exposure or public deployment is implemented.
> Phase 23 finalizes the premium enterprise fintech UI/UX design system across the existing product: semantic tokens, shell/sidebar/header consistency, financial formatting and status treatment, KPI/card/table/filter/chart/state systems, accessible responsive behavior at seven viewports, exact synthetic-notice preservation and a 15-surface browser/screenshot audit. Phase 23 adds no migration and keeps `APP_VERSION = "1.0.0-phase22"`. No new business workflow, official filing, real gateway/bank operation, production authentication hardening, credential exposure or public deployment is introduced.

Phase 24 local hardening and verification results are recorded in the [completion audit](docs/PHASE24_COMPLETION_AUDIT.md). See the [final sign-off](docs/PHASE24_FINAL_SIGNOFF.md) for the isolated browser and live Gemini results.

See the [Phase 24.1B completion audit](docs/PHASE24_1B_COMPLETION_AUDIT.md) for the composition engine and current verification.

See the [Phase 24.1A final sign-off](docs/PHASE24_1A_FINAL_SIGNOFF.md) for conversation intelligence, response depth, and verification status.

## Structure

```text
frontend/            Next.js App Router, TypeScript, Tailwind CSS, shadcn-style UI
backend/             FastAPI, SQLAlchemy, Alembic, Pydantic, versioned REST APIs
scripts/             Deterministic database seeding, dataset generation and verification scripts
data/                Dataset manifests and validation reports
storage/             Local artifacts, generated PDFs and screenshots
docs/                Architecture, API, integrity rules and implementation status
tests/               Cross-stack, database and browser tests
```

## Requirements

- Node.js 24+ and npm 11+
- Python 3.12+
- PostgreSQL 16+ (17 is used locally)
- Redis is optional and not required for Phase 02
- Docker is optional; the local Phase 02 environment uses a manually installed PostgreSQL service

## Setup

```bash
cp .env.example backend/.env
cp frontend/.env.local.example frontend/.env.local

python -m venv backend/.venv
backend/.venv/Scripts/python -m pip install -r backend/requirements.txt

backend/.venv/Scripts/python -m alembic upgrade head
backend/.venv/Scripts/python -m scripts.seed_database
backend/.venv/Scripts/python scripts/generate_dataset.py --dry-run
backend/.venv/Scripts/python scripts/generate_dataset.py
backend/.venv/Scripts/python scripts/validate_dataset.py
```

Set `DATABASE_URL` in `backend/.env` to the local PostgreSQL database. Never put database, Redis or Gemini credentials in `NEXT_PUBLIC_*` variables.

For a new Docker Compose database, set `POSTGRES_PASSWORD` in your shell or ignored root `.env` before starting Compose. Use that password in your local backend connection URL.

## Run locally

```bash
backend/.venv/Scripts/python -m uvicorn app.main:app --app-dir backend --reload --host 0.0.0.0 --port 8010
npm run dev --prefix frontend
```

Frontend: http://localhost:3000
Backend health: http://localhost:8010/health
Database health: http://localhost:8010/api/v1/health/database
API docs: http://localhost:8010/docs

## Simulation engine

Phase 04 added local-development controls at `/settings` and `/api/v1/simulation/*`. State-changing controls are restricted to local clients; merchant context is server-controlled. Speeds are 1x/2x/5x, and the engine writes labelled simulation records, events and outbox rows to PostgreSQL. Phase 05 drains committed outbox rows into `event_publications` and streams them over `/api/v1/events/stream` with replay/cursor/resync handling.

All simulation settings are non-secret. Defaults and behavior are documented in `docs/SIMULATION_ENGINE.md`; startup generation is disabled unless `SIMULATION_ENABLE_ON_STARTUP=true`. Phase 15 extends `/settings` with versioned preferences, 11 bounded scenarios, session exports, live monitoring, circuit-breaker controls and audit activity; see `docs/PHASE15_SIMULATION_CONTROL_CENTER.md`. State-changing simulation/model routes require a local client in development. SSE settings are documented in `docs/SSE_ARCHITECTURE.md` and `docs/EVENT_STREAM_API.md`.

## Verification

```bash
npm run test --prefix frontend
npm run lint --prefix frontend
npm run typecheck --prefix frontend
npm run build --prefix frontend
backend/.venv/Scripts/python -m pytest -q
backend/.venv/Scripts/python scripts/check_backend.py
backend/.venv/Scripts/python scripts/validate_dataset.py --output data/manifests/validation_report.json
backend/.venv/Scripts/python scripts/verify_phase12_tax.py
backend/.venv/Scripts/python -u scripts/measure_phase12_tax.py
backend/.venv/Scripts/python scripts/measure_phase13_reports.py
backend/.venv/Scripts/python -u scripts/measure_phase14_alerts.py
backend/.venv/Scripts/python -u scripts/measure_phase15_settings.py
backend/.venv/Scripts/python scripts/setup_phase16_auth.py
backend\.venv\Scripts\python.exe -u scripts/verify_phase16_auth.py
backend/.venv/Scripts/python.exe -u scripts/verify_phase17_reconciliation.py
backend/.venv/Scripts/python.exe -u scripts/measure_phase17_reconciliation.py
backend/.venv/Scripts/python.exe -u scripts/verify_phase18_documents.py
backend/.venv/Scripts/python.exe -u scripts/measure_phase18_documents.py
backend/.venv/Scripts/python.exe -u scripts/verify_phase19_gemini.py
backend/.venv/Scripts/python.exe -u scripts/measure_phase19_gemini.py
npm run test:e2e
```

Pytest creates a uniquely named disposable PostgreSQL database, runs Alembic, seeds it and drops it afterward. The development `finsight_ai` database is never reset or dropped by tests. Phase 04 results are in `docs/SIMULATION_TEST_REPORT.md`; Phase 05 results are in `docs/SSE_TEST_REPORT.md`; Phase 06 results are in `docs/PHASE06_VISUAL_TEST_REPORT.md`; Phase 07 results are in `docs/PHASE07_TEST_REPORT.md`; Phase 08 results are in `docs/PHASE08_TEST_REPORT.md`; Phase 09 results are in `docs/PHASE09_TEST_REPORT.md`; Phase 10 results are in `docs/PHASE10_TEST_REPORT.md`; Phase 11 results are in `docs/PHASE11_TEST_REPORT.md`; Phase 12 results are in `docs/PHASE12_TEST_REPORT.md`; Phase 13 results are in `docs/PHASE13_TEST_REPORT.md`; Phase 14 results are in `docs/PHASE14_TEST_REPORT.md`; Phase 15 results are in `docs/PHASE15_TEST_REPORT.md`, `docs/PHASE15_PERFORMANCE_REPORT.md` and `docs/PHASE15_COMPLETION_AUDIT.md`; Phase 16 results are in `docs/PHASE16_TEST_REPORT.md`, `docs/PHASE16_PERFORMANCE_REPORT.md` and `docs/PHASE16_COMPLETION_AUDIT.md`; Phase 17 results are in `docs/PHASE17_TEST_REPORT.md`, `docs/PHASE17_PERFORMANCE_REPORT.md` and `docs/PHASE17_COMPLETION_AUDIT.md`. Phase 18 final verification evidence is recorded in `docs/PHASE18_TEST_REPORT.md` and `docs/PHASE18_COMPLETION_AUDIT.md`. Phase 19 results are in `docs/GEMINI_LIVE_VERIFICATION.md`, `docs/AI_PERFORMANCE_REPORT.md`, `docs/PHASE19_TEST_REPORT.md` and `docs/PHASE19_COMPLETION_AUDIT.md`. Phase 23 UI/UX verification results are in `docs/PHASE23_TEST_REPORT.md`, `docs/PHASE23_COMPLETION_AUDIT.md`, `docs/PHASE23_SCREENSHOT_MANIFEST.md` and `docs/FINAL_DESIGN_SYSTEM.md`; the dedicated audit spec is `tests/e2e/phase23-ui-audit.spec.ts`. Phase 14.5 special performance optimization remains `UNVERIFIED` as a separate legacy follow-up.

## Documentation

- `docs/IMPLEMENTATION_STATUS.md`: actual executed commands and results
- `docs/DATABASE_SCHEMA.md`: database tables and relationships
- `docs/API_REFERENCE.md`: versioned API surface
- `docs/FINANCIAL_INTEGRITY_RULES.md`: paise, reconciliation and settlement rules
- `docs/DATASET_GENERATION.md`: deterministic dataset commands and safety rules
- `docs/DATASET_DICTIONARY.md`: generated tables, identifiers and date conventions
- `docs/ANOMALY_SCENARIOS.md`: injected anomaly ground truth
- `docs/DATASET_VALIDATION_REPORT.md`: latest generation and validation results
- `docs/SIMULATION_ENGINE.md`: Phase 04 architecture, lifecycle and settings
- `docs/SIMULATION_API.md`: simulation control APIs
- `docs/SIMULATION_EVENT_SCHEMA.md`: generated event fields and event types
- `docs/SIMULATION_TEST_REPORT.md`: Phase 04 executed verification results
- `docs/SSE_ARCHITECTURE.md`: committed-outbox streaming architecture
- `docs/EVENT_STREAM_API.md`: SSE endpoints, frames and cursors
- `docs/FRONTEND_SYNCHRONIZATION.md`: browser stream manager and query sync
- `docs/SSE_TEST_REPORT.md`: Phase 05 executed verification results
- `docs/DESIGN_SYSTEM.md`: Phase 06 semantic tokens and formatting system
- `docs/UI_COMPONENT_LIBRARY.md`: shared UI and shell component rules
- `docs/RESPONSIVE_DESIGN.md`: responsive breakpoints and layout behavior
- `docs/ACCESSIBILITY_REPORT.md`: accessibility implementation and manual checks
- `docs/PHASE06_VISUAL_TEST_REPORT.md`: Phase 06 executed verification results
- `docs/DASHBOARD_ARCHITECTURE.md`: Phase 07 dashboard request flow and component boundaries
- `docs/DASHBOARD_METRIC_DEFINITIONS.md`: authoritative formulas, recognition dates and rounding rules
- `docs/DASHBOARD_API.md`: overview endpoint contract and validation rules
- `docs/FINANCIAL_INSIGHTS_RULES.md`: deterministic insight and financial health rules
- `docs/DASHBOARD_PERFORMANCE_REPORT.md`: measured endpoint latency and browser request counts
- `docs/PHASE07_TEST_REPORT.md`: Phase 07 executed verification results
- `docs/SETTLEMENT_EXPLORER_ARCHITECTURE.md`: Phase 08 request flow and component boundaries
- `docs/SETTLEMENT_API.md`: explorer, detail, evidence and export endpoint contract
- `docs/SETTLEMENT_CALCULATION_RULES.md`: payout waterfall, discrepancy and reconciliation rules
- `docs/SETTLEMENT_EVIDENCE_MODEL.md`: evidence, timeline and citation semantics
- `docs/SETTLEMENT_PERFORMANCE_REPORT.md`: measured endpoint and SSE latency
- `docs/PHASE08_TEST_REPORT.md`: Phase 08 executed verification results
- `docs/TRANSACTION_MODULE_ARCHITECTURE.md`: Phase 09 request flow and component boundaries
- `docs/TRANSACTION_API.md`: explorer, detail, evidence and export endpoint contract
- `docs/PAYMENT_LIFECYCLE.md`: statuses, timestamps, timeline and linked records
- `docs/PAYMENT_METRIC_DEFINITIONS.md`: authoritative payment formulas and cohorts
- `docs/PAYMENT_FAILURE_ANALYTICS.md`: honest failure-reason limitations
- `docs/LIVE_PAYMENT_FEED.md`: one-stream transaction invalidation and filtered indicators
- `docs/TRANSACTION_PERFORMANCE_REPORT.md`: measured endpoint latency and controlled simulation
- `docs/PHASE09_TEST_REPORT.md`: Phase 09 executed verification results
- `docs/INVOICE_PERFORMANCE_REPORT.md`: measured invoice and transaction endpoint latency after Phase 10 batching
- `docs/PHASE10_TEST_REPORT.md`: Phase 10 executed verification results
- `docs/REFUND_MODULE_ARCHITECTURE.md`: Phase 11 request flow and component boundaries
- `docs/REFUND_API.md`: refund workspace, initiation, lifecycle and evidence endpoint contract
- `docs/REFUND_CALCULATION_RULES.md`: eligibility, reservation, rate and allocation formulas
- `docs/REFUND_LIFECYCLE.md`: synthetic pending/processed/failed states and transitions
- `docs/REFUND_VALIDATION_AND_IDEMPOTENCY.md`: validation, request hashes and concurrency rules
- `docs/REFUND_SETTLEMENT_DEDUCTIONS.md`: settlement deduction evidence model
- `docs/REFUND_INVOICE_IMPACT.md`: invoice allocation and refund impact rules
- `docs/REFUND_ANALYTICS.md`: deterministic KPI, reason, failure and aging analytics
- `docs/REFUND_PERFORMANCE_REPORT.md`: measured refund endpoint and SSE latency
- `docs/PHASE11_TEST_REPORT.md`: Phase 11 executed verification results
- `docs/PHASE11_COMPLETION_AUDIT.md`: Phase 11 requirement audit and handoff state
- `docs/TAX_MODULE_ARCHITECTURE.md`: Phase 12 request flow and component boundaries
- `docs/TAX_API.md`: tax intelligence endpoint contract and validation rules
- `docs/GST_COMPONENT_MODEL.md`: CGST/SGST/IGST persistence and reporting model
- `docs/PROCESSING_FEE_TAX_ANALYSIS.md`: fee GST cohort, formulas and source links
- `docs/INVOICE_GST_ANALYSIS.md`: eligible invoice GST, rate evidence and verification
- `docs/TAX_ADJUSTMENT_RULES.md`: signed refund reversals and no-double-count rules
- `docs/TAX_RECONCILIATION.md`: legacy and v2 reconciliation semantics
- `docs/TAX_DATA_QUALITY.md`: deterministic evidence-gap checks and readiness basis points
- `docs/TAX_COMPLIANCE_LIMITATIONS.md`: explicit product, data and technology boundaries
- `docs/TAX_REPORT_GENERATION.md`: CSV/PDF reports and accountant review workflow
- `docs/TAX_CALCULATION_RULES.md`: GST formulas, signed adjustments and no-double-count rules
- `docs/TAX_COMPLIANCE_RULES.md`: deterministic anomalies, reconciliation and readiness semantics
- `docs/TAX_PERFORMANCE_REPORT.md`: measured legacy and SQL-backed tax endpoint latency
- `docs/PHASE12_TEST_REPORT.md`: Phase 12 executed verification results
- `docs/PHASE12_COMPLETION_AUDIT.md`: Phase 12 requirement audit and handoff state
- `docs/REPORTS_MODULE_ARCHITECTURE.md`: Phase 13 request flow and component boundaries
- `docs/REPORTS_API.md`: report template, preview, generation, history, schedule and export contract
- `docs/REPORTS_CALCULATION_RULES.md`: deterministic report metrics, periods, evidence and export semantics
- `docs/REPORTS_PERFORMANCE_REPORT.md`: authoritative report endpoint and SSE lifecycle performance notes
- `docs/PHASE13_TEST_REPORT.md`: Phase 13 executed verification results
- `docs/PHASE13_COMPLETION_AUDIT.md`: Phase 13 requirement audit and handoff state
- `docs/ALERT_MODULE_ARCHITECTURE.md`: Phase 14 request flow and component boundaries
- `docs/ALERT_API.md`: alert, anomaly, rule, lifecycle and notification endpoint contract
- `docs/ALERT_RULE_ENGINE.md`: 12 versioned rules, evaluation, cooldown and restoration
- `docs/ALERT_LIFECYCLE.md`: statuses, transitions, review notes and notifications
- `docs/ALERT_DEDUPLICATION.md`: fingerprints, entity constraints, cooldown and test triggers
- `docs/STATISTICAL_ANOMALY_DETECTION.md`: deterministic z-style review signals
- `docs/ML_ANOMALY_DETECTION.md`: IsolationForest training/inference and fallback
- `docs/ANOMALY_FEATURE_ENGINEERING.md`: leakage-free feature families
- `docs/ANOMALY_MODEL_EVALUATION.md`: reported metrics and honest limitations
- `docs/ANOMALY_MODEL_CARD.md`: intended use, data, features and limitations
- `docs/ANOMALY_EXPLAINABILITY.md`: score, threshold and evidence explanation semantics
- `docs/ALERT_FINANCIAL_EVIDENCE.md`: linked authoritative source evidence
- `docs/ALERT_PERFORMANCE_REPORT.md`: measured alert/anomaly endpoint latency
- `docs/PHASE14_TEST_REPORT.md`: Phase 14 executed verification results
- `docs/PHASE14_COMPLETION_AUDIT.md`: Phase 14 requirement audit and handoff state
- `docs/PHASE15_MODULE_ARCHITECTURE.md`: Phase 15 request flow and component boundaries
- `docs/PHASE15_API.md`: settings, simulation and model-management endpoint contract
- `docs/PHASE15_SIMULATION_CONTROL_CENTER.md`: lifecycle, config, scenarios, sessions and monitor
- `docs/PHASE15_PREFERENCES.md`: versioned preferences and shared formatting propagation
- `docs/PHASE15_ACTIVITY_AUDIT.md`: safe configuration diffs and audit trail
- `docs/PHASE15_PERMISSIONS.md`: local-control and merchant-context boundaries
- `docs/PHASE15_DATA_MANAGEMENT.md`: persistence, export, restore and diagnostics
- `docs/PHASE15_LIMITATIONS.md`: explicit product, auth and integration placeholders
- `docs/PHASE15_PERFORMANCE_REPORT.md`: measured settings and simulation latency
- `docs/PHASE15_TEST_REPORT.md`: Phase 15 executed verification results
- `docs/PHASE15_COMPLETION_AUDIT.md`: Phase 15 requirement audit and handoff state
- `docs/PHASE16_AUTH_API.md`: auth, team and security endpoint contract
- `docs/PHASE16_RBAC_MATRIX.md`: roles, permissions and endpoint mapping
- `docs/PHASE16_SESSION_SECURITY.md`: opaque cookies, CSRF/origin and lifecycle
- `docs/PHASE16_TENANT_ISOLATION.md`: server-controlled merchant context and evidence
- `docs/PHASE16_MODULE_ARCHITECTURE.md`: Phase 16 request flow and component boundaries
- `docs/PHASE16_CONTROL_CENTER.md`: login, shell and role-aware settings controls
- `docs/PHASE16_PREFERENCES.md`: Phase 15 preferences under authenticated sessions
- `docs/PHASE16_AUDIT.md`: security/session events and configuration audit boundary
- `docs/PHASE16_PERMISSIONS.md`: deny-by-default enforcement and test overrides
- `docs/PHASE16_DATA_MANAGEMENT.md`: additive schema, local credentials and scoped exports
- `docs/PHASE16_LIMITATIONS.md`: explicit product, security and phase limitations
- `docs/PHASE16_PERFORMANCE_REPORT.md`: bounded workload characteristics
- `docs/PHASE16_TEST_REPORT.md`: Phase 16 executed verification results
- `docs/PHASE16_COMPLETION_AUDIT.md`: Phase 16 requirement audit, verdict and handoff state
- `docs/PHASE17_MODULE_ARCHITECTURE.md`: Phase 17 reconciliation request flow and component boundaries
- `docs/PHASE17_EVIDENCE_MODEL.md`: reconciliation evidence graph and citation semantics
- `docs/PHASE17_TEST_REPORT.md`: Phase 17 executed verification results
- `docs/PHASE17_COMPLETION_AUDIT.md`: Phase 17 requirement audit and handoff state
- `docs/DOCUMENT_PROCESSING_ARCHITECTURE.md`: Phase 18 upload, extraction, review and evidence flow
- `docs/DOCUMENT_API.md`: document upload, processing, review, evidence and export endpoint contract
- `docs/OCR_PIPELINE.md`: local OCR path, Windows `Polygon` compatibility shim and limitations
- `docs/DOCUMENT_SECURITY_REPORT.md`: untrusted-upload handling, tenant isolation and OCR disclosure
- `docs/ROLE_PERMISSION_MATRIX.md`: document permissions across owner, admin, analyst and viewer roles
- `docs/MERCHANT_ISOLATION.md`: server-controlled merchant context for document evidence and downloads
- `docs/RECONCILIATION_EVIDENCE_MODEL.md`: reconciliation and document evidence classification boundaries
- `docs/PHASE18_TEST_REPORT.md`: executed and verified Phase 18 evidence
- `docs/PHASE18_COMPLETION_AUDIT.md`: Phase 18 requirement audit and verification verdict
- `docs/GEMINI_INTEGRATION_ARCHITECTURE.md`: Phase 19 provider gateway, data flow and boundaries
- `docs/GEMINI_CONFIGURATION.md`: backend-only credentials and merchant configuration
- `docs/GEMINI_MODEL_REGISTRY.md`: live model discovery and selection rules
- `docs/GEMINI_API_REFERENCE.md`: `/api/v1/ai/*` endpoint contract
- `docs/AI_GATEWAY_ARCHITECTURE.md`: evidence-first gateway lifecycle and limits
- `docs/AI_SYSTEM_PROMPTS.md`: untrusted-input and non-authoritative prompt rules
- `docs/AI_STRUCTURED_OUTPUT.md`: Pydantic/Zod contracts and claim validation
- `docs/AI_FINANCIAL_TOOL_REGISTRY.md`: 15 read-only financial/document tools
- `docs/AI_FUNCTION_CALLING.md`: tool planning, validation and execution
- `docs/AI_EVIDENCE_CONTEXT.md`: evidence refs, claims and assistant anchors
- `docs/AI_MULTIMODAL_DOCUMENT_ANALYSIS.md`: review-only document candidates
- `docs/AI_RESPONSE_STREAMING.md`: SSE frame contract and numeric redaction
- `docs/AI_USAGE_MONITORING.md`: request, token and diagnostic persistence
- `docs/AI_RATE_LIMITING.md`: rate, concurrency and retry controls
- `docs/AI_ERROR_HANDLING.md`: standardized and sanitized provider errors
- `docs/AI_DATA_PRIVACY.md`: secrets, prompts, documents and tenant isolation
- `docs/AI_SECURITY_REPORT.md`: authorization, CSRF, origin and tool boundaries
- `docs/AI_PERFORMANCE_REPORT.md`: stored Phase 19 latency and cache results
- `docs/GEMINI_LIVE_VERIFICATION.md`: live verifier checks and secret non-disclosure
- `docs/PHASE19_TEST_REPORT.md`: Phase 19 executed verification evidence
- `docs/PHASE19_COMPLETION_AUDIT.md`: Phase 19 requirement audit and verdict
- `docs/PHASE20_RAG_ARCHITECTURE.md`: knowledge indexing, retrieval and grounded answer architecture
- `docs/PHASE20_API_REFERENCE.md`: knowledge/RAG endpoint contract
- `docs/PHASE20_TEST_REPORT.md`: Phase 20 executed verification evidence
- `docs/PHASE20_COMPLETION_AUDIT.md`: Phase 20 requirement audit and verdict
- `docs/ASSISTANT_SYSTEM_ARCHITECTURE.md`: Phase 21 persistent assistant architecture
- `docs/ASSISTANT_CONVERSATION_MODEL.md`: conversation lifecycle and persistence model
- `docs/ASSISTANT_MEMORY_ARCHITECTURE.md`: bounded memory and context assembly
- `docs/ASSISTANT_MESSAGE_PERSISTENCE.md`: versioned messages and repository boundaries
- `docs/ASSISTANT_RESPONSE_SCHEMA.md`: structured response and review-status contract
- `docs/ASSISTANT_CITATION_VIEWER.md`: evidence and citation semantics
- `docs/ASSISTANT_FINANCIAL_VISUALIZATIONS.md`: chart allowlist and integer-paise rendering
- `docs/ASSISTANT_API_REFERENCE.md`: `/api/v1/assistant/*` endpoint contract
- `docs/ASSISTANT_STREAMING_ARCHITECTURE.md`: stage frames, cancellation and invalidation
- `docs/ASSISTANT_FINANCIAL_TOOL_INTEGRATION.md`: read-only deterministic tool reuse
- `docs/ASSISTANT_RAG_INTEGRATION.md`: Phase 20 retrieval reuse boundary
- `docs/ASSISTANT_CONTEXTUAL_INTEGRATION.md`: refund and financial-record context handling
- `docs/ASSISTANT_UI_UX_GUIDELINES.md`: role-aware workspace and responsive behavior
- `docs/ASSISTANT_SECURITY_REPORT.md`: auth, tenant, prompt-injection and secret boundaries
- `docs/ASSISTANT_PERFORMANCE_REPORT.md`: bounded performance evidence
- `docs/ASSISTANT_LIVE_GEMINI_VERIFICATION.md`: live grounded-generation verification
- `docs/PHASE21_TEST_REPORT.md`: Phase 21 executed verification evidence
- `docs/PHASE21_COMPLETION_AUDIT.md`: Phase 21 requirement audit and verdict
- `docs/HALLUCINATION_GUARD_ARCHITECTURE.md`: Phase 22 guard architecture and boundaries
- `docs/FINANCIAL_CLAIM_SCHEMA.md`: extracted claim and issue-code contract
- `docs/CLAIM_VALIDATION_ENGINE.md`: deterministic claim validation rules
- `docs/FINANCIAL_AMOUNT_VALIDATION.md`: integer-paise amount checks
- `docs/CALCULATION_VERIFICATION.md`: calculation-trace verification
- `docs/TEMPORAL_VALIDATION.md`: period and staleness checks
- `docs/CITATION_VERIFICATION_ENGINE.md`: citation validity checks
- `docs/SEMANTIC_CLAIM_SUPPORT.md`: lexical/structural support limits
- `docs/EVIDENCE_CONFLICT_DETECTION.md`: conflicting-evidence detection
- `docs/EVIDENCE_COMPLETENESS.md`: evidence coverage and limitation rules
- `docs/SAFE_ABSTENTION_POLICY.md`: abstention and clarification decisions
- `docs/RESPONSE_REPAIR_ENGINE.md`: bounded claim-removal repair
- `docs/GUARD_RESPONSE_POLICY.md`: versioned policy and rule model
- `docs/GUARD_AUDIT_ARCHITECTURE.md`: committed-outbox audit lifecycle
- `docs/GUARD_API_REFERENCE.md`: `/api/v1/guard/*` endpoint contract
- `docs/GUARD_EVALUATION_DATASET.md`: 225-case pinned evaluation dataset
- `docs/GUARD_EVALUATION_REPORT.md`: deterministic and live evaluation evidence
- `docs/GUARD_ADVERSARIAL_TEST_REPORT.md`: mutation coverage and replay result
- `docs/GUARD_SECURITY_REPORT.md`: auth, tenant, CSRF and secret boundaries
- `docs/GUARD_PERFORMANCE_REPORT.md`: bounded GET-only performance evidence
- `docs/GUARD_LIMITATIONS.md`: guard and verification limitations
- `docs/PHASE22_TEST_REPORT.md`: Phase 22 executed verification evidence
- `docs/PHASE22_COMPLETION_AUDIT.md`: Phase 22 requirement audit and verdict
- `docs/FINAL_DESIGN_SYSTEM.md`: Phase 23 final enterprise fintech design system and exact notice preservation
- `docs/PHASE23_UI_UX_AUDIT.md`: Phase 23 visual/UI audit, fixes and browser evidence
- `docs/PHASE23_ROUTE_INVENTORY.md`: all 40 route entries and the 15 audited surfaces
- `docs/PHASE23_INTERACTION_AUDIT.md`: navigation, filters, details, dialogs, simulation and SSE interaction review
- `docs/PHASE23_VISUAL_REGRESSION_REPORT.md`: before/after screenshot inventory and DOM/overflow/console checks
- `docs/PHASE23_RESPONSIVE_DESIGN_REPORT.md`: seven-viewport responsive verification
- `docs/PHASE23_ACCESSIBILITY_REPORT.md`: semantics, focus, notice exposure and explicit accessibility limits
- `docs/PHASE23_FRONTEND_PERFORMANCE_REPORT.md`: build, browser audit and regression timing
- `docs/PHASE23_BACKEND_RESPONSIVENESS_REPORT.md`: health, database, validator and proxy responsiveness evidence
- `docs/PHASE23_SCREENSHOT_MANIFEST.md`: screenshot naming, inventory and limits
- `docs/PHASE23_TEST_REPORT.md`: Phase 23 executed verification evidence and transient retries
- `docs/PHASE23_COMPLETION_AUDIT.md`: Phase 23 requirement audit and verdict

Phase 25A preparation and release gates are tracked in [the free deployment guide](docs/FREE_DEPLOYMENT_GUIDE.md).
