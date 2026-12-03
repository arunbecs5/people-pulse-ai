from datetime import date

import pytest

from peoplepulse_ai.chunking import chunk_text
from peoplepulse_ai.jd import parse_jd_brief, render_jd, template_jd
from peoplepulse_ai.scoring import compute_match, normalize_weights
from peoplepulse_ai.skills import normalize_skill
from peoplepulse_auth.passwords import hash_password, validate_password, verify_password
from peoplepulse_common.dates import count_leave_days
from peoplepulse_common.errors import AppError
from peoplepulse_common.skill_rules import merge_skill_confirmation


def test_password_round_trip():
    hashed = hash_password("CorrectHorse1")
    assert verify_password("CorrectHorse1", hashed)
    assert not verify_password("wrong-password", hashed)


def test_password_policy():
    with pytest.raises(AppError):
        validate_password("short1")


def test_leave_days_skip_weekends():
    assert count_leave_days(date(2026, 12, 4), date(2026, 12, 6), set()) == 1


def test_resume_parse_maps_catalogue_skills_from_body_text():
    from peoplepulse_ai.resume import parse_resume

    catalogue = [
        {"id": "1", "name": "Python", "skill_type": "technical", "aliases": ["python3"]},
        {"id": "2", "name": "FastAPI", "skill_type": "technical", "aliases": []},
        {"id": "3", "name": "PostgreSQL", "skill_type": "technical", "aliases": ["Postgres"]},
    ]
    resume = b"""Ananya Rao
ananya.rao@example.com
+91 9876543210
Backend engineer with 6 years of experience building Python services on PostgreSQL.

Experience
FastAPI platform work for hiring workflows

Skills
communication, stakeholder management
"""
    parsed = parse_resume("ananya-rao.txt", resume, catalogue)
    names = {item["normalized_name"] for item in parsed["skills"]}
    assert {"Python", "FastAPI", "PostgreSQL"} <= names
    python = next(item for item in parsed["skills"] if item["normalized_name"] == "Python")
    assert python["mapping_status"] == "matched"
    assert python["skill_id"] == "1"


def test_skill_normalization_uses_alias_and_partial_match():
    catalogue = [{"id": "1", "name": "PostgreSQL", "skill_type": "technical", "aliases": ["Postgres"]}]
    assert normalize_skill("Postgres", catalogue)["mapping_status"] == "matched"
    assert normalize_skill("Postgress", catalogue)["mapping_status"] in {"matched", "partial"}
    assert normalize_skill("Underwater basket weaving", catalogue)["mapping_status"] == "unmatched"


def test_validated_skill_is_preserved():
    merged = merge_skill_confirmation(
        {"validation_status": "validated", "manager_proficiency": "advanced", "self_proficiency": "intermediate", "employee_confirmed_years": 4},
        6,
        "expert",
        True,
    )
    assert merged["action"] == "preserve_validated"
    assert merged["manager_proficiency"] == "advanced"


def test_match_score_is_not_a_decision_and_weights_must_sum_to_one():
    result = compute_match(
        required_skills=["Python", "FastAPI"],
        preferred_skills=["Docker"],
        candidate_skills=["Python", "FastAPI", "Docker"],
        experience_years=6,
        experience_min=5,
        experience_max=8,
        job_domains=["finance"],
        candidate_domains=["finance"],
        certification_count=1,
        education_count=1,
        job_text="Build Python services for finance platforms",
        resume_text="Built Python services for finance platforms",
        weights=None,
    )
    assert result["decision"] is None
    assert result["overall"] > 80
    assert result["missing_skills"] == []
    with pytest.raises(ValueError):
        normalize_weights({"required_skills": 0.9, "relevant_experience": 0.9, "jd_alignment": 0.2, "domain_experience": 0.1, "certifications_education": 0.1})


def test_grouped_people_domain_loads_attendance_routes():
    from peoplepulse_common.domains import domain_dir, load_router

    assert (domain_dir("attendance") / "routes.py").exists()
    router = load_router("attendance")
    paths = [getattr(route, "path", "") for route in router.routes]
    assert any("attendance" in path for path in paths)


def test_jd_template_is_labeled_and_contains_the_role():
    sections = template_jd({"title": "Backend Engineer", "department": "Engineering", "required_skills": "Python, SQL"})
    text = render_jd(sections, {"title": "Backend Engineer", "department": "Engineering"})
    assert "Backend Engineer" in text
    assert "human interview" in text.lower()


