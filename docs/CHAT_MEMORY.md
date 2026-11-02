# Doctor and prescription chat memory

2–3 November 2026. The user authorized implementation in both chats and selected **opt-in, seven-day expiry**, with review and forgetting controls. This supersedes earlier memory-off descriptions for these two chats only. Mia's booking/symptom flow is unchanged.

## Memory layers

| Layer | Implemented behaviour |
|---|---|
| Working / short-term | Bounded recent conversation and an allowlisted topic/date hint. Doctor follow-ups such as “What about tomorrow?” retain the previous read-only intent; prescription pronouns resolve only against the selected source's medicines. Available without saving. |
| Persistent conversation | Explicit per-chat opt-in stores up to twelve user questions plus validated topic metadata in private PostgreSQL. Reload and API restart can restore the conversation. No browser localStorage, external memory provider or new generative summarization is used. |
| Episodic | Timestamped topic timeline: what was discussed, source medicine when clear, and resolved doctor date. Each exchange can be forgotten. Summaries are deterministic topic labels, not inferred clinical facts. |
| Semantic preferences | Explicit Standard/Larger text-size preference, persisted within that same chat and expiry. No arbitrary “remember these instructions” field or automatic health profile. |
| Source-backed knowledge | Medical facts remain in existing authorized records and services. Prescription source fingerprints invalidate stale memory. Doctor replies are recomputed from the current assigned schedule/records, including the original resolved date of a saved Today/Tomorrow question. |
| Procedural rules | Authorization, source validation, medication-publication limits and other workflow rules remain version-controlled service code. Conversation memory cannot rewrite those rules or learn new executable actions. |

The distinction between short-term state and semantic/episodic/procedural memory follows the [LangGraph memory overview](https://langchain-ai.github.io/langgraph/concepts/memory/). The current deterministic chats use a shared purpose-built PostgreSQL service rather than introducing a graph/checkpoint framework or vector database solely for memory. A future model/MCP adapter must reuse that service and its authorization/retention rules.

## Consent, scope and retention

Open **Chat memory** inside either chat. **Enable 7-day memory** starts a new saved conversation; earlier unsaved exchanges are not imported. Users can review the topic timeline, forget an exchange, edit text size or **Forget saved chat**. Prescription **Clear this conversation** also forgets the saved chat when memory is enabled. Without opt-in, questions remain transient and no memory row is created.

Scope is `(verified actor, flow, context)`: one prescription document for the patient flow and one selected workspace date for the doctor day assistant. Sharing a patient scope does not share an actor's memories. Staff and caregivers cannot access patient prescription memory. Doctor memory is not a cross-patient health profile and does not provide a new patient-specific clinical-chat or prescribing workflow.

Expiry is fixed at seven days from consent, not seven days from the last message. Saving a preference or adding a turn does not renew it. Expired memory is rejected immediately on the server. A bounded worker purge removes expired rows about once a minute; reads also remove an expired matching row. The browser clears restored content when its expiry timer fires. Forgetting removes the row's questions, topic metadata and preference; medical records, metadata-only audit and model-cost ledgers are separate and remain intact. This is deletion from the application store, not a claim about external-provider retention, database backups or physical disk erasure.

Only user questions and validated topic metadata are saved. Source pages, consultation transcripts, generated diagnosis/allergy/current-use claims, patient lists, appointment counts, provider payloads and assistant clinical snapshots are not copied into memory. Requests rejected or left uncertain by moderation, and doctor out-of-scope instructions, are not saved. Restored answers are reconstructed locally from the current authorized source or service. No paid generation or moderation call runs merely to load saved history. Optional existing moderation still accounts for each new question normally.

## Engineering boundaries

- `api/app/services/chat_memory.py` owns opt-in, source signature, projections, version checks, idempotent turn IDs and forgetting. Typed thin adapters live in `memory_routes.py` / `memory_schemas.py`; the doctor and prescription services own current source authorization and replies.
- Migration `013_chat_memory.sql` adds private `care.chat_memories`, actor-scoped RLS using a transaction-local verified-actor context, a twelve-exchange/100 kB row bound, indexes, no browser grants and an expiry-only worker function. Security-definer code has an empty search path and schema-qualified table references, following [Supabase's function guidance](https://supabase.com/docs/guides/database/functions).
- Every memory read revalidates role and source access. Upload memory also rechecks readiness and private-byte integrity. A changed prescription fingerprint clears saved turns before returning content. Forget-all remains available to the owner even when the source is no longer readable.
- A request must present the current saved-memory version to use or append saved context. Concurrent updates cannot silently overwrite each other. Repeating an already saved turn ID returns a source-refreshed reply without a second moderation attempt; reusing it for different text fails. Source changes, deletion and expiry fail closed rather than resurrecting a thread.
- There are at most thirty active saved contexts per actor. Only the last twelve exchanges remain in a context. These limits bound storage and reconstruction work; they are not an unbounded lifelong memory service.
- Audit and telemetry receive action/route/version outcomes only, with no memory questions or content. No new provider key, external memory service or embedding service is required.

## Verification and operation

Focused unit tests: **107 passed** across `test_chat_memory.py` and the existing prescription, intake, consultation and moderation tests. `docker/check_chat_memory.py` passed using only temporary synthetic identities to exercise real Auth/HTTP/PostgreSQL/RLS, consent, fixed expiry, reload reconstruction, same-patient/different-actor separation, doctor isolation, editable preferences, individual deletion, concurrent versions, idempotent replay without paid re-moderation, bounds and expiry purge. It removes its identities and cascading memory rows and is included in the default Docker checker. Standalone command: `docker compose --env-file docker/compose.defaults run --rm --no-deps --entrypoint python check -m docker.check_chat_memory`. On a live-moderation installation its new synthetic questions use that configured, metered service; restore/replay does not make another moderation call.

Passed: the live browser checker exercised both memory panels, reload and an actual API restart, text-size persistence, topic timeline, source invalidation, individual forgetting and forget-all. It also verified that an unreadable prescription hides saved content while keeping owner erasure available. Temporary identities, uploads and memory rows were removed. Screenshots were inspected at 390×844, 768×1024, 1280×800, 1366×768 and 1440×900 with no document overflow. A separate doctor-widget check verified text contrast of at least 4.5:1 at all five viewports. Temporary evidence lives under `/private/tmp/sahyog-ui-check/{doctor,prescription}-memory-*.png`.

Passed: frontend type checks, production builds, additive migration/setup, code-format checks and healthy API/worker/web after update. The full fresh-install suite was not rerun for this slice; its earlier unrelated reschedule replay failure remains documented in [the prior report](SOAP_AND_UPLOAD_FIXES.md). No all-green full-suite claim is made. Changes remain uncommitted.

Apply the normal README Docker update command; setup applies the additive migration before API/worker startup. Keep the private volumes. To roll back UI/service behaviour, hide/disable memory requests and leave the expiry worker running until existing consented rows have expired or been explicitly forgotten. Do not restore a pre-memory worker alone while retaining memory indefinitely. No real patient data or public deployment is authorized by this slice.
