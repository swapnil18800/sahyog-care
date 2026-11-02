-- Retire unused fixture copies. Operational directory/slots and all patient,
-- document, consent, clinical and note provenance remain in their existing tables.
-- The booking slot FK ensures every historical appointment still resolves.
delete from care.fixtures where kind in (
    'journeys', 'appointments', 'specialties', 'stock', 'symptom_policy',
    'source_register', 'slots', 'doctors', 'clinics'
);
