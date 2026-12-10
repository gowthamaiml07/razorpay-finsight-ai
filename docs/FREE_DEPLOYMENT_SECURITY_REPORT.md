# Free deployment security report

Production startup requires TLS-verifying database configuration, secure cookies, an explicit HTTPS origin allowlist and configured private object storage. The direct API sends credentials and uses the existing session, RBAC and CSRF boundaries. Tests cover exact frontend origin matching, unsafe file paths and namespaced private storage. The cloud seed provisions a restricted viewer through an interactive password prompt. A private source archive and ignore rules exclude credentials, generated files and local sessions from release preparation.

The Gemini cloud profile limits configured generation to gemini-3.1-flash-lite and adds process-wide request caps across existing gateway calls. These counters reset with the process. Google account quotas remain the enforcement boundary for zero spend, so keep the project unbilled. Production cloud credentials and the actual domains still need verification. [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing)


The source scan returned zero candidates for its configured signatures. The scan covers source patterns and is complementary to manual staging review. The documented same-site domain requirement and live private bucket verification remain release gates.

## Phase 25A.1

Phase 25A.1 uses the same Render HTTPS origin for both UI and API, preserving host-only secure cookies, CSRF checks and merchant isolation. The combined image requires live proxy and browser verification. See the [authentication architecture](FREE_DEPLOYMENT_AUTH_ARCHITECTURE.md).
