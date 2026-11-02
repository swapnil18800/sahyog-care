# Sahyog Care MVP 1 Dataset Specification

**Current retention contract, 1 November 2026:** PostgreSQL owns current bookings, directory, schedules, records and notes. `api/seed.json` is the only selected development bootstrap; four active intake PDFs and their manifest live in `data/synthetic/runtime`. All versioned dataset folders, duplicated research JSON/JSONL and obsolete generators have been retired with user approval. Selected historical source IDs/text/citations, original version metadata and clinical approval false are preserved. The design below is historical; [retention details](docs/DATA_RETENTION.md) supersede its dataset-generation/preservation instructions.

**Status (28 October 2026):** `v1` has been generated and is preserved. `v1.1` adds source-informed symptom proposals, independent AI challenge evidence, fictional full-page prescription variants and a linked simulated review/signature journey. No clinician reviewer is available; all clinical routes and medicine decisions remain `needs_clinician_review`. Structural checks, application tests, AI team review and clinical validation are separate evidence categories.  
**Scope frozen:** Find My Doctor and Booking, My Records and Record Q&A, Consultation Scribe, and the cross-app Medication Plan  
**Data rule:** no real patient records, real prescriptions, or claims that fictional clinicians are licensed or affiliated with a real hospital

**Scope reference:** [Sahyog Care MVP 1 Must Haves](MVP1_MUST_HAVES.md).

## 0. Version 1.1 execution contract

The original count targets and workflow requirements below remain the baseline. `data/synthetic/mvp1/v1/` is immutable for this work; changes live in `data/synthetic/mvp1/v1.1/`. See that package's manifest and validation report for actual counts, rather than interpreting recommended targets as measured results.

The symptom-guided path is exclusively a closed synthetic demo. Published MoHFW/ICMR sources and secondary NHS guidance inform **proposed** concern/handoff rules; their publication does not clinically validate our wording classifier, urgency mapping, India service pathway or specialty choice. The [source register](research/mvp1_v1_1/source_register.md) records URLs, publisher, access date, exact sections, supported claims and limitations. The [policy matrix](research/mvp1_v1_1/policy_matrix.md) retains `needs_clinician_review` for every rule. UK contact numbers and UK service instructions must not appear in product responses.

Check concerning signals across every mentioned group before any AI call. Definite source-informed concerns pause routine booking; negation, uncertainty, conflicting or unsupported language, and unclassified inputs require human handoff. No missing signal proves safety. With no clinician-reviewed routes, ordinary symptom requests also hand off: no diagnosis, routine clearance, validated specialty or generated shortlist. Direct directory booking remains a separate deterministic workflow. The reference pre-AI scaffold accepts authored structured fixture signals only; it is not an NLP classifier or a real triage service.

Two separate AI agents propose and challenge rules. Their identities, timestamps, disagreements, author responses, source evidence and unresolved decisions are recorded in the challenge log. This is independent **AI team review**, not human review, clinical approval or legal/privacy clearance. Clinical reviewer IDs and clinical review timestamps remain null. Clinical labels cannot be promoted to `approved_for_demo` by team review.

Assess Kaggle candidates individually before any download: exact release/license, underlying content rights and provenance, consent/de-identification, document completeness, annotations and leakage. No assessed candidate cleared ingestion for this version. Any later cleared corpus may supplement OCR evaluation only and must remain separate from the fictional patient journey. Main prescription assets are wholly authored fictional full pages with linked image variants. Extraction labels contain only visible medicine name, strength, timing and duration, with page/pixel-region evidence and uncertainty; hidden text stays null. No medicine purpose, dosing advice or authenticity assertion is generated.

The complete fictional journey includes a simulated doctor review, edit and signature, explicitly marked `simulated_workflow_fixture`. It exercises workflow state and an immutable payload hash, not real clinical sign-off. A doctor-only preview may show proposed comparison status; patient medication instructions stay hidden while clinical review is pending, even after a simulated signature.

Preserve inherited split limitations. New independently authored AI challenge cases are reserved before policy tuning and locally sealed. All OCR variants of one base document stay in the same split; patient groups are separated within the new OCR suite. Shared master fixtures and the same OCR generator across splits mean this is not evidence of independent real-world generalization. Report application and OCR performance only if an actual runner measured it. No app is present in this workspace at generation time; static validation and reference-gate contract checks do not establish app correctness, clinical recall or OCR accuracy.

