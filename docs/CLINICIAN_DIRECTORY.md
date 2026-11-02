# Clinician directory scope

The active records cover exactly four conditions: type 2 diabetes, essential hypertension, primary hypothyroidism and seasonal allergic rhinitis. Older must-have documents describe four symptom groups; those remain historical, unapproved routing requirements. This change aligns direct browsing with the current condition dataset, without changing those gates or adding diagnoses.

| Condition | Relevant directory expertise |
|---|---|
| Type 2 diabetes | Endocrinology and internal medicine |
| Essential hypertension | Cardiology and internal medicine |
| Primary hypothyroidism | Endocrinology and internal medicine |
| Seasonal allergic rhinitis | Allergy and immunology and internal medicine |

These are authored profile associations for a fictional directory, not a validated referral policy or a claim that every patient needs specialist care. General/primary care remains available. Names, degrees and biographies of real practitioners are not imported.

| Clinician | City | Specialty | Care focus |
|---|---|---|---|
| Dr Aarav Menon | Pune | Endocrinology | Type 2 diabetes and hypothyroidism care |
| Dr Nisha Shah | Hyderabad | Internal medicine | Hypothyroidism and allergic rhinitis care |
| Dr Meera Iyer | Pune | Internal medicine | Type 2 diabetes and hypertension care |
| Dr Rohan Deshmukh | Hyderabad | Cardiology | Hypertension and blood pressure care |
| Dr Ananya Sen | Pune | Endocrinology | Type 2 diabetes and hypothyroidism care |
| Dr Kabir Sethi | Hyderabad | Allergy and immunology | Allergic rhinitis care |
| Dr Priya Nair | Pune | Allergy and immunology | Allergic rhinitis care |
| Dr Vikram Joshi | Hyderabad | Cardiology | Hypertension and blood pressure care |
| Dr Aditi Kulkarni | Pune | Cardiology | Hypertension and blood pressure care |
| Dr Sameer Patil | Pune | Cardiology | Hypertension and blood pressure care |
| Dr Neha Deshpande | Pune | Allergy and immunology | Allergic rhinitis care |
| Dr Arjun Joshi | Pune | Internal medicine | Type 2 diabetes, hypertension, hypothyroidism and allergic rhinitis care |
| Dr Anika Reddy | Hyderabad | Endocrinology | Type 2 diabetes and hypothyroidism care |
| Dr Sandeep Rao | Hyderabad | Endocrinology | Type 2 diabetes and hypothyroidism care |
| Dr Kavitha Reddy | Hyderabad | Allergy and immunology | Allergic rhinitis care |
| Dr Rahul Varma | Hyderabad | Internal medicine | Type 2 diabetes, hypertension, hypothyroidism and allergic rhinitis care |

Nisha and Meera retain broad internal-medicine personas consistent with their existing authored consultations; records and citations are not rewritten. Profiles are initialized from the explicit `api/seed.json` bootstrap, then maintained in `care.doctors`. The duplicate projection generator has been retired. Availability continues to use each doctor's database schedule. The API filters by the actual specialty name or derived specialty identifier, and search includes care focus. No universal legacy specialty ID is returned.

Pune and Hyderabad each have eight fictional profiles, with two per specialty. New doctors receive the existing Monday–Saturday hours (09:00–12:00 and 14:00–17:00 IST, 30-minute slots). Their clinic IDs are explicit in the bootstrap, so array order cannot move a doctor between cities. Existing installations add missing profiles and upgrade only former generic specialty/focus defaults at setup. Operator-edited values, clinician IDs, identities, hours, appointments and clinical evidence are preserved. No schema or permission expansion is required.

## Research checked 29 October 2026

- [CDC: diabetes care team](https://www.cdc.gov/diabetes/treatment/diabetes-doctors.html): primary care and endocrinology both participate in diabetes care.
- [Society for Endocrinology: specialist endocrinology services](https://www.endocrinology.org/media/1784/11-10_specialistendocrinologyservices.pdf): thyroid disorders fall within endocrinology; many are managed in primary care.
- [AHA: finding the right healthcare professional](https://www.heart.org/en/health-topics/consumer-healthcare/doctor-appointments-questions-to-ask-your-doctor/finding-the-right-doctor): primary care and cardiology have complementary roles.
- [AAFA: rhinitis, nasal allergy, hayfever](https://aafa.org/allergies/allergy-symptoms/rhinitis-nasal-allergy-hayfever/): allergists evaluate chronic allergic rhinitis.

Symptom input still hands off to a person. No automated symptom-to-specialty mapping, referral requirement, medical credentials verification or clinical approval is introduced.

## Patient-facing specialty wording

The interface displays **General Medicine** for the stored `Internal medicine` specialty. This is a plain-language label for adult medical care, including ongoing conditions; it does not change credentials, specialist assignments or database values. [American College of Physicians: About Internal Medicine](https://www.acponline.org/about-acp/about-internal-medicine). Directory search accepts both terms.
