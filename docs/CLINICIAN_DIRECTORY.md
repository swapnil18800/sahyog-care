# Clinician directory scope

The active records cover exactly four conditions: type 2 diabetes, essential hypertension, primary hypothyroidism and seasonal allergic rhinitis. Older must-have documents describe four symptom groups; those remain historical, unapproved routing requirements. This change aligns direct browsing with the current condition dataset, without changing those gates or adding diagnoses.

| Condition | Relevant directory expertise |
|---|---|
| Type 2 diabetes | Endocrinology and internal medicine |
| Essential hypertension | Cardiology and internal medicine |
| Primary hypothyroidism | Endocrinology and internal medicine |
| Seasonal allergic rhinitis | Allergy and immunology and internal medicine |

These are authored profile associations for a fictional directory, not a validated referral policy or a claim that every patient needs specialist care. General/primary care remains available. Names, degrees and biographies of real practitioners are not imported.

| Clinician | Specialty | Care focus |
|---|---|---|
| Dr Aarav Menon | Endocrinology | Type 2 diabetes and hypothyroidism |
| Dr Nisha Shah | Internal medicine | Hypothyroidism and allergic rhinitis |
| Dr Meera Iyer | Internal medicine | Type 2 diabetes and hypertension |
| Dr Rohan Deshmukh | Cardiology | Hypertension and blood pressure |
| Dr Ananya Sen | Endocrinology | Type 2 diabetes and hypothyroidism |
| Dr Kabir Sethi | Allergy and immunology | Allergic rhinitis |
| Dr Priya Nair | Allergy and immunology | Allergic rhinitis |
| Dr Vikram Joshi | Cardiology | Hypertension and blood pressure |

Nisha and Meera retain broad internal-medicine personas consistent with their existing authored consultations; records and citations are not rewritten. Profiles are projected by `scripts/app/clinician_directory.py` into `api/seed.json`, then stored in `care.doctors`. Availability continues to use each doctor's database schedule. The API filters by the actual specialty name or derived specialty identifier, and search includes care focus. No universal legacy specialty ID is returned.

Existing installations upgrade the former generic specialty/focus defaults at setup. Operator-edited values, clinician IDs, identities, hours, appointments and clinical evidence are preserved. No schema or permission expansion is required.

## Research checked 29 October 2026

- [CDC: diabetes care team](https://www.cdc.gov/diabetes/treatment/diabetes-doctors.html): primary care and endocrinology both participate in diabetes care.
- [Society for Endocrinology: specialist endocrinology services](https://www.endocrinology.org/media/1784/11-10_specialistendocrinologyservices.pdf): thyroid disorders fall within endocrinology; many are managed in primary care.
- [AHA: finding the right healthcare professional](https://www.heart.org/en/health-topics/consumer-healthcare/doctor-appointments-questions-to-ask-your-doctor/finding-the-right-doctor): primary care and cardiology have complementary roles.
- [AAFA: rhinitis, nasal allergy, hayfever](https://aafa.org/allergies/allergy-symptoms/rhinitis-nasal-allergy-hayfever/): allergists evaluate chronic allergic rhinitis.

Symptom input still hands off to a person. No automated symptom-to-specialty mapping, referral requirement, medical credentials verification or clinical approval is introduced.
