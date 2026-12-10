# Free deployment execution checkpoint

- Paused Phase 24.1 enhancements and reviewed the application sign-offs and service configuration.
- Saved a source-only backup at storage/local/phase25a-source-backup.zip.
- Added private cloud storage, bounded Render runtime configuration, direct browser API mode and a separate synthetic cloud seed command.
- Measured the development database and stored files through read-only operations. A full database copy exceeds the current Neon Free quota.
- Recorded tested versus outstanding deployment checks in the resource and security reports.


## Local verification

- Backend regressions passed 367 tests with two existing framework warnings. The suite includes authentication, SSE, storage, cloud origin and readiness checks.
- Frontend lint, type checking, 198 unit tests and the production build passed. The direct HTTPS profile disabled rewrites and rejected an insecure API origin.
- All 23 financial integrity checks passed. [Result manifest](../data/manifests/validation_report_phase25a.json)
- Read-only PostgreSQL inspection verified the migration at a22b1c2d3e4f, the persisted generation model at gemini-3.1-flash-lite, and zero active simulators.
- The prepared readiness probe returned HTTP 200. The cloud launcher rejected the local profile. Dashboard, Assistant and backend health all returned HTTP 200 against the running development services. Windows opened Dashboard and Assistant.
- Development services stayed on 3000, 8010 and 5432. Port 8000 was left untouched. The existing development service processes were retained.
- No Git repository was initialized, source was uploaded, or cloud service provisioned.

## Remaining release checks

Confirm an existing same-site HTTPS domain arrangement and the smaller synthetic dataset scope. Build and exercise the Linux container under Render's memory and CPU limits. Verify the dedicated Neon account, TLS, migrations and reconnection, private Supabase persistence across a restart, and authentication, uploads and SSE across the actual domains. Confirm unbilled account quotas and Render traffic terms before provisioning.

## Phase 25A.1 verification

The Docker deployment now routes the UI and API through one Render HTTPS origin. The reduced seed was run twice against a disposable PostgreSQL database. Its final size was 40,597,171 bytes, with 10 keyword evidence chunks and zero vector rows. All 23 financial checks passed.

The backend passed 367 regression tests, including authentication, SSE, document OCR and mocked private storage. Frontend lint, TypeScript, 198 unit tests and the standalone production build passed. The static secret scan reported zero candidates in the scanned source. Git 2.56.1 is installed and the workspace has no Git metadata.

Dashboard, Assistant and backend health returned HTTP 200 against the retained development services. Windows opened Dashboard and Assistant. PostgreSQL returned zero active simulators. Listeners on 3000, 8010 and 5432 stayed running, and port 8000 was left untouched.

The Phase 25A.1 release gates supersede the earlier same-site domain requirement. Linux image, peak memory and live provider verification remain pending. See [release gates](FREE_DEPLOYMENT_RELEASE_GATES.md).

## Phase 25C Neon verification

The direct Neon Singapore endpoint authenticated with certificate verification and channel binding. The verified database and role were `neondb` and `neondb_owner`. The migration reached `a22b1c2d3e4f`. The reduced seed passed all 23 financial checks and the second run retained the dataset. PostgreSQL measured 40,910,848 bytes. Keyword retrieval and tenant isolation passed. A rolled-back pgvector 0.8.7 probe confirmed compatibility. The ten synthetic document files await private Supabase upload. Render was not deployed. [Neon results and handoff](FREE_DEPLOYMENT_NEON.md)

## Phase 25D private storage verification

The new Supabase secret key authenticated through the apikey header. The private 32 MiB bucket accepted the application uploads. All ten synthetic PDF checksums matched the persisted Neon mappings and owner downloads. Anonymous object access and cross-merchant document and report access were denied. CSV, XLSX and PDF report probes passed and were removed after verification. Render deployment and hosted browser and restart checks remain pending. [Supabase verification](FREE_DEPLOYMENT_SUPABASE.md)

## Phase 25E.1 source verification

The final backend suite passed 371 tests against disposable databases, including secure HTTPS cookies and CSRF, authenticated SSE and tenant scoping, document uploads, report downloads, launcher routing and Supabase key selection. Frontend ESLint, TypeScript, 198 unit tests and the standalone production build passed. The temporary loopback standalone server returned HTTP 200 for the login and health routes and HTTP 401 for anonymous access to the protected auth route.

The read-only cloud check validated the direct Neon identity and TLS, three pooled connections plus one overflow with pre-ping, zero active simulators and all ten Supabase PDF checksums. The existing local and cloud datasets were preserved.

The source includes an nginx configuration test in the Docker image build. Docker and WSL were unavailable on this host. Linux image execution and peak memory below 512 MiB remain unverified, as do the actual Render ingress and cold-start flows. Render was not deployed. [Render configuration](FREE_DEPLOYMENT_RENDER.md) · [Release gates](FREE_DEPLOYMENT_RELEASE_GATES.md)
