# Future MCP interface — after integrated baseline

**Status: design seam only; no custom MCP server is implemented.** A future adapter imports the same booking, access, quota, audit and handoff services used by FastAPI. Authentication/transport is separate from clinical approval. It cannot turn raw symptoms into clearance.

Each request carries a verified transport identity, server-resolved actor scope, patient ID, purpose, trace context and bounded typed input. Subject/role cannot be supplied as authority by the model. Enforce the same consent, ownership, assignment, quota and idempotency rules before tool execution. Persist metadata-only outcomes; never log raw conversation/health text or return unnecessary source text.

| Narrow tool | Input | Output / current gate |
|---|---|---|
| `lookup_care_route` | Patient, authored concern context or raw text with length cap | Until approval: human_handoff, null route, no model clearance; link reviewed policy context only |
| `eligible_doctors` | Approved route version and patient scope | Currently disabled. After clinical/NLP gate: eligible fictional directory IDs, minimum next-slot data; no invented specialties |
| `next_slots` | Doctor ID, bounded time window, page limit | Existing directory/slot service, not model availability |
| `confirm_booking` | Patient, slot, explicit patient confirmation, idempotency key | Existing `booking.book`; one appointment or stable conflict |
| `request_human_handoff` | Patient/purpose, structured reason category | Shared handoff service; metadata-only handoff ID/state |

Do not expose raw SQL/database access, unrestricted document search, patient-data export, medication writes, signature transitions or patient-plan publication as tools. Initial MCP scope does not need record Q&A or clinical writes. Tool discovery never grants additional role permissions.

## Work package and go/no-go

1. Lead extracts shared directory/handoff operations as needed without changing their rules; freezes tool input/output schemas and auth binding. Add quotas and metadata trace at adapter boundary using existing core services.
2. Implement transport with explicit user confirmation for booking and safe retry/recovery. Run tool contract tests against the same services and database contention checks as API.
3. **Clinical NO-GO** for routine chatbot routes/shortlists until a qualified clinician approves four-group concern rules, India handoff language and specialty mappings, and an independent natural-language pre-AI gate evaluation meets agreed recall/abstention thresholds. Thresholds and evaluation owner are not invented here; client/clinical reviewer must define them.
4. Evaluate multilingual input, negation, uncertain/mixed symptoms, policy versioning, tool failures, session expiry and booking contention on an appropriately independent reserved set controlled by its evaluation owner. Existing reserved cases stay out of developer prompts/tuning/UI.
5. Human review of evidence makes the go/no-go decision. AI/team review is never clinical approval. Failure keeps handoff-only behavior and direct booking available separately. Rollback disables MCP transport while the integrated API/UI continues to run.
