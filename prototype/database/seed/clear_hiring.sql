-- Clears requisitions, JDs, candidates, interviews, and offers.
-- Keeps interview workflow templates and HRMS people records.

UPDATE recruitment.job_descriptions SET current_version_id = NULL;
UPDATE recruitment.offers SET current_version_id = NULL;

DELETE FROM recruitment.offer_employee_links;
DELETE FROM recruitment.onboarding_tasks;
DELETE FROM recruitment.offer_versions;
DELETE FROM recruitment.offers;
DELETE FROM recruitment.interview_feedback;
DELETE FROM recruitment.interview_scorecards;
DELETE FROM recruitment.interview_panel;
DELETE FROM recruitment.interviews;
DELETE FROM recruitment.candidate_job_match_scores;
DELETE FROM recruitment.candidate_applications;
DELETE FROM recruitment.candidate_skills;
DELETE FROM recruitment.candidate_experience;
DELETE FROM recruitment.candidate_education;
DELETE FROM recruitment.candidate_certifications;
DELETE FROM recruitment.candidate_documents;
DELETE FROM recruitment.candidate_notes;
DELETE FROM recruitment.candidate_timeline;
DELETE FROM resume.resume_documents WHERE owner_type = 'candidate';
DELETE FROM recruitment.candidates;
DELETE FROM recruitment.job_skills;
DELETE FROM recruitment.job_description_versions;
DELETE FROM recruitment.job_descriptions;
DELETE FROM recruitment.job_requisitions;

DELETE FROM public.notifications WHERE category = 'interview';
DELETE FROM public.approval_requests WHERE module IN ('recruitment', 'offer') OR entity_type IN ('job_requisition', 'job_description', 'offer', 'candidate');

SELECT setval('recruitment.job_code_seq', 100, false);
