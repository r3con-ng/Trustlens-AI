# TrustLens AI 2.0

**Pause. Check. Then decide.** TrustLens checks for warning signs in suspicious links and communications, with English, Hindi, and Hinglish rules and an English/Hindi interface. The [dashboard](frontend/src/routes/DashboardPage.tsx) links all five scanners, recent threat-feed status, opt-in history, privacy settings, and the methodology.

| Scanner | Page | Input and checks |
| --- | --- | --- |
| URL Check | `/scan/url` | HTTP(S) address structure and exact URLhaus reputation when a current snapshot is configured |
| Message Check | `/scan/message` | SMS or chat wording and up to five distinct embedded addresses |
| Call Transcript | `/scan/call` | Written transcript, including pressure, authority claims, requests for remote access, and transfers to purported safe accounts |
| Email Check | `/scan/email` | Pasted body or UTF-8 `.eml` source; sender and reply-to domains, supplied authentication results, links and attachment metadata |
| QR Check | `/scan/qr` | PNG, JPEG, WebP, or pasted decoded text; HTTP(S) destinations use the same checks as URL Check |

Addresses are inspected passively. The scanners never open a submitted destination, resolve its DNS, load remote email content, or execute attachments. QR images are decoded in the browser; only the reviewed decoded text is submitted. Call Transcript accepts text only. Sender headers and written transcripts do not establish anyone’s identity or voice authenticity.

Reports distinguish **Suspicious** from **Inconclusive**, explain the checks and limitations, and leave risk score and confidence unset. OpenRouter ordering, private history, and URLhaus reputation are optional. The bundled URL and SMS models can run for evaluation; their current artifacts are not eligible to contribute evidence. See the [model card](ml/README.md) and [architecture plan](TrustLens-AI-2.0-Architecture-and-Implementation-Plan.md).

## Run locally

