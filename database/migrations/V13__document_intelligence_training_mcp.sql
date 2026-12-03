-- Document intelligence artifacts, model registry, MCP adapters, and training jobs.
-- RAG indexing remains knowledge.processing_jobs. Fine-tune jobs stay unsupported unless an adapter is configured.

ALTER TABLE knowledge.documents
    ADD COLUMN IF NOT EXISTS processing_status text NOT NULL DEFAULT 'uploaded';

ALTER TABLE knowledge.documents
    DROP CONSTRAINT IF EXISTS knowledge_documents_processing_status_check;

ALTER TABLE knowledge.documents
    ADD CONSTRAINT knowledge_documents_processing_status_check
    CHECK (processing_status IN (
        'uploaded', 'pending_approval', 'approved', 'processing', 'extracting',
        'summarizing', 'indexing', 'completed', 'failed', 'reprocessing'
    ));

CREATE TABLE IF NOT EXISTS knowledge.document_summaries (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id uuid NOT NULL REFERENCES knowledge.documents(id) ON DELETE CASCADE,
    document_version_id uuid NOT NULL REFERENCES knowledge.document_versions(id) ON DELETE CASCADE,
    summary_type text NOT NULL CHECK (summary_type IN ('short', 'detailed', 'executive', 'section', 'structured')),
    content text NOT NULL,
    key_points jsonb NOT NULL DEFAULT '[]'::jsonb,
    dates jsonb NOT NULL DEFAULT '[]'::jsonb,
    action_items jsonb NOT NULL DEFAULT '[]'::jsonb,
    risks jsonb NOT NULL DEFAULT '[]'::jsonb,
    entities jsonb NOT NULL DEFAULT '[]'::jsonb,
    citations jsonb NOT NULL DEFAULT '[]'::jsonb,
    source text NOT NULL DEFAULT 'extractive' CHECK (source IN ('extractive', 'llm', 'mock', 'human')),
    llm_used boolean NOT NULL DEFAULT false,
    model_name text,
    provider text,
    token_usage jsonb,
    edited boolean NOT NULL DEFAULT false,
    created_by uuid,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS document_summaries_doc_idx ON knowledge.document_summaries (document_id, created_at DESC);

CREATE TABLE IF NOT EXISTS ai.model_registry (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL,
    provider text NOT NULL,
    model_type text NOT NULL CHECK (model_type IN ('llm', 'embedding', 'rerank', 'other')),
    version text,
    deployment_status text NOT NULL DEFAULT 'configured' CHECK (deployment_status IN ('configured', 'available', 'unavailable', 'disabled')),
    endpoint text,
    context_window integer,
    embedding_dimension integer,
    capabilities jsonb NOT NULL DEFAULT '[]'::jsonb,
    evaluation_metrics jsonb NOT NULL DEFAULT '{}'::jsonb,
    approval_status text NOT NULL DEFAULT 'approved',
    last_health jsonb,
    last_checked_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (provider, name, model_type)
);

CREATE TABLE IF NOT EXISTS ai.mcp_servers (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code text NOT NULL UNIQUE,
    name text NOT NULL,
    transport text NOT NULL DEFAULT 'http' CHECK (transport IN ('http', 'stdio')),
    base_url text,
    secret_ref text,
    enabled boolean NOT NULL DEFAULT false,
    status text NOT NULL DEFAULT 'not_configured' CHECK (status IN ('not_configured', 'configured', 'reachable', 'unreachable', 'disabled')),
    allowed_tools text[] NOT NULL DEFAULT ARRAY[]::text[],
    allowed_roles text[] NOT NULL DEFAULT ARRAY[]::text[],
    discovered_tools jsonb NOT NULL DEFAULT '[]'::jsonb,
    timeout_seconds integer NOT NULL DEFAULT 20,
    last_error text,
    last_checked_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS ai.mcp_tool_logs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    server_id uuid NOT NULL REFERENCES ai.mcp_servers(id) ON DELETE CASCADE,
    user_id uuid,
    tool_name text NOT NULL,
    arguments jsonb NOT NULL DEFAULT '{}'::jsonb,
    status text NOT NULL,
    result jsonb,
    error text,
    duration_ms integer,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS ai.training_datasets (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL,
    dataset_type text NOT NULL CHECK (dataset_type IN ('knowledge', 'prompt_eval', 'summarization_eval', 'embedding_eval', 'fine_tune')),
    description text,
    contains_personal_data boolean NOT NULL DEFAULT false,
    governance_approved boolean NOT NULL DEFAULT false,
    status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'validated', 'approved', 'rejected', 'archived')),
    created_by uuid,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (name)
);

CREATE TABLE IF NOT EXISTS ai.dataset_versions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    dataset_id uuid NOT NULL REFERENCES ai.training_datasets(id) ON DELETE CASCADE,
    version_no integer NOT NULL,
    source_document_ids uuid[] NOT NULL DEFAULT ARRAY[]::uuid[],
    statistics jsonb NOT NULL DEFAULT '{}'::jsonb,
    split jsonb NOT NULL DEFAULT '{}'::jsonb,
    notes text,
    created_by uuid,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (dataset_id, version_no)
);

