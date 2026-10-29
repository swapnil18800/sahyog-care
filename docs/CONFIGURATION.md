# Configuration reference

Default local startup requires **no manual configuration**. Docker generates machine-local configuration in named volumes; see LOCAL_DOCKER.md. `docker/compose.defaults` is a supplied empty input that prevents Compose implicitly loading a host `.env` file and works across Windows/macOS/Linux. Agents must never read actual environment/secret files, private runtime-volume files or saved account files.

The root `.env.example` is only a safe placeholder contract for legacy manual development and optional future hosting. It is not a file to populate for Docker.

| Variable | Visibility / purpose |
|---|---|
| `NEXT_PUBLIC_SUPABASE_URL` | Public browser Auth URL, 127.0.0.1:54321 in Docker |
| `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` | Public client key generated locally; never authorizes a user by itself |
| `SUPABASE_INTERNAL_URL` | Web-server-only Auth gateway URL; Docker uses its private network for SSR validation |
| `API_ORIGIN` | Web-server-only `/api` proxy destination; Docker uses the private API service |
| `SUPABASE_URL` | API-server Auth/optional Storage URL |
| `SUPABASE_PUBLISHABLE_KEY` | Public config sent with verified user's bearer token for provider validation |
| `SUPABASE_SECRET_KEY` | Server-only privileged provider token; generated locally and never bundled into web |
| `DATABASE_URL` | Server-only Postgres DSN; Docker API/worker use the least-privilege runtime role |
| `STORAGE_BACKEND` | Local private named-volume adapter by default; optional hosted Supabase adapter remains separate |
| `PRIVATE_STORAGE_ROOT` | Docker-private uploads path, never under public web files |
| `STORAGE_BUCKET` | Private bucket name for optional hosted storage |
| `MODEL_PROVIDER`, `OCR_PROVIDER` | Disabled/reserved; no runtime model/OCR adapters |
| `MODEL_API_KEY` | Optional future server-only provider key; unused locally |
| `MODEL_DAILY_TOKEN_CAP`, `MODEL_DAILY_COST_CAP` | Reserved zero limits; actual external model calls/tokens/spend remain zero |

PostgreSQL admin and Auth signing credentials are generated into server-only volumes. The web container receives only public Auth settings plus its internal Auth/proxy URLs. The API validates user access tokens through the local provider on every protected request; it never grants access based on the public key, browser role or decoded unverified claims. Auth, consent and appointment checks use actual time. Booking reads the relational directory/schedule/slot tables and current PostgreSQL clock; there is no frozen booking clock. See docs/POSTGRES.md.

## Legacy manual development

The earlier `scripts/app/local.py` helpers are retained for developers who intentionally operate the Supabase CLI stack and Python/Node processes. That stack and its accounts are independent of Docker Compose. It is not needed for installation and must not occupy the Docker recipe's host ports at the same time. The earlier isolated suite remains `scripts/app/local.py acceptance`; it depends on that legacy local provider. The Docker-native `check` service is the default verification path now.

For optional hosting, place credentials directly into trusted service settings, use `.env.example` only for variable names, and follow DEPLOYMENT.md. A hosted account/provider/region/worker remains an external gate; no local setup result proves hosted readiness.
