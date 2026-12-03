CREATE EXTENSION IF NOT EXISTS vector;
CREATE SCHEMA IF NOT EXISTS knowledge;

CREATE TABLE knowledge.documents (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    title text NOT NULL,
    category text,
    owner_id uuid,
    status text NOT NULL DEFAULT 'pending_approval' CHECK (status IN ('draft', 'pending_approval', 'approved', 'archived')),
    access_scope text NOT NULL DEFAULT 'organization' CHECK (access_scope IN ('organization', 'department', 'restricted')),
    department_id uuid REFERENCES public.departments(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE knowledge.document_versions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id uuid NOT NULL REFERENCES knowledge.documents(id) ON DELETE CASCADE,
    version_no integer NOT NULL,
    storage_key text,
    file_name text,
    content_type text,
    size_bytes bigint NOT NULL DEFAULT 0,
    scan_status text NOT NULL DEFAULT 'skipped',
    extracted_text text,
    created_by uuid,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (document_id, version_no)
);

CREATE TABLE knowledge.processing_jobs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    document_version_id uuid NOT NULL REFERENCES knowledge.document_versions(id) ON DELETE CASCADE,
    status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'processing', 'indexed', 'indexed_fts', 'failed')),
    error text,
    embedding_model text,
    created_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz
);

CREATE TABLE knowledge.chunks (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    document_version_id uuid NOT NULL REFERENCES knowledge.document_versions(id) ON DELETE CASCADE,
    chunk_index integer NOT NULL,
    content text NOT NULL,
    token_estimate integer NOT NULL DEFAULT 0,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    content_tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', content)) STORED,
    UNIQUE (document_version_id, chunk_index)
);

CREATE INDEX knowledge_chunks_tsv_idx ON knowledge.chunks USING gin (content_tsv);

CREATE TABLE knowledge.embeddings (
    chunk_id uuid PRIMARY KEY REFERENCES knowledge.chunks(id) ON DELETE CASCADE,
    embedding vector(768) NOT NULL,
    model_name text NOT NULL
);

CREATE INDEX knowledge_embeddings_idx ON knowledge.embeddings USING hnsw (embedding vector_cosine_ops);

CREATE TABLE knowledge.access_policies (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id uuid NOT NULL REFERENCES knowledge.documents(id) ON DELETE CASCADE,
    principal_type text NOT NULL CHECK (principal_type IN ('role', 'user', 'department')),
    principal_id text NOT NULL,
    can_read boolean NOT NULL DEFAULT true
);

CREATE TABLE knowledge.outbox_events (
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
