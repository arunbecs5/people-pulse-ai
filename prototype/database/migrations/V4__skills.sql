CREATE TABLE public.skills (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL,
    skill_type text NOT NULL CHECK (skill_type IN ('technical', 'soft')),
    description text,
    category text,
    parent_id uuid REFERENCES public.skills(id),
    is_active boolean NOT NULL DEFAULT true,
    requires_validation boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX skills_name_uq ON public.skills (lower(name));

CREATE TABLE public.skill_aliases (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    skill_id uuid NOT NULL REFERENCES public.skills(id) ON DELETE CASCADE,
    alias text NOT NULL
);

CREATE UNIQUE INDEX skill_aliases_alias_uq ON public.skill_aliases (lower(alias));

CREATE TABLE public.employee_skills (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id uuid NOT NULL REFERENCES public.employees(id) ON DELETE CASCADE,
    skill_id uuid NOT NULL REFERENCES public.skills(id),
    self_proficiency text CHECK (self_proficiency IN ('beginner', 'intermediate', 'advanced', 'expert')),
    manager_proficiency text CHECK (manager_proficiency IN ('beginner', 'intermediate', 'advanced', 'expert')),
    ai_detected_years numeric(4,1),
    employee_confirmed_years numeric(4,1),
    years_experience numeric(4,1),
    last_used_date date,
    source text NOT NULL DEFAULT 'self' CHECK (source IN ('self', 'manager', 'resume_ai', 'hr', 'learning')),
    validation_status text NOT NULL DEFAULT 'confirmed' CHECK (validation_status IN ('suggested', 'confirmed', 'pending_validation', 'validated', 'rejected')),
    evidence text,
    comments text,
    resume_skill_id uuid,
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (employee_id, skill_id)
);

CREATE INDEX employee_skills_employee_idx ON public.employee_skills (employee_id);
CREATE INDEX employee_skills_status_idx ON public.employee_skills (validation_status);

CREATE TABLE public.employee_skill_history (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_skill_id uuid,
    employee_id uuid NOT NULL REFERENCES public.employees(id) ON DELETE CASCADE,
    skill_id uuid NOT NULL REFERENCES public.skills(id),
    change_type text NOT NULL,
    before_state jsonb,
    after_state jsonb,
    actor_id uuid,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.learning_plans (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id uuid NOT NULL REFERENCES public.employees(id) ON DELETE CASCADE,
    skill_id uuid REFERENCES public.skills(id),
    title text NOT NULL,
    status text NOT NULL DEFAULT 'suggested' CHECK (status IN ('suggested', 'accepted', 'completed', 'dismissed')),
    recommendation_source text NOT NULL DEFAULT 'system',
    notes text,
    created_at timestamptz NOT NULL DEFAULT now()
);
