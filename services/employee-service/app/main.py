import asyncio
import os

import uvicorn

from app.routes import router
from peoplepulse_ai.resume_jobs import process_next_resume
from peoplepulse_common.factory import create_service

app = create_service(
    "employee-service",
    [router],
    outbox_schemas=["public", "resume"],
    background=lambda app, stop: _worker(app, stop),
)


async def _worker(app, stop: asyncio.Event) -> None:
    while not stop.is_set():
        worked = False
        try:
            async with app.state.pool.acquire() as conn:
                worked = await process_next_resume(conn, app.state.settings, "employee")
        except Exception:
            worked = False
        try:
            await asyncio.wait_for(stop.wait(), timeout=1 if worked else 3)
        except TimeoutError:
            continue


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
