> This document covers optional future hosting. Current local startup is fully Docker-based and does not require Vercel or hosted Supabase. See [LOCAL_DOCKER.md](LOCAL_DOCKER.md).

# Deployment runbook and external gates

Chosen topology: **two Vercel projects from this private monorepo**, root directories `web/` (Next.js) and `api/` (FastAPI). Account-specific Services availability was not established, so it is not assumed. Frontend rewrites `/api/:path*` to `${API_ORIGIN}/api/:path*`. FastAPI exposes `/api/v1/health`; `api/pyproject.toml` selects `app.main:app`. Server-side provider validation needs no browser CORS grant to FastAPI.

**Measured blocker:** `python3 scripts/app/safe_vercel_check.py` returned “Vercel CLI has no usable account session. Human login required; no deployment attempted.” No Vercel project, preview URL, hosted database, region or hosted authorized call has been verified. Local auth/database success is not hosted deployment evidence. This check occurred during implementation once the minimal health endpoint/web foundation existed; workflow work continued locally.

Human operator prerequisites:

1. Sign into Vercel directly with `npx vercel login`; do not send account tokens in chat. Select the team/project and approved region.
2. Create a private Supabase demo project, choose region with client, enable patient registration with email/password and require email confirmation for a hosted environment (local Docker alone autoconfirms); configure email delivery before exposing signup. Put provider/storage/DB credentials directly into Vercel/API/worker secret settings, using `.env.example` as a name contract.
3. Run `api/migrations/001_baseline.sql` as a migration administrator, import `api/seed.json` via `python -m api.app.seed` in a trusted setup shell, and provision individual auth users. Map each provider UUID to `care.actors.subject` using a parameterized operator command. The local provision helper deliberately refuses remote providers. No passwords are seeded.
4. Use a dedicated login granted `care_api` for runtime DSN, with only schema/table permissions defined by migration. Migration/provision credentials do not belong in the browser. Set `sslmode=require` and use a transaction pooler supported by the account. Backend private DB access remains actor-scoped in services even when an elevated connection is used.
5. Create **private** bucket `sahyog-private`, max size 20 MB, PDF MIME allowlist. Set `STORAGE_BACKEND=supabase`, server-only Storage admin key. Restrict storage policies: browser does not receive list/read grants. Signed upload requests are authorized by API for an owned byte-allowlisted fixture; URL TTL is provider-defined (currently two hours). For production/general intake, add scanning/quarantine before readiness; this baseline admits only known fictional bytes and does not claim antivirus.
6. Deploy `api/` first (`npx vercel --cwd api` after human account/team linkage), then `web/` with API_ORIGIN set to its API preview and public Supabase configuration set at frontend build time. Do not leave the local API default on hosting. Preview protection must permit the frontend's server rewrite to reach the API; configure an account-approved bypass mechanism if required, without exposing it to browser code.
7. Run the independent Python worker in a durable container/VM with the same DB and private storage settings. No always-running worker is claimed on Vercel functions. Until a worker host is supplied, hosted document processing is blocked even if web and API deploy successfully. A scheduled single-step worker can be a later deployment slice, with authenticated scheduling/retry evidence.

**Upload path:** browser → API intent (small JSON, verified bearer/ownership) → short-lived signed URL → private Supabase Storage directly → API complete (small JSON) → durable Postgres queue → independent worker → owner-only status/page Q&A. Objects do not pass through Next.js/FastAPI function bodies on hosting. Local-only PUT is capped at 1 MB. Hosted local-disk adapter fails closed. Never use Vercel function disk for durable storage. Only PDF fixtures are supported in this baseline; no large image/audio support is advertised.

Preview acceptance (all **NOT RUN** until accounts/services exist): frontend page; `/api/v1/health` via rewrite; email/password sign-in; signed bearer `/me`; linked booking retry; signed direct PDF upload; worker readiness; cited owned page; cross-patient denial. Record deployment ID/URLs, region and redacted evidence in VERIFICATION.md. Do not publish the dataset as public static assets.

Official guidance checked 29 October 2026:

- [FastAPI supported entrypoints and Python configuration](https://vercel.com/docs/frameworks/backend/fastapi)
- [Python runtime](https://vercel.com/docs/functions/runtimes/python)
- [Monorepo project roots](https://vercel.com/docs/monorepos)
- [Function limits: 4.5 MB body limit](https://vercel.com/docs/functions/limitations)
- [Supabase SSR clients and verified cookie refresh](https://supabase.com/docs/guides/auth/server-side/nextjs)
- [Provider user validation](https://supabase.com/docs/reference/python/auth-getuser)
- [Private signed upload URL](https://supabase.com/docs/reference/python/storage-from-createsigneduploadurl)
- [Email provider versus global registration configuration](https://github.com/supabase/cli/issues/7055)
