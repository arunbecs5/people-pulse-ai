from peoplepulse_ai.chunking import chunk_text
from peoplepulse_ai.provider import embed_texts
from peoplepulse_ai.qdrant import configured as qdrant_configured, replace_version_points
from peoplepulse_ai.resume import extract_text
from peoplepulse_common.files import read_storage


async def process_next(conn, settings) -> bool:
    async with conn.transaction():
        job = await conn.fetchrow(
            """
            UPDATE knowledge.processing_jobs SET status = 'processing'
            WHERE id = (
                SELECT id FROM knowledge.processing_jobs WHERE status = 'queued' ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1
            ) RETURNING *
            """
        )
        if job is None:
            return False
        version = await conn.fetchrow("SELECT * FROM knowledge.document_versions WHERE id = $1", job["document_version_id"])
        document = await conn.fetchrow(
            "SELECT d.* FROM knowledge.documents d JOIN knowledge.document_versions v ON v.document_id = d.id WHERE v.id = $1",
            version["id"],
        )
        try:
            text = version["extracted_text"] or ""
            if not text and version["storage_key"]:
                data = read_storage(settings, version["storage_key"])
                text, _method = extract_text(version["file_name"] or "document.txt", data)
                await conn.execute("UPDATE knowledge.document_versions SET extracted_text = $2 WHERE id = $1", version["id"], text)
            chunks = chunk_text(text)
            await conn.execute("DELETE FROM knowledge.chunks WHERE document_version_id = $1", version["id"])
            chunk_ids = []
            for index, content in enumerate(chunks):
                chunk_id = await conn.fetchval(
                    "INSERT INTO knowledge.chunks (document_version_id, chunk_index, content, token_estimate) VALUES ($1,$2,$3,$4) RETURNING id",
                    version["id"],
                    index,
                    content,
                    max(1, len(content) // 4),
                )
                chunk_ids.append(chunk_id)
        except Exception as exc:
            await conn.execute("UPDATE knowledge.processing_jobs SET status = 'failed', error = $2, finished_at = now() WHERE id = $1", job["id"], str(exc)[:500])
            await conn.execute(
                """
                UPDATE knowledge.documents d SET processing_status = 'failed', updated_at = now()
                FROM knowledge.document_versions v
                WHERE v.id = $1 AND v.document_id = d.id
                """,
                job["document_version_id"],
            )
            return True
    try:
        vectors = await embed_texts(settings, chunks) if chunks else None
        status = "indexed_fts"
        note = None
        if vectors:
            if not qdrant_configured(settings):
                status = "indexed_fts"
                note = "Embeddings were produced but QDRANT_URL is not set. Chunks remain searchable with PostgreSQL FTS. pgvector is not used as the knowledge store."
            else:
                await replace_version_points(settings, document=document, version_id=version["id"], chunk_ids=chunk_ids, vectors=vectors, chunks=chunks)
                status = "indexed"
        await conn.execute(
            "UPDATE knowledge.processing_jobs SET status = $2, finished_at = now(), embedding_model = $3, error = $4 WHERE id = $1",
            job["id"],
            status,
            settings.embedding_model if status == "indexed" else None,
            note,
        )
        await conn.execute(
            """
            UPDATE knowledge.documents d SET processing_status = $2, updated_at = now()
            FROM knowledge.document_versions v
            WHERE v.id = $1 AND v.document_id = d.id AND d.status = 'approved'
            """,
            version["id"],
            "completed" if status in {"indexed", "indexed_fts"} else status,
        )
    except Exception as exc:
        await conn.execute("UPDATE knowledge.processing_jobs SET status = 'failed', error = $2, finished_at = now() WHERE id = $1", job["id"], str(exc)[:500])
        await conn.execute(
            """
            UPDATE knowledge.documents d SET processing_status = 'failed', updated_at = now()
            FROM knowledge.document_versions v
            WHERE v.id = $1 AND v.document_id = d.id
            """,
            job["document_version_id"],
        )
    return True
