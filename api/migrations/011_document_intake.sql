-- Uploaded bytes and extracted pages remain private; unknown sources need review.
alter table care.documents
add column if not exists intake_kind text not null default 'trusted_fixture' check (intake_kind in ('trusted_fixture', 'reviewed_upload'));

alter table care.documents
add column if not exists integrity_state text not null default 'pending' check (integrity_state in ('pending', 'verified', 'failed'));

alter table care.documents
add column if not exists scan_state text not null default 'pending' check (
    scan_state in (
        'pending',
        'clean',
        'unavailable',
        'blocked',
        'trusted_fixture'
    )
);

alter table care.documents
add column if not exists review_state text not null default 'not_required' check (
    review_state in ('not_required', 'pending', 'approved', 'rejected')
);

alter table care.documents
add column if not exists review_version integer not null default 1 check (review_version > 0);

alter table care.documents
add column if not exists synthetic_confirmed boolean not null default false;

alter table care.documents
add column if not exists source_verified boolean not null default false;

alter table care.documents
add column if not exists reviewed_by_actor_id text references care.actors (id);

alter table care.documents
add column if not exists reviewed_at timestamptz;

alter table care.documents
add column if not exists upload_workflow_id text;

alter table care.documents
add column if not exists upload_request_id text;

create index if not exists documents_review_queue on care.documents (created_at)
where
    state = 'needs_review'
    and intake_kind = 'reviewed_upload';

create index if not exists documents_reviewer on care.documents (reviewed_by_actor_id)
where
    reviewed_by_actor_id is not null;

update care.documents
set
    integrity_state = 'verified',
    scan_state = 'trusted_fixture'
where
    state = 'ready'
    and intake_kind = 'trusted_fixture';
