# SOAP and patient upload fixes — 2 November 2026

SOAP transcription succeeded, but its subsequent chat-completions request returned HTTP 404 with the provider's “No endpoints found” / data-policy indicators. No response body, source content or credential was recorded. The configured provider privacy constraints remain in place; the remote SOAP route is still unavailable under those constraints.

The consultation workflow now returns a labelled `manual_extractive_provider_fallback` draft on known provider/output/configuration/budget failures. It reuses the transcript, makes no second paid request and preserves pending cost reservations. Exact source grounding, doctor review, optimistic versions and medication publication restrictions remain enforced. Unlabelled lines stay in Subjective; absent sections say “Not discussed.” Authorization, database and unexpected failures are not swallowed. This is usable draft recovery, not evidence that AI SOAP classification is healthy or clinically validated.

Patients can choose **View uploaded file** after integrity, structural and malware checks, without first obtaining doctor approval. `GET /api/v1/documents/{id}/source-preview` authorizes the owning patient, rechecks bytes and returns only sanitised page images. It never runs OCR or releases extracted fields. Failed/pending safety checks, rejected review, tampered bytes and other actors remain blocked. The viewer supports enlarge/fit and keyboard-accessible scrolling. Source review still gates extracted details and prescription chat, as requested.

Storage already uses the Docker `uploads` named volume, shared between API and worker at `/private/uploads`, with ownership and review metadata in PostgreSQL. No external storage account or new storage product is required. Existing volumes were retained during the application update.

## Verification

| Check | Result |
|---|---|
| Docker-based `pytest api/tests/test_consultations.py api/tests/test_document_intake.py -q -p no:cacheprovider` | Passed: 28 tests, including grounded fallback without retry, unknown-error propagation, owner-only preview, safety failures and tampering |
| `npm run check` | Passed after API contract regeneration and final viewer changes |
| `npm run build`, Docker API/web builds and running web production build | Passed; API, worker and web healthy after update |
| Isolated fresh-volume live API checks | Consultation lifecycle and PDF/PNG/scanned-PDF intake passed: owner preview before approval, other roles denied, extracted details/chat gated, assigned review/version checks and tamper rejection |
| Headless browser, real public synthetic patient signup and private PDF upload | Passed: preview before approval, no extracted details/chat, enlarge/fit, no page errors or horizontal document overflow |
| Screenshots inspected | 390×844, 768×1024, 1280×800, 1366×768 and 1440×900; temporary evidence under `/private/tmp/sahyog-ui-check/upload-owner-preview-*.png` |
| Complete fresh-install suite | Failed later at the unchanged reschedule replay equality assertion in `docker/check_patient_bookings.py:85`; not an all-green suite. Disposable projects removed; main volumes retained |

The live installation has model guardrails enabled. A separate direct intake checker run against that configuration did not meet its no-key Q&A expectation; isolated no-key intake checks passed. The live provider diagnostic was one bounded synthetic SOAP attempt and retained its unknown-cost reservation. No real patient data or audio was used. Changes remain uncommitted.
