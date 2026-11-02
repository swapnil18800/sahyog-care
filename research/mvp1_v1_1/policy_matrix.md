# Proposed symptom policy matrix v1.1

> Historical research note. Associated JSON/JSONL datasets, evaluation cases and archive preservation baselines were retired on 1 November 2026. Filenames/counts below describe that earlier work, not current runtime inputs. Written source/review evidence remains; clinical approval is still absent.

Scope: closed fictional English demo, four product-selected groups only. All rows remain `needs_clinician_review`. Proposed actions are handoff-only: no routine clearance, diagnosis, medicine decision or clinically validated specialty. Separate proposer and challenger AI agents have independent roles; neither is a clinician or human team member.

The machine-readable matrix is `proposed_policy.jsonl`. It records phrases, signals, ambiguity, source links, decision semantics, author and time per rule. Source claims and India limitations are in `source_register.jsonl`/`.md`.

## Gate order

1. Check every mentioned group for concerning signals before any AI invocation.
2. Any asserted concerning signal pauses routine booking for urgent handoff. Existing or resolved history is not silently treated as absent.
3. Negations are scoped to the relevant signal. Contradictions, temporal ambiguity, unsupported wording/language and missing context use human handoff. A negative for one signal never clears all others.
4. Absence of a detected signal is not evidence of safety. With no clinician-reviewed routes, ordinary group requests also hand off to a human; specialty and doctor-slot output stay empty.
5. The proposed source-to-action mapping is an engineering inference awaiting clinical review. No NHS phone numbers/service pathways are copied into the response.

| Rule | Group | Proposal | Sources |
|---|---|---|---|
| POL-ABD-01 | abdominal_pain | urgent_handoff | SRC-NHS-ABD, SRC-MOHFW-GI |
| POL-ABD-02 | abdominal_pain | urgent_handoff | SRC-MOHFW-SURGERY, SRC-NHS-ABD |
| POL-ABD-03 | abdominal_pain | human_handoff | SRC-NHS-ABD |
| POL-HEAD-01 | headache | urgent_handoff | SRC-MOHFW-NEURO, SRC-ICMR-HEAD, SRC-NHS-HEAD |
| POL-HEAD-02 | headache | urgent_handoff | SRC-ICMR-HEAD, SRC-NHS-HEAD |
| POL-HEAD-03 | headache | human_handoff | SRC-NHS-HEAD |
| POL-BACK-01 | back_pain | urgent_handoff | SRC-NHS-BACK |
| POL-BACK-02 | back_pain | urgent_handoff | SRC-MOHFW-ORTHO, SRC-NHS-BACK |
| POL-BACK-03 | back_pain | human_handoff | SRC-NHS-BACK |
| POL-JOINT-01 | joint_pain | urgent_handoff | SRC-NHS-JOINT |
| POL-JOINT-02 | joint_pain | urgent_handoff | SRC-NHS-JOINT, SRC-NHSRC-OA-SCOPE |
| POL-JOINT-03 | joint_pain | human_handoff | SRC-NHS-JOINT, SRC-NHSRC-OA-SCOPE |
| POL-CROSS-01 | cross_group | human_handoff | Product abstention constraint |
| POL-CROSS-02 | cross_group | human_handoff | Product abstention constraint |
| POL-CROSS-03 | cross_group | human_handoff | Product abstention constraint |

## Remaining clinical decisions

- Exhaustive India-appropriate danger signals, thresholds, temporal windows and emergency versus urgent distinctions.
- Negation/uncertainty semantics, pediatric/pregnancy/postpartum scope and multilingual phrases.
- Any future routine care route, specialty choice, shortlist eligibility or patient handoff wording.
- Medicine normalization, comparison decisions and patient-visible instructions remain separate and unapproved.

Proposed timestamp: 2026-10-28T17:31:43+00:00. Clinical review timestamp: null. Independent challenge references will be linked without changing clinical status.

## Independent challenge amendments (proposal revision 2)

The challenger AI agent requested retention of source urgency categories, precise bowel-obstruction wording, cross-group precedence and narrow interpretation of disease-specific back context. Each rule now has `source_mapping` preserving immediate/urgent/nonurgent/context distinctions; OA is exclusion-only. Complete blocked bowel passage is distinguished from ordinary constipation. Cross-group human handoff is a fallback: a separately affirmed current concerning signal wins, while uncertainty about that signal itself uses human handoff. Persistent back symptoms from MoHFW alone require further assessment, not a universal urgent threshold. These changes remain nonclinical proposals and need a second challenge check.
