CREATE SCHEMA IF NOT EXISTS delivery;

CREATE TABLE delivery.clients (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL UNIQUE,
    industry text,
    status text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'inactive', 'prospect')),
    owner_employee_id uuid REFERENCES public.employees(id),
    notes text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE delivery.client_contacts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    client_id uuid NOT NULL REFERENCES delivery.clients(id) ON DELETE CASCADE,
    name text NOT NULL,
    email text,
    phone text,
    title text,
    is_primary boolean NOT NULL DEFAULT false
);

CREATE TABLE delivery.contracts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    client_id uuid NOT NULL REFERENCES delivery.clients(id) ON DELETE CASCADE,
    name text NOT NULL,
    start_date date,
    end_date date,
    value_amount numeric(14,2),
    currency text NOT NULL DEFAULT 'INR',
    status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'active', 'expired', 'terminated')),
    commercial jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE delivery.projects (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    client_id uuid NOT NULL REFERENCES delivery.clients(id),
    contract_id uuid REFERENCES delivery.contracts(id),
    name text NOT NULL,
    status text NOT NULL DEFAULT 'planned' CHECK (status IN ('planned', 'active', 'on_hold', 'completed', 'cancelled')),
    start_date date,
    end_date date,
    manager_id uuid REFERENCES public.employees(id),
    budget numeric(14,2),
    currency text NOT NULL DEFAULT 'INR',
    description text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX projects_status_idx ON delivery.projects (status);

CREATE TABLE delivery.project_roles (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id uuid NOT NULL REFERENCES delivery.projects(id) ON DELETE CASCADE,
    title text NOT NULL,
    headcount integer NOT NULL DEFAULT 1 CHECK (headcount > 0),
    billable boolean NOT NULL DEFAULT true,
    description text
);

CREATE TABLE delivery.project_skill_requirements (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id uuid NOT NULL REFERENCES delivery.projects(id) ON DELETE CASCADE,
    role_id uuid REFERENCES delivery.project_roles(id) ON DELETE CASCADE,
    skill_id uuid REFERENCES public.skills(id),
    skill_name text NOT NULL,
    min_proficiency text,
    required boolean NOT NULL DEFAULT true
);

CREATE TABLE delivery.project_documents (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id uuid NOT NULL REFERENCES delivery.projects(id) ON DELETE CASCADE,
    file_name text NOT NULL,
    storage_key text NOT NULL,
    content_type text,
    size_bytes bigint NOT NULL DEFAULT 0,
    scan_status text NOT NULL DEFAULT 'skipped',
    uploaded_by uuid,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE delivery.resource_allocations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id uuid NOT NULL REFERENCES public.employees(id),
    project_id uuid NOT NULL REFERENCES delivery.projects(id),
    role_id uuid REFERENCES delivery.project_roles(id),
    allocation_pct numeric(5,2) NOT NULL CHECK (allocation_pct > 0 AND allocation_pct <= 100),
    start_date date NOT NULL,
    end_date date NOT NULL,
    billable boolean NOT NULL DEFAULT true,
    status text NOT NULL DEFAULT 'proposed' CHECK (status IN ('proposed', 'approved', 'active', 'ended', 'rejected')),
    notes text,
    approved_by uuid,
    created_by uuid,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (end_date >= start_date)
);

CREATE INDEX allocations_employee_idx ON delivery.resource_allocations (employee_id, start_date, end_date);
CREATE INDEX allocations_project_idx ON delivery.resource_allocations (project_id, status);

CREATE TABLE delivery.resource_availability (
    employee_id uuid PRIMARY KEY REFERENCES public.employees(id) ON DELETE CASCADE,
    available_from date,
    available_pct numeric(5,2) NOT NULL DEFAULT 100,
    notes text,
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE delivery.backup_resource_mappings (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id uuid NOT NULL REFERENCES public.employees(id),
    backup_employee_id uuid NOT NULL REFERENCES public.employees(id),
    project_id uuid REFERENCES delivery.projects(id),
    notes text,
    CHECK (employee_id <> backup_employee_id)
);

CREATE TABLE delivery.utilization_records (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id uuid NOT NULL REFERENCES public.employees(id) ON DELETE CASCADE,
    period_start date NOT NULL,
    period_end date NOT NULL,
    billable_pct numeric(5,2) NOT NULL,
    allocated_pct numeric(5,2) NOT NULL,
    computed_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (employee_id, period_start, period_end)
);

CREATE TABLE delivery.capacity_snapshots (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    department_id uuid REFERENCES public.departments(id),
    snapshot_date date NOT NULL,
    total_capacity numeric(8,2) NOT NULL,
    allocated numeric(8,2) NOT NULL,
    bench numeric(8,2) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE delivery.outbox_events (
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

CREATE INDEX delivery_outbox_unpublished_idx ON delivery.outbox_events (created_at) WHERE published_at IS NULL;
