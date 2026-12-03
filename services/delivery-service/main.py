import os

import uvicorn

from peoplepulse_common.domains import load_router
from peoplepulse_common.factory import create_service

clients = load_router("client")
resources = load_router("resource")

app = create_service("delivery-service", [clients, resources], outbox_schema="public")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
