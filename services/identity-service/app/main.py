import os

import uvicorn

from app.bootstrap import ensure_admin
from app.routes import router
from peoplepulse_common.factory import create_service

app = create_service("identity-service", [router], startup=ensure_admin, outbox_schema="identity")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
