from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from pydantic import BaseModel

from peoplepulse_ai.provider import complete_json, complete_text, embed_texts
from peoplepulse_ai.qdrant import delete_document_points, search as qdrant_search, status as qdrant_status
from peoplepulse_ai.resume import extract_text
from peoplepulse_ai.summarize import extractive_summary, labeled_mock_summary
from peoplepulse_auth.principal import Principal
from peoplepulse_authz.deps import require
from peoplepulse_common.audit import write_audit
from peoplepulse_common.db import connection, trace_id
from peoplepulse_common.errors import AppError, bad_request, not_found
from peoplepulse_common.files import save_upload
from peoplepulse_common.serializers import dump

router = APIRouter()


class DocumentBody(BaseModel):
    title: str
    category: str | None = None
    access_scope: str = "organization"
    department_id: UUID | None = None
    text: str | None = None
    role_codes: list[str] = []


class QueryBody(BaseModel):
    question: str
    limit: int = 5
    document_id: UUID | None = None
    use_llm: bool = False


class SummaryEditBody(BaseModel):
    content: str
    summary_type: str = "detailed"


def _acl(start: int) -> str:
    return f"""
        (
            d.access_scope = 'organization'
            OR (d.access_scope = 'department' AND d.department_id = ${start})
            OR EXISTS (
                SELECT 1 FROM knowledge.access_policies p
                WHERE p.document_id = d.id AND p.can_read
                  AND ((p.principal_type = 'role' AND p.principal_id = ANY(${start + 1}::text[]))
                    OR (p.principal_type = 'user' AND p.principal_id = ${start + 2}))
            )
        )
        """


def _acl_args(principal: Principal) -> list:
    return [principal.department_id, principal.roles, str(principal.user_id)]


async def _readable(conn, principal: Principal, document_id: UUID):
    if principal.has("knowledge.manage"):
        row = await conn.fetchrow("SELECT * FROM knowledge.documents WHERE id = $1", document_id)
    else:
        row = await conn.fetchrow(
            f"SELECT d.* FROM knowledge.documents d WHERE d.id = $1 AND d.status = 'approved' AND {_acl(2)}",
            document_id,
            *_acl_args(principal),
        )
    if row is None:
        raise not_found("Document not found")
    return row


@router.get("/api/v1/knowledge/status")
async def infrastructure(request: Request, _: Principal = Depends(require("knowledge.read", "knowledge.manage", "ai.agent.execute"))):
    return await qdrant_status(request.app.state.settings)


@router.get("/api/v1/knowledge/documents")
async def documents(conn=Depends(connection), principal: Principal = Depends(require("knowledge.read", "knowledge.manage"))):
    if principal.has("knowledge.manage"):
        rows = await conn.fetch("SELECT * FROM knowledge.documents ORDER BY updated_at DESC")
    else:
        rows = await conn.fetch(
            f"SELECT d.* FROM knowledge.documents d WHERE d.status = 'approved' AND {_acl(1)}",
            *_acl_args(principal),
        )
    return [dump(row) for row in rows]


@router.get("/api/v1/knowledge/documents/{document_id}")
async def document_detail(document_id: UUID, conn=Depends(connection), principal: Principal = Depends(require("knowledge.read", "knowledge.manage", "knowledge.summarize"))):
    document = await _readable(conn, principal, document_id)
    versions = [dump(row) for row in await conn.fetch("SELECT id, version_no, file_name, content_type, size_bytes, scan_status, created_at, left(extracted_text, 4000) AS extracted_preview FROM knowledge.document_versions WHERE document_id = $1 ORDER BY version_no DESC", document_id)]
    jobs = [dump(row) for row in await conn.fetch(
        """
        SELECT j.* FROM knowledge.processing_jobs j
        JOIN knowledge.document_versions v ON v.id = j.document_version_id
        WHERE v.document_id = $1 ORDER BY j.created_at DESC
        """,
        document_id,
    )]
    summaries = [dump(row) for row in await conn.fetch("SELECT * FROM knowledge.document_summaries WHERE document_id = $1 ORDER BY created_at DESC", document_id)]
    return {**dump(document), "versions": versions, "jobs": jobs, "summaries": summaries}


