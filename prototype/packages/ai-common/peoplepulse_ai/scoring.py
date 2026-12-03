import re
from difflib import SequenceMatcher

DEFAULT_WEIGHTS = {
    "required_skills": 0.35,
    "relevant_experience": 0.25,
    "jd_alignment": 0.20,
    "domain_experience": 0.10,
    "certifications_education": 0.10,
}
MODEL_VERSION = "rules-v1"
_STOP = {"and", "the", "with", "for", "that", "this", "from", "your", "our", "will", "into", "using", "have", "has"}


def normalize_weights(weights: dict | None) -> dict[str, float]:
    if not weights:
        return dict(DEFAULT_WEIGHTS)
    cleaned = {key: float(weights.get(key, DEFAULT_WEIGHTS[key])) for key in DEFAULT_WEIGHTS}
    if any(value < 0 for value in cleaned.values()):
        raise ValueError("Match weights cannot be negative")
    total = sum(cleaned.values())
    if abs(total - 1) > 0.02:
        raise ValueError("Match weights must sum to 1")
    return cleaned


def _tokens(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-zA-Z][a-zA-Z0-9+.#-]{2,}", (text or "").lower()) if token not in _STOP}


def compute_match(
    *,
    required_skills: list[str],
    preferred_skills: list[str],
    candidate_skills: list[str],
    experience_years: float | None,
    experience_min: float | None,
    experience_max: float | None,
    job_domains: list[str],
    candidate_domains: list[str],
    certification_count: int,
    education_count: int,
    job_text: str,
    resume_text: str,
    weights: dict | None,
) -> dict:
    applied = normalize_weights(weights)
    matched, partial, missing = [], [], []
    for skill in required_skills:
        best = 0.0
        for candidate in candidate_skills:
            if skill.lower() == candidate.lower():
                best = 1.0
                break
            best = max(best, SequenceMatcher(None, skill.lower(), candidate.lower()).ratio())
        if best >= 0.96:
            matched.append(skill)
        elif best >= 0.86:
            partial.append(skill)
        else:
            missing.append(skill)
    required_total = len(required_skills) or 1
    skill_score = (len(matched) + 0.5 * len(partial)) / required_total if required_skills else 1.0
    skill_score = min(1.0, skill_score)
    preferred_hits = [skill for skill in preferred_skills if any(skill.lower() == item.lower() for item in candidate_skills)]
    if experience_min:
        years = experience_years or 0
        experience_score = max(0.0, min(1.0, years / float(experience_min)))
    elif experience_years:
        experience_score = 1.0
    else:
        experience_score = 0.4
    if experience_max and experience_years and experience_years > float(experience_max) + 3:
        experience_score = min(experience_score, 0.85)
    job_tokens = _tokens(job_text)
    resume_tokens = _tokens(resume_text)
    alignment = (len(job_tokens & resume_tokens) / len(job_tokens)) if job_tokens else 0.5
    alignment = min(1.0, alignment)
    domain_job = {item.lower() for item in job_domains if item}
    domain_candidate = {item.lower() for item in candidate_domains if item}
    domain_score = (len(domain_job & domain_candidate) / len(domain_job)) if domain_job else 0.5
    credential_score = 1.0 if certification_count or education_count else 0.2
    parts = {
        "required_skills": round(skill_score * 100, 2),
        "relevant_experience": round(experience_score * 100, 2),
        "jd_alignment": round(alignment * 100, 2),
        "domain_experience": round(domain_score * 100, 2),
        "certifications_education": round(credential_score * 100, 2),
    }
    overall = round(sum(parts[key] * applied[key] for key in applied), 2)
    evidence = [f"Matched required skills: {', '.join(matched) or 'none'}"]
    if partial:
        evidence.append(f"Partially matched skills: {', '.join(partial)}")
    if missing:
        evidence.append(f"Missing required skills: {', '.join(missing)}")
    if preferred_hits:
        evidence.append(f"Preferred skills present: {', '.join(preferred_hits)}")
    evidence.append(f"Relevant experience used in the score: {experience_years if experience_years is not None else 'not provided'}")
    explanation = (
        "This score compares confirmed candidate evidence with the job. "
        "It is an aid for recruiters and hiring managers, not a hiring decision."
    )
    return {
        "overall": overall,
        "criterion_scores": parts,
        "weights": applied,
        "matched_skills": matched,
        "partial_skills": partial,
        "missing_skills": missing,
        "preferred_skills": preferred_hits,
        "evidence": evidence,
        "explanation": explanation,
        "model_version": MODEL_VERSION,
        "decision": None,
    }
