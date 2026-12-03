CREATE TABLE public.approval_workflows (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code text NOT NULL UNIQUE,
    name text NOT NULL,
    module text NOT NULL,
    description text,
    active boolean NOT NULL DEFAULT true
);

CREATE TABLE public.approval_workflow_steps (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    workflow_id uuid NOT NULL REFERENCES public.approval_workflows(id) ON DELETE CASCADE,
    step_order integer NOT NULL,
    approver_type text NOT NULL CHECK (approver_type IN ('manager', 'role')),
    approver_role_code text,
    sla_hours integer NOT NULL DEFAULT 48,
    is_exception_step boolean NOT NULL DEFAULT false,
    UNIQUE (workflow_id, step_order)
);

CREATE TABLE public.approval_requests (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    workflow_id uuid NOT NULL REFERENCES public.approval_workflows(id),
    module text NOT NULL,
    entity_type text NOT NULL,
    entity_id uuid NOT NULL,
    requester_id uuid,
    requester_employee_id uuid,
    status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected', 'cancelled')),
    current_step integer NOT NULL DEFAULT 1,
    payload jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX approval_requests_status_idx ON public.approval_requests (status, module);
CREATE INDEX approval_requests_entity_idx ON public.approval_requests (entity_type, entity_id);

CREATE TABLE public.approval_decisions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    request_id uuid NOT NULL REFERENCES public.approval_requests(id) ON DELETE CASCADE,
    step_order integer NOT NULL,
    actor_id uuid,
    decision text NOT NULL CHECK (decision IN ('approve', 'reject', 'escalate')),
    notes text,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.notifications (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL,
    title text NOT NULL,
    body text NOT NULL,
    category text NOT NULL,
    entity_type text,
    entity_id uuid,
    event_id uuid,
    read_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX notifications_event_user_uq ON public.notifications (event_id, user_id) WHERE event_id IS NOT NULL;
CREATE INDEX notifications_user_idx ON public.notifications (user_id, created_at DESC);

CREATE TABLE public.audit_events (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    occurred_at timestamptz NOT NULL DEFAULT now(),
    actor_id uuid,
    actor_type text NOT NULL DEFAULT 'user',
    action text NOT NULL,
    entity_type text NOT NULL,
    entity_id uuid,
    before_state jsonb,
    after_state jsonb,
    ip_address text,
    user_agent text,
    trace_id text,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX audit_events_entity_idx ON public.audit_events (entity_type, entity_id, occurred_at DESC);
CREATE INDEX audit_events_actor_idx ON public.audit_events (actor_id, occurred_at DESC);
CREATE INDEX audit_events_action_idx ON public.audit_events (action, occurred_at DESC);

CREATE TABLE public.outbox_events (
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

CREATE INDEX public_outbox_unpublished_idx ON public.outbox_events (created_at) WHERE published_at IS NULL;

CREATE TABLE public.organization_settings (
    id integer PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    name text NOT NULL DEFAULT 'PeoplePulse',
    timezone text NOT NULL DEFAULT 'Asia/Kolkata',
    currency text NOT NULL DEFAULT 'INR',
    brand_color text NOT NULL DEFAULT '#5C4DFF',
    retention_days integer NOT NULL DEFAULT 365,
    feature_flags jsonb NOT NULL DEFAULT '{}'::jsonb,
    updated_at timestamptz NOT NULL DEFAULT now()
);

INSERT INTO public.organization_settings (id) VALUES (1);

CREATE TABLE public.integration_providers (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code text NOT NULL UNIQUE,
    name text NOT NULL,
    category text NOT NULL,
    config jsonb NOT NULL DEFAULT '{}'::jsonb,
    secret_ref text,
    enabled boolean NOT NULL DEFAULT false,
    status text NOT NULL DEFAULT 'not_configured',
    updated_at timestamptz NOT NULL DEFAULT now()
);