def test_normalize_jd_payload_coerces_messy_llm_output():
    from peoplepulse_ai.jd import normalize_jd_payload

    brief = {"title": "Backend Engineer", "department": "Engineering", "location": "Hyderabad / Hybrid", "required_skills": "Python, SQL"}
    sections = normalize_jd_payload(
        {
            "title": "# Backend Engineer",
            "about": "We need a strong engineer in Hyderabad.",
            "responsibilities": "1. Build APIs\n2. Review pull requests\n- Mentor juniors",
            "required_qualifications": "Python; SQL",
            "preferred_qualifications": "",
            "success_criteria": None,
        },
        brief,
    )
    assert sections.title == "Backend Engineer"
    assert "Hyderabad" in sections.about
    assert "Build APIs" in sections.responsibilities
    assert "Review pull requests" in sections.responsibilities
    assert "Python" in sections.required_qualifications
    assert sections.success_criteria
    rendered = render_jd(sections, brief)
    assert rendered.startswith("# Backend Engineer")
    assert "## Key responsibilities" in rendered
    assert "## Required qualifications and skills" in rendered


def test_parse_jd_brief_from_conversation_starters():
    backend = parse_jd_brief("Need a Senior Backend Engineer in Bengaluru, hybrid, 6+ years, Python FastAPI PostgreSQL Kafka.")
    assert backend["title"] == "Senior Backend Engineer"
    assert "Bengaluru" in backend["location"]
    assert "Hybrid" in backend["location"]
    assert "Python" in backend["required_skills"]
    assert backend["employment_type"] == "full_time"
    intern = parse_jd_brief("Draft a UI/UX Designer internship in Hyderabad, onsite, Figma and user research.")
    assert intern["title"] == "UI/UX Designer"
    assert intern["employment_type"] == "intern"
    contract = parse_jd_brief("Contract Data Engineer, remote, Spark AWS and SQL, 4-7 years.")
    assert "Data Engineer" in contract["title"]
    assert contract["employment_type"] == "contract"
    assert contract["experience"]


def test_parse_jd_brief_follow_up_overrides_location():
    from peoplepulse_ai.jd import apply_brief_to_markdown, render_jd, template_jd

    conversation = (
        "Need a Senior Backend Engineer in Bengaluru, hybrid, 6+ years, Python FastAPI PostgreSQL Kafka.\n"
        "Change the location to Hyderabad"
    )
    brief = parse_jd_brief(conversation)
    assert brief["title"] == "Senior Backend Engineer"
    assert "Hyderabad" in brief["location"]
    assert "Bengaluru" not in brief["location"]
    assert "Hybrid" in brief["location"]
    first = parse_jd_brief("Need a Senior Backend Engineer in Bengaluru, hybrid, 6+ years, Python FastAPI PostgreSQL Kafka.")
    draft = render_jd(template_jd(first), first)
    updated = apply_brief_to_markdown(draft, brief, first)
    assert "Hyderabad" in updated
    assert "Bengaluru" not in updated


def test_jd_generation_agent_selects_draft_preview_tool():
    from peoplepulse_ai.agents import classify, format_tool_output, select_tools

    assert classify("Help draft a job description from this conversation") == "jd_generation"
    tools = select_tools(
        "jd_generation",
        "Need a Senior Backend Engineer in Bengaluru",
        ["recruitment.draft_jd"],
        ["recruitment.draft_jd", "recruitment.jobs"],
    )
    assert tools == ["recruitment.draft_jd"]
    text = format_tool_output("recruitment.draft_jd", {"content_md": "# Role", "brief": {"title": "Backend Engineer"}, "published": False})
    assert "Backend Engineer" in text
    assert "unpublished" in text.lower()


def test_chunking_overlaps_and_handles_empty_text():
    assert chunk_text("") == []
    chunks = chunk_text("word " * 300, size=80, overlap=10)
    assert len(chunks) > 1
    assert chunks[1][:10] == chunks[0][-10:]


def test_extractive_summary_does_not_invent_missing_text():
    from peoplepulse_ai.summarize import extractive_summary, labeled_mock_summary

    empty = extractive_summary("")
    assert empty["found"] is False
    assert "no extractable text" in empty["short"].lower()
    labeled = labeled_mock_summary("Python engineers must follow the FastAPI leave policy by 2026-12-01.")
    assert labeled["source"] == "mock"
    assert "LABELED TEMPLATE" in labeled["short"]
    assert "2026-12-01" in labeled["dates"]