@router.post("/api/v1/knowledge/documents", status_code=201)
async def create_document(body: DocumentBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("knowledge.manage"))):
    if body.access_scope not in {"organization", "department", "restricted"}:
        raise bad_request("Unknown access scope")
    async with conn.transaction():
        document = await conn.fetchrow(
            """
            INSERT INTO knowledge.documents (title, category, owner_id, access_scope, department_id, status, processing_status)
            VALUES ($1,$2,$3,$4,$5,'pending_approval','pending_approval') RETURNING *
            """,
            body.title,
            body.category,
            principal.user_id,
            body.access_scope,
            body.department_id,
        )
        version = await conn.fetchrow(
            """
            INSERT INTO knowledge.document_versions (document_id, version_no, storage_key, file_name, content_type, size_bytes, scan_status, extracted_text, created_by)
            VALUES ($1,1,NULL,$2,'text/plain',$3,'skipped',$4,$5) RETURNING *
            """,
            document["id"],
            f"{body.title}.txt",
            len(body.text or ""),
            body.text,
            principal.user_id,
        )
        await conn.execute("INSERT INTO knowledge.processing_jobs (document_version_id) VALUES ($1)", version["id"])
        for role in body.role_codes:
            await conn.execute(
                "INSERT INTO knowledge.access_policies (document_id, principal_type, principal_id) VALUES ($1,'role',$2)",
                document["id"],
                role,
            )
        await write_audit(conn, principal, "knowledge.uploaded", "knowledge_document", document["id"], after={"title": body.title, "scan_status": "skipped"}, trace_id=trace_id(request))
    return dump(document)


@router.post("/api/v1/knowledge/documents/upload", status_code=201)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    title: str | None = Form(None),
    category: str | None = Form(None),
    access_scope: str = Form("organization"),
    conn=Depends(connection),
    principal: Principal = Depends(require("knowledge.manage")),
):
    if access_scope not in {"organization", "department", "restricted"}:
        raise bad_request("Unknown access scope")
    stored = await save_upload(file, request.app.state.settings, "knowledge")
    extracted, method = extract_text(stored["file_name"], stored["data"])
    async with conn.transaction():
        document = await conn.fetchrow(
            """
            INSERT INTO knowledge.documents (title, category, owner_id, access_scope, status, processing_status)
            VALUES ($1,$2,$3,$4,'pending_approval','pending_approval') RETURNING *
            """,
            title or stored["file_name"],
            category,
            principal.user_id,
            access_scope,
        )
        version = await conn.fetchrow(
            """
            INSERT INTO knowledge.document_versions (document_id, version_no, storage_key, file_name, content_type, size_bytes, scan_status, extracted_text, created_by)
            VALUES ($1,1,$2,$3,$4,$5,$6,$7,$8) RETURNING *
            """,
            document["id"],
            stored["storage_key"],
            stored["file_name"],
            stored["content_type"],
            stored["size_bytes"],
            stored["scan_status"],
            extracted,
            principal.user_id,
        )
        await conn.execute("INSERT INTO knowledge.processing_jobs (document_version_id) VALUES ($1)", version["id"])
        await write_audit(conn, principal, "knowledge.uploaded", "knowledge_document", document["id"], after={"file_name": stored["file_name"], "extract_method": method}, trace_id=trace_id(request))
    return {**dump(document), "extract_method": method, "extracted": bool(extracted)}


@router.delete("/api/v1/knowledge/documents/{document_id}")
async def delete_document(document_id: UUID, request: Request, conn=Depends(connection), principal: Principal = Depends(require("knowledge.manage"))):
    document = await conn.fetchrow("SELECT * FROM knowledge.documents WHERE id = $1", document_id)
    if document is None:
        raise not_found("Document not found")
    await delete_document_points(request.app.state.settings, document_id)
    await conn.execute("DELETE FROM knowledge.documents WHERE id = $1", document_id)
    await write_audit(conn, principal, "knowledge.deleted", "knowledge_document", document_id, after={"title": document["title"]}, trace_id=trace_id(request))
    return {"status": "deleted", "id": str(document_id)}


@router.post("/api/v1/knowledge/documents/{document_id}/approve")
async def approve(document_id: UUID, request: Request, conn=Depends(connection), principal: Principal = Depends(require("knowledge.approve"))):
    row = await conn.fetchrow(
        "UPDATE knowledge.documents SET status = 'approved', processing_status = 'approved', updated_at = now() WHERE id = $1 RETURNING *",
        document_id,
    )
    if row is None:
        raise not_found("Document not found")
    await write_audit(conn, principal, "knowledge.approved", "knowledge_document", document_id, trace_id=trace_id(request))
    return dump(row)


