# Independent AI challenge review - symptom policy v1.1

> Historical research note. Associated JSON/JSONL datasets, evaluation cases and archive preservation baselines were retired on 1 November 2026. Filenames/counts below describe that earlier work, not current runtime inputs. Written source/review evidence remains; clinical approval is still absent.

This review was performed by a separate AI agent, `ai:/root/challenger`, after `ai:/root/policy_proposer` prepared a source-linked draft. Neither agent is a clinician or a human team member. This is independent AI team review only. Human team review and clinical validation have not occurred. Every clinical rule and proposed case remains `needs_clinician_review`.

## Evidence and timing

The machine-readable `challenge_log.jsonl` has one review event for each of all 15 policy rules, with proposer/reviewer identity, actual UTC review time, source URL and exact section, issue, author response, disposition and unresolved decisions. The final reviewed policy hash is `3f5fb45ef086cedf97b310ca37aec7ed7e000a10a47545548c77eab6dd2f1c87` and source-register hash is `a19e0ae5e06033428ed5b3abd6103b0ed20b49df704374157b748ecc81e83eae`. Review completed at 2026-10-28T17:34:18+00:00. Clinical reviewer/time fields remain null.

The challenger independently retrieved the four NHS symptom pages, MoHFW GI and general-surgery documents, the orthopaedics document, the ICMR headache workflow and the NHSRC knee-OA scope. The MoHFW archived neurology collection itself was not independently re-retrieved by this agent; its proposer-supplied provenance and limitations were reviewed. The register accurately distinguishes archived official hosting from current clinical validity.

## Disagreements and author responses

- Abdominal bowel language could confuse incomplete constipation wording with complete blocked passage. The proposer separated explicit blocked passage from ordinary or uncertain constipation and kept diagnosis forbidden.
- Urgent and immediate source pathways were flattened into one demo action. The proposer retained original source urgency/context in `source_mapping`; India-specific timing and transport remain unresolved.
- Two source contexts were missing from the headache proposal: severe headache waking someone from sleep and severe new headache in a hormone-treatment context. The proposer added both from the ICMR workflow.
- Persistent back symptoms in a disease-specific Indian chapter did not establish a universal urgent threshold. The proposer removed that context from unconditional concerning signals and recorded separate human investigation context.
- Joint heat plus swelling does not need fever as an additional condition. Systemic unwellness with joint pain is a separate alternative. Knee-OA exclusion criteria are scope evidence only, not support for emergency thresholds. The proposer preserved these distinctions.
- Generic mixed-input/negation fallback could suppress a separate clearly affirmed concern. The proposer made the cross-rule fallback and precedence explicit. Contradictions about the concerning signal itself still go to human handoff.

These revisions improve source traceability and conservative demo logic. They do not establish clinical correctness or safe natural-language triage.

## Reserved independent challenge inputs

`challenge_cases.jsonl` contains **25 independently authored AI challenge inputs**. The proposer did not receive their wording, and the challenger did not read v1 development or held-out utterances. Cases cover all four groups, narrow versus global negation, incomplete conjunctions, remote/hypothetical assertions, mixed signals, lay wording, contradictory corrections, untrusted instructions and unsupported Hindi-English language. They are proposed expectations, not clinician gold labels, and are not separately human-adjudicated.

Import these rows programmatically into the reserved v1.1 split after policy freeze. The shared workspace is not a security boundary; owner-only local permissions and hashes do not constitute a controlled evaluation service. Do not run policy tuning against reserved wording or failures. No symptom gate application was executed by this reviewer, and no recall, accuracy or latency metric was measured.

## Remaining clinical decisions

1. India-specific emergency versus urgent thresholds, local escalation destination, and patient-facing handoff copy.
2. Exhaustive danger signals, temporal windows, resolved episodes, pregnancy/postpartum/hormone context, pediatric boundaries and coexisting disease.
3. Natural-language affirmation/negation, corrections, multilingual and low-literacy wording; no detected signal is not evidence of safety.
4. Any routine specialty route and the eligibility of a three-doctor shortlist.
5. Medicine matching, explicit change decisions and patient instructions; a simulated signature cannot clinically approve them.
