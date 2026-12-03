def merge_skill_confirmation(existing: dict | None, confirmed_years, proficiency: str | None, requires_validation: bool) -> dict:
    """Return how an employee confirmation may change an authoritative skill row.

    Validated proficiency is preserved. AI-detected years never become manager proficiency.
    """
    status = "pending_validation" if requires_validation else "confirmed"
    if existing and existing.get("validation_status") == "validated":
        return {
            "action": "preserve_validated",
            "validation_status": "validated",
            "manager_proficiency": existing.get("manager_proficiency"),
            "self_proficiency": existing.get("self_proficiency") or proficiency,
            "employee_confirmed_years": confirmed_years if confirmed_years is not None else existing.get("employee_confirmed_years"),
        }
    return {
        "action": "upsert",
        "validation_status": status,
        "manager_proficiency": None if not existing else existing.get("manager_proficiency"),
        "self_proficiency": proficiency or (existing or {}).get("self_proficiency"),
        "employee_confirmed_years": confirmed_years,
    }
