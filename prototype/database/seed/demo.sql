-- Optional fictional org rows. Prefer `python database/seed/seed_demo.py` for users, passwords, and module data.
-- This file does not create login accounts because passwords must be bcrypt hashes.

INSERT INTO public.locations (name, timezone)
VALUES ('Coimbatore', 'Asia/Kolkata')
ON CONFLICT (name) DO NOTHING;

INSERT INTO public.departments (name, code)
VALUES ('Engineering', 'ENG'), ('Delivery', 'DEL'), ('People & HR', 'HR'), ('QA', 'QA')
ON CONFLICT (code) DO NOTHING;
