import os

import uvicorn

from app.routes import router
from peoplepulse_common.factory import create_service

app = create_service("resource-management-service", [router], outbox_schema="delivery")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
