from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictInt

from commerce_api.evidence_schemas import Text


class JobCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_revision: StrictInt = Field(ge=1)
    kind: Literal["provider_probe"] = "provider_probe"
    provider: Literal["mock"] = "mock"
    scenario: Literal["success", "reject_400", "retry_429", "retry_503", "response_lost"] = (
        "success"
    )
    cost_minor: StrictInt = Field(default=10, ge=1, le=1000000)
    request_key: str = Field(default="default", min_length=1, max_length=100)


class JobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    project_id: UUID
    revision: int
    kind: str
    provider: str
    model: str
    request_hash: str
    operation_id: str | None
    status: str
    attempt: int
    reserved_cost: int
    reserved_storage_bytes: int = 0
    actual_cost: int | None
    error_code: str | None
    result: dict | None
    cancel_requested: bool
    created_at: datetime
    cost_source: Literal["mock", "local"] = "mock"


class ReconcileRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["failed", "cancelled"]
    actual_cost: StrictInt = Field(ge=0, le=1000000)
    evidence_ref: Text
    reason: Text


class CostSummary(BaseModel):
    budget_limit_minor: int
    currency: str
    reserved_minor: int
    actual_minor: int
    uncertain_reserved_minor: int
    available_minor: int
    cost_source: Literal["mock"]