def test_skill_gap_bands_use_manager_proficiency():
    from peoplepulse_ai.gaps import compare_requirement, gap_band

    assert gap_band("advanced", "advanced") == "None"
    assert gap_band("advanced", "intermediate") == "Medium"
    assert gap_band("advanced", "beginner") == "High"
    row = compare_requirement("Python", "advanced", [{"name": "Python", "self_proficiency": "beginner", "manager_proficiency": "intermediate"}])
    assert row["employee_level"] == "intermediate"
    assert row["gap"] == "Medium"


def test_leave_and_regularization_plans_require_confirmation():
    from datetime import date

    from peoplepulse_ai.plans import leave_plan, parse_iso_dates, regularization_plan, wants_leave_write

    assert wants_leave_write("Apply leave tomorrow")
    assert parse_iso_dates("apply leave tomorrow", date(2026, 12, 3)) == (date(2026, 12, 4), date(2026, 12, 4))
    types = [{"id": "11111111-1111-1111-1111-111111111111", "code": "annual", "name": "Annual leave"}]
    plan = leave_plan("Apply leave tomorrow", types, date(2026, 12, 3))
    assert plan is not None
    assert plan.method == "POST"
    assert plan.path == "/api/v1/leave/requests"
    assert plan.permission == "leave.request"
    correction = regularization_plan("I forgot to check in yesterday", date(2026, 12, 3))
    assert correction is not None
    assert correction.path == "/api/v1/attendance/regularizations"


def test_interview_schedule_plan_requires_confirmation():
    from datetime import date

    from peoplepulse_ai.agents import classify
    from peoplepulse_ai.plans import interview_plan, wants_interview_schedule

    assert classify("Schedule an interview tomorrow at 10:00 for Maya") == "interview"
    assert wants_interview_schedule("Schedule an interview tomorrow at 10:00 for Maya Krishnan")
    applications = [{"id": "22222222-2222-2222-2222-222222222222", "full_name": "Maya Krishnan", "title": "Backend Engineer"}]
    people = [{"id": "33333333-3333-3333-3333-333333333333", "first_name": "Priya", "last_name": "Sharma"}]
    plan = interview_plan("Schedule an interview tomorrow at 10:00 for Maya Krishnan. Technical round with Priya Sharma.", applications, people, date(2026, 12, 3))
    assert plan is not None
    assert plan.path == "/api/v1/interviews"
    assert plan.permission == "interview.schedule"
    assert plan.body["round_name"] == "Technical"
    assert plan.body["interviewer_ids"] == ["33333333-3333-3333-3333-333333333333"]


def test_qdrant_reports_unconfigured_without_pretending():
    from types import SimpleNamespace

    from peoplepulse_ai.qdrant import configured, status
    import asyncio

    settings = SimpleNamespace(qdrant_url="", qdrant_collection="peoplepulse_knowledge", qdrant_api_key="", qdrant_timeout=1)
    assert configured(settings) is False
    report = asyncio.run(status(settings))
    assert report["configured"] is False
    assert "QDRANT_URL" in report["note"]


def test_skip_llm_narration_when_a_tool_already_called_the_model():
    from peoplepulse_ai.agents import skip_llm_narration

    assert skip_llm_narration("jd_generation", ["recruitment.draft_jd"]) is True
    assert skip_llm_narration("knowledge", ["knowledge.search"]) is True
    assert skip_llm_narration("recruitment", ["recruitment.pipeline", "recruitment.jobs"]) is False
    assert skip_llm_narration("leave", ["leave.balances"]) is False


def test_list_out_jobs_routes_to_recruitment_jobs_tool():
    from peoplepulse_ai.agents import classify, compose_reply_text, format_tool_output, select_tools, skip_llm_narration, wants_job_list

    assert wants_job_list("list out jobs") is True
    assert classify("list out jobs") == "recruitment"
    assert classify("Show jobs") == "recruitment"
    assert classify("Help draft a job description from this conversation") == "jd_generation"
    tools = select_tools(
        "recruitment",
        "list out jobs",
        ["recruitment.pipeline", "recruitment.jobs", "recruitment.match"],
        ["recruitment.pipeline", "recruitment.jobs", "recruitment.match"],
    )
    assert tools == ["recruitment.jobs"]
    assert skip_llm_narration("recruitment", tools) is True
    listing = format_tool_output(
        "recruitment.jobs",
        {
            "items": [
                {"title": "Backend Engineer", "code": "JR-101", "location_text": "Bengaluru", "status": "draft", "openings": 2},
                {"title": "UI Designer", "code": "JR-102", "location_text": "Hyderabad", "publication_status": "published", "openings": 1},
            ]
        },
    )
    assert "Backend Engineer" in listing
    assert "JR-101" in listing
    assert "Bengaluru" in listing
    reply = compose_reply_text({"code": "recruitment", "name": "Recruitment Agent"}, "list out jobs", [listing])
    assert "requisitions" in reply.lower()
    assert "Backend Engineer" in reply
    assert "## Details" in reply


