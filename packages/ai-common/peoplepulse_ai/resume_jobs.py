import logging
from pathlib import Path

from peoplepulse_ai.resume import parse_resume
from peoplepulse_ai.skills import build_catalogue
from peoplepulse_common.files import read_storage, resolve_storage_path
from peoplepulse_common.serializers import dump
from peoplepulse_messaging.outbox import notify

log = logging.getLogger(__name__)


async def _catalogue(conn) -> list[dict]:
    rows = await conn.fetch(
        """
        SELECT s.id, s.name, s.skill_type, a.alias
        FROM public.skills s
        LEFT JOIN public.skill_aliases a ON a.skill_id = s.id
        WHERE s.is_active
        """
    )
    return build_catalogue([dict(row) for row in rows])


def _looks_like_filename(value: str | None) -> bool:
    text = (value or "").strip().lower()
    return not text or text.endswith((".pdf", ".docx", ".doc", ".txt", ".png", ".jpg", ".jpeg"))


async def apply_candidate_parse(conn, candidate_id, profile: dict) -> None:
    current = await conn.fetchrow("SELECT * FROM recruitment.candidates WHERE id = $1", candidate_id)
    if current is None:
        return
    name = profile.get("full_name")
    email = profile.get("email")
    phone = profile.get("phone")
    years = profile.get("total_experience_years")
    summary = profile.get("summary")
    await conn.execute(
        """
        UPDATE recruitment.candidates
        SET full_name = CASE WHEN $2::text IS NOT NULL AND ($6 OR full_name IS NULL OR full_name = '') THEN $2 ELSE full_name END,
            email = COALESCE(email, $3),
            phone = COALESCE(phone, $4),
            total_experience = COALESCE($5, total_experience),
            summary = COALESCE(summary, $7),
            updated_at = now()
        WHERE id = $1
        """,
        candidate_id,
        name,
        email.lower() if isinstance(email, str) and email else None,
        phone,
        years,
        _looks_like_filename(current["full_name"]),
        (summary or "")[:400] or None,
    )
    for item in profile.get("experience") or []:
        title = (item.get("title") or item.get("description") or "").strip()
        if not title:
            continue
        exists = await conn.fetchval(
            "SELECT 1 FROM recruitment.candidate_experience WHERE candidate_id = $1 AND title = $2",
            candidate_id,
            title[:200],
        )
        if exists:
            continue
        await conn.execute(
            "INSERT INTO recruitment.candidate_experience (candidate_id, title, organization, description, source) VALUES ($1,$2,$3,$4,'resume_ai')",
            candidate_id,
            title[:200],
            (item.get("organization") or None),
            (item.get("description") or title)[:1000],
        )
    for item in profile.get("education") or []:
        qualification = (item.get("qualification") or item.get("name") or "").strip()
        if not qualification:
            continue
        exists = await conn.fetchval(
            "SELECT 1 FROM recruitment.candidate_education WHERE candidate_id = $1 AND qualification = $2",
            candidate_id,
            qualification[:200],
        )
        if exists:
            continue
        await conn.execute(
            "INSERT INTO recruitment.candidate_education (candidate_id, institution, qualification, source) VALUES ($1,$2,$3,'resume_ai')",
            candidate_id,
            (item.get("institution") or "Not specified")[:200],
            qualification[:200],
        )
    for item in profile.get("certifications") or []:
        name = item if isinstance(item, str) else item.get("name")
        if not name:
            continue
        exists = await conn.fetchval("SELECT 1 FROM recruitment.candidate_certifications WHERE candidate_id = $1 AND name = $2", candidate_id, str(name)[:200])
        if exists:
            continue
        await conn.execute(
            "INSERT INTO recruitment.candidate_certifications (candidate_id, name, issuer, source) VALUES ($1,$2,$3,'resume_ai')",
            candidate_id,
            str(name)[:200],
            None,
        )
    await conn.execute(
        "INSERT INTO recruitment.candidate_timeline (candidate_id, event_type, message) VALUES ($1,'resume_parsed','Resume parsed. Skills stay unconfirmed until a recruiter reviews them.')",
        candidate_id,
    )


