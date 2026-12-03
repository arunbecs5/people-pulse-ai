CREATE TABLE recruitment.interview_workflows (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL,
    job_family text,
    description text,
    is_template boolean NOT NULL DEFAULT true,
    created_by uuid,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE recruitment.interview_stages (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    workflow_id uuid NOT NULL REFERENCES recruitment.interview_workflows(id) ON DELETE CASCADE,
    stage_order integer NOT NULL,
    name text NOT NULL,
    interviewer_role text,
    mandatory boolean NOT NULL DEFAULT true,
    duration_minutes integer NOT NULL DEFAULT 60,
    scorecard_criteria jsonb NOT NULL DEFAULT '[]'::jsonb,
    UNIQUE (workflow_id, stage_order)
);

ALTER TABLE recruitment.job_requisitions
    ADD CONSTRAINT job_requisitions_workflow_fk
    FOREIGN KEY (workflow_id) REFERENCES recruitment.interview_workflows(id);

CREATE TABLE recruitment.interviews (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    application_id uuid NOT NULL REFERENCES recruitment.candidate_applications(id) ON DELETE CASCADE,
    stage_id uuid REFERENCES recruitment.interview_stages(id),
    round_name text NOT NULL,
    scheduled_start timestamptz NOT NULL,
    scheduled_end timestamptz NOT NULL,
    meeting_link text,
    status text NOT NULL DEFAULT 'scheduled' CHECK (status IN ('scheduled', 'rescheduled', 'completed', 'cancelled')),
    decision text CHECK (decision IN ('pending', 'advance', 'hold', 'reject')),
    created_by uuid,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (scheduled_end > scheduled_start)
);

CREATE INDEX interviews_start_idx ON recruitment.interviews (scheduled_start);

CREATE TABLE recruitment.interview_panel (
    interview_id uuid NOT NULL REFERENCES recruitment.interviews(id) ON DELETE CASCADE,
    employee_id uuid NOT NULL REFERENCES public.employees(id),
    panel_role text,
    PRIMARY KEY (interview_id, employee_id)
);

CREATE TABLE recruitment.interview_feedback (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    interview_id uuid NOT NULL REFERENCES recruitment.interviews(id) ON DELETE CASCADE,
    interviewer_id uuid NOT NULL REFERENCES public.employees(id),
    overall_rating numeric(3,1),
    recommendation text CHECK (recommendation IN ('strong_yes', 'yes', 'neutral', 'no', 'strong_no')),
    comments text,
    submitted_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (interview_id, interviewer_id)
);

CREATE TABLE recruitment.interview_scorecards (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    interview_id uuid NOT NULL REFERENCES recruitment.interviews(id) ON DELETE CASCADE,
    interviewer_id uuid NOT NULL REFERENCES public.employees(id),
    criteria jsonb NOT NULL DEFAULT '[]'::jsonb,
    submitted_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (interview_id, interviewer_id)
);

CREATE TABLE recruitment.offers (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    application_id uuid NOT NULL UNIQUE REFERENCES recruitment.candidate_applications(id),
    status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'pending_approval', 'approved', 'sent', 'accepted', 'rejected', 'withdrawn')),
    joining_date date,
    currency text NOT NULL DEFAULT 'INR',
    compensation jsonb NOT NULL DEFAULT '{}'::jsonb,
    owner_id uuid,
    current_version_id uuid,
    approval_request_id uuid,
    created_by uuid,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE recruitment.offer_versions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    offer_id uuid NOT NULL REFERENCES recruitment.offers(id) ON DELETE CASCADE,
    version_no integer NOT NULL,
    content_md text NOT NULL,
    compensation jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_by uuid,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (offer_id, version_no)
);

ALTER TABLE recruitment.offers
    ADD CONSTRAINT offers_current_version_fk
    FOREIGN KEY (current_version_id) REFERENCES recruitment.offer_versions(id);

CREATE TABLE recruitment.onboarding_tasks (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    offer_id uuid NOT NULL REFERENCES recruitment.offers(id) ON DELETE CASCADE,
    employee_id uuid REFERENCES public.employees(id),
    title text NOT NULL,
    owner_role text,
    status text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'done', 'blocked')),
    due_date date,
    completed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now()
);
