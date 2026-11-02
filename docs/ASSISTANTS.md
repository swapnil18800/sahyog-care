# Doctor brief and Mia — updated 2 November 2026

Doctor Home begins with a date-scoped day brief: appointment count, distinct booked patients, their recorded condition groups and the hour(s) with the most appointment starts in IST. Conditions may overlap for one patient. Counts use all assigned bookings for the date, not a model estimate. Surgery planning is not represented in the database, so the card explicitly says **Not tracked** rather than asserting zero procedures.

Specialty reading links to short, authored article descriptions from [NIDDK diabetes](https://www.niddk.nih.gov/health-information/diabetes/overview/managing-diabetes), [NIDDK hypothyroidism](https://www.niddk.nih.gov/health-information/endocrine-diseases/hypothyroidism), [NHLBI blood pressure](https://www.nhlbi.nih.gov/health/high-blood-pressure) and [NHS allergic rhinitis](https://www.nhs.uk/conditions/allergic-rhinitis/). These are background reading links, not copied article corpora or generated patient treatment advice.

The doctor chat selects deterministic, read-only service operations. It can show the verified doctor's appointments, the booked patient mix, busiest hour, surgery-data status and curated article list. Every private query uses the provider-verified actor's doctor ID; message text cannot supply an identity, execute a query, change a booking or access another doctor's patients. Explicit Today/Tomorrow/Upcoming wording overrides the currently selected fallback date for new questions. Chat is transient by default; the user-authorized **Chat memory** control can save a bounded private conversation and preferences for seven days. Restored replies re-read current authorized services. This is not patient clinical memory. See [memory layers and controls](CHAT_MEMORY.md).

## Patient Mia

Guest Home and signed-in patient Home offer **Not sure which doctor can help you? Talk to Mia**. Mia now supports a narrow, user-authorized synthetic symptom-navigation flow as well as independent direct booking. Supported descriptions include tiredness, mild cold/cough or nasal symptoms, recurring itchy/sneezing concerns and patient-stated existing-condition follow-ups. Unrecognized or mixed unsupported complaints hand off instead of guessing.

Before showing symptom-based options, Mia asks three explicit questions: urgent concerns now, whether the appointment is for an adult, and pregnancy/immunosuppression/worsening or new symptoms with a major ongoing condition. Answers start empty. Urgent reports produce a 112 handoff with no booking cards. Uncertainty, children and complex contexts require human assessment. Negated urgent phrases prompt clarification; a negative phrase never clears a concern. New symptom text restarts the questions, and affirmative urgent text overrides prior answers and selected appointments.

General Medicine is the broad adult assessment option. Recurring nasal/eye concerns can also offer Allergy; established-condition follow-ups can offer a relevant directory specialty. These optional specialist filters are application navigation inferences, not source-validated triage rules or a diagnosis. References: [NHS fatigue](https://www.nhs.uk/symptoms/tiredness-and-fatigue/), [NHS common cold](https://www.nhs.uk/conditions/common-cold/) and [NHS allergic rhinitis](https://www.nhs.uk/conditions/allergic-rhinitis/). The [official India helpline directory](https://www.india.gov.in/directory/helpline) lists 112 for integrated emergency response; links open the dialler without placing calls automatically.

The bounded LangGraph runs safety checks before public directory choices. An opaque, random, 15-minute process-local token binds a supported pattern to completed questions. Only pattern enums and expiry/screened state are held in bounded memory; raw symptom text is not stored. Expiry, server restart or a different API process requires repeating the concern. The current local API runs one process; multi-instance deployment needs a shared ephemeral token store before use. Tokens do not grant booking authorization, and clients cannot invent a completed screen. Clinical approval remains false; this is not clinical clearance or validated natural-language triage. Production symptom routing still requires clinician review and measured safety evaluation.

No appointment is created by a chat message or by selecting a card. **Confirm appointment** calls the existing bearer-protected booking service, which checks ownership, live slot eligibility and idempotency. A guest saves only the public slot/key intent and resumes the established sign-in/review flow. Unknown confirmation outcomes retain the same intent/key for retry; known stale slots require a fresh eligible time. A failed safety-message request retries the original message, never silently substitutes a booking request.

No-key mode runs locally without external model calls. Optional Mia classification now uses the actual TypeSafe Jev 1.14 native decision API through local LiteLLM and OpenRouter; consultation transcription remains independently configured. See [Jev and tracking](JEV_AND_TRACKING.md). There is no new durable cross-visit memory, external article ingestion, uploaded corpus or medical recommendation engine.

## Roster appointment seed

Operator setup fills each active doctor's future calendar toward three booked visits, counting existing bookings. It uses the existing three fictional patient profiles and their existing four-condition scope, chooses live eligible slots, and avoids observed patient/doctor overlaps when adding visits. Existing visits, operator edits, clinical source IDs, preparation, signed notes, moved bookings and cancellations are retained. No surgery fixtures are invented.

A once-per-doctor marker prevents reseeding on restart or moving aged visits back into the future. Times naturally become historical. The initial running installation added **28 appointments**, giving all **16 doctors** future coverage at verification. Setup happens before API startup; this does not add a new global patient-overlap rule to the existing booking service.

## Verification

- [56 unit tests](assistants-unit-check.txt) passed: deterministic classification, exact UI phrases, urgent/mixed/negated/control-character inputs, scope denials, date precedence and consultation regression.
- [Running-stack checks](assistants-flow-check.txt) and [fresh-volume checks](docker-fresh-check.txt) passed. All 23 fresh logins work; all 16 doctors have scoped accounts and appointment coverage. Main data/passwords were preserved; only the disposable fresh project was removed.
- Mia's public choice/review calls were verified not to create appointments. The separate bearer-protected Confirm call creates one booking; same-key replay returns the same visit and the claimed slot no longer produces a new review.
- [Browser results](assistants-browser-check.txt) passed. Doctor brief/chat were checked at five viewports. Guest review resumes the selected slot after sign-in; urgent input removes prior booking cards; an interrupted confirmation retries the identical intent/key. No provider calls or persistent UI test identities were used.
- TypeScript, production build, touched-file formatting and diff checks passed. Existing consultation, record ownership, reception denials and booking lifecycle remain covered by the full check.
- Screenshots: [doctor desktop](screenshots/doctor-brief-1366.png), [doctor mobile](screenshots/doctor-brief-390.png), [scoped chat](screenshots/doctor-assistant-1440.png), [Mia review](screenshots/mia-review-390.png) and [Mia handoff](screenshots/mia-emergency-390.png).

All changes remain uncommitted. These checks do not constitute clinical triage validation or approval.

## Symptom-navigation verification — 2 November 2026

- [86 focused unit/regression tests](mia-symptom-unit-check.txt) passed, including supported patterns, mixed unsupported complaints, negation, forged/expired tokens, scope questions, urgent overrides and doctor/consultation regressions.
- [Complete running-stack check](mia-symptom-flow-check.txt) passed, including protected booking, records, staff denials and signup.
- [New browser checks](mia-symptom-browser-check.txt) passed at mobile 390 and desktop 1366: cough to screening/General Medicine/live-slot review, optional Allergy switching, negated-urgent clarification and affirmative-urgent card removal. Public choices created no appointments. Screenshots were inspected: [questions](screenshots/mia-screening-390.png), [review](screenshots/mia-symptom-review-390.png), [doctor options](screenshots/mia-options-1366.png).
- Frontend typecheck/production build, Prettier and diff checks passed. Existing browser sign-in/retry evidence above predates this update; the requested additional rerun was declined. No clinical-validation claim is made.

## TypeSafe Jev and tracing update — 2 November 2026

The actual `typesafe/jev-1.14` model can classify urgency, information sufficiency and the four-specialty directory scope in one native System One call. Strict validation and the existing mandatory questions precede candidate doctor cards; provider failure does not silently fall back to routine options. Default startup keeps inference disabled. Request/workflow/turn IDs, actual OTel traces and per-attempt cost/status metadata now link through the local LiteLLM gateway and Jaeger. [Configuration and SQL inspection](JEV_AND_TRACKING.md).

The composer now starts at 44px, autogrows, supports Enter/Shift+Enter and preserves workflow correlation through sign-in and confirmation. These software changes do not establish clinically validated triage.