Use Node.js 20.19+ or 22.12+, Python 3.12 for parity with Vercel, and [uv](https://docs.astral.sh/uv/). From the repository root:

```sh
mkdir -p .cache/tmp
export TMPDIR="$PWD/.cache/tmp" UV_CACHE_DIR="$PWD/.cache/uv" UV_PROJECT_ENVIRONMENT="$PWD/.cache/venv"
uv sync --locked --python 3.12
.cache/venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers
```

In a second terminal from the same directory:

```sh
npm --prefix frontend ci
npm --prefix frontend run dev -- --host 127.0.0.1
```

Open [127.0.0.1:5173](http://127.0.0.1:5173/). Vite proxies `/api/v1` to port 8000. If using another API port, set `TRUSTLENS_API_ORIGIN` when starting Vite.

The interface follows the device theme until a manual override is selected. The language and theme are saved in the browser. Drop `logo.png` and either `favicon.png` or `favicon.ico` in [`frontend/public/`](frontend/public/); PNG takes favicon precedence, and `trustlens.svg` is the fallback. Rebuild for production after replacing artwork.

## Configure optional services

Set these variables for **FastAPI** before startup. None are needed to run the rule-based scanners. Use separate settings and credentials for local, preview, and production. See [`.env.example`](.env.example) for a template.

| Environment variable | Purpose |
| --- | --- |
| `URLHAUS_AUTH_KEY` | abuse.ch Auth-Key used by the daily refresh to download the current URLhaus CSV; never sent to browsers |
| `TRUSTLENS_URLHAUS_CSV` | Optional packaged fallback CSV for local development or an operator-supplied deployment |
| `TRUSTLENS_DATABASE_URL` | PostgreSQL connection string for the restricted runtime role; hosted Vercel connections use `sslmode=verify-full` and the bundled CA certificates unless `sslrootcert` specifies a different trust bundle |
| `CRON_SECRET` | Random secret for the retention and feed-refresh endpoints; required on Vercel when history or live URLhaus is enabled |
| `OPENROUTER_API_KEY` | Server-side OpenRouter key with a provider-side usage cap |
| `TRUSTLENS_OPENROUTER_MODEL` | OpenRouter model ID with JSON output and a provider that supports the requested data-collection opt-out; up to four comma-separated IDs are tried in order, so a throttled free model can fall back to another |
| `TRUSTLENS_MODELS` | `shadow` (default) or `off`. `supporting` additionally requires explicit approval in the model registry for that artifact |

### URLhaus reputation

Create a free [abuse.ch Auth-Key](https://auth.abuse.ch/) and set `URLHAUS_AUTH_KEY` for the hosted environment. The daily Vercel cron calls `GET /api/v1/maintenance/refresh-urlhaus` with `CRON_SECRET`; the function downloads the current `recent.csv` over TLS, validates its header and rows, and stores a compact snapshot in PostgreSQL. Only sorted 16-byte digests are stored, never the provider's raw URLs. Cold starts load the snapshot into memory, and a copy that passes the 24-hour freshness window is reloaded from PostgreSQL (attempted at most every five minutes), so warm instances do not keep an expired feed. The function runs with a 30-second maximum duration and a 25-second internal budget covering download, parsing, and the database write; a timeout or invalid feed returns `503` and keeps the previous usable snapshot.

For local development, set `TRUSTLENS_URLHAUS_CSV` to an uncompressed export, for example `.cache/urlhaus/recent.csv`, and preserve the `# Last updated:` header. A packaged file at `backend/feeds/recent.csv` remains a fallback for operator deployments. Stale snapshots (older than 24 hours), unusable files, or files over 128 MiB are unavailable. A match is evidence that the exact normalized URL was listed for malware distribution; a miss is not proof of safety. TrustLens does not send lookups to URLhaus. The dashboard exposes the snapshot timestamp and count, not the URL list.

Matching normalizes only DNS-equivalent host spellings and HTTP defaults: the scheme and host are lowercased, IDN labels are converted to their ASCII form, a trailing host dot is removed, default `:80`/`:443` ports are omitted, and credentials before `@` are ignored because they do not change the destination. Everything that identifies a different resource stays exact, including non-default ports, paths, and query strings (an empty `?` differs from no query). A listing for one path therefore does not cover another path on the same host, and a fragment is ignored because it is not sent to the server. URLhaus entries that do not parse as HTTP(S) URLs are skipped; the feed is not a blocklist of every risky address.

### Private history and feedback

Run [`backend/sql/001_history.sql`](backend/sql/001_history.sql) and [`backend/sql/002_urlhaus.sql`](backend/sql/002_urlhaus.sql) as the migration role that owns the tables, using a direct PostgreSQL connection (`psql -v ON_ERROR_STOP=1 -f backend/sql/001_history.sql -f backend/sql/002_urlhaus.sql`). Or set `TRUSTLENS_MIGRATION_DATABASE_URL` and run `scripts/migrate.sh`. Create a separate login role for the application with no ownership, superuser role, or `BYPASSRLS` privilege. Grant only:

```sql
GRANT USAGE ON SCHEMA public TO trustlens_app;
GRANT SELECT, INSERT, DELETE ON public.trustlens_scan_reports TO trustlens_app;
GRANT SELECT, INSERT, UPDATE ON public.trustlens_feedback TO trustlens_app;
GRANT SELECT, INSERT, UPDATE ON public.trustlens_feed_snapshots TO trustlens_app;
GRANT EXECUTE ON FUNCTION public.trustlens_purge_expired() TO trustlens_app;
```

Point `TRUSTLENS_DATABASE_URL` at that login. Use a managed pooled connection near the Vercel function region and a TLS hostname/certificate supported by the provider. The function opens at most four connections per instance. Keep migration credentials out of the application.

History is off until enabled in `/settings`. The browser generates and stores a private key; the database stores its digest and a redacted bilingual report. Reports are limited to 50 per key, expire after 30 days, and can be deleted with their feedback. Clearing site data removes the browser’s access. `GET /api/v1/maintenance/purge` with the `CRON_SECRET` bearer token physically removes expired rows. Vercel runs this daily in production, and refreshes the URLhaus snapshot daily at 04:15 UTC. Invoke either endpoint manually on a protected preview to verify it; for self-hosting, schedule the same requests or run `SELECT public.trustlens_purge_expired();` with an authorized database role. Apply the same retention policy to managed database backups as appropriate.

### OpenRouter evidence priorities

Enable with both OpenRouter variables and opt in via `/settings`. Only predefined evidence codes, sources, and severity levels are sent, and only when there are at least two findings. The API accepts a shortlist of existing codes and uses TrustLens’s own bilingual titles. Invalid output, provider errors, timeouts, and throttling fall back to the ordinary report. No submitted text, URL component, or sender is included in the provider request. Free OpenRouter models are throttled by the provider, so list several comma-separated IDs; the request keeps the data-collection opt-out, and the interface states when ordering was unavailable.

## Analysis API

Local OpenAPI UI: [127.0.0.1:8000/docs](http://127.0.0.1:8000/docs). `GET /api/v1/health` checks availability, `GET /api/v1/capabilities` lists configured services, and `GET /api/v1/intelligence/summary` describes the URLhaus snapshot.

| POST endpoint under `/api/v1` | JSON input | Maximum characters |
| --- | --- | ---: |
| `/analyze/url` | `{"url":"example.com"}` | 2,048 |
| `/analyze/message` | `{"text":"The meeting is tomorrow."}` | 5,000 |
| `/analyze/call-transcript` | `{"transcript":"Caller: The meeting is tomorrow."}` | 10,000 |
| `/analyze/email` | `{"email":"The meeting is tomorrow."}` | 48,000 |
| `/analyze/qr` | `{"payload":"https://example.com/"}` | 4,096 |

Each scan takes optional `explain` and `save_report` booleans, both defaulting to `false`. History (`GET` or `DELETE /scans` and `/scans/{scan_id}`) and `POST /feedback` require the same 32-byte hex bearer key used to save the report. Feedback takes `scan_id` and a `verdict` of `helpful`, `too_strong`, or `missed_warning`. Saved reports omit the original input, destinations and sender fields. Immediate reports show the normalized host and port for URLs, never the path, query, credentials, or fragment.

Narrative fields use `{en, hi}` so translation does not resubmit an input. API responses use `X-Request-ID` and `Cache-Control: no-store`; scanner errors use stable `detail.code` values. Per-process rate limits are 60 API requests per minute per IP, 30 private operations per minute per history key, and up to 3 OpenRouter requests per minute per IP (20 total per process). Apply a Vercel Firewall rule for `/api/v1/*` and a provider-side spend cap before public release; in-process limits do not span function instances.

## Verify

Run the backend suite from the project directory. Set `TRUSTLENS_TEST_DATABASE_URL` and `TRUSTLENS_TEST_DATABASE_ADMIN_URL` to a **disposable, migrated PostgreSQL database** to run the permission, retention and concurrent-write tests. The app test DSN must use the restricted role above. External provider tests use a local URLhaus fixture and a mocked OpenRouter transport.

```sh
.cache/venv/bin/python -m pytest -q -o cache_dir=.cache/pytest backend/tests
source .cache/venv/bin/activate
export PLAYWRIGHT_BROWSERS_PATH="$PWD/.cache/playwright"
npm --prefix frontend exec -- playwright install --only-shell chromium
npm --prefix frontend test
```

Set `TRUSTLENS_DATABASE_URL` to the same disposable app DSN for the Playwright history round trip. On Linux with system Chromium, a short cache path avoids socket-length errors:

```sh
TMPDIR="/proc/$$/cwd/.cache/tmp" PLAYWRIGHT_CHROMIUM_EXECUTABLE=/usr/bin/chromium npm --prefix frontend test
```

## Vercel release

[`app.py`](app.py), [`pyproject.toml`](pyproject.toml), and [`vercel.json`](vercel.json) define a same-origin Vercel project: the Vite build is served as static assets, known React routes serve the frontend shell on direct visits, and `/api/v1` uses FastAPI. Vercel installs the runtime dependencies from [`uv.lock`](uv.lock).

To check the production entry point locally, run:

```sh
npm --prefix frontend run build
.cache/venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 4180 --no-access-log --no-proxy-headers
```

On port 4180, verify a scanner deep link, `/api/v1/health`, an unknown API path (JSON 404), and a missing asset (404). Use the hosted preview to confirm Vercel routing and response headers. Vercel CLI 66.6.0 in local mode can stop the Python worker while a browser is loading assets; run `app:app` directly for local browser checks.

After deploying a protected preview, run `TRUSTLENS_SMOKE_BASE_URL=https://your-preview.example CRON_SECRET=... scripts/smoke.sh` to check routing, security headers, history authentication, and maintenance authentication.

1. Link the approved Vercel project with this directory as the project root. If connecting Git, import a repository that contains this directory and set its Root Directory accordingly. Use Node.js 22 or 24 and the Python version in `.python-version`. Enable Deployment Protection before uploading the first build.
2. Migrate the preview database and configure the needed server-side variables. Run `vercel deploy --dry` to inspect the proposed framework and uploads, then deploy a protected preview. Check public asset routing, response headers, database TLS and role, provider responses, bundle size, cold starts, and logs. A local preview does not verify those hosted behaviors.
3. Configure production secrets, cron, rate limits, and budget alerts. Promote the verified release. Record the deployed revision and, if using Git, the release tag.

For rollback, promote the previous healthy Vercel deployment and review its environment and compatible SQL schema. Set `TRUSTLENS_MODELS=off` (and redeploy) to disable model inference independently. Logs include request IDs, durations, assessment and service statuses, and model version/timing; configure dashboards for errors, latency, provider failures and budget, and review the feedback queue before using it for any future training.
