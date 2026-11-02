# Sahyog Care MVP 1.1 delivery report

> Historical generation report. On 1 November 2026 the user authorized retiring v1/v1.1 after migration and fresh-install verification. Counts and results below describe that earlier generation; the archive evaluation suite is no longer present. Current selected development sources live in `api/seed.json`. See [retention](docs/DATA_RETENTION.md).

Created `data/synthetic/mvp1/v1.1/` and updated `dataset_spec.md`. The original `v1` is preserved byte-for-byte against a 105-file baseline, excluding operating-system `.DS_Store` metadata. This is a private closed synthetic demo; it has no clinical approval.

| Deliverable | Location |
|---|---|
| Evidence register: 11 official sources | [Source register](research/mvp1_v1_1/source_register.md) (written evidence retained; JSONL retired) |
| Four-group policy: 15 proposed rules | [Policy matrix](research/mvp1_v1_1/policy_matrix.md) (written evidence retained; JSONL retired) |
| Independent AI challenge: 15 reviews, 25 reserved cases | [Challenge review](research/mvp1_v1_1/challenge_review.md) (written review retained; JSONL retired) |
| Three individually screened Kaggle candidates | [Assessment](research/mvp1_v1_1/kaggle_assessment.md) |
| Updated version/safety contract | [Dataset spec](dataset_spec.md) |
| Dataset, assets, schema, manifest and reserved split | Archive retired; see [retention](docs/DATA_RETENTION.md) |
| Complete fictional review/signature journey | Selected journey sources in [bootstrap](api/seed.json) |
| Executed validation evidence | Historical results summarized below; archive retired |
| Clinical decisions still open | [Decision list](research/mvp1_v1_1/remaining_clinical_decisions.md) |

The register begins with the [MoHFW standard-treatment index](https://www.clinicalestablishments.mohfw.gov.in/), records exact relevant sections and publication-age/access limitations, and uses NHS symptom pages as secondary context. The [ICMR headache workflow](https://www.icmr.gov.in/icmrobject/uploads/STWs/1725952344_neurology_headache.pdf) supplies additional India-specific published context. Official hosting is not evidence that our NLP or routes are clinically validated. The NHSRC document linked as “Approach To Joint Pain” is a narrow knee-osteoarthritis guideline and is treated as scope evidence, not broad acute-joint triage authority. No UK emergency number appears in proposed product responses.

All symptom proposals check concerning signals before AI and abstain from routine specialty routing. The reference gate takes authored structured signals only; raw language is handed to a human. No diagnosis, natural-language safety clearance or clinically validated specialty is produced. Each rule retains `needs_clinician_review` and has a separate AI reviewer identity/time and source evidence. The source-to-action mapping remains a proposal.

The challenger found missing headache contexts, ambiguous bowel language, overbroad disease-specific back context and mixed-symptom/negation precedence gaps. The proposer revised those before policy freeze. This is actual separate-agent AI review; no human team review or clinician review is claimed. The 25 reserved challenge inputs were not disclosed for policy tuning and were not used to measure or tune NLP.

The package has **259 evaluation cases: 170 development and 89 reserved**. It retains 16 patients and 96 slots, adds eight fictional full-page prescriptions with 48 image forms, and includes 384 page/region-linked extraction labels. Eight completely occluded strength labels stay null. Only visible medicine name, strength, timing and duration are labeled. Main assets are wholly fictional; none of the Kaggle candidates cleared license/provenance/privacy/annotation screening, so **zero Kaggle datasets were downloaded or ingested**. Typeset augmented fixtures are not evidence of real handwriting performance.

The complete journey connects one consistent appointment chain, owned records, citation/extraction evidence, current-use confirmation and consultation to a simulated doctor review/edit/signature. Its immutable payload hash is a workflow fixture. The Medication Plan's proposed comparison is doctor-only; real clinical decision/signature fields remain null and patient instructions/status remain hidden.

| Evidence category | Result | Meaning and limit |
|---|---|---|
| Structural validation | PASS; exact counts in linked JSON report | Schemas, IDs, foreign keys, hashes, pages/regions, ownership/consent, source/review links, splits, statuses, simulated payload hash and v1 preservation were checked. |
| Reference-gate contract tests | **7/7 measured checks passed** | Structured authored signals only: concern, raw input, absence, uncertainty, contradiction, unknown rule and closed-demo restriction. No NLP/clinical accuracy claim. |
| Application evaluation | Not run | No application or application evaluation runner exists in this repository. |
| OCR evaluation | Not run | No OCR engine/runner is supplied. Accuracy is unmeasured; no model output was inspected to create labels. |
| AI team review | 15/15 rules have a separate-agent challenge event | Source/logic challenge only; no human team or clinical approval. |
| Clinical validation | Not performed | No clinician reviewer; all clinical routes and medicine decisions remain `needs_clinician_review`. |

AI visual QA inspected all eight clean layouts and one six-variant transformation set. Static geometry/hash checks cover every image/field. This is not independent human transcription adjudication. Inherited holdout authorship limitations persist; OCR splits share a generator/layout and master fixtures. Local owner-only permissions/hash seals are not a controlled evaluation service. Synthea redistribution permission remains unresolved.

No clinical recall, specialty accuracy, faithfulness, OCR accuracy, latency, cost, real signature, notification, booking-contention or audio-deletion metric is reported as achieved. The [remaining clinical decisions](research/mvp1_v1_1/remaining_clinical_decisions.md) must be resolved before any patient-facing clinical routing or medicine instructions are enabled.
