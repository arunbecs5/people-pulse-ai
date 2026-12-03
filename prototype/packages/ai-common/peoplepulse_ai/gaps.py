LEVELS = {"beginner": 1, "intermediate": 2, "advanced": 3, "expert": 4}


def proficiency_rank(level: str | None) -> int:
    if not level:
        return 0
    return LEVELS.get(str(level).strip().lower(), 0)


def gap_band(required: str | None, actual: str | None) -> str:
    delta = proficiency_rank(required) - proficiency_rank(actual)
    if delta <= 0:
        return "None"
    if delta == 1:
        return "Medium"
    return "High"


def effective_proficiency(row: dict) -> str | None:
    return row.get("manager_proficiency") or row.get("self_proficiency")


def compare_requirement(required_name: str, required_level: str | None, employee_skills: list[dict]) -> dict:
    match = None
    for skill in employee_skills:
        if str(skill.get("name") or "").lower() == required_name.lower():
            match = skill
            break
    actual = effective_proficiency(match) if match else None
    band = gap_band(required_level, actual) if match else "High"
    return {
        "skill": required_name,
        "required_level": required_level or "unspecified",
        "employee_level": actual or "missing",
        "gap": band if match else "High",
        "validation_status": (match or {}).get("validation_status") or "missing",
        "matched": match is not None,
    }


def learning_titles(rows: list[dict]) -> list[str]:
    return [f"Build {row['skill']} toward {row['required_level']}" for row in rows if row["gap"] != "None"]
