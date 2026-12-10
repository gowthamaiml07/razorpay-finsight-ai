# Free deployment supabase

Create one private bucket called finsight-private on the Free project. Keep public access disabled. Use the HTTPS project URL and legacy service_role credential on Render. The API authorizes the merchant-owned document or report before object access. It stores files under uploads or reports, followed by the merchant and record keys. Document workers materialize private files inside a disposable directory. Authorized preview and download responses continue to come from FastAPI over the direct browser API path.

Database records and extracted evidence remain in PostgreSQL. Existing CSV, Excel and PDF report formats use the same report storage adapter. Upload and download paths were exercised against a mocked Storage REST endpoint. Live Supabase persistence, ACLs and restart behavior are release checks. [Private downloads](https://supabase.com/docs/guides/storage/serving/downloads) · [Storage quota](https://supabase.com/docs/guides/storage/pricing)


## Phase 25A.1

Set the private bucket object-size limit to 32 MiB to match STORAGE_MAX_OBJECT_BYTES=33554432. The application document limit is 20 MiB. Monitor object storage and egress usage in the provider dashboard. Verify a bucket rejection above the object limit before publishing the demo. Browser previews and downloads use the same Render origin.