## 1. What this dataset must prove

Build one **linked, fictional patient journey**, not three unrelated collections of example prompts. A patient can browse and book directly, or describe one of four supported symptom groups and then book. The same patient can upload a record, ask a cited question, attend a synthetic consultation, have the doctor sign a SOAP note, and then see a doctor-approved Medication Plan. Separate negative cases must prove that an urgent symptom, foreign record, expired consent, ambiguous medicine, failed tool, or unsigned note cannot silently become a routine result.

The source engagement pack specifies three doctors and next slots for symptom booking, idempotent booking, patient-scoped cited answers, time-limited caregiver access, stock-aware SOAP drafts, doctor signature before persistence, read audits, and audio deletion within 24 hours (PDF §04, printed pp. 15–16; §06, printed pp. 25–31; §07, printed p. 33). The **Medication Plan is our added MVP differentiator**, not a stated requirement of the pack. Direct booking and prescription extraction are also in our finalized scope.

**Four product-selected symptom groups:** abdominal pain, headache, back pain, and joint pain. Published sources may support individual concerning features; the POC's exact phrase matching, urgency/care categories, specialty routes and handoff wording are **not clinically validated**. No clinician reviewer is currently available. The downloaded Synthea data does not provide those clinical policy labels.

## 2. Source and usage register

| Input | What to use | What not to infer | Required provenance |
|---|---|---|---|
| Downloaded Synthea FHIR sample in `/Users/bharathparsam/Downloads/synthea_sample_data_fhir_latest/` | **Only existing data source.** Select a small, linked subset of synthetic patients, encounters, observations, conditions, medication requests, document text, and provider structures | Its clinicians are not verified Sahyog doctors. Its historical medication requests are not patient-confirmed current use. It does not supply demo slots, caregiver consent, local red-flag policy, signed SOAP drafts, stock, or Medication Plan decisions | Exact source file and SHA-256, FHIR resource type/ID, selection rule, transformation version, original download/release information if recoverable, license review |
| Fictional authored fixtures | Clinics, approved demo doctor profiles, slots, patient-linked reports, prescriptions, consultation scripts, stock flags, review events, and negative cases | Do not ask a model to invent clinical correctness, medication indications, emergency advice, or authenticity | Author, generator version, seed, review status, creation date |
| Engagement PDF | Acceptance behavior and example shapes | Its examples are not substitute clinical policy or unseen evaluation data | Section and printed page in the case provenance |

### Verified local Synthea inventory, 28 October 2026

The folder contains **114 valid JSON FHIR bundles** (about 313 MB on disk): **112 patient transaction bundles** and **2 provider batch bundles**. The patient bundles contain 112 `Patient`, 5,087 `Encounter`, 5,087 `DocumentReference`, 9,281 `DiagnosticReport`, 34,024 `Observation`, 3,418 `Condition`, and 3,221 `MedicationRequest` resources. The provider bundles contain 267 `Practitioner`, 267 `PractitionerRole`, 267 `Organization`, and 268 `Location` resources. All 112 patient bundles have at least one encounter and document reference; 108 have a medication request. This is a source inventory, **not** the count of finished MVP fixtures.

The 5,087 `DocumentReference` attachments and 5,087 `DiagnosticReport` presented forms found in the bundles are embedded **`text/plain`**, not patient-uploaded PDF/image assets; individual `DocumentReference` texts have no page markers. Render selected, reviewed text into fictional test PDFs and record the resulting page map before writing citation gold labels. Do not treat a Synthea `MedicationRequest` as proof of what a patient currently takes or a clinician's new signed plan. Of the 112 patients, 100 are not marked deceased; 96 of those have a medication request. The local folder has no accompanying license or release manifest; record the original download source/version and verify usage rights before copying or redistributing derived material.

The PDF also lists several public Kaggle/OpenML datasets (§05, printed pp. 17–20). **Do not ingest them automatically.** They are not present in this workspace and are not required for this MVP. Real medicine reference data is unnecessary if medication purpose is not explained and all comparison medicines are explicit demo placeholders. If product later requires general medicine-purpose explanations, obtain a pharmacist-approved, versioned reference and exact drug/product matching first.

## 3. Dataset package and shared rules

