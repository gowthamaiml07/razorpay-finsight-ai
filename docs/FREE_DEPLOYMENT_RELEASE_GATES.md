# Phase 25A.1 release gates

The release remains pending Linux memory and hosted verification.

1. Review the secret scan and stage only application source and sanitized templates using [GitHub preparation](FREE_DEPLOYMENT_GITHUB.md). The next manual deployment step is authorization to create the empty private GitHub repository and push the reviewed first commit.
2. In zero-cost accounts, configure the dedicated Neon database and a private Supabase bucket. Apply Alembic and the reduced seed using [Neon setup](FREE_DEPLOYMENT_NEON.md). Verify the exact database name, migration head, TLS and object access.
3. Build the image from `Dockerfile.same-origin` and exercise [constrained Linux workloads](FREE_DEPLOYMENT_MEMORY_OPTIMIZATION.md). Capture cold/warm peak memory and OOM status under 512 MiB.
4. Deploy the Free Render web service with `render.yaml`. Check `/ready` and authenticated browser sign-in, logout, denied anonymous access, CSRF/origin denial, viewer authorization and merchant isolation. Repeat after a cold start.
5. Verify hosted SSE reconnect and replay, long Gemini responses, authorized uploads and previews, PDF/CSV/XLSX reports, object privacy and persistence after restart. Review quota usage and reject uploads beyond the configured bucket file limit.
6. Verify the selected Gemini model remains eligible for free usage in the configured project. Confirm one genuinely generated, evidence-grounded response. Record deterministic fallback separately and verify throttling and quota behavior.

Use synthetic data in every cloud check. Keep paid billing off. Record the results per gate before announcing a hosted deployment.
