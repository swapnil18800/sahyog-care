# Product flows

Agreed product direction, 1 November 2026: four role flows over the same services and versioned API. This records scope and current implementation status; it does not claim new functionality was built during asset cleanup.

| Flow | Scope | Current implementation |
|---|---|---|
| Patient | Private profile, direct booking, appointment preparation, owned records, cited record Q&A and consultation follow-up | `/`, `/doctors`, `/appointments`, `/records`: Pune/Hyderabad, booking, owned past/upcoming/cancelled history, cancellation, same-doctor rescheduling and in-app mock reminders. `/symptoms` remains a supporting handoff endpoint. Public signup creates a private patient only. Medication instructions remain withheld. |
| Doctor | Assigned consultations, patient preparation, transcript-grounded SOAP draft, review/edit/reject/simulated sign-off and medicine comparison | `/clinician`; assignment and clinical publication gates apply. |
| Medical store | Proposed catalogue and stock workspace; prescription fulfilment requires a separately defined authorization and clinical release contract | No store page, staff provisioning option or store API exists. Four catalogue entries and stock flags are data foundations only. |
| Front desk | Assigned-patient lookup, daily schedule and attributed assisted booking | `/front-desk`; administrative fields only, with no clinical record or medicine access. |

Caregiver consent and metadata audit are supporting permissions, not additional primary product flows. Preserve their denial tests and existing historical links. Home and navigation are role-specific for Patient, Doctor and Frontdesk. Patient summaries use owned data, doctor schedules use assigned appointments, and reception summaries expose administrative fields only.

## Next delivery gates

1. Patient navigation now shows Home, Book a doctor, Appointments and Records in one top bar, with a mobile menu. Guest Home starts with city choices; signed-in Home shows patient history/conditions/records, a doctor schedule or a front-desk board. The navigation becomes rounded on scroll, shows name/role, and includes the 112 emergency link. Booking and rescheduling use shared styled dropdowns and availability-only calendars. Preserve server-enforced role and resource checks and verify direct URL access.
2. Define the medical-store operator role, store/clinic assignment and minimum readable fields. Store access must not imply access to records, transcripts or unsigned comparison drafts. Public signup must never create staff.
3. Implement store catalogue/stock services behind thin API routes, then a workspace using shared UI controls. Define inventory ownership, stock freshness, permitted edits and audit metadata before introducing mutable inventory.
4. Define a separate prescription release and fulfilment contract with the clinical owner. Until clinical approval and a real clinical signature exist, use clearly labeled synthetic workflow fixtures and block actual fulfilment and patient medication instructions. Never infer doses or substitutes from stock.
5. Verify ownership/assignment denials, expired consent, booking retries, immutable notes and withheld medication publication across the four flows. Inspect responsive screenshots before claiming visual completion.

Use only the current four-condition clinical fixtures. Medical-store development must not import a new medicine corpus or reserved evaluation cases. Keep schema/contracts generated through the existing API workflow; future MCP adapters must reuse the same services.
