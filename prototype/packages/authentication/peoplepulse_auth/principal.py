from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class Principal(BaseModel):
    model_config = ConfigDict(extra="ignore")

    sub: UUID
    email: str
    name: str
    employee_id: UUID | None = None
    department_id: UUID | None = None
    roles: list[str] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)
    scope_type: str = "self"

    @property
    def user_id(self) -> UUID:
        return self.sub

    def has(self, *codes: str) -> bool:
        if "super_admin" in self.roles:
            return True
        return any(code in self.permissions for code in codes)
