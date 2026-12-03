CREATE TABLE recruitment.offer_employee_links (
    offer_id uuid PRIMARY KEY REFERENCES recruitment.offers(id) ON DELETE CASCADE,
    candidate_id uuid NOT NULL REFERENCES recruitment.candidates(id),
    employee_id uuid NOT NULL REFERENCES public.employees(id),
    user_id uuid REFERENCES identity.users(id),
    created_by uuid,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX offer_employee_links_employee_uq ON recruitment.offer_employee_links (employee_id);
CREATE INDEX offer_employee_links_candidate_idx ON recruitment.offer_employee_links (candidate_id);
