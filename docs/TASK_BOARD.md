# Four-person mainline task board

Contracts are shared first: API v1/OpenAPI, stable fixture IDs, errors, note/document states, trace/citation formats and UI tokens. This board assigns future work; no additional agents or people are claimed to have participated in this implementation.

| Owner | Module boundary / delivered baseline | Next handoff / exit evidence |
|---|---|---|
| Patient booking owner | `web/components/domains/{home,doctors,signin}.tsx`; shared UI only | API owner accepts changed contract first; directory/filter/keyboard/responsive booking checks; no duplicate slot logic in UI |
| Records/intake owner | `domains/{records,symptoms}.tsx`; `services/records.py`, private storage adapter and worker | Agree schema with lead; signed-upload + queue + owned-citation acceptance; no clinical routing or arbitrary unscanned intake |
| Clinician owner | `domains/clinician.tsx`; scribe/version/comparison services | Evidence/immutable versions/sign state checks; qualification/signature gate owner approves any patient publication changes |
| Lead/integration owner | Auth, access, DB migration, booking service, audit/quota, contracts, deployment, acceptance | Integration suite and all viewport screenshots; hosted preview proof; coordinate API compatibility and grants |

Integration order: health/auth/seed → direct booking → records/worker → scribe/comparison → audit/recovery/screenshots → hosted proof → future MCP. Changes merge to one integrated journey. Reuse `components/ui.tsx`, `lib/api.ts`, and `services/access.py`; do not copy authorization or booking rules into separate UIs/tools. Each owner hands off changed API schema, focused verification and dependency/rollback notes.

Product scope is now organized into [four role flows](PRODUCT_FLOWS.md): Patient, Doctor, Medical store and Front desk. The medical-store workspace remains pending. Its next work package must define operator-provisioned store identity, store assignment, catalogue/stock services and least-privilege API contracts before UI delivery. The existing pharmacy catalogue does not establish a completed store flow. Fulfilment must remain blocked while clinical approval and a real clinical signature are absent. Keep caregiver and audit access as supporting controls.

Rollback: preserve the retained standalone bootstrap, active clinical datasets and previous immutable note versions. v1/v1.1 were retired under the user's 1 November approval after migration and fresh-install verification; see [retention](DATA_RETENTION.md). New schema changes require additive migrations/backups by an operator; disable new endpoints/feature entry points to roll back presentation. Do not mutate signed payloads or rewrite clinical statuses. No production migration or public deployment has been performed. Restoring pre-lifecycle application code alone is unsafe after cancellation/rescheduling: keep the new lifecycle service until an operator has reconciled cancelled rows, reused slots and change history.
