CREATE SCHEMA IF NOT EXISTS resume;

CREATE TABLE resume.resume_documents (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_type text NOT NULL CHECK (owner_type IN ('candidate', 'employee')),
    owner_id uuid NOT NULL,
    version_no integer NOT NULL,
    file_name text NOT NULL,
    storage_key text NOT NULL,
    content_type text,
    size_bytes bigint NOT NULL DEFAULT 0,
    sha256 text NOT NULL,
    scan_status text NOT NULL DEFAULT 'skipped' CHECK (scan_status IN ('skipped', 'clean', 'infected')),
    is_current boolean NOT NULL DEFAULT true,
    uploaded_by uuid,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (owner_type, owner_id, version_no)
);

CREATE INDEX resume_documents_owner_idx ON resume.resume_documents (owner_type, owner_id, is_current);
CREATE INDEX resume_documents_sha_idx ON resume.resume_documents (owner_type, owner_id, sha256);

CREATE TABLE resume.resume_parse_jobs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id uuid NOT NULL REFERENCES resume.resume_documents(id) ON DELETE CASCADE,
    owner_type text NOT NULL CHECK (owner_type IN ('candidate', 'employee')),
    status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'processing', 'needs_review', 'confirmed', 'failed')),
    attempts integer NOT NULL DEFAULT 0,
    last_error text,
    idempotency_key text UNIQUE,
    model_provider text,
    model_name text,
    prompt_version text,
    started_at timestamptz,
    finished_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX resume_jobs_status_idx ON resume.resume_parse_jobs (owner_type, status, created_at);

CREATE TABLE resume.resume_extracted_profiles (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id uuid NOT NULL UNIQUE REFERENCES resume.resume_parse_jobs(id) ON DELETE CASCADE,
    document_id uuid NOT NULL REFERENCES resume.resume_documents(id) ON DELETE CASCADE,
    profile jsonb NOT NULL,
    raw_text text,
    extraction_method text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE resume.resume_extracted_skills (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    profile_id uuid NOT NULL REFERENCES resume.resume_extracted_profiles(id) ON DELETE CASCADE,
    original_name text NOT NULL,
    normalized_name text,
    skill_id uuid REFERENCES public.skills(id),
    skill_type text,
    confidence numeric(4,3),
    evidence text,
    source_section text,
    mapping_status text NOT NULL CHECK (mapping_status IN ('matched', 'partial', 'unmatched')),
    review_status text NOT NULL DEFAULT 'pending' CHECK (review_status IN ('pending', 'confirmed', 'rejected', 'edited')),
    years numeric(4,1),
    extracted_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX resume_extracted_skills_profile_idx ON resume.resume_extracted_skills (profile_id);

CREATE TABLE resume.resume_processing_events (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id uuid NOT NULL REFERENCES resume.resume_parse_jobs(id) ON DELETE CASCADE,
    event_type text NOT NULL,
    message text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE resume.outbox_events (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    aggregate_type text NOT NULL,
    aggregate_id uuid,
    event_type text NOT NULL,
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    published_at timestamptz,
    attempts integer NOT NULL DEFAULT 0,
    last_error text
);

CREATE INDEX resume_outbox_unpublished_idx ON resume.outbox_events (created_at) WHERE published_at IS NULL;
