# Local Docker operations

The README is the quick-start source of truth. `Dockerfile` has application, web, PostgreSQL and Auth targets; `compose.yaml` starts all required services. No Docker-in-Docker, host Docker socket mount, hosted Supabase project, managed worker is required. Optional external inference is disabled by default.

## Startup sequence and ports

1. `bootstrap`: generate a per-machine database password, API database password, Auth signing secret and legacy Supabase-compatible public/admin JWTs. Reuse existing values on later starts. Only the public client key and public Auth URL enter the frontend.
2. `db`: PostgreSQL 16, private Docker network; initialize separate Auth and application database roles.
3. `auth`: official Supabase GoTrue v2.197.0 image; email/password enabled, public email/password signup enabled, anonymous login disabled. Local signup and admin-created users are confirmed immediately; no email is delivered. Public signup creates patient-only profiles through the verified API; staff accounts remain operator-provisioned.
4. `gateway`: localhost **54321**; Auth under `/auth/v1/`, public admin routes blocked. The browser and API still require real user tokens. This is not a substitute authentication system.
5. `setup`: apply schema/import the explicit seed; provision 23 default local Auth users (all 16 doctors, three patients, two caregivers, frontdesk and audit) and map verified subjects to app actors. Seed owned patient histories, once-only patient/doctor appointments, clinics, schedules and rolling live slots. Create an independent expired-caregiver actor/grant. Reruns keep existing account passwords and mutable data.
6. `api`: localhost **8000**, FastAPI health `/api/v1/health`, contracts `/docs`; least-privilege `care_runtime` login granted the `care_api` group. Browser roles have no private schema grants.
7. `worker`: process the Postgres queue using the private uploads volume; independent heartbeat health check.
8. `web`: localhost **3000**; Node 22 / Next.js production server, generated public configuration and server-side `/api` proxy. Server-side session refresh uses the internal gateway URL with the same explicit auth-cookie name as the browser. It compiles at startup so per-machine public configuration is bundled correctly.

Compose waits for health and successful setup, rather than racing database initialization. All published ports bind to 127.0.0.1. Use that hostname consistently for browser cookies and CORS. No Postgres/Auth-admin port is published directly. Optional `accounts` and `check` tool services share the same images and private local network.

## Persistent volumes

| Volume | Contents | Who uses it |
|---|---|---|
| `runtime` | Generated signing/DB secrets and internal runtime configuration | bootstrap, database/Auth, trusted server/setup tools; not web/browser |
| `public_config` | Public Auth URL/client key and frontend proxy origin | bootstrap and web |
| `database` | Auth password hashes, actor mappings, bookings, immutable notes, audits, processing states | Postgres |
| `accounts` | Per-machine generated test-account passwords, email/role/subject mapping | setup and explicit human account command only |
| `uploads` | Private fictional PDF/image uploads | API and worker only |
| `verification` | Private persistence-test checkpoint, no credential display | Docker check tool only |

Private account/config files are written with mode 0600 in private volume directories. They are **no-read files for agents**. The normal app/service logs never print them. The human's explicit `accounts list` command intentionally displays the saved local test passwords; never paste its output into tickets, screenshots or commits. This machine-local credential saving is explicitly requested for the local demo and supersedes the earlier provider-only password-storage instruction; it is not a production credential design.

A checkout on a different machine creates its own keys and passwords. `down`/`up`, Docker Desktop restarts and rebuilds retain volumes. Keep database, accounts and runtime volumes together. Copying only one can break identity/signature mappings. Named volumes belong to Compose project `sahyog-care-local`; this recipe supports one installation per machine. Concurrent installations require distinct public URLs, ports and cookie names, beyond the default recipe.

## New local accounts

`accounts create --role patient --email you@sahyog.demo` creates an attributable provider identity and server-side app actor, with a generated saved password. Role templates: patient-001 owner, active document-001 caregiver, clinician doctor-003 assigned encounter, front desk assigned patient-001, or compliance metadata audit. It never lets a browser-supplied role grant access. Duplicate emails are rejected rather than silently replacing credentials. View passwords using `accounts list` in your private terminal. No real-person onboarding, new patient fixture or medical relationship is inferred.

Default negative-test accounts include patient-002, doctor-001 and a caregiver with an expired grant. Tests can demonstrate ownership, assignment and expiry without changing active grants. Consent and Auth expiry use current time. A narrow, document-001-only active caregiver test grant is initialised once for 30 days; restarts do not renew it. Appointment availability is generated from editable Postgres working hours for the next seven calendar days.

## Local checks and boundaries

`docker compose --env-file docker/compose.defaults run --rm check` signs in internally with saved credentials and prints only PASS labels. It checks every saved account, identity/consent/role boundaries, idempotent booking, stale slot, citation resolution, real API upload and running worker, linked scribe version/signature gates, withheld patient plan, audit, signup/admin restrictions, and the web proxy. It creates synthetic bookings/uploads/note versions in this demo database and retains them as attributable evidence; later checks reuse the linked booking. It never prints test passwords or tokens. Later runs also verify that saved default credentials/keys, the first linked booking, uploaded document and immutable signed-note hash match the private checkpoint across restarts.

The original seven-group isolated Supabase CLI test suite remains available as the legacy development path; Docker checks are the default setup verification. This minimal local stack deliberately uses private filesystem-backed Docker storage, not the optional hosted Supabase Storage service. Local printed-image/scanned-PDF OCR and malware scanning are implemented; accuracy is not clinically validated. External transcription/models require explicit private configuration. Clinical approval remains false. Large/hosted direct uploads remain a separate deployment gate.

First setup needs internet access for registry images and npm/Python dependencies. With the default no-key configuration, the application makes no paid model calls; Docker Desktop resources and local disk are still required. This is a local setup, not a production deployment.

