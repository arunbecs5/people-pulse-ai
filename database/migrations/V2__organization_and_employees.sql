CREATE TABLE public.locations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL UNIQUE,
    timezone text NOT NULL DEFAULT 'Asia/Kolkata',
    address text,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.departments (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL UNIQUE,
    code text NOT NULL UNIQUE,
    parent_id uuid REFERENCES public.departments(id),
    head_employee_id uuid,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.designations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL UNIQUE,
    level integer NOT NULL DEFAULT 1
);

CREATE TABLE public.teams (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL,
    department_id uuid NOT NULL REFERENCES public.departments(id),
    manager_employee_id uuid,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (department_id, name)
);

CREATE SEQUENCE public.employee_code_seq START 1001;

CREATE TABLE public.employees (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_code text NOT NULL UNIQUE,
    user_id uuid UNIQUE,
    first_name text NOT NULL,
    last_name text NOT NULL,
    preferred_name text,
    work_email text NOT NULL,
    personal_email text,
    phone text,
    date_of_birth date,
    gender text,
    address text,
    emergency_contact_name text,
    emergency_contact_phone text,
    bio text,
    department_id uuid REFERENCES public.departments(id),
    designation_id uuid REFERENCES public.designations(id),
    team_id uuid REFERENCES public.teams(id),
    manager_id uuid REFERENCES public.employees(id),
    location_id uuid REFERENCES public.locations(id),
    employment_type text NOT NULL DEFAULT 'full_time' CHECK (employment_type IN ('full_time', 'contract', 'part_time', 'intern')),
    status text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'on_leave', 'probation', 'onboarding', 'offboarded')),
    joining_date date,
    exit_date date,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX employees_work_email_uq ON public.employees (lower(work_email));
CREATE INDEX employees_manager_idx ON public.employees (manager_id);
CREATE INDEX employees_department_idx ON public.employees (department_id);
CREATE INDEX employees_status_idx ON public.employees (status);

ALTER TABLE public.departments
    ADD CONSTRAINT departments_head_fk FOREIGN KEY (head_employee_id) REFERENCES public.employees(id);
ALTER TABLE public.teams
    ADD CONSTRAINT teams_manager_fk FOREIGN KEY (manager_employee_id) REFERENCES public.employees(id);
ALTER TABLE public.employees
    ADD CONSTRAINT employees_user_fk FOREIGN KEY (user_id) REFERENCES identity.users(id);
ALTER TABLE identity.users
    ADD CONSTRAINT users_employee_fk FOREIGN KEY (employee_id) REFERENCES public.employees(id);

CREATE TABLE public.employee_documents (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id uuid NOT NULL REFERENCES public.employees(id) ON DELETE CASCADE,
    doc_type text NOT NULL,
    file_name text NOT NULL,
    storage_key text NOT NULL,
    content_type text,
    size_bytes bigint NOT NULL DEFAULT 0,
    sha256 text,
    scan_status text NOT NULL DEFAULT 'skipped' CHECK (scan_status IN ('skipped', 'clean', 'infected')),
    uploaded_by uuid,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX employee_documents_employee_idx ON public.employee_documents (employee_id);

CREATE TABLE public.employee_work_history (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id uuid NOT NULL REFERENCES public.employees(id) ON DELETE CASCADE,
    title text NOT NULL,
    organization text NOT NULL,
    start_date date,
    end_date date,
    description text,
    source text NOT NULL DEFAULT 'self' CHECK (source IN ('self', 'hr', 'resume_ai')),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.employee_education (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id uuid NOT NULL REFERENCES public.employees(id) ON DELETE CASCADE,
    institution text NOT NULL,
    qualification text NOT NULL,
    year_completed integer,
    source text NOT NULL DEFAULT 'self',
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.employee_certifications (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id uuid NOT NULL REFERENCES public.employees(id) ON DELETE CASCADE,
    name text NOT NULL,
    issuer text,
    issued_on date,
    expires_on date,
    source text NOT NULL DEFAULT 'self',
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.employee_projects (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id uuid NOT NULL REFERENCES public.employees(id) ON DELETE CASCADE,
    name text NOT NULL,
    role_title text,
    description text,
    start_date date,
    end_date date,
    source text NOT NULL DEFAULT 'self',
    created_at timestamptz NOT NULL DEFAULT now()
);
