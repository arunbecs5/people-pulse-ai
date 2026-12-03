from typing import Any

from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    code: str
    message: str
    trace_id: str | None = None
    details: Any = None


class Page(BaseModel):
    items: list[Any]
    total: int
    page: int = 1
    page_size: int = Field(default=20, le=100)