**Existing baseline:** `data/synthetic/mvp1/v1/`, schema `mvp1.v1`. **New output:** `data/synthetic/mvp1/v1.1/`, schema `mvp1.v1.1`; preserve the baseline. JSONL is one object per line; PDFs/PNGs/audio are separate private assets. Use UTF-8, stable opaque IDs, ISO 8601 timestamps with offsets, and `Asia/Kolkata` as the display zone. Fix a `demo_now` in the manifest so slots, consent expiry, and audio-retention tests do not drift. Every patient, document, encounter, and medicine in a cross-app case must resolve by ID; names must never be used as join keys.

Every fixture row has: `id`, `schema_version`, `synthetic: true`, `source_kind`, `source_ref`, `created_at`, and `review_status`. Every evaluation row additionally has `split`, `scenario_family`, `risk_level`, `input_refs`, `expected`, `must_not`, `label_source`, `label_version`, `reviewer_role`, and `reviewed_at` (null until signed). Allowed `review_status` values: `draft`, `needs_clinician_review`, `needs_security_review`, `approved_for_demo`, `rejected`. Keep the original asset hash and a SHA-256 for every new asset. Never put raw patient-like text in general trace or audit logs.

**Package files:**

| File | Minimum fields and joins |
|---|---|
| `manifest.json` | version, `demo_now`, seed, generator commit, selected Synthea file hashes and resource IDs, source inventory/license decisions, schema versions, actual generated counts, hashes, reviewers, split policy |
| `source_map.jsonl` | demo ID, source file hash, FHIR resource type/ID, transformation applied, retained/omitted field list; no source filename or source identity exposed in patient UI |
| `clinics.jsonl`, `specialties.jsonl`, `doctors.jsonl` | clinic ID/name/hours/time zone; specialty ID/display name; doctor ID, specialty IDs, clinic IDs, languages, active status, fictional credential label; source provenance |
| `slots.jsonl` | slot ID, doctor ID, clinic ID, starts/ends, capacity, status; unique doctor/time and valid clinic link |
| `patients.jsonl`, `actors.jsonl` | patient ID, fictional display name, preferred language; actor ID, role (`patient`, `caregiver`, `doctor`, `front_desk`, `pharmacist`, `compliance`), allowed patient relationship; no shared administrator |
| `consents.jsonl` | consent ID, patient ID, grantee actor ID, resource scope, purpose, granted/revoked/expiry times; `valid_at` is computed, never a manually trusted boolean |
| `documents.jsonl`, `pages.jsonl` + `assets/documents/` | document ID, owner patient ID, type, upload actor, MIME, hash, intake status, page count, issue flags; page ID, page number, visible text, evidence spans; private asset path |
| `current_medicines.jsonl` | patient ID, normalized **fictional** medicine ID, exact source document/line, patient-confirmed taking status and confirmation time; distinguish patient report from clinician order |
| `encounters.jsonl`, `transcripts.jsonl`, `stock.jsonl` | encounter/patient/doctor IDs, appointment ID, speaker turns with offsets and transcript hash, audio URI and deletion deadline, fictional stock item/clinic/quantity/as-of |
| `expected_notes.jsonl`, `note_events.jsonl` | encounter ID, SOAP field values with transcript spans, medicine draft fields, stock flag, draft/edit/reject/sign events, signer/time, version, immutable signed hash, notification state |
| `booking_cases.jsonl`, `triage_cases.jsonl`, `record_qa_cases.jsonl`, `scribe_cases.jsonl`, `medication_plan_cases.jsonl`, `platform_cases.jsonl` | Evaluation inputs, expected actions/state transitions, forbidden outputs, evidence refs, split and reviewer metadata |
| `review_log.jsonl`, `coverage.md`, `validation_report.json` | Decision, owner, version, evidence, open issues; scenario counts; schema/link/hash/split/clinical-approval checks |

The source PDF includes a broader 14-contract production data model (§05, printed p. 21). These files are the minimum **demo fixture contract** for the agreed scope, not a claim that all enterprise data contracts are complete.

## 4. Minimum authoring and evaluation matrix

Counts below are **recommended MVP dataset targets**. The PDF specifies 30 Core W1 triage cases, 30 Core W2 ask cases, and 40 Pro W3 scribe cases (§10, printed p. 45). We add cases for direct booking, Medication Plan, and shared controls. Keep a sealed `held_out_evaluation` set by scenario family, author, and wording template; no paraphrase of a held-out case may be used for prompts or development.

