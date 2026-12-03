# Talent acquisition workflow

```
Requisition/JD draft → HR approval → Publish → Candidate + resume parse → Recruiter confirm extraction
  → Match score (advisory) → Schedule interview → Panel feedback → Human selection
  → Offer draft → Offer approval → Release → Accept/decline → Onboarding tasks
```

APIs live in recruitment-service, interview-service, and onboarding-service. The UI exposes job detail tabs, candidate review, stage changes, schedule/feedback/decision, offer create/approve/release/response, and `POST /api/v1/offers/{id}/convert-to-employee` after acceptance. Duplicate emails are rejected and the mapping is stored in `recruitment.offer_employee_links`.

AI may draft a JD or explain a match score. It cannot publish a job, reject a candidate, or release an offer.
