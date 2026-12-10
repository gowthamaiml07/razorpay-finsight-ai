# Free deployment supabase

Create one private bucket called finsight-private on the Free project. Keep public access disabled. The API authorizes the merchant-owned document or report before object access. It stores files under uploads or reports, followed by the merchant and record keys. Document workers materialize private files inside a disposable directory. FastAPI serves authorized previews and downloads.

Set SUPABASE_URL to the HTTPS project origin and SUPABASE_SECRET_KEY to the project's new server-side secret key. The adapter sends this key only in the apikey header. Existing installations can use SUPABASE_SERVICE_ROLE_KEY with a legacy service_role JWT when SUPABASE_SECRET_KEY is unset. Keep either credential on the backend. [Supabase key migration guide](https://supabase.com/docs/guides/getting-started/migrating-to-new-api-keys)

Database records and extracted evidence remain in PostgreSQL. CSV, Excel and PDF report formats use the same report storage adapter. [Private downloads](https://supabase.com/docs/guides/storage/serving/downloads) · [Storage quota](https://supabase.com/docs/guides/storage/pricing)


## Phase 25A.1

Set the private bucket object-size limit to 32 MiB to match STORAGE_MAX_OBJECT_BYTES=33554432. The application document limit is 20 MiB. Monitor object storage and egress usage in the provider dashboard. Verify a bucket rejection above the object limit before publishing the demo. Browser previews and downloads use the same Render origin.

## Phase 25D live verification

Run `backend/.venv/Scripts/python.exe scripts/run_phase25d_supabase.py` from the repository root with the separate ignored Supabase and Neon environment files. Use `--preflight` to check bucket metadata without uploading files or opening Neon.

The Supabase API confirmed that `finsight-private` is private, has a 33,554,432-byte object limit and accepts the adapter's `application/octet-stream` uploads. The backend downloaded all ten uploaded synthetic PDFs using their persisted Neon document mappings. All ten SHA-256 values matched. Anonymous requests to the public, authenticated and ordinary object paths were denied. A different application merchant received 404 before storage access.

CSV, XLSX and PDF report exports passed live write, owner download and checksum checks. Anonymous and cross-merchant downloads were denied. The verifier rolled back its temporary report records and removed the three report objects. Existing report records were preserved. The local result manifest is `data/manifests/phase25d_supabase_verification.json`. Hosted browser and restart checks remain release gates.
