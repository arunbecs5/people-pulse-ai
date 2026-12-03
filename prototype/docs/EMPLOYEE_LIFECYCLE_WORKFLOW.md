# Employee lifecycle workflow

```
Offer accepted → onboarding tasks → employee record (employee-service)
  → profile / resume parse / skill confirm
  → attendance punches and regularization
  → leave request → manager → HR exception
  → skills validation → allocation
```

Self-service writes go through `/api/v1/employees/me`, attendance, and leave services. Sensitive employment fields still require HR. Regularization and leave never skip the approval engine.
