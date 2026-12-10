# Free deployment guide

Phase 25A prepares the existing application for a private synthetic demonstration. Remaining Phase 24.1 enhancements are paused. The working tree has no Git metadata. A local source archive was saved under storage/local before the changes.

Use GitHub Free for the private repository, Render Free for the combined Next.js and FastAPI HTTPS service, Neon Free for a dedicated synthetic database, and private Supabase Storage for files. Verify account plans and quota settings before provisioning.

- [Environment variables](FREE_DEPLOYMENT_ENV_VARIABLES.md)
- [Render build and startup](FREE_DEPLOYMENT_RENDER.md)
- [Neon migrations and seed](FREE_DEPLOYMENT_NEON.md)
- [Supabase private storage](FREE_DEPLOYMENT_SUPABASE.md)
- [Same-origin authentication](FREE_DEPLOYMENT_AUTH_ARCHITECTURE.md)
- [Memory verification](FREE_DEPLOYMENT_MEMORY_OPTIMIZATION.md)
- [Reduced seed report](FREE_DEPLOYMENT_CLOUD_SEED_REPORT.md)
- [Release gates](FREE_DEPLOYMENT_RELEASE_GATES.md)
- [Private GitHub preparation](FREE_DEPLOYMENT_GITHUB.md)
- [Resource report](FREE_DEPLOYMENT_RESOURCE_REPORT.md)
- [Security report](FREE_DEPLOYMENT_SECURITY_REPORT.md)
- [Execution checkpoint](FREE_DEPLOYMENT_EXECUTION_CHECKPOINT.md)


## Current status

The same-origin image uses Render's existing HTTPS hostname. The isolated reduced synthetic seed measured 40,597,171 bytes and passed 23 financial checks. The existing development database stays local. The release still requires constrained Linux image testing and live provider checks.
