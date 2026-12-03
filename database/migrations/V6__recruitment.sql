CREATE SCHEMA IF NOT EXISTS recruitment;

CREATE TABLE recruitment.job_requisitions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code text NOT NULL UNIQUE,
    title text NOT NULL,
    department_id uuid REFERENCES public.departments(id),
    hiring_manager_id uuid REFERENCES public.employees(id),
    recruiter_id uuid REFERENCES public.employees(id),
    employment_type text NOT NULL DEFAULT 'full_time' CHECK (employment_type IN ('full_time', 'contract', 'part_time', 'intern')),
    location_id uuid REFERENCES public.locations(id),
    location_text text,
    experience_min numeric(4,1),
    experience_max numeric(4,1),
    openings integer NOT NULL DEFAULT 1 CHECK (openings > 0),
    priority text NOT NULL DEFAULT 'normal' CHECK (priority IN ('low', 'normal', 'high', 'critical')),
    status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'pending_approval', 'approved', 'rejected', 'closed')),
    publication_status text NOT NULL DEFAULT 'unpublished' CHECK (publication_status IN ('unpublished', 'published')),
    compensation_min numeric(12,2),
    compensation_max numeric(12,2),
    currency text NOT NULL DEFAULT 'INR',
    workflow_id uuid,
    match_weights jsonb NOT NULL DEFAULT '{"required_skills":0.35,"relevant_experience":0.25,"jd_alignment":0.20,"domain_experience":0.10,"certifications_education":0.10}'::jsonb,
    responsibilities text,
    qualifications text,
    created_by uuid,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE SEQUENCE recruitment.job_code_seq START 100;

CREATE INDEX job_requisitions_status_idx ON recruitment.job_requisitions (status, publication_status);

CREATE TABLE recruitment.job_skills (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id uuid NOT NULL REFERENCES recruitment.job_requisitions(id) ON DELETE CASCADE,
    skill_id uuid REFERENCES public.skills(id),
    skill_name text NOT NULL,
    requirement text NOT NULL CHECK (requirement IN ('required', 'preferred')),
    UNIQUE (job_id, skill_name, requirement)
);

CREATE TABLE recruitment.job_descriptions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id uuid NOT NULL UNIQUE REFERENCES recruitment.job_requisitions(id) ON DELETE CASCADE,
    status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'pending_approval', 'approved')),
    current_version_id uuid
);

CREATE TABLE recruitment.job_description_versions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    job_description_id uuid NOT NULL REFERENCES recruitment.job_descriptions(id) ON DELETE CASCADE,
    version_no integer NOT NULL,
    content_md text NOT NULL,
    sections jsonb NOT NULL DEFAULT '{}'::jsonb,
    source text NOT NULL CHECK (source IN ('human', 'ai', 'mock')),
    model_provider text,
    model_name text,
    prompt_version text,
    created_by uuid,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (job_description_id, version_no)
);

ALTER TABLE recruitment.job_descriptions
    ADD CONSTRAINT job_descriptions_current_version_fk
    FOREIGN KEY (current_version_id) REFERENCES recruitment.job_description_versions(id);

CREATE TABLE recruitment.candidates (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    full_name text NOT NULL,
    email text,
    phone text,
    source text,
    total_experience numeric(4,1),
    summary text,
    status text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'hired', 'withdrawn', 'archived')),
    notes text,
    created_by uuid,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX candidates_email_uq ON recruitment.candidates (lower(email)) WHERE email IS NOT NULL AND email <> '';
CREATE INDEX candidates_phone_idx ON recruitment.candidates (phone) WHERE phone IS NOT NULL;

CREATE TABLE recruitment.candidate_applications (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    candidate_id uuid NOT NULL REFERENCES recruitment.candidates(id) ON DELETE CASCADE,
    job_id uuid NOT NULL REFERENCES recruitment.job_requisitions(id),
    stage text NOT NULL DEFAULT 'applied',
    status text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'rejected', 'hired', 'withdrawn')),
    owner_id uuid,
    applied_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (candidate_id, job_id)
);

CREATE INDEX candidate_applications_job_idx ON recruitment.candidate_applications (job_id, stage);

CREATE TABLE recruitment.candidate_skills (
    candidate_id uuid NOT NULL REFERENCES recruitment.candidates(id) ON DELETE CASCADE,
    skill_id uuid REFERENCES public.skills(id),
    skill_name text NOT NULL,
    years numeric(4,1),
    evidence text,
    source text NOT NULL DEFAULT 'recruiter',
    confirmed_by uuid,
    confirmed_at timestamptz,
    PRIMARY KEY (candidate_id, skill_name)
);

CREATE TABLE recruitment.candidate_experience (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    candidate_id uuid NOT NULL REFERENCES recruitment.candidates(id) ON DELETE CASCADE,
    title text NOT NULL,
    organization text,
    start_date date,
    end_date date,
    description text,
    source text NOT NULL DEFAULT 'recruiter'
);

CREATE TABLE recruitment.candidate_education (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    candidate_id uuid NOT NULL REFERENCES recruitment.candidates(id) ON DELETE CASCADE,
    institution text NOT NULL,
    qualification text NOT NULL,
    year_completed integer,
    source text NOT NULL DEFAULT 'recruiter'
);

CREATE TABLE recruitment.candidate_certifications (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    candidate_id uuid NOT NULL REFERENCES recruitment.candidates(id) ON DELETE CASCADE,
    name text NOT NULL,
    issuer text,
    source text NOT NULL DEFAULT 'recruiter'
);

CREATE TABLE recruitment.candidate_documents (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    candidate_id uuid NOT NULL REFERENCES recruitment.candidates(id) ON DELETE CASCADE,
    doc_type text NOT NULL,
    file_name text NOT NULL,
    storage_key text NOT NULL,
    content_type text,
    size_bytes bigint NOT NULL DEFAULT 0,
    sha256 text,
    scan_status text NOT NULL DEFAULT 'skipped',
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE recruitment.candidate_notes (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    candidate_id uuid NOT NULL REFERENCES recruitment.candidates(id) ON DELETE CASCADE,
    author_id uuid,
    body text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE recruitment.candidate_timeline (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    candidate_id uuid NOT NULL REFERENCES recruitment.candidates(id) ON DELETE CASCADE,
    event_type text NOT NULL,
    message text NOT NULL,
    actor_id uuid,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE recruitment.candidate_job_match_scores (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    application_id uuid NOT NULL REFERENCES recruitment.candidate_applications(id) ON DELETE CASCADE,
    overall numeric(5,2) NOT NULL,
    criterion_scores jsonb NOT NULL,
    explanation text NOT NULL,
    evidence jsonb NOT NULL DEFAULT '[]'::jsonb,
    model_version text NOT NULL,
    weights jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX match_scores_application_idx ON recruitment.candidate_job_match_scores (application_id, created_at DESC);

CREATE TABLE recruitment.outbox_events (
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

CREATE INDEX recruitment_outbox_unpublished_idx ON recruitment.outbox_events (created_at) WHERE published_at IS NULL;
