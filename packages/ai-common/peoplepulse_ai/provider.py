import json

import httpx

from peoplepulse_common.errors import AppError
from peoplepulse_common.settings import Settings

# CPU Ollama spends most of execute time in prompt eval + token generation.
# Cap context and completions so chat/JD calls cannot run unbounded.
_NUM_CTX = 4096
_KEEP_ALIVE = "30m"


def _ns_to_ms(value) -> int:
    try:
        return int(value or 0) // 1_000_000
    except (TypeError, ValueError):
        return 0


def _usage(body: dict, source: str) -> dict:
    return {
        "prompt_tokens": body.get("prompt_eval_count"),
        "completion_tokens": body.get("eval_count"),
        "source": source,
        "load_ms": _ns_to_ms(body.get("load_duration")),
        "prompt_eval_ms": _ns_to_ms(body.get("prompt_eval_duration")),
        "eval_ms": _ns_to_ms(body.get("eval_duration")),
        "total_ms": _ns_to_ms(body.get("total_duration")),
    }


def _unavailable(settings: Settings) -> AppError:
    return AppError(
        "llm_unavailable",
        f"Ollama is not reachable at {settings.ollama_base_url}. Pull the configured model or set LLM_PROVIDER=mock for labeled templates.",
        503,
    )


def _chat_payload(
    settings: Settings,
    *,
    system: str,
    user: str,
    model: str | None,
    temperature: float,
    num_predict: int,
    fmt=None,
) -> dict:
    payload = {
        "model": model or settings.ollama_model,
        "stream": False,
        "keep_alive": _KEEP_ALIVE,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "options": {"temperature": temperature, "num_predict": num_predict, "num_ctx": _NUM_CTX},
    }
    if fmt is not None:
        payload["format"] = fmt
    return payload


async def _chat(settings: Settings, payload: dict) -> dict:
    try:
        async with httpx.AsyncClient(timeout=300) as client:
            response = await client.post(f"{settings.ollama_base_url.rstrip('/')}/api/chat", json=payload)
            response.raise_for_status()
            return response.json()
    except httpx.HTTPError as exc:
        raise _unavailable(settings) from exc


def provider_snapshot(settings: Settings) -> dict:
    return {
        "provider": settings.llm_provider,
        "configured_model": settings.ollama_model,
        "reachable": settings.llm_provider == "ollama",
    }


async def complete_text(
    settings: Settings,
    *,
    system: str,
    user: str,
    model: str | None = None,
    temperature: float = 0.2,
    num_predict: int = 360,
) -> tuple[str, dict]:
    if settings.llm_provider == "mock":
        excerpt = " ".join((user or "").split())[:800]
        text = "[LABELED TEMPLATE — LLM_PROVIDER=mock does not call a model]\n" + (excerpt or "No source text was supplied.")
        return text, {"prompt_tokens": 0, "completion_tokens": 0, "source": "mock"}
    if settings.llm_provider != "ollama":
        raise AppError("llm_not_configured", f"LLM provider {settings.llm_provider} is not implemented", 501)
    body = await _chat(
        settings,
        _chat_payload(settings, system=system, user=user, model=model, temperature=temperature, num_predict=num_predict),
    )
    content = ((body.get("message") or {}).get("content")) or ""
    return content, _usage(body, "ollama")


async def complete_json(
    settings: Settings,
    *,
    system: str,
    user: str,
    model: str | None = None,
    temperature: float = 0.2,
    schema: dict | None = None,
    num_predict: int = 640,
) -> tuple[dict, dict]:
    if settings.llm_provider == "mock":
        raise AppError("llm_not_used", "LLM_PROVIDER=mock does not call a model", 409)
    if settings.llm_provider != "ollama":
        raise AppError("llm_not_configured", f"LLM provider {settings.llm_provider} is not implemented", 501)
    # JSON-mode is enough; a JSON Schema grammar on CPU gemma3 is several minutes per call.
    fmt = "json" if schema is None else schema
    payload = _chat_payload(
        settings,
        system=system,
        user=user,
        model=model,
        temperature=temperature,
        num_predict=num_predict,
        fmt=fmt,
    )
    try:
        body = await _chat(settings, payload)
    except AppError:
        if schema is None:
            raise
        body = await _chat(
            settings,
            _chat_payload(
                settings,
                system=system,
                user=user,
                model=model,
                temperature=temperature,
                num_predict=num_predict,
                fmt="json",
            ),
        )
    content = ((body.get("message") or {}).get("content")) or "{}"
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError as exc:
        raise AppError("llm_invalid_output", "The model did not return valid JSON", 502) from exc
    if not isinstance(parsed, dict):
        raise AppError("llm_invalid_output", "The model did not return a JSON object", 502)
    return parsed, _usage(body, "ollama")


async def warmup_model(settings: Settings) -> None:
    if settings.llm_provider != "ollama":
        return
    try:
        await _chat(
            settings,
            _chat_payload(
                settings,
                system="Reply with ok.",
                user="ping",
                model=None,
                temperature=0,
                num_predict=1,
            ),
        )
    except AppError:
        return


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
