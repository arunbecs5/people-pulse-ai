# Resume intelligence

Shared engine in `packages/ai-common` and async jobs in employee/recruitment services.

1. Validate and store the original file.
2. Extract text (OCR adapter is skipped with an honest status when the binary is missing).
3. Extract skills/experience as unconfirmed suggestions.
4. Normalize against the skills catalogue.
5. Recruiter or employee confirms, rejects, or edits.
6. Manager-validated proficiency is never overwritten.

Candidate and employee resumes share `resume.*` tables keyed by `owner_type`.
