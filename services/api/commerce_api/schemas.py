from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator


class ProjectCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    locale: Literal["ko-KR", "en-US"] = "ko-KR"
    target_duration_ms: StrictInt = Field(json_schema_extra={"enum": [15000, 30000]})
    budget_limit_minor: StrictInt = Field(ge=0, le=9007199254740991)
    currency: Literal["KRW", "USD", "EUR", "JPY"]

    @field_validator("target_duration_ms")
    @classmethod
    def allowed_duration(cls, value: int) -> int:
        if value not in (15000, 30000):
            raise ValueError("Only 15000 or 30000 milliseconds are supported")
        return value


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")
    id: UUID
    owner: UUID
    locale: Literal["ko-KR", "en-US"]
    target_duration_ms: int
    revision: int
    status: Literal[
        "draft",
        "facts_verified",
        "storyboard_approved",
        "generating",
        "rendered",
        "qa_passed",
        "export_approved",
        "exported",
    ]
    budget_limit_minor: int
    currency: Literal["KRW", "USD", "EUR", "JPY"]
    created_at: datetime


class ProjectList(BaseModel):
    items: list[ProjectRead]
    limit: int
    offset: int
    has_more: bool


class ErrorDetail(BaseModel):
    code: str
    message: str
    request_id: str
    details: list[dict] | None = None


class ErrorEnvelope(BaseModel):
    error: ErrorDetail
