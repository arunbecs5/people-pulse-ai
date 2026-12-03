import asyncio
import os

import uvicorn

from app.indexer import process_next
from app.routes import router
from peoplepulse_common.factory import create_service

app = create_service("knowledge-service", [router], outbox_schema="knowledge", background=lambda app, stop: _worker(app, stop))


async def _worker(app, stop: asyncio.Event) -> None:
    while not stop.is_set():
        worked = False
        try:
            async with app.state.pool.acquire() as conn:
                worked = await process_next(conn, app.state.settings)
        except Exception:
            worked = False
        try:
            await asyncio.wait_for(stop.wait(), timeout=1 if worked else 4)
        except TimeoutError:
            continue


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
