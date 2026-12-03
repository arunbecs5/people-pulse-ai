CREATE TABLE public.shifts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL UNIQUE,
    start_time time NOT NULL,
    end_time time NOT NULL,
    grace_minutes integer NOT NULL DEFAULT 10,
    is_default boolean NOT NULL DEFAULT false
);

CREATE TABLE public.shift_assignments (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id uuid NOT NULL REFERENCES public.employees(id) ON DELETE CASCADE,
    shift_id uuid NOT NULL REFERENCES public.shifts(id),
    effective_from date NOT NULL,
    effective_to date
);

CREATE INDEX shift_assignments_employee_idx ON public.shift_assignments (employee_id, effective_from);

CREATE TABLE public.attendance_records (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id uuid NOT NULL REFERENCES public.employees(id) ON DELETE CASCADE,
    work_date date NOT NULL,
    shift_id uuid REFERENCES public.shifts(id),
    check_in timestamptz,
    check_out timestamptz,
    source text NOT NULL DEFAULT 'manual' CHECK (source IN ('manual', 'biometric', 'system')),
    status text NOT NULL DEFAULT 'present' CHECK (status IN ('present', 'late', 'absent', 'half_day', 'leave', 'holiday', 'missing_punch')),
    worked_minutes integer,
    UNIQUE (employee_id, work_date)
);

CREATE INDEX attendance_records_date_idx ON public.attendance_records (work_date);

CREATE TABLE public.attendance_punches (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id uuid NOT NULL REFERENCES public.employees(id) ON DELETE CASCADE,
    punched_at timestamptz NOT NULL,
    direction text NOT NULL CHECK (direction IN ('in', 'out')),
    source text NOT NULL CHECK (source IN ('manual', 'biometric', 'system')),
    external_id text,
    raw jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX attendance_punches_external_uq ON public.attendance_punches (source, external_id) WHERE external_id IS NOT NULL;

CREATE TABLE public.attendance_regularizations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id uuid NOT NULL REFERENCES public.employees(id) ON DELETE CASCADE,
    work_date date NOT NULL,
    requested_check_in timestamptz,
    requested_check_out timestamptz,
    reason text NOT NULL,
    status text NOT NULL DEFAULT 'pending_manager' CHECK (status IN ('pending_manager', 'pending_hr', 'approved', 'rejected', 'cancelled')),
    approval_request_id uuid,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE public.leave_types (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code text NOT NULL UNIQUE,
    name text NOT NULL,
    paid boolean NOT NULL DEFAULT true,
    requires_attachment boolean NOT NULL DEFAULT false,
    annual_allowance numeric(6,1) NOT NULL DEFAULT 0
);

CREATE TABLE public.leave_policies (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    leave_type_id uuid NOT NULL REFERENCES public.leave_types(id),
    name text NOT NULL,
    rules jsonb NOT NULL DEFAULT '{}'::jsonb,
    active boolean NOT NULL DEFAULT true
);

CREATE TABLE public.leave_balances (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id uuid NOT NULL REFERENCES public.employees(id) ON DELETE CASCADE,
    leave_type_id uuid NOT NULL REFERENCES public.leave_types(id),
    year integer NOT NULL,
    allocated numeric(6,1) NOT NULL DEFAULT 0,
    used numeric(6,1) NOT NULL DEFAULT 0,
    pending numeric(6,1) NOT NULL DEFAULT 0,
    UNIQUE (employee_id, leave_type_id, year)
);

CREATE TABLE public.holidays (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    location_id uuid REFERENCES public.locations(id),
    holiday_date date NOT NULL,
    name text NOT NULL,
    UNIQUE (location_id, holiday_date)
);

CREATE TABLE public.leave_requests (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id uuid NOT NULL REFERENCES public.employees(id) ON DELETE CASCADE,
    leave_type_id uuid NOT NULL REFERENCES public.leave_types(id),
    start_date date NOT NULL,
    end_date date NOT NULL,
    days numeric(6,1) NOT NULL,
    reason text,
    status text NOT NULL DEFAULT 'pending_manager' CHECK (status IN ('pending_manager', 'pending_hr', 'approved', 'rejected', 'cancelled')),
    approval_request_id uuid,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CHECK (end_date >= start_date)
);

CREATE INDEX leave_requests_employee_idx ON public.leave_requests (employee_id, start_date);
CREATE INDEX leave_requests_status_idx ON public.leave_requests (status);
