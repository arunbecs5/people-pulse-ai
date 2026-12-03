from typing import Any, Awaitable, Callable

from pydantic import BaseModel, Field


class ActionPlan(BaseModel):
    summary: str
    method: str
    path: str
    body: dict[str, Any] = Field(default_factory=dict)
    permission: str


class ToolContext(BaseModel):
    model_config = {"arbitrary_types_allowed": True}

    token: str
    trace_id: str
    roles: list[str]
    permissions: list[str]
    gateway_url: str
    caller: Callable[..., Awaitable[Any]] | None = None


class ToolResult(BaseModel):
    name: str
    ok: bool
    output: Any = None
    error: str | None = None
    plan: ActionPlan | None = None


class AgentReply(BaseModel):
    agent_code: str
    text: str
    llm_used: bool = False
    plan: ActionPlan | None = None
    tool_results: list[ToolResult] = Field(default_factory=list)
    model_provider: str | None = None
    model_name: str | None = None
    token_usage: dict | None = None
