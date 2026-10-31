"""Authored clinician personas for direct browsing, never a symptom-routing policy.

Existing clinicians on historical records remain internal-medicine personas.
No real practitioner identity, verified degree or clinical approval is implied.
"""

PROFILES = {
    "doctor-001": ("Endocrinology", "Type 2 diabetes and hypothyroidism care"),
    "doctor-002": ("Internal medicine", "Hypothyroidism and allergic rhinitis care"),
    "doctor-003": ("Internal medicine", "Type 2 diabetes and hypertension care"),
    "doctor-004": ("Cardiology", "Hypertension and blood pressure care"),
    "doctor-005": ("Endocrinology", "Type 2 diabetes and hypothyroidism care"),
    "doctor-006": ("Allergy and immunology", "Allergic rhinitis care"),
    "doctor-007": ("Allergy and immunology", "Allergic rhinitis care"),
    "doctor-008": ("Cardiology", "Hypertension and blood pressure care"),
}


def apply_directory(projection):
    for doctor in projection["tables"]["doctors"]:
        specialty, focus = PROFILES[doctor["id"]]
        doctor.update(specialty=specialty, credential_label=focus)
    return projection
