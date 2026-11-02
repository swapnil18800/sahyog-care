# Personalised Home — 1 November 2026

Patient Home reads the verified owner's appointments, records and recorded conditions. Familiar doctors are ranked by historical non-cancelled bookings; this does not claim attendance or a clinical relationship. New signup remains private and initially empty. Doctor Home reads only the assigned doctor's schedule and appointment preparation. Frontdesk Home reads assigned-patient administrative fields; it cannot read clinical records, condition cards or notes.

Arjun Rao (`patient@sahyog.demo`) has diabetes/hypertension history, Kavya Menon (`other-patient@sahyog.demo`) has hypothyroidism/rhinitis history, and Riya Sharma (`riya@sahyog.demo`) has authored hypertension visit/monitoring records. There are 30 bootstrap records in total. Three past bookings and one next eligible booking are created once per patient. Restarting never refreshes or replaces those visits; future visits can age into past history. Existing operator data remains intact.

Only a human should run the private credential command in their terminal:

```sh
docker compose --env-file docker/compose.defaults run --rm accounts list
```

The default set now has nine accounts. Passwords remain in private Docker volumes; no password-list output is included in this report. Staff names derive from their mapped doctor or verified provider username; role labels are Patient, Doctor and Frontdesk.

## General education and emergency sources

Checked 1 November 2026. Health cards paraphrase short general education points from these pages and link the applicable source directly. Selection uses the existing recorded condition, without inferred diagnosis, prognosis, dose changes or a personal treatment plan. Clinical approval remains false.

- [NHS type 2 diabetes treatment](https://www.nhs.uk/conditions/type-2-diabetes/treatment/): varied healthy meals, routine checks and questions for the care team.
- [NHS high blood pressure](https://www.nhs.uk/conditions/high-blood-pressure/): balanced diet/less salt and home monitoring when advised.
- [NHS underactive thyroid](https://www.nhs.uk/conditions/underactive-thyroid-hypothyroidism/): blood-test follow-up and discussing symptom changes.
- [NHS allergic rhinitis](https://www.nhs.uk/conditions/allergic-rhinitis/): reducing known triggers and discussing symptoms affecting daily life.
- [India's official 112 service](https://112.gov.in/) and [National Portal helpline directory](https://www.india.gov.in/directory/helpline): the header/footer link uses `tel:112`; browser checks inspect the link without placing a call.

## Verification

- TypeScript and production Next.js build passed.
- Full running-stack checks passed: [dashboard-check.txt](dashboard-check.txt), including ownership/role denials and Riya's exact record citation.
- Fresh empty-volume setup passed with all nine default logins: [docker-fresh-check.txt](docker-fresh-check.txt). Only its disposable project was removed.
- [Local Playwright results](dashboard-browser-check.txt): logged into five isolated accounts mapped to the three patient scopes, assigned doctor and frontdesk. Checked 390×844, 768×1024, 1280×800, 1366×768 and 1440×900 without horizontal overflow; inspected representative screenshots at all five sizes.
- Styled city/specialty dropdowns, available/disabled calendar dates, Escape dismissal, doctor preparation and date/time selection inside the reschedule dialog passed. The dialog test kept the original booking. Disposable test identities were removed; no credentials/session files were saved.
- Screenshot evidence: [patient desktop](screenshots/care-patient-dashboard-1366.png), [Riya mobile](screenshots/care-riya-dashboard-390.png), [doctor](screenshots/care-doctor-dashboard-1366.png), [frontdesk](screenshots/care-frontdesk-dashboard-1366.png), [calendar](screenshots/care-calendar-390.png) and [reschedule](screenshots/care-reschedule-390.png).

All changes remain uncommitted. This verifies the synthetic local demo, not clinical approval or production readiness.

## Visual refresh from supplied references

The user-supplied palette is now the shared visual direction: navy `#000D28`, teal `#1BBF9A`, lime `#E0FF33`, white and `#F1F1F1`. Guest Home has an editorial hero, original vector artwork and an immediately visible booking CTA. Signed-in roles have compact personalised hero panels, rounded metric/content cards and clearer visual hierarchy. The footer uses **Explore care**, and the two requested demo/access taglines were removed. No clinical data or permissions changed.

The patient-facing label **General Medicine** replaces **Internal medicine** in the directory/filter, search, booking review/history, appointment preparation, reception and dashboard. The database/API specialty remains unchanged, and search accepts both labels. See [specialty wording and source](CLINICIAN_DIRECTORY.md#patient-facing-specialty-wording).

Three parallel agents handled the guest hero, role dashboards and specialty wording; integration retained the existing shared controls and live API data. TypeScript and production build passed. Playwright checked guest and role layouts at all five documented viewports, visible guest booking CTA, removed footer text, General Medicine filter results, calendar disabled dates and reschedule dialog interaction. [Current browser evidence](dashboard-browser-check.txt). Refreshed [desktop hero](screenshots/care-home-1366.png), [mobile hero](screenshots/care-home-390.png) and [booking controls](screenshots/care-booking-390.png) accompany the role screenshots above.