CREATE TABLE IF NOT EXISTS ai.training_jobs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    pipeline_type text NOT NULL CHECK (pipeline_type IN (
        'knowledge_index', 'dataset_prep', 'summarization_eval', 'embedding_eval',
        'prompt_eval', 'fine_tune', 'model_register'
    )),
    dataset_id uuid REFERENCES ai.training_datasets(id),
    dataset_version_id uuid REFERENCES ai.dataset_versions(id),
    model_id uuid REFERENCES ai.model_registry(id),
    status text NOT NULL DEFAULT 'queued' CHECK (status IN (
        'queued', 'validating', 'running', 'completed', 'failed', 'cancelled', 'unsupported', 'needs_approval'
    )),
    stage text NOT NULL DEFAULT 'queued',
    progress numeric(5,2) NOT NULL DEFAULT 0,
    logs jsonb NOT NULL DEFAULT '[]'::jsonb,
    metrics jsonb NOT NULL DEFAULT '{}'::jsonb,
    error text,
    token_usage jsonb,
    approval_status text NOT NULL DEFAULT 'not_required',
    started_at timestamptz,
    finished_at timestamptz,
    created_by uuid,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS training_jobs_status_idx ON ai.training_jobs (status, created_at DESC);

CREATE TABLE IF NOT EXISTS ai.training_artifacts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id uuid NOT NULL REFERENCES ai.training_jobs(id) ON DELETE CASCADE,
    artifact_type text NOT NULL,
    storage_key text,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

INSERT INTO identity.permissions (code, module, action, description) VALUES
('knowledge.summarize', 'knowledge', 'summarize', 'Generate and view document summaries'),
('training.read', 'training', 'read', 'Read training pipelines, datasets, and model registry'),
('training.manage', 'training', 'manage', 'Create datasets and start evaluation or indexing jobs'),
('model.read', 'ai', 'model_read', 'Read the model registry'),
('model.manage', 'ai', 'model_manage', 'Update model registry rows and run health checks'),
('mcp.read', 'ai', 'mcp_read', 'Read MCP server configuration and discovered tools'),
('mcp.manage', 'ai', 'mcp_manage', 'Enable MCP servers and refresh tool discovery'),
('mcp.invoke', 'ai', 'mcp_invoke', 'Invoke an approved MCP tool')
ON CONFLICT (code) DO NOTHING;

INSERT INTO identity.role_permissions (role_id, permission_id)
SELECT r.id, p.id
FROM identity.roles r
JOIN identity.permissions p ON p.code IN (
    'knowledge.summarize', 'training.read', 'training.manage', 'model.read', 'model.manage', 'mcp.read', 'mcp.manage', 'mcp.invoke'
)
WHERE r.code = 'super_admin'
ON CONFLICT DO NOTHING;

INSERT INTO identity.role_permissions (role_id, permission_id)
SELECT r.id, p.id
FROM identity.roles r
JOIN identity.permissions p ON p.code IN (
    'knowledge.summarize', 'training.read', 'training.manage', 'model.read', 'model.manage', 'mcp.read', 'mcp.manage'
)
WHERE r.code = 'admin'
ON CONFLICT DO NOTHING;

INSERT INTO identity.role_permissions (role_id, permission_id)
SELECT r.id, p.id
FROM identity.roles r
JOIN identity.permissions p ON p.code IN ('knowledge.summarize', 'training.read', 'model.read')
WHERE r.code IN ('hr', 'manager')
ON CONFLICT DO NOTHING;

INSERT INTO identity.role_permissions (role_id, permission_id)
SELECT r.id, p.id
FROM identity.roles r
JOIN identity.permissions p ON p.code IN ('knowledge.summarize', 'model.read')
WHERE r.code IN ('employee', 'recruiter', 'resource_manager', 'project_manager')
ON CONFLICT DO NOTHING;

INSERT INTO ai.model_registry (name, provider, model_type, version, deployment_status, endpoint, context_window, embedding_dimension, capabilities)
VALUES
('gemma3:4b', 'ollama', 'llm', 'gemma3:4b', 'configured', 'OLLAMA_BASE_URL', 8192, NULL, '["chat","json"]'::jsonb),
('nomic-embed-text', 'ollama', 'embedding', 'nomic-embed-text', 'configured', 'OLLAMA_BASE_URL', NULL, 768, '["embed"]'::jsonb)
ON CONFLICT (provider, name, model_type) DO NOTHING;

INSERT INTO ai.mcp_servers (code, name, transport, base_url, secret_ref, enabled, status, allowed_roles)
VALUES
('gitlab', 'GitLab MCP', 'http', NULL, 'GITLAB_MCP_TOKEN', false, 'not_configured', ARRAY['admin','super_admin']),
('redmine', 'Redmine MCP', 'http', NULL, 'REDMINE_MCP_TOKEN', false, 'not_configured', ARRAY['admin','super_admin'])
ON CONFLICT (code) DO NOTHING;

INSERT INTO ai.training_datasets (name, dataset_type, description, contains_personal_data, governance_approved, status)
VALUES
('Approved knowledge corpus', 'knowledge', 'Approved internal documents used for RAG indexing. This is not a fine-tuning corpus.', false, true, 'approved'),
('Prompt evaluation fixtures', 'prompt_eval', 'Labeled prompt fixtures for structured output checks.', false, true, 'approved')
ON CONFLICT (name) DO NOTHING;
