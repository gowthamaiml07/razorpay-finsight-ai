# Free deployment guide

The deployment preparation uses the existing application as a private synthetic demonstration. Remaining Phase 24.1 enhancements are paused. The source repository is private.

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

Neon holds the reduced synthetic dataset, which passed 23 financial checks. Supabase holds ten checksum-verified synthetic PDFs. The same-origin image is configured for the eventual Render HTTPS hostname. The release still requires a constrained Linux image run and hosted verification. [Current release gates](FREE_DEPLOYMENT_RELEASE_GATES.md)
