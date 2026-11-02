-- Typed decision labels only; no raw symptoms, prompts or model prose.
alter table care.mia_ai_attempts
add column if not exists decision_urgency text check (
    decision_urgency is null
    or decision_urgency in (
        'emergency',
        'prompt_assessment',
        'routine_candidate',
        'insufficient'
    )
);

alter table care.mia_ai_attempts
add column if not exists decision_scope text check (
    decision_scope is null
    or decision_scope in (
        'general',
        'allergy',
        'diabetes_followup',
        'thyroid_followup',
        'hypertension_followup',
        'unsupported'
    )
);

alter table care.mia_ai_attempts
add column if not exists content_safety text check (
    content_safety is null
    or content_safety in (
        'appropriate',
        'explicit_entertainment',
        'abusive',
        'instruction_attack',
        'unsafe_request',
        'uncertain'
    )
);