async def persist_parsed_resume(conn, settings, *, job, document, data: bytes) -> dict:
    profile = parse_resume(document["file_name"], data, await _catalogue(conn))
    payload = dump(profile)
    await conn.execute("DELETE FROM resume.resume_extracted_profiles WHERE job_id = $1", job["id"])
    await conn.execute(
        """
        INSERT INTO resume.resume_extracted_profiles (job_id, document_id, profile, raw_text, extraction_method)
        VALUES ($1,$2,$3,$4,$5)
        """,
        job["id"],
        document["id"],
        payload,
        profile.get("raw_text"),
        profile.get("extraction_method") or "heuristic",
    )
    profile_id = await conn.fetchval("SELECT id FROM resume.resume_extracted_profiles WHERE job_id = $1", job["id"])
    await conn.execute("DELETE FROM resume.resume_extracted_skills WHERE profile_id = $1", profile_id)
    for skill in profile.get("skills") or []:
        await conn.execute(
            """
            INSERT INTO resume.resume_extracted_skills
            (profile_id, original_name, normalized_name, skill_id, skill_type, confidence, evidence, source_section, mapping_status, years)
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
            """,
            profile_id,
            skill.get("original_name"),
            skill.get("normalized_name"),
            skill.get("skill_id"),
            skill.get("skill_type"),
            skill.get("confidence"),
            skill.get("evidence"),
            skill.get("source_section"),
            skill.get("mapping_status") or "unmatched",
            None,
        )
    note = profile.get("ocr_note") or "Parsing finished. A person must review the suggestions before they change confirmed skills."
    await conn.execute("INSERT INTO resume.resume_processing_events (job_id, event_type, message) VALUES ($1,'parsed',$2)", job["id"], note)
    await conn.execute(
        """
        UPDATE resume.resume_parse_jobs
        SET status = 'needs_review', finished_at = now(), model_provider = $2, model_name = $3, prompt_version = 'heuristic-v1', last_error = $4
        WHERE id = $1
        """,
        job["id"],
        "heuristic" if settings.llm_provider == "mock" else settings.llm_provider,
        None if settings.llm_provider == "mock" else settings.ollama_model,
        profile.get("ocr_note"),
    )
    if document["owner_type"] == "candidate":
        await apply_candidate_parse(conn, document["owner_id"], profile)
    recipients = [document["uploaded_by"]] if document["uploaded_by"] else []
    if recipients:
        await notify(
            conn,
            "resume",
            recipients,
            "Resume ready for review",
            "Parsing finished. Review the suggestions before confirming them.",
            "resume",
            "resume_parse_job",
            job["id"],
        )
    return profile


async def process_next_resume(conn, settings, owner_type: str) -> bool:
    async with conn.transaction():
        job = await conn.fetchrow(
            """
            UPDATE resume.resume_parse_jobs
            SET status = 'processing', started_at = now(), attempts = attempts + 1
            WHERE id = (
                SELECT id FROM resume.resume_parse_jobs
                WHERE owner_type = $1 AND (
                    status = 'queued'
                    OR (status = 'failed' AND attempts < 3 AND last_error ILIKE '%No such file%')
                )
                ORDER BY created_at
                FOR UPDATE SKIP LOCKED
                LIMIT 1
            )
            RETURNING *
            """,
            owner_type,
        )
        if job is None:
            return False
        document = await conn.fetchrow("SELECT * FROM resume.resume_documents WHERE id = $1", job["document_id"])
        try:
            path = resolve_storage_path(settings, document["storage_key"])
            if not Path(path).exists():
                raise FileNotFoundError(f"Resume file is not in {settings.upload_dir}: {document['storage_key']}")
            data = read_storage(settings, document["storage_key"])
            await persist_parsed_resume(conn, settings, job=job, document=document, data=data)
        except Exception as exc:
            log.exception("resume parse failed")
            await conn.execute(
                "UPDATE resume.resume_parse_jobs SET status = 'failed', finished_at = now(), last_error = $2 WHERE id = $1",
                job["id"],
                str(exc)[:500],
            )
            await conn.execute(
                "INSERT INTO resume.resume_processing_events (job_id, event_type, message) VALUES ($1,'failed',$2)",
                job["id"],
                str(exc)[:500],
            )
    return True
