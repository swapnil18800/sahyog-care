# Four-person mainline task board

Contracts are shared first: API v1/OpenAPI, stable fixture IDs, errors, note/document states, trace/citation formats and UI tokens. This board assigns future work; no additional agents or people are claimed to have participated in this implementation.

| Owner | Module boundary / delivered baseline | Next handoff / exit evidence |
|---|---|---|
| Patient booking owner | `web/components/domains/{home,doctors,signin}.tsx`; shared UI only | API owner accepts changed contract first; directory/filter/keyboard/responsive booking checks; no duplicate slot logic in UI |
| Records/intake owner | `domains/{records,symptoms}.tsx`; `services/records.py`, private storage adapter and worker | Agree schema with lead; signed-upload + queue + owned-citation acceptance; no clinical routing or arbitrary unscanned intake |
| Clinician owner | `domains/clinician.tsx`; scribe/version/comparison services | Evidence/immutable versions/sign state checks; qualification/signature gate owner approves any patient publication changes |
| Lead/integration owner | Auth, access, DB migration, booking service, audit/quota, contracts, deployment, acceptance | Integration suite and all viewport screenshots; hosted preview proof; coordinate API compatibility and grants |

Integration order: health/auth/seed → direct booking → records/worker → scribe/comparison → audit/recovery/screenshots → hosted proof → future MCP. Changes merge to one integrated journey. Reuse `components/ui.tsx`, `lib/api.ts`, and `services/access.py`; do not copy authorization or booking rules into separate UIs/tools. Each owner hands off changed API schema, focused verification and dependency/rollback notes.

Rollback: preserve original datasets and previous immutable note versions. New schema changes require additive migrations/backups by an operator; disable new endpoints/feature entry points to roll back presentation. Do not drop original fixtures, mutate signed payloads or rewrite clinical statuses. No production migration or public deployment has been performed.
