CREATE SCHEMA IF NOT EXISTS ai;

CREATE TABLE ai.agent_registry (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code text NOT NULL UNIQUE,
    name text NOT NULL,
    description text NOT NULL,
    agent_type text NOT NULL,
    enabled boolean NOT NULL DEFAULT true,
    provider text NOT NULL DEFAULT 'ollama',
    model_name text NOT NULL DEFAULT 'gemma3:4b',
    temperature numeric(3,2) NOT NULL DEFAULT 0.2,
    max_tokens integer NOT NULL DEFAULT 1200,
    system_prompt text NOT NULL,
    prompt_version integer NOT NULL DEFAULT 1,
    tool_allowlist text[] NOT NULL DEFAULT ARRAY[]::text[],
    allowed_roles text[] NOT NULL DEFAULT ARRAY[]::text[],
    data_scope text NOT NULL DEFAULT 'caller',
    approval_policy text NOT NULL DEFAULT 'writes' CHECK (approval_policy IN ('always', 'writes', 'never')),
    max_steps integer NOT NULL DEFAULT 4,
    timeout_seconds integer NOT NULL DEFAULT 30,
    rate_limit_per_hour integer NOT NULL DEFAULT 60,
    retry_limit integer NOT NULL DEFAULT 1,
    version integer NOT NULL DEFAULT 1,
    deployment_status text NOT NULL DEFAULT 'active',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE ai.agent_prompt_versions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    agent_id uuid NOT NULL REFERENCES ai.agent_registry(id) ON DELETE CASCADE,
    version_no integer NOT NULL,
    system_prompt text NOT NULL,
    created_by uuid,
    notes text,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (agent_id, version_no)
);

CREATE TABLE ai.agent_execution_runs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    agent_id uuid REFERENCES ai.agent_registry(id),
    agent_code text NOT NULL,
    agent_version integer,
    prompt_version integer,
    user_id uuid NOT NULL,
    trace_id text,
    request_text text NOT NULL,
    status text NOT NULL CHECK (status IN ('completed', 'needs_confirmation', 'failed', 'rejected')),
    provider text,
    model_name text,
    started_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz,
    duration_ms integer,
    token_usage jsonb,
    error text,
    approval_id uuid,
    response_text text
);

CREATE INDEX agent_runs_user_idx ON ai.agent_execution_runs (user_id, started_at DESC);
CREATE INDEX agent_runs_status_idx ON ai.agent_execution_runs (status, started_at DESC);

CREATE TABLE ai.agent_tool_execution_logs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id uuid NOT NULL REFERENCES ai.agent_execution_runs(id) ON DELETE CASCADE,
    tool_name text NOT NULL,
    arguments jsonb NOT NULL DEFAULT '{}'::jsonb,
    result jsonb,
    status text NOT NULL,
    started_at timestamptz NOT NULL DEFAULT now(),
    duration_ms integer,
    error text
);

CREATE TABLE ai.agent_approval_requests (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id uuid NOT NULL REFERENCES ai.agent_execution_runs(id) ON DELETE CASCADE,
    user_id uuid NOT NULL,
    action_plan jsonb NOT NULL,
    status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'confirmed', 'rejected', 'expired')),
    confirmed_at timestamptz
);

CREATE TABLE ai.outbox_events (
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
