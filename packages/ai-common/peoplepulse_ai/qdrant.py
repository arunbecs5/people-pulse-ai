from __future__ import annotations

from typing import Any
from uuid import UUID

import httpx

from peoplepulse_common.errors import AppError


def configured(settings) -> bool:
    return bool(getattr(settings, "qdrant_url", "") or "")


def _headers(settings) -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    key = getattr(settings, "qdrant_api_key", "") or ""
    if key:
        headers["api-key"] = key
    return headers


def _url(settings, path: str) -> str:
    return getattr(settings, "qdrant_url", "").rstrip("/") + path


async def status(settings) -> dict[str, Any]:
    if not configured(settings):
        return {"configured": False, "reachable": False, "collection": getattr(settings, "qdrant_collection", "peoplepulse_knowledge"), "note": "QDRANT_URL is empty. Knowledge retrieval uses PostgreSQL full-text search until Qdrant is configured."}
    try:
        async with httpx.AsyncClient(timeout=getattr(settings, "qdrant_timeout", 30)) as client:
            response = await client.get(_url(settings, "/collections/" + settings.qdrant_collection), headers=_headers(settings))
        if response.status_code == 404:
            return {"configured": True, "reachable": True, "collection": settings.qdrant_collection, "exists": False, "note": "Qdrant is reachable. The collection is created on the first successful index job."}
        response.raise_for_status()
        result = response.json().get("result") or {}
        return {"configured": True, "reachable": True, "collection": settings.qdrant_collection, "exists": True, "points": (result.get("points_count") or result.get("indexed_vectors_count")), "note": "Qdrant is the knowledge embedding store. PostgreSQL remains the source of truth for documents and ACL."}
    except httpx.HTTPError as exc:
        return {"configured": True, "reachable": False, "collection": settings.qdrant_collection, "note": f"Qdrant is not reachable: {exc}"}


async def ensure_collection(settings) -> None:
    if not configured(settings):
        return
    payload = {"vectors": {"size": int(settings.embedding_dimension), "distance": "Cosine"}}
    async with httpx.AsyncClient(timeout=getattr(settings, "qdrant_timeout", 30)) as client:
        response = await client.put(_url(settings, "/collections/" + settings.qdrant_collection), headers=_headers(settings), json=payload)
    if response.status_code not in {200, 201, 409}:
        raise AppError("qdrant_unavailable", f"Qdrant rejected collection {settings.qdrant_collection}: {response.text[:300]}", 503)


async def replace_version_points(settings, *, document: dict, version_id: UUID, chunk_ids: list, vectors: list[list[float]], chunks: list[str]) -> None:
    if not configured(settings):
        raise AppError("qdrant_not_configured", "QDRANT_URL is not set. Knowledge embeddings are not stored in PostgreSQL pgvector.", 503)
    await ensure_collection(settings)
    timeout = getattr(settings, "qdrant_timeout", 30)
    async with httpx.AsyncClient(timeout=timeout) as client:
        await client.post(
            _url(settings, f"/collections/{settings.qdrant_collection}/points/delete"),
            headers=_headers(settings),
            json={"filter": {"must": [{"key": "document_version_id", "match": {"value": str(version_id)}}]}},
        )
        points = []
        for chunk_id, vector, content in zip(chunk_ids, vectors, chunks):
            points.append({
                "id": str(chunk_id),
                "vector": vector,
                "payload": {
                    "chunk_id": str(chunk_id),
                    "document_id": str(document["id"]),
                    "document_version_id": str(version_id),
                    "document_name": document.get("title") or "",
                    "document_type": document.get("category") or "",
                    "category": document.get("category") or "",
                    "access_scope": document.get("access_scope") or "organization",
                    "department_id": str(document["department_id"]) if document.get("department_id") else None,
                    "embedding_model": settings.embedding_model,
                    "excerpt": content[:400],
                },
            })
        if points:
            response = await client.put(
                _url(settings, f"/collections/{settings.qdrant_collection}/points?wait=true"),
                headers=_headers(settings),
                json={"points": points},
            )
            if response.status_code >= 400:
                raise AppError("qdrant_upsert_failed", f"Qdrant upsert failed: {response.text[:300]}", 503)


async def delete_document_points(settings, document_id: UUID) -> None:
    if not configured(settings):
        return
    async with httpx.AsyncClient(timeout=getattr(settings, "qdrant_timeout", 30)) as client:
        response = await client.post(
            _url(settings, f"/collections/{settings.qdrant_collection}/points/delete"),
            headers=_headers(settings),
            json={"filter": {"must": [{"key": "document_id", "match": {"value": str(document_id)}}]}},
        )
    if response.status_code >= 400 and response.status_code != 404:
        raise AppError("qdrant_delete_failed", f"Qdrant did not delete document vectors: {response.text[:300]}", 503)


async def search(settings, vector: list[float], *, limit: int, document_id: UUID | None = None) -> list[dict]:
    if not configured(settings):
        return []
    body: dict[str, Any] = {"vector": vector, "limit": limit, "with_payload": True}
    if document_id:
        body["filter"] = {"must": [{"key": "document_id", "match": {"value": str(document_id)}}]}
    try:
        async with httpx.AsyncClient(timeout=getattr(settings, "qdrant_timeout", 30)) as client:
            response = await client.post(
                _url(settings, f"/collections/{settings.qdrant_collection}/points/search"),
                headers=_headers(settings),
                json=body,
            )
            if response.status_code == 404:
                return []
            response.raise_for_status()
    except httpx.HTTPError:
        return []
    hits = []
    for item in response.json().get("result") or []:
        payload = item.get("payload") or {}
        chunk_id = payload.get("chunk_id") or item.get("id")
        if not chunk_id:
            continue
        hits.append({"chunk_id": str(chunk_id), "score": float(item.get("score") or 0)})
    return hits
