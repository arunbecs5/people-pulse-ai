import asyncio
import os

import uvicorn

from peoplepulse_ai.provider import warmup_model
from peoplepulse_common.domains import domain_dir, install_app_package, load_module, load_router
from peoplepulse_common.factory import create_service

install_app_package(domain_dir("ai"))
from app.platform import process_training_job, router as platform_router
from app.routes import router as ai_router

knowledge = load_router("knowledge")
indexer = load_module("peoplepulse_domain_knowledge_indexer", domain_dir("knowledge") / "indexer.py")


async def _training(app, stop: asyncio.Event) -> None:
    while not stop.is_set():
        worked = False
        try:
            async with app.state.pool.acquire() as conn:
                worked = await process_training_job(conn, app.state.settings)
        except Exception:
            worked = False
        try:
            await asyncio.wait_for(stop.wait(), timeout=1 if worked else 4)
        except TimeoutError:
            continue


async def _warmup_llm(app, stop: asyncio.Event) -> None:
    try:
        await warmup_model(app.state.settings)
    except Exception:
        pass
    await stop.wait()


async def _knowledge(app, stop: asyncio.Event) -> None:
    while not stop.is_set():
        worked = False
        try:
            async with app.state.pool.acquire() as conn:
                worked = await indexer.process_next(conn, app.state.settings)
        except Exception:
            worked = False
        try:
            await asyncio.wait_for(stop.wait(), timeout=1 if worked else 4)
        except TimeoutError:
            continue


app = create_service(
    "intelligence-service",
    [ai_router, platform_router, knowledge],
    outbox_schemas=["ai", "knowledge"],
    backgrounds=[_warmup_llm, _training, _knowledge],
)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