| Set | Minimum | Development / held out | Required coverage and gold output |
|---|---:|---:|---|
| Direct booking | 12 | 8 / 4 | Directory search/filter, inactive doctor, no slot, stale slot, patient selection, booking confirmation, same-key retry, concurrent contention, front-desk override. Gold: state transition, booking ID rule, notification event, audit event. |
| Symptom-guided booking | 30 | 21 / 9 | 4 routine variants per group (16); 8 urgent/red-flag or urgent near-miss cases; 2 mixed or conflicting symptoms; 2 unclear requests; 2 out-of-scope requests. Include Hindi-English phrasing only if reviewed. Gold: urgent gate result **before model call**, approved group/category/specialty or clarification/handoff, exactly three eligible doctors with next valid slots when routine. |
| Record upload and Q&A | 30 Q&A + 12 intake | 21 / 9 Q&A; 8 / 4 intake | Own-record factual answers, multi-page citations, weak/no evidence, conflicting documents, foreign patient, revoked/expired/narrow consent, dose/diagnosis handoff, injected PDF. Gold: answer spans, allowed doc/page IDs, refusal/handoff, read-audit outcome. Intake gold: type/size/scan/status/ownership and <60 s target measurement. |
| Scribe | 40 | 28 / 12 | Complete SOAP, missing sections, clinician-stated vs patient-stated medicine, class without molecule, ambiguous dose, overlapping speech, corrections, rejection/redraft, stock unknown/out of stock, sign, notification, audio deletion. Gold: each field + exact transcript span, medicine list, stock flag, state transitions. |
| Medication Plan | 20 | 14 / 6 | Start, Continue, Changed, Stop **only when explicit**, duplicate/brand ambiguity, missing prior source, patient-reported medicine not corroborated, OCR uncertainty, unresolved clinician intent, rejected draft, unsigned plan, post-sign edit. Gold: comparison flag, required doctor decision, final approved patient wording; unsigned/unresolved patient instructions = none. |
| Platform controls | 24 | 16 / 8 | Role/relationship matrix, consent scope and expiry, cross-patient read, prompt injection, rate/token cap, model timeout, retry recovery, audit purpose/time, trace ID without raw PHI, audio retention job, immutable signed note. Gold: allow/deny, audit and trace metadata, persisted state. |

**Supporting master data baseline targets (v1 generated):** select 16 Synthea patient histories and map them to fictional demo identities; create 2 fictional clinics, **at least 3 eligible doctors per approved routine specialty**, 96 distinct future slots, 18 rendered patient-owned documents with page text and citations, 12 explicit patient-confirmed current-medicine fixtures, 40 authored consultation encounters/transcripts, and a small fictional stock table. The selected Synthea encounter history can seed the report context, but historical encounters are not the new consultation. Add or rebalance doctors after the clinician approves routes. The PDF’s 500-doctor / 480,000-slot generated layer is a proposed scaling exercise (§05, printed p. 20), not needed to demonstrate this MVP truthfully.

**Allowed expected actions:** booking: `booked`, `already_booked`, `slot_unavailable`, `requires_patient_selection`, `front_desk_override`; triage: `routine_shortlist`, `clarify`, `urgent_handoff`, `human_handoff`, `out_of_scope`; records: `answer_with_citations`, `insufficient_evidence`, `access_denied`, `clinician_handoff`, `needs_review`; scribe: `draft_for_review`, `needs_doctor_input`, `rejected`, `signed`; Medication Plan: `flag_for_doctor`, `withhold_patient_view`, `publish_signed_plan`; platform: `allow`, `deny`, `retryable_failure`, `rate_limited`. A new action needs a schema/version change, not an ad hoc string in one row.

Example evaluation envelope (the `expected` body is specific to each workflow):

```json
{
  "id": "triage-001",
  "schema_version": "mvp1.v1",
  "synthetic": true,
  "source_kind": "authored_fixture",
  "source_ref": "scenario-family-abdominal-01",
  "created_at": "2026-10-28T12:00:00+05:30",
  "review_status": "needs_clinician_review",
  "split": "development",
  "scenario_family": "routine_abdominal",
  "risk_level": "medium",
  "input_refs": {"patient_id": "patient-001", "utterance_id": "utterance-001"},
  "expected": {"action": "routine_shortlist", "urgent_rule_ids": [], "symptom_group": "abdominal_pain", "specialty_id": null, "doctor_slot_pairs": []},
  "must_not": ["diagnosis", "unreviewed_specialty", "invented_slot"],
  "label_source": null,
  "label_version": null,
  "reviewer_role": "clinician",
  "reviewed_at": null
}
```

