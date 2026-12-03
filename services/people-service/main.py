import asyncio
import os

import uvicorn

from peoplepulse_ai.resume_jobs import process_next_resume
from peoplepulse_common.domains import load_router
from peoplepulse_common.factory import create_service

employee = load_router("employee")
attendance = load_router("attendance")
leave = load_router("leave")
skills = load_router("skills")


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


app = create_service(
    "people-service",
    [employee, attendance, leave, skills],
    outbox_schemas=["public", "resume"],
    background=_worker,
)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
