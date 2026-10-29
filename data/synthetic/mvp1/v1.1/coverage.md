# Coverage and evidence boundaries

Version: `mvp1.v1.1`. Scope: closed fictional POC only. Clinical status: **needs_clinician_review**.

| Evaluation set | Development | Reserved | Total |
|---|---:|---:|---:|
| Direct booking | 9 | 4 | 13 |
| Inherited symptom inputs, now source-linked abstention proposals | 21 | 9 | 30 |
| New policy-rule structured contracts | 15 | 0 | 15 |
| Independent AI raw-language challenges | 0 | 25 | 25 |
| Record Q&A | 21 | 9 | 30 |
| Record intake | 8 | 4 | 12 |
| Prescription extraction | 36 | 12 | 48 |
| Prescription patient-boundary negatives | 2 | 0 | 2 |
| Scribe | 28 | 12 | 40 |
| Medication Plan | 14 | 6 | 20 |
| Platform | 16 | 8 | 24 |
| **Total** | **170** | **89** | **259** |

Sixteen linked patients, two clinics, eight fictional doctors, 96 slots, 43 appointments, 26 owned PDFs/42 mapped pages, 13 current-use reports, 40 authored transcripts, 41 note versions, 49 note events, 16 fictional medicine IDs and one withheld simulated-review Medication Plan are packaged. Eight new full-page prescription PDFs have 48 image forms and 384 region-linked field labels (eight occluded strengths null).

The source register has 11 authoritative entries. The policy has 15 rows covering all four groups and cross-group abstention controls; each has a separate-agent review event. The register distinguishes clinical context, narrow/scope-only evidence, UK/India limitations and engineering inference. Current accessibility does not make older Indian guidance a current clinical policy. All proposed routes remain unapproved; ordinary symptom requests also hand off. Thirty inherited triage utterances use conservative fallback rather than being relabeled as known-safe or clinically classified inputs.

The new 25-case challenge suite covers negations, conjunctions, recent versus remote symptoms, mixed groups, conflicting wording, source context and unsupported language. It was sealed after source/policy freeze without sharing its wording for policy tuning. It is independently authored AI evidence, not human adjudication. Inherited split limitations remain. OCR variants are grouped by base document and patient within the OCR suite, but share one generator/layout; they cannot establish real-handwriting generalization.

Structural validation checks schemas, unique IDs, typed foreign keys, source/policy/review links, document/page maps, image polygons, hashes and transformations, ownership and consent boundaries, split grouping, before-AI abstention flags, medicine speaker spans, simulated-signature payload immutability, patient-view withholding and v1 byte preservation. Actual results and check counts are in `validation_report.json`.

The reference structured-signal gate has seven measured contract checks. No NLP or reserved-case classification was scored. No app exists in this repository, and no OCR engine/runner is supplied. Clinical recall, specialty accuracy, faithfulness, OCR accuracy, latency, cost, real signatures, notification delivery, booking contention and audio deletion are **unmeasured**.

Open gates: no clinician reviewer; no human team review; India emergency/urgent destination and wording unresolved; no validated routine routes or shortlists; fictional medicine decisions remain unapproved; Kaggle and inherited source redistribution unresolved; no production application or OCR evaluation; typeset fixtures do not cover real handwriting, multilingual scripts, glare, crumpled paper or partial scans.