Official implementation references checked 29 October 2026: [Supabase self-hosted Compose configuration](https://github.com/supabase/supabase/blob/master/docker/docker-compose.yml), [Supabase Auth configuration](https://github.com/supabase/auth/blob/master/README.md), [Docker dependency readiness](https://docs.docker.com/compose/how-tos/startup-order/). No static upstream example signing secrets/passwords are copied.

## Troubleshooting

- Ports already in use: stop the earlier manual app and Supabase CLI stack; Compose uses separate volumes and does not delete the old data.
- Setup not ready: run `docker compose --env-file docker/compose.defaults ps` and `docker compose --env-file docker/compose.defaults logs --tail=50 setup api worker web`. Do not print runtime/account files to diagnose configuration.
- Sign-in fails after switching stacks: use the Docker-generated password from the account command, clear the old session/sign in again, and use 127.0.0.1 consistently.
- First download/build fails: verify Docker Desktop is running, registry/network access and available disk/RAM, then rerun the startup command. Existing volumes are reused.
- Restart versus reset: `down` preserves volumes; `down -v` is an intentional complete local deletion and generates new credentials next time.

The current machine also contains `setup-check@sahyog.demo`, created to verify the custom-account command. It is not a default on fresh machines. Full configuration/legacy-path reference: [CONFIGURATION.md](CONFIGURATION.md).

## Optional developer verification of a fresh machine

`python3 docker/verify_fresh.py` builds a uniquely named disposable Compose project with empty volumes and no published host ports, verifies all 23 defaults, doctor coverage, patient/frontdesk boundaries and the linked journey, and removes only that project’s test volumes in a finally block. It never targets `sahyog-care-local`. Its report is `docs/docker-fresh-check.txt`; the main-stack report is `docs/docker-check.txt`. Python is needed only to run this optional developer verifier, not to install or operate the app.

## Public patient registration

Visit `/sign-up`, enter a test email, password (8+ characters), and matching confirmation. Local Auth signs the user in immediately; this local convenience does not verify ownership of the email. Use fictional/test addresses. No external API key or SMTP service is required. Password reset/email recovery is not implemented.

The API validates the provider session before atomically creating one actor and one empty private patient profile per subject. Roles and patient IDs in browser metadata are ignored. Repeated/concurrent setup returns the same profile; existing staff mappings are retained. The private SQL registration function is unavailable to browser database roles. A failed API setup can be retried with **Finish account setup** or by signing in again.

Select a slot before signup/sign-in to resume booking. Only its public slot ID and an opaque retry key are retained in this tab’s session storage. No reservation is made until confirmation; a claimed time requires a new selection. New patients can book and view their empty records; demo records, fixture uploads, assigned clinician encounters and audit remain restricted. The seeded patient is still needed for the complete records/SOAP demo.

Public users and password hashes persist in the database volume across `down`/`up`; public passwords are never stored in the operator account file or displayed by `accounts list`. Operator-created accounts retain the separately documented generated-password storage. An operator account creation attempt using a publicly registered email is refused; use a different email.

To update an existing running installation after changing Auth configuration, run `docker compose --env-file docker/compose.defaults up --build --force-recreate -d --wait`. Volumes are preserved. Normal fresh installation uses the README command. Do not use `down -v` to upgrade.

The check additionally registers two temporary synthetic users through public Auth, tests concurrent profile creation, duplicate registration/login, metadata spoofing, private-record/staff denials, operator-email collision, and UUID-profile booking/retry. Credentials exist only in checker memory; test identities/bookings remain in this local demo database as evidence. A private checkpoint retains only subject/profile/booking identifiers to verify persistence on later runs.

## Localhost and Auth CORS

Both `http://localhost:3000` and `http://127.0.0.1:3000` are supported. The Auth gateway maps those exact origins to the matching Access-Control-Allow-Origin value, adds Vary: Origin, and handles signup/sign-in preflights. Other origins receive no CORS grant. The client Auth URL can remain `http://127.0.0.1:54321` for either app address. No wildcard or disabled browser protection is needed. Sessions are hostname-specific; use one address consistently.

After a source/configuration update, use the README force-recreate command to regenerate local settings and restart the gateway/Auth/web with existing volumes. `docker compose --env-file docker/compose.defaults exec -T gateway nginx -t` validates gateway syntax. `docker compose --env-file docker/compose.defaults exec -T gateway nginx -s reload` applies a gateway-only configuration edit. The current live check includes actual public signup/password login and matching preflight headers from both origins, plus rejection of an untrusted origin.

## Local AI gateway and trace viewer

The stack now also starts an internal LiteLLM proxy, an OpenTelemetry Collector and Jaeger. The Jaeger viewer is exposed at **http://127.0.0.1:16686** and LiteLLM at **http://127.0.0.1:4000/ui**, both on loopback. The collector stays on the Docker network. LiteLLM requires a separate generated operator login; display it privately with `docker compose --env-file docker/compose.defaults run --rm accounts dashboard`. Its database/role cannot access clinical/Auth schemas. Bootstrap adds a generated internal proxy credential while preserving existing local keys/passwords. Provider keys are passed only to LiteLLM. Model inference stays disabled with the normal no-key startup command. See [Jev configuration and tracking](JEV_AND_TRACKING.md).

Jaeger diagnostics are metadata-only and ephemeral in this local setup; request/audit/model-attempt metadata persists in PostgreSQL. The trace viewer is local operational tooling, not a patient-facing record store. `docker/fresh-check.yaml` resets the LiteLLM and Jaeger published ports for isolated acceptance projects. The acceptance runner refuses live-inference flags before model calls; use the fresh verifier while keeping the main app live.
