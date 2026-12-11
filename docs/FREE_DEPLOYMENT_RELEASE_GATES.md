# Free deployment release gates

The release remains pending Linux memory and hosted verification.

1. Review the secret scan and stage only application source and sanitized templates using [GitHub preparation](FREE_DEPLOYMENT_GITHUB.md). The private GitHub repository and initial source upload are complete.
2. In zero-cost accounts, configure the dedicated Neon database and a private Supabase bucket. Apply Alembic and the reduced seed using [Neon setup](FREE_DEPLOYMENT_NEON.md). Verify the exact database name, migration head, TLS and object access.
3. Build the image from `Dockerfile.same-origin` and exercise [constrained Linux workloads](FREE_DEPLOYMENT_MEMORY_OPTIMIZATION.md). Capture cold/warm peak memory and OOM status under 512 MiB.
4. Deploy the Free Render web service with `render.yaml`. Check `/ready` and authenticated browser sign-in, logout, denied anonymous access, CSRF/origin denial, viewer authorization and merchant isolation. Repeat after a cold start.
5. Verify hosted SSE reconnect and replay, long Gemini responses, authorized uploads and previews, PDF/CSV/XLSX reports, object privacy and persistence after restart. Review quota usage and reject uploads beyond the configured bucket file limit.
6. Verify the selected Gemini model remains eligible for free usage in the configured project. Confirm one genuinely generated, evidence-grounded response. Record deterministic fallback separately and verify throttling and quota behavior.

Use synthetic data in every cloud check. Keep paid billing off. Record the results per gate before announcing a hosted deployment.

## Phase 25C status

The private source upload and Neon database setup are complete. Neon TLS, migrations, reduced dataset counts, idempotency, 23 financial checks, keyword retrieval and pgvector compatibility passed.

## Phase 25D status

Private Supabase setup, ten synthetic document uploads with persisted Neon mappings, PDF checksums, CSV/XLSX/PDF report round trips and application merchant isolation passed. The constrained Linux image and hosted verification gates remain pending. [Supabase verification](FREE_DEPLOYMENT_SUPABASE.md)

## Phase 25E.1 status

The release has a standalone production build, local HTTPS application authentication tests, launcher checks and a read-only Neon and Supabase check. The database pool was three plus one, with pre-ping enabled. Neon reported zero active simulators, and all ten stored PDFs matched their Neon checksums. The remaining gates are Linux container startup and peak memory, then hosted authentication, SSE, uploads and downloads. [Exact Render configuration](FREE_DEPLOYMENT_RENDER.md)

## Phase 25E.2 recovery gate

Rotate exposed provider credentials, obtain the complete sanitized Render logs if available, and keep auto-deploy off. The next authorized deploy must verify the IPv4 connection path from Render, `/ready`, startup logs and the combined 512 MiB Linux workload. [Recovery procedure](PHASE25E_2_DEPLOYMENT_RECOVERY.md)
