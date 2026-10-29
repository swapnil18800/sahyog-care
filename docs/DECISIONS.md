# Scope reconciliation and service decisions

The November 1 demo is a closed synthetic workflow demonstration. All choices below are implementation decisions, not clinical approvals.

| Source conflict / gap | Implemented decision |
|---|---|
| Must-haves request symptom→specialty→3 doctors; v1.1 has only unapproved structured proposals | Symptom entry persists metadata-only human handoff. No NLP clearance, routine route or shortlist. Direct booking remains independent |
| Must-haves request final signed note, patient medication list and notification | Immutable simulated workflow versions only; notification is explicitly simulated; patient list is always withheld |
| Must-haves require audio deletion within 24 hours; WAV assets are silence and original versions immutable | No raw audio intake, transcription or deletion job. Do not claim retention execution. Use authored transcript |
| Record dataset has more cases than this factual baseline can answer | Exact bounded historical-status fact with verified page span; other questions abstain or hand off |
| Prescription fixtures include image variants and field labels, without measured OCR | Accept only known patient-owned synthetic PDF bytes. Fixture page projection, no OCR/handwriting performance claim |
| Consent rows encode alternative scenarios, often with same grantee/resource | Seed only the active grant. Isolated acceptance creates a separate actor with one expired grant |
| Earlier build section asks for commit; final delivery explicitly says not to commit | Git initialized after ignore rules; changes left unstaged/uncommitted |
| Front-desk account is only scoped to patient-001 | Override stays within assigned scope; no blanket front-desk access |

| Component | License/portability | November 1 rationale, usage/region/export/replacement |
|---|---|---|
| Next.js/React/TypeScript | MIT, portable Node app | Local build works; self-host with Node/container if desired. No third-party asset copying |
| FastAPI/Uvicorn/Psycopg | MIT/BSD/LGPL-family open-source packages; retain upstream notices if redistributed | Thin API, portable services; Python container replacement for Vercel |
| PostgreSQL | PostgreSQL License | Primary durable mutable state; no extra vector service. SQL schema/export with pg_dump from trusted operator shell; never dump credentials/health text into logs |
| Supabase local Auth/Postgres/Storage | Open-source stack; Docker-based local setup verified; individual component licenses apply | Real local email/password without a fake role selector. Supabase local storage is used as portable option; local filesystem adapter is the smallest laptop-only path |
| Vercel hosted UI/API — managed exception, not deployed | Managed terms; not represented as open source | Small preview and low demo traffic assumed; plan/account allowance **not verified**. Selected region TBD. Export Git source/build config; replace with Node + Uvicorn containers. No public availability/uptime promise |
| Hosted Supabase Auth/Postgres — managed exception, not provisioned | Managed service built around open components | Reduces account/database operations for demo. Free-tier sufficiency and account quotas **not verified**; no purchase made. Region requires client choice. Export DB/auth configuration with provider guidance; replace with operated local/self-hosted stack. Password credentials remain provider-managed |
| Hosted Supabase private Storage — managed exception, not provisioned | Managed S3-compatible service interface | Direct uploads bypass function limits. Tiny allowlisted PDFs assumed; region/egress/limits **not verified**. Export private objects through authenticated operator; replace storage adapter with operated S3-compatible store |
| Worker host — external gate | Portable Python process | Separate reliable process required; provider/budget/region undecided. Local worker verified. No paid or closed orchestration introduced |
| Models, OCR, STT, external observability | None integrated | Model calls/tokens/spend zero by construction. No accuracy metrics or paid provider claim |

No additional S3 server was selected for redistribution or hosting, so no unverified MinIO/license/cost assumption is needed. A new store requires a current license, operating-cost and operator review. The existing Supabase Storage adapter is the hosted portable seam. Hosted exceptions are optional pending account access, region and budget approval; local operation is available now. These services have no demonstrated production compliance for real patient data.

## Decisions needed

1. Qualified clinician: approve four-group concern rules, India-specific handoff destination/wording, routine symptom-to-specialty mappings and a measured natural-language pre-AI gate before any route/shortlist.
2. Prescribing clinician/pharmacist: approve fictional medicine normalization, conflicting prescription/current-use/draft handling, and patient-safe instructions. A real clinical signature system is a separate gate.
3. Client: approved private deployment account/team, region, data rights, worker host, usage budget and access roster. Inherited synthetic-source redistribution rights remain unresolved.
4. Product/clinical owner: real notification transport and retry policy, audio consent/retention/deletion execution and validation, OCR/general intake scope and scanning policy.

Next smallest slice: authenticate Vercel, provision private hosted Supabase and worker, then prove browser → API → direct private upload → queued worker → cited page on one preview. Keep all clinical release flags disabled throughout.