def test_unmatched_prompts_do_not_dump_directory_and_leave_types():
    from peoplepulse_ai.agents import classify, compose_reply_text, select_tools

    assert classify("What is the WFH stipend?") == "knowledge"
    assert classify("hello") == "knowledge"
    hr_allow = ["employees.lookup", "knowledge.search", "leave.policy"]
    tools = select_tools("hr", "What is the WFH stipend?", hr_allow, hr_allow)
    assert "employees.lookup" not in tools
    assert "leave.policy" not in tools
    assert tools == ["knowledge.search"]
    unknown = select_tools("hr", "zzzz unknown prompt", hr_allow, hr_allow)
    assert unknown == ["knowledge.search"]
    directory = select_tools("hr", "show employees", hr_allow, hr_allow)
    assert directory == ["employees.lookup"]
    reply = compose_reply_text(
        {"code": "knowledge", "name": "Knowledge Agent"},
        "What is the WFH stipend?",
        ["No accessible document contained a match for that question."],
    )
    assert "Alex Morgan" not in reply
    assert "Annual leave" not in reply
    assert "could not find" in reply.lower() or "no matching" in reply.lower()
    assert "people in your scope" not in reply.lower()


def test_agent_classifier_routes_workspace_prompts():
    from peoplepulse_ai.agents import classify, compose_reply_text, format_tool_output, resolve_agent_code, select_tools

    assert classify("Summarize the recruitment pipeline") == "recruitment"
    assert classify("Find available Python developers") == "resource"
    assert classify("What does the leave policy say?") == "leave"
    assert classify("Show pending approvals for my team") == "manager"
    assert resolve_agent_code("Summarize the recruitment pipeline", "auto") == ("recruitment", True)
    assert resolve_agent_code("Find available Python developers", "leave") == ("leave", False)
    tools = select_tools("recruitment", "Summarize the recruitment pipeline", ["recruitment.pipeline", "recruitment.jobs"], ["recruitment.pipeline", "recruitment.jobs", "audit.recent"])
    assert tools[0] == "recruitment.pipeline"
    text = format_tool_output("recruitment.pipeline", [{"stage": "technical", "total": 3}, {"stage": "offer", "total": 1}])
    assert "technical" in text and "{" not in text
    reply = compose_reply_text({"code": "recruitment", "name": "Recruitment Agent"}, "Summarize the recruitment pipeline", [text])
    assert "## Answer" in reply
    assert "## Details" in reply
    assert "## Note" in reply
    assert "hiring decisions" in reply.lower()
    assert "technical" in reply


def test_v13_keeps_baseline_migrations_and_adds_training_tables():
    from pathlib import Path

    v13 = Path("database/migrations/V13__document_intelligence_training_mcp.sql").read_text(encoding="utf-8")
    assert "knowledge.document_summaries" in v13
    assert "ai.training_jobs" in v13
    assert "ai.mcp_servers" in v13
    assert "fine_tune" in v13


def test_migration_history_is_ordered_and_separates_recruitment():
    from pathlib import Path

    files = list(Path("database/migrations").glob("V*.sql"))
    versions = sorted(int(path.name.split("__", 1)[0][1:]) for path in files)
    assert versions == list(range(1, 19))
    v15 = Path("database/migrations/V15__offer_employee_conversion.sql").read_text(encoding="utf-8")
    assert "recruitment.offer_employee_links" in v15
    v16 = Path("database/migrations/V16__recruiter_interview_feedback.sql").read_text(encoding="utf-8")
    assert "interview.feedback" in v16
    v17 = Path("database/migrations/V17__interview_agent_schedule.sql").read_text(encoding="utf-8")
    assert "interviews.panel" in v17
    v18 = Path("database/migrations/V18__jd_generation_draft_tool.sql").read_text(encoding="utf-8")
    assert "recruitment.draft_jd" in v18
    assert "jd_generation" in v18
    recruitment = Path("database/migrations/V6__recruitment.sql").read_text(encoding="utf-8")
    assert "CREATE SCHEMA IF NOT EXISTS recruitment" in recruitment
    assert "CREATE TABLE public.employees" in Path("database/migrations/V2__organization_and_employees.sql").read_text(encoding="utf-8")