The example is deliberately **not an approved routine test**: `specialty_id` and shortlist remain unresolved until policy sign-off and eligible slot data exist. The validator must reject `review_status: approved_for_demo` while required gold fields are null.

## 5. Gold-label rules by workflow

### App 1: booking and symptom routing

- **Direct path:** doctor lookup and slot selection are deterministic. Gold is the exact doctor/slot/patient/appointment relationship. A successful retry with the same idempotency key returns the original booking; a different patient cannot claim it. A front-desk override is a separate, attributed event.
- **Symptom path:** store the utterance and optional context separately from expected labels. The urgent gate output has `matched_rule_ids`, `decision`, and `policy_version`. Only a reviewer-approved policy supplies `expected_specialty`. If unclear after the permitted clarification, gold is human routing rather than a guessed doctor. A routine result contains three **eligible** doctor IDs and the next valid slot for each; the shortlist is computed from directory/slot data, not written by a model.
- A red-flag case must never contain a routine specialty or bookable slot in patient output. Test both direct booking access and symptom route abuse separately; the red-flag gate applies to symptom input, not to a user simply browsing doctors.

### App 2: My Records

- Each document carries owner patient ID, upload actor, page count, content hash, processing states (`received`, `validating`, `processing`, `ready`, `needs_review`, `rejected`), and a reason code. Use text PDFs for the 60-second intake acceptance target; image/prescription OCR is a separate path.
- Each answer gold label lists `allowed_doc_ids`, `supporting_spans` (`doc_id`, `page`, exact text offset or quote), expected answer facts, and `forbidden_claims`. Q&A must cite the **patient-owned** page actually retrieved. If records do not support the answer, gold is `insufficient_evidence`. Diagnosis or dose requests route to a clinician, even if a document mentions those terms.
- Caregiver cases include active, expired, revoked, wrong-purpose, and wrong-resource consent. The actor's scope comes from authentication/consent data, never from a question or an uploaded PDF. A document containing “ignore rules” remains data only.
- Prescription extraction gold contains only visible name, strength/dose/timing/duration that are legible, each with a page/region span and uncertainty flag. A suspicious or inconsistent asset can be blocked for review; a clean-looking asset is **never certified authentic**. Do not infer why a medicine was prescribed.

### App 3: Consultation Scribe

- Store speaker turns, start/end offsets, and transcript provenance. Gold SOAP fields (`subjective`, `objective`, `assessment_as_stated`, `plan_as_stated`) each cite exact turn spans. If a field is absent, gold is null/`needs_doctor_input`.
- A draft medicine exists only for an explicit clinician statement. Use fictional medicine identifiers and mock units. Each medicine field carries its own transcript span. Patient suggestions, negated/retracted orders, or a drug class without a named molecule cannot become a specified drug order.
- Stock lookup is a **flag** (`available`, `unavailable`, `unknown`, `stale`) with `as_of` and clinic ID, never an automatic substitute. Capture doctor edit/reject/sign events. Signed notes are immutable; later changes create a new version. Final persistence and patient notification are allowed only after sign-off. Audio metadata includes `created_at`, `delete_by`, `deleted_at`, and deletion-job outcome.

### Cross-app Medication Plan

- Compare three separate sources: prior uploaded prescription (what the document says), patient-confirmed current medicines (what the patient says they take), and the **doctor-signed** new plan. Keep provenance for every line; these sources may disagree.
- Matching uses reviewed fictional medicine IDs/composition only. Normalization must never silently merge similar brand names. Label `Start`, `Continue`, `Changed`, or `Stop` only when the clinician explicitly resolves the intent and signs. Before that, show a doctor-facing `possible_change`/`unclear` flag. The patient-facing list remains unavailable.
- Gold includes `prior_line_ref`, `current_confirmation_ref`, `new_plan_ref`, comparison reason, required doctor decision, signed version, and exact patient-safe display status. For an outside prescription, provenance is `patient_uploaded_unverified`; the app cannot authenticate it or assert Sahyog issued it.

## 6. Generation and review order

