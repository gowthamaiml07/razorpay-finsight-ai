# Free HTTPS authentication architecture

One Free Render web service serves Next.js and FastAPI from `https://YOUR-SERVICE.onrender.com`. nginx is the public listener. Next.js and the one FastAPI worker bind to loopback. nginx forwards `/api/v1/`, `/health` and `/ready` to FastAPI. The frontend uses relative API URLs. Set `BACKEND_CORS_ORIGINS` to the exact HTTPS service origin and `AUTH_COOKIE_SECURE=true`. The existing opaque host-only HttpOnly session cookie, server-side expiry, CSRF and merchant authorization apply. This design needs neither a purchased domain nor a browser token refresh implementation.

| Alternative | Assessment |
| --- | --- |
| Direct Vercel and Render | Different browser sites. Cookie delivery can depend on browser third-party cookie policy. |
| Vercel rewrite | Same-origin browser interface, though external rewrites have a 120-second timeout. Vercel Functions also enforce a 4.5 MB request/response limit. |
| Browser access tokens | Requires new refresh, revocation and storage semantics for this application's existing cookie sessions. |
| Single Render origin | Direct streaming proxy and shared free HTTPS origin. Both runtimes share the 512 MiB memory budget. |

nginx disables proxy request and response buffering. Its 22 MiB envelope allows the application's 20 MiB multipart file limit, and the upstream inactivity timer is 180 seconds. These are internal proxy settings. Exercise public ingress with live SSE reconnect, Gemini streaming, multipart uploads near 20 MiB and authorized report downloads before release. [Vercel limits](https://vercel.com/docs/limits) · [Next.js self-hosting](https://nextjs.org/docs/pages/guides/self-hosting) · [Render Free](https://render.com/docs/free)
