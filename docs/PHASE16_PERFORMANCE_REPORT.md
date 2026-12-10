# Phase 16 performance report

> Scope: bounded workload characteristics and measured verification counts. No new optimization is claimed.

## Measurement posture

Phase 16 is an authentication and authorization phase. No new performance script was added, simulator speed was not exercised for optimization, and no latency improvement is claimed. The relevant evidence is structural: bounded data access, bounded rate limiting, bounded audit reads and a passing authoritative URL sweep against the running local services.

## Bounded behavior

| Area | Bound |
| --- | --- |
| Auth rate limit | `AUTH_RATE_LIMIT_PER_MINUTE`, default `30`, keyed by client host and authentication path. |
| Login lockout | Five failures per email within a 15-minute window. |
| Session lookup | SHA-256 hash indexed in `auth_sessions.session_token_hash`. |
| Session inventory | `list_sessions` limits to 100 rows per merchant. |
| Security events | `limit` validated from 1 to 200 with offset pagination. |
| Token lifetime | Absolute TTL default 720 minutes; idle timeout default 30 minutes. |
| SSE | Existing single shared connection, replay limit and heartbeat settings from Phase 05 remain unchanged. |
| Exports | Existing server-side scoped exports remain bounded by authoritative query filters. |

## Observed functional throughput

`scripts/verify_phase16_auth.py` executed `126` real HTTP checks against `http://localhost:8010` using three role sessions plus an unauthenticated client. All `126` checks passed. The manifest records response byte counts per URL but intentionally does not store credential, cookie or token values. The run included authenticated SSE, five scoped exports, detail/evidence/timeline subviews and denial checks.

## Build and test throughput

- Backend Pytest: `230 passed`.
- Frontend unit tests: `20` files, `136` tests passed.
- Frontend ESLint and TypeScript: passed.
- Next.js production build: passed.
- Full Playwright: `228 total`, `196 passed`, `32 skipped`, `0 failed`.
- Financial validator: `validation_passed=true`, `23 PASS` checks.
- Phase 16 screenshots: `40` PNGs present, all `20` exact required filenames present.

## Local environment

Backend health reported `status=ok`, `version=1.0.0-phase16`, `environment=development`. Alembic current was `a16b1c2d3e4f (head)`. Frontend remained on port `3000`, backend on port `8010`, PostgreSQL on port `5432`, and the simulator was `stopped` at handoff. The unrelated service on port `8000` was not touched.

## Honest limitations

These are local functional results, not production benchmarks. No concurrency profile, large-session-count benchmark, external network latency study or security stress test was performed. Phase 14.5 special performance optimization remains `UNVERIFIED` as a separate legacy item.

## Prototype boundaries (explicit)

- No real external email or notifications are sent.
- No MFA is implemented; the UI marks MFA unavailable.
- Password reset and invitation token delivery are development-only and never available in production configuration.
- No production authentication hardening beyond this prototype is claimed.
- No Gemini/RAG is implemented or invoked by Phase 16.
- No real gateway or bank operations are performed.
- No public deployment is performed.
- Phase 17 is not started and must not be started without explicit approval.
