import asyncio
import os

import uvicorn

from app.platform import process_training_job, router as platform_router
from app.routes import router
from peoplepulse_common.factory import create_service


async def _worker(app, stop: asyncio.Event) -> None:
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


app = create_service("ai-orchestration-service", [router, platform_router], outbox_schema="ai", background=_worker)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
