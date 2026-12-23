# Cloud deployment and release checks

Deploy a staging environment first. Render's web service and background worker, the persistent disk, and database operations can incur charges. Review provider pricing and region before creating resources. No live account details belong in this repository.

## Storage and migration

1. Create a dedicated Supabase project. Enable [pgvector](https://supabase.com/docs/guides/database/extensions/pgvector) in the extensions schema. Use a direct or session-mode Postgres URL with TLS, preferably sslmode=verify-full with the provider CA. Use an application role with permission to create its own private schemas, use the extension schema and create tables. Keep medintel and mi_* schemas outside the exposed Data API schemas. Do not allow untrusted roles to create objects on the application search path.
2. The migration command creates or verifies a [private Storage bucket](https://supabase.com/docs/guides/storage/security/access-control) named medintel-imports. Allow application access only. Configure a retention check for abandoned uploads. The service uses random object names, verifies the digest and requests deletion after processing. Inspect object storage for orphans after worker or network failure. A server secret key is privileged and must never reach Vercel or the browser.
3. Set DATABASE_URL in the backend environment. Run `python -m scripts.migrate_cloud` for a fresh schema. To import existing data, stop writes, take an encrypted backup of the local database, indexes and corpus, then run `python -m scripts.migrate_cloud --from-sqlite data/workbench.sqlite3 --index-dir data/research-index` from a trusted host. The target workbench must be empty. Workbench migration is transactional. Each project index has its own transaction. Retry indexes alone with --index-dir if interrupted. Use only matching source and destination project IDs. Verify inventory, events, review counts and retrieval before cutover. No patient data.
4. Back up the database including private schemas, the regulatory disk and any separately licensed corpus files. Rehearse restoration. To roll back, stop writes, reconcile any post-cutover edits, and restore the prior app and matching backups. Never operate separate writable copies.

## Render API and worker

Create the shared environment group **medintel-private** with DATABASE_URL, SUPABASE_URL (https://PROJECT.supabase.co), STORAGE_KEY and STORAGE_BUCKET. Use the same group for both services. The blueprint enables QUEUE_IMPORTS=true for both. Set it explicitly when running the migration locally against cloud storage. Keep the administrator key exclusive to the web service. Import [render.yaml](../render.yaml) using [Render Blueprints](https://render.com/docs/blueprint-spec). Set ALLOWED_ORIGINS to the final HTTPS frontend origin without a trailing slash. Retrieve the generated ADMIN_API_KEY privately. Add GEMINI_API_KEY to the web service only if optional AI is needed. Never reuse a key from Git history.

The Docker build verifies the MiniLM archive. The web service runs migrations before deploy. Keep one web instance while rate limits are process-local. Check that the non-root service can write /app/data. Provide permitted regulatory originals separately under the configured CORPUS_ROOT, preserving manifest paths. Chroma and regulatory uploads still require persistent storage. Never treat imported research as approved guidance.

Check /health for liveness and /ready for the cloud schema and extension. Inspect the worker logs and imports table for stale jobs. Jobs are claimed with a 30-minute lease. Failed imports require a fresh submission. Confirm processing and bucket cleanup with a small synthetic file. Verify an unrelated account cannot access it.

## Vercel UI

Automatic Vercel Git deployments are paused in vercel.json. Remove the git.deploymentEnabled override only when ready to launch. Use framework preset Other. Set only BACKEND_ORIGIN to the trusted HTTPS Render origin without a path or trailing slash. [vercel.json](../vercel.json) installs Jinja and builds seven static pages with [Build Output API routing](https://vercel.com/docs/build-output-api/configuration). The /api routes proxy to Render. Any party controlling that origin can receive access keys. Use a separate staging backend for previews. Never put database or API credentials in frontend build settings. Restrict preview deployments and protect the backend with provider rate limits.

Verify login, project isolation, trial search, a queued synthetic upload, search, proposal review and JSON export from the deployed origin. Check proxy upload limits before accepting larger documents. For CI use TEST_POSTGRES_URL only with an empty disposable database. The integration test writes data.

## Public release

Confirm all historical secrets were revoked and review repository history with Gitleaks. Enable private vulnerability reporting, secret scanning, push protection and required CI checks in GitHub. Review distribution rights for every asset. The Apache licence applies to project code. Third-party literature, datasets, models, trademarks and externally hosted assets retain their own terms. Repository visibility is a separate owner decision.
