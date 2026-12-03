import json

import httpx

from peoplepulse_common.errors import AppError
from peoplepulse_common.settings import Settings


async def complete_text(settings: Settings, *, system: str, user: str, model: str | None = None, temperature: float = 0.2) -> tuple[str, dict]:
    if settings.llm_provider == "mock":
        excerpt = " ".join((user or "").split())[:800]
        text = "[LABELED TEMPLATE — LLM_PROVIDER=mock does not call a model]\n" + (excerpt or "No source text was supplied.")
        return text, {"prompt_tokens": 0, "completion_tokens": 0, "source": "mock"}
    if settings.llm_provider != "ollama":
        raise AppError("llm_not_configured", f"LLM provider {settings.llm_provider} is not implemented", 501)
    payload = {
        "model": model or settings.ollama_model,
        "stream": False,
        "keep_alive": "30m",
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "options": {"temperature": temperature},
    }
    try:
        async with httpx.AsyncClient(timeout=300) as client:
            response = await client.post(f"{settings.ollama_base_url.rstrip('/')}/api/chat", json=payload)
            response.raise_for_status()
            body = response.json()
    except httpx.HTTPError as exc:
        raise AppError(
            "llm_unavailable",
            f"Ollama is not reachable at {settings.ollama_base_url}. Pull the configured model or set LLM_PROVIDER=mock for labeled templates.",
            503,
        ) from exc
    content = ((body.get("message") or {}).get("content")) or ""
    usage = {
        "prompt_tokens": body.get("prompt_eval_count"),
        "completion_tokens": body.get("eval_count"),
        "source": "ollama",
    }
    return content, usage


async def complete_json(
    settings: Settings,
    *,
    system: str,
    user: str,
    model: str | None = None,
    temperature: float = 0.2,
    schema: dict | None = None,
    num_predict: int = 900,
) -> tuple[dict, dict]:
    if settings.llm_provider == "mock":
        raise AppError("llm_not_used", "LLM_PROVIDER=mock does not call a model", 409)
    if settings.llm_provider != "ollama":
        raise AppError("llm_not_configured", f"LLM provider {settings.llm_provider} is not implemented", 501)
    formats = [schema, "json"] if schema else ["json"]
    last_error: Exception | None = None
    for fmt in formats:
        payload = {
            "model": model or settings.ollama_model,
            "stream": False,
            "format": fmt,
            "keep_alive": "30m",
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "options": {"temperature": temperature, "num_predict": num_predict},
        }
        try:
            async with httpx.AsyncClient(timeout=300) as client:
                response = await client.post(f"{settings.ollama_base_url.rstrip('/')}/api/chat", json=payload)
                if schema and fmt != "json" and response.status_code in {400, 422}:
                    last_error = httpx.HTTPStatusError("schema rejected", request=response.request, response=response)
                    continue
                response.raise_for_status()
                body = response.json()
        except httpx.HTTPError as exc:
            raise AppError(
                "llm_unavailable",
                f"Ollama is not reachable at {settings.ollama_base_url}. Pull the configured model or set LLM_PROVIDER=mock for labeled templates.",
                503,
            ) from exc
        content = ((body.get("message") or {}).get("content")) or "{}"
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError as exc:
            last_error = exc
            if schema and fmt != "json":
                continue
            raise AppError("llm_invalid_output", "The model did not return valid JSON", 502) from exc
        if not isinstance(parsed, dict):
            last_error = TypeError("model JSON was not an object")
            if schema and fmt != "json":
                continue
            raise AppError("llm_invalid_output", "The model did not return a JSON object", 502)
        usage = {
            "prompt_tokens": body.get("prompt_eval_count"),
            "completion_tokens": body.get("eval_count"),
        }
        return parsed, usage
    raise AppError("llm_invalid_output", "The model did not return valid JSON", 502) from last_error


async def embed_texts(settings: Settings, texts: list[str]) -> list[list[float]] | None:
    if settings.llm_provider == "mock" or not texts:
        return None
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                f"{settings.ollama_base_url.rstrip('/')}/api/embed",
                json={"model": settings.embedding_model, "input": texts},
            )
            response.raise_for_status()
            vectors = response.json().get("embeddings") or []
    except httpx.HTTPError:
        return None
    if vectors and len(vectors[0]) != settings.embedding_dimension:
        raise AppError(
            "embedding_dimension_mismatch",
            f"Embedding model returned {len(vectors[0])} dimensions; the database column expects {settings.embedding_dimension}",
            500,
        )
    return vectors


async def provider_status(settings: Settings) -> dict:
    if settings.llm_provider == "mock":
        return {"provider": "mock", "reachable": False, "configured_model": settings.ollama_model, "installed_models": [], "note": "Mock mode returns labeled templates and does not call Ollama."}
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags")
            response.raise_for_status()
            models = [item.get("name") for item in response.json().get("models", [])]
    except httpx.HTTPError as exc:
        return {"provider": "ollama", "reachable": False, "configured_model": settings.ollama_model, "installed_models": [], "note": str(exc)}
    return {
        "provider": "ollama",
        "reachable": True,
        "configured_model": settings.ollama_model,
        "embedding_model": settings.embedding_model,
        "installed_models": models,
        "model_present": any(settings.ollama_model.split(":")[0] in (name or "") for name in models),
    }
