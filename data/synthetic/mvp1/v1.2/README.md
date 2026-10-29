# Sahyog Care curated clinical cases — v1.2

A small authored dataset with natural fictional names, not real patient records or a treatment recommendation. No real clinician identity, registration number, signature, phone number or medical-record identifier is copied. Clinical/pharmacy review is pending.

| Patient | Recorded condition | Generic medicine example |
|---|---|---|
| Arjun Rao, 46 | Type 2 diabetes mellitus | Metformin hydrochloride |
| Arjun Rao, 46 | Essential hypertension | Amlodipine |
| Kavya Menon, 34 | Primary hypothyroidism | Levothyroxine sodium |
| Kavya Menon, 34 | Seasonal allergic rhinitis | Cetirizine hydrochloride |

`cases.json` contains case history, observations, recorded medicines, review checks, nine source references and fictional directory names. `assets/` has two two-page visit summaries and two one-page prescription records. `manifest.json` seals the PDF bytes. The pharmacy catalogue has four generic/formulation/strength entries; it is not a live pharmacy inventory and does not assert stock or permit substitution/dispensing.

The condition–medicine associations are informed by the linked ICMR/NHM guidance, NHS medicine pages and a metformin product label. Labs, ages, narrative histories, dates and recorded regimens are authored examples. References do not clinically validate these cases or establish a universally correct regimen. Thyroid dose is an established maintenance example; cetirizine duration remains unspecified. No names or clinical gold labels are drawn from held-out evaluation cases.

The full linked workflow uses `document-101`, `rx-document-101`, `transcript-natural-001`, `note-natural-001` and the existing `encounter-001`. Existing booking/identity IDs are preserved. New SOAP medicine fields remain incomplete when the consultation does not state timing/duration; no prior-record text fills those fields automatically. Medication publication is still withheld.

The projection retains v1/v1.1 clinical source IDs and text for existing citations, uploads and signed-note provenance. Old seeded record entries are archived from the primary patient list; original API IDs remain available under the same access controls. An existing caregiver's document-001 consent is preserved and does not silently expand to new records. Older uploads remain readable to their owners. v1/v1.1 files are unchanged.

Rebuild the projection without touching the frozen datasets:

```sh
.venv/bin/python -m scripts.app.curated_dataset
.venv/bin/python -m scripts.app.project_seed
.venv/bin/python -m scripts.app.check_curated_dataset
python3 scripts/app/preserve_check.py
```

Rendering uses ReportLab; validation uses pypdf. Ordinary Docker startup uses checked-in assets/seed, so these host tools are unnecessary to run the app. After editing data, rebuild Docker with the README command. Database inspection: [POSTGRES.md](../../../../docs/POSTGRES.md). Evidence/review scope: [research note](../../../../research/mvp1_v1_2/clinical_examples.md).
