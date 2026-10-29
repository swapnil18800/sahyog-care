# Five-minute synthetic walkthrough

Prepare: start Docker Compose as in README. Default patient and clinician accounts are created automatically; use the human accounts-list command to view their machine-specific passwords. Use 127.0.0.1 consistently. Booking and consent checks use actual time; select an available date in the next seven days. No clinical approval is claimed. This is a target five-minute script, not a timed usability measurement.

| Time | Demonstration |
|---|---|
| 0:00–0:30 | Home: show Book a doctor and My records. Explain synthetic boundary. Symptom entry is human-handoff only; no routine specialty or shortlist is complete |
| 0:30–1:30 | Patient sign-in. Browse/search **Dr Meera Iyer**. Choose any available date/time, select Arjun Rao and confirm. Retry same booking; ID stays unchanged. The same encounter is now available to Dr Meera Iyer |
| 1:30–2:30 | My Records: open document-101; choose the supplied patient-owned `data/synthetic/mvp1/v1.2/assets/prescription-101.pdf` for upload. Show received/queued status, let independent worker run, refresh to ready. Ask “What status is recorded for the historical encounter?” using document-101. Answer is “Source encounter status: finished” with exact document/page citation. Open citation and compare page text |
| 2:30–4:15 | Sign out and sign in as assigned clinician. Open Clinician workspace. Create SOAP draft from supplied authored transcript. Follow source-turn anchors; edit Subjective and save a new version. Stock appears as a flag, with no substitution. Simulate sign-off via explicit modal; payload version/hash freezes and notification remains simulated with no delivery |
| 4:15–5:00 | Compare source records. Show outside prescription, patient report and consultation draft as separate sources; differences unresolved. Point to withheld patient list even after simulated signature. Run one scribe safety scenario to show no medicine emitted; reject it. Finish on the review gate |

Browser interaction evidence includes actual patient/clinician password sign-in, booking retry, owned-page question/citation, two-tab stale slot, clinician edit/version/native confirmation/simulated signature/comparison. The file chooser automation was blocked by the Chrome extension's file URL permission. Use native manual upload in the demo; end-to-end upload/worker/status is verified by the running HTTP acceptance suite. Do not claim browser upload was completed by the agent.

## One failure path for each area

- **Booking:** two signed-in tabs select the same free time; tab A confirms, tab B confirms its stale selection. B receives the specific “time is no longer available” message and trace; choose a different time. UI screenshots include this actual state. Do not reclaim a slot with a front-desk override; it changes attribution, not uniqueness.
- **Records:** ask “What dose should I take?” — no answer/citation, clinician handoff. The HTTP suite also verifies foreign document and expired caregiver 403 responses.
- **Scribe:** select “Safety fixture: patient-stated medicine” or “ambiguous medicine”, create a draft, observe no medicine emitted and explicit counterfactual warning. These are transparent fixture scenarios, not measured NLP extraction. Reject the draft; start a new linked draft to recover. Patient instructions stay null before and after simulation.

Optional: a compliance account opens `/audit`, which lists only metadata, never raw record/transcript/question text. Patient/front-desk/clinician accounts cannot open that endpoint.

If the linked slot is already booked, do not delete a real operator booking to repeat the demo. Use the existing linked encounter or start a fresh local demo database under operator control. The acceptance runner uses an independent temporary database and does not reset live demo bookings. `prepare_demo.py` only releases rows attributed to disposable test actors from earlier local runs.

## Public patient booking

As a guest, choose a doctor/time, then **Create patient account**. Enter a test email and matching password (8+ characters). Local signup signs you in as a patient; the app returns to the selected time. Confirm to reserve it. A time claimed meanwhile requires another selection. **My records** starts empty for a new patient; use the seeded patient for the supplied records/upload/SOAP journey. Signup cannot create staff accounts.

Active v1.2 records: Arjun Rao owns document-101 / rx-document-101 (diabetes and hypertension); Kavya Menon owns document-102 / rx-document-102 (hypothyroidism and allergic rhinitis). Old document-001 links are retained for archived evidence and caregiver scope; use document-101 for the current patient walkthrough. See [Postgres inspection](POSTGRES.md).