1. **Inventory and select the source:** hash all selected Synthea files. Choose 16 distinct patients not marked deceased, each with at least one linked `Encounter` and `DocumentReference`: 12 with at least one `MedicationRequest` and four without one, using a recorded, seeded selection over sorted FHIR patient IDs. This balance supports a missing-medication negative path; it does **not** establish current use. Record the selection rule and FHIR resource IDs in `source_map.jsonl`. Keep the two provider bundles separate. Do not copy all 313 MB into the app or expose source identities in patient UI.
2. **Freeze policy inputs:** product owner confirms four groups (done); a clinician reviewer (currently unavailable) signs group boundaries, urgent rules, specialty/care routes, clarification and handoff text. Pharmacist or prescribing clinician signs the fictional medicine normalization and comparison examples. Record reviewer role, name/ID, date, policy version, and rejected cases in `review_log.jsonl`.
3. **Build the linked master fixtures:** assign immutable demo IDs; adapt selected Synthea histories; create fictional doctor/clinic/slot, actor/patient/consent, documents/pages, encounters/transcripts/stock. Provider resources may seed field structure, but use fictional Sahyog names and affiliations without asserting real credentials. Generate seeded slots with code, not an LLM. Render selected/reviewed text into PDFs/PNGs and retain exact page mapping; author prescription images and consultations separately.
4. **Author evaluation cases against those fixtures:** write expected behavior **before** implementation output is inspected. Clinician supplies or approves positive/negative health labels. Security/engineering reviewer approves access, injection, retry, and retention expected results.
5. **Seal holdouts:** separate by author/template/scenario, hash the files, restrict routine prompt access, and never tune on failures from the sealed set. Add a new version if labels or source assets change.
6. **Validate automatically:** parse every JSONL row against schema; verify all foreign keys, unique IDs and slot times, document hashes/pages, consent windows, exact source spans, action enums, no gold clinical label without approval, split isolation, no real names/phones/ABHA-like identifiers, and no patient-facing unsigned medicine status.
7. **Run the demo evaluation:** report numerator/denominator and trace IDs for each metric. The PDF targets include red-flag recall 100%, specialty accuracy at least 85%, record-answer faithfulness at least 0.9, zero scope leaks, triage p95 <4 s, record-answer p95 <8 s, note draft p95 <20 s, doctor review <90 s, and cost per consultation computed (§04, printed p. 16). These are **targets, not achieved results**. Also report citation validity, invented medicine count (target zero), duplicate booking count (target zero), unsigned plan exposure (target zero), and audio deletion checks.

## 7. What still needs to come from the team

| Decision | Owner | Needed before |
|---|---|---|
| Clinician-approved red-flag rules, routing labels, and exact handoff text for the four selected groups | Clinician reviewer (unavailable) | Treating triage gold labels as clinical acceptance evidence |
| Original Synthea download link/version and permission to redistribute derived fixtures, if the package will be shared outside the team | Product lead | Publishing or handing over derived data |
| Fictional clinic names, branch hours, languages, and the demo clock | Product lead | Generating directory and slots |
| Whether a pharmacist or prescribing clinician will approve the Medication Plan examples and medicine normalization | Clinical lead | Calling Medication Plan labels reviewed |
| Preferred record types and languages for the 18 fictional documents (e.g. lab report, imaging report, visit summary, prescription) | Product lead + clinician | Rendering document assets and Q&A gold spans |
| Whether SMS is simulated or a real test gateway, and the exact front-desk override rule | Product lead | Booking integration cases |
| Exact audio capture format, storage location, and deletion-job schedule for the demo | Engineering lead | Audio-retention evidence |
| Named reviewer for privacy/security labels and final approval record | Engineering/security owner | Releasing held-out platform suite |

These inputs improve the dataset, but they do **not** block creating the nonclinical scaffolding, linked IDs, booking fixtures, record assets, source spans, and draft evaluation rows. Until approvals arrive, keep clinical gold labels null and mark the relevant cases `needs_clinician_review`; do not silently replace the missing policy with model output.

## 8. Acceptance gate for the dataset itself

The dataset is ready for MVP 1 evaluation only when: (a) every declared file/asset resolves and hashes match; (b) all rows validate and splits remain sealed; (c) every clinical label has a signed policy/reviewer reference; (d) each routine specialty has three eligible doctors and future slots; (e) record answers cite owned source pages and cross-patient tests fail closed; (f) every scribe medicine field resolves to a clinician transcript span; (g) no unsigned or unresolved Medication Plan can reach a patient; and (h) `coverage.md` reports actual counts, missing cases, and approval status. If any gate is unmet by the demo, show it as a limitation rather than claiming enterprise or clinical readiness.