@router.post("/api/v1/knowledge/documents/{document_id}/reindex")
async def reindex(document_id: UUID, request: Request, conn=Depends(connection), principal: Principal = Depends(require("knowledge.manage"))):
    version = await conn.fetchrow("SELECT id FROM knowledge.document_versions WHERE document_id = $1 ORDER BY version_no DESC LIMIT 1", document_id)
    if version is None:
        raise not_found("Document version not found")
    await conn.execute("UPDATE knowledge.documents SET processing_status = 'reprocessing', updated_at = now() WHERE id = $1", document_id)
    job = await conn.fetchrow("INSERT INTO knowledge.processing_jobs (document_version_id) VALUES ($1) RETURNING id", version["id"])
    await write_audit(conn, principal, "knowledge.reindex_requested", "knowledge_document", document_id, trace_id=trace_id(request))
    return {"job_id": str(job["id"]), "status": "queued", "note": "This queues RAG indexing. It is not a model training job."}


@router.post("/api/v1/knowledge/documents/{document_id}/summarize")
async def summarize(document_id: UUID, request: Request, conn=Depends(connection), principal: Principal = Depends(require("knowledge.summarize", "knowledge.manage", "knowledge.read"))):
    document = await _readable(conn, principal, document_id)
    version = await conn.fetchrow("SELECT * FROM knowledge.document_versions WHERE document_id = $1 ORDER BY version_no DESC LIMIT 1", document_id)
    if version is None:
        raise not_found("Document version not found")
    text = version["extracted_text"] or ""
    settings = request.app.state.settings
    await conn.execute("UPDATE knowledge.documents SET processing_status = 'summarizing', updated_at = now() WHERE id = $1", document_id)
    llm_used = False
    model_name = None
    provider = settings.llm_provider
    usage = None
    source = "extractive"
    payload = extractive_summary(text)
    if settings.llm_provider == "mock":
        payload = labeled_mock_summary(text)
        source = "mock"
    elif settings.llm_provider == "ollama":
        try:
            parsed, usage = await complete_json(
                settings,
                system="Summarize the document. Return JSON with keys short, detailed, executive, key_points, dates, action_items, risks, entities. If a fact is absent, say it was not found. Do not invent.",
                user=text[:12000] or "The document has no extractable text.",
            )
            llm_used = True
            source = "llm"
            model_name = settings.ollama_model
            payload = {
                **payload,
                "short": parsed.get("short") or payload["short"],
                "detailed": parsed.get("detailed") or payload["detailed"],
                "executive": parsed.get("executive") or payload["executive"],
                "key_points": parsed.get("key_points") or payload["key_points"],
                "dates": parsed.get("dates") or payload["dates"],
                "action_items": parsed.get("action_items") or payload["action_items"],
                "risks": parsed.get("risks") or payload["risks"],
                "entities": parsed.get("entities") or payload["entities"],
                "source": "llm",
            }
        except AppError:
            labeled, usage = await complete_text(
                settings,
                system="Write a faithful summary. If information is absent, say it was not found.",
                user=text[:8000] or "The document has no extractable text.",
            )
            llm_used = True
            source = "llm"
            model_name = settings.ollama_model
            payload["detailed"] = labeled
            payload["short"] = labeled[:500]
            payload["source"] = "llm"
    citations = [{"document_id": str(document_id), "title": document["title"], "version": version["version_no"]}]
    stored = []
    async with conn.transaction():
        for summary_type, content in (("short", payload["short"]), ("detailed", payload["detailed"]), ("executive", payload["executive"])):
            row = await conn.fetchrow(
                """
                INSERT INTO knowledge.document_summaries
                (document_id, document_version_id, summary_type, content, key_points, dates, action_items, risks, entities, citations, source, llm_used, model_name, provider, token_usage, created_by)
                VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16) RETURNING *
                """,
                document_id,
                version["id"],
                summary_type,
                content,
                payload.get("key_points") or [],
                payload.get("dates") or [],
                payload.get("action_items") or [],
                payload.get("risks") or [],
                payload.get("entities") or [],
                citations,
                source,
                llm_used,
                model_name,
                provider,
                usage,
                principal.user_id,
            )
            stored.append(dump(row))
        await conn.execute("UPDATE knowledge.documents SET processing_status = 'completed', updated_at = now() WHERE id = $1", document_id)
        await write_audit(conn, principal, "knowledge.summarized", "knowledge_document", document_id, after={"source": source, "llm_used": llm_used}, trace_id=trace_id(request))
    return {"document_id": str(document_id), "llm_used": llm_used, "source": source, "summary": payload, "stored": stored}


