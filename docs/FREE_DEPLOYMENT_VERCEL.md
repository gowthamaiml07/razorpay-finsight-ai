# Free deployment vercel

Create a Next.js project with Root Directory frontend, install command npm ci, build command npm run build and the Next.js default output. Use Hobby for a personal non-commercial demonstration. Configure NEXT_PUBLIC_DIRECT_API=true and NEXT_PUBLIC_API_BASE_URL to the direct authenticated HTTPS API origin. The cloud build disables external rewrites, so SSE streams and uploads travel directly to Render. The current backend upload cap remains 20 MiB.

Use existing sibling domains such as app.example.test and api.example.test under a domain you control, with HTTPS enabled on both. The backend uses host-only, Secure, SameSite=Lax cookies and the frontend obtains CSRF tokens through an authenticated request. Configure BACKEND_CORS_ORIGINS to exactly the frontend origin. Test sign-in, SSE, document preview and uploads on the actual domains before any public launch. Default Vercel and Render provider domains are different sites, which blocks this authentication design.

Vercel documents a 120-second external rewrite limit and a separate function body size limit. The direct configuration keeps streams and uploads outside those limits. [Hobby conditions](https://vercel.com/docs/plans/hobby) · [Platform limits](https://vercel.com/docs/limits)


Use Node 24.x to match the locally verified v24.20.0 build. The hosted Node runtime remains an account-side setting.

## Phase 25A.1

Phase 25A.1 uses the [single Render origin](FREE_DEPLOYMENT_AUTH_ARCHITECTURE.md). The Vercel profile above is optional for an existing same-site HTTPS domain pair.