@router.post("/api/v1/knowledge/documents/{document_id}/summaries/{summary_id}")
async def edit_summary(document_id: UUID, summary_id: UUID, body: SummaryEditBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("knowledge.manage", "knowledge.summarize"))):
    await _readable(conn, principal, document_id)
    row = await conn.fetchrow(
        "UPDATE knowledge.document_summaries SET content = $3, edited = true, summary_type = COALESCE($4, summary_type) WHERE id = $1 AND document_id = $2 RETURNING *",
        summary_id,
        document_id,
        body.content,
        body.summary_type,
    )
    if row is None:
        raise not_found("Summary not found")
    await write_audit(conn, principal, "knowledge.summary_edited", "document_summary", summary_id, trace_id=trace_id(request))
    return dump(row)


@router.post("/api/v1/knowledge/query")
async def query(body: QueryBody, request: Request, conn=Depends(connection), principal: Principal = Depends(require("knowledge.read"))):
    limit = min(max(body.limit, 1), 8)
    extra = ""
    args: list = [body.question, *_acl_args(principal)]
    if body.document_id:
        extra = f" AND d.id = ${len(args) + 1}"
        args.append(body.document_id)
    citations = []
    mode = "extractive"
    vectors = await embed_texts(request.app.state.settings, [body.question])
    if vectors:
        hits = await qdrant_search(request.app.state.settings, vectors[0], limit=limit * 3, document_id=body.document_id)
        chunk_ids = [hit["chunk_id"] for hit in hits]
        if chunk_ids:
            rows = await conn.fetch(
                f"""
                SELECT c.id, c.content, d.title, d.id AS document_id, v.version_no
                FROM knowledge.chunks c
                JOIN knowledge.document_versions v ON v.id = c.document_version_id
                JOIN knowledge.documents d ON d.id = v.document_id
                WHERE d.status = 'approved' AND c.id = ANY($1::uuid[]) AND {_acl(2)} {(' AND d.id = $5' if body.document_id else '')}
                """,
                chunk_ids,
                *_acl_args(principal),
                *([body.document_id] if body.document_id else []),
            )
            by_id = {str(row["id"]): row for row in rows}
            ordered = []
            for hit in hits:
                row = by_id.get(hit["chunk_id"])
                if row:
                    ordered.append((row, hit["score"]))
            if ordered:
                mode = "qdrant"
                citations = [{"document_id": str(row["document_id"]), "title": row["title"], "version": row["version_no"], "excerpt": row["content"][:400], "rank": float(score)} for row, score in ordered[:limit]]
    if not citations:
        rows = await conn.fetch(
            f"""
            SELECT c.content, d.title, d.id AS document_id, v.version_no, ts_rank(c.content_tsv, plainto_tsquery('english', $1)) AS rank
            FROM knowledge.chunks c
            JOIN knowledge.document_versions v ON v.id = c.document_version_id
            JOIN knowledge.documents d ON d.id = v.document_id
            WHERE d.status = 'approved' AND c.content_tsv @@ plainto_tsquery('english', $1) AND {_acl(2)} {extra}
            ORDER BY rank DESC
            LIMIT {limit}
            """,
            *args,
        )
        citations = [{"document_id": str(row["document_id"]), "title": row["title"], "version": row["version_no"], "excerpt": row["content"][:400], "rank": float(row["rank"] or 0)} for row in rows]
    llm_used = False
    if not citations:
        answer = "No accessible document contains a match for that question."
    else:
        assembled = "\n\n".join(f"{item['title']}: {item['excerpt']}" for item in citations)
        answer = "Retrieved passages:\n" + assembled
        if body.use_llm:
            try:
                generated, _usage = await complete_text(
                    request.app.state.settings,
                    system="Answer only from the retrieved passages. Cite document titles. If the answer is absent, say it was not found. Do not invent.",
                    user=f"Question: {body.question}\n\nPassages:\n{assembled}",
                    num_predict=280,
                )
                answer = generated
                llm_used = request.app.state.settings.llm_provider != "mock"
            except AppError as exc:
                answer = f"{assembled}\n\nLLM synthesis unavailable: {exc.message}"
    return {"mode": mode, "llm_used": llm_used, "answer": answer, "citations": citations}
