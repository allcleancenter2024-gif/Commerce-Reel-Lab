from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StringConstraints

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Mutation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_revision: StrictInt = Field(ge=1)


class RightsUpdate(Mutation):
    status: Literal["approved", "revoked"]
    reason: Text
    consent_ref: Text | None = None


class AssetRead(BaseModel):
    id: UUID
    hash: str
    mime: str
    duration_ms: int
    size_bytes: int
    source: str
    rights_basis: str
    rights_status: Literal["pending", "approved", "revoked"]
    consent_ref: str | None
    uri: str
    probe_data: dict
    project_revision: int

    @classmethod
    def from_asset(cls, asset, revision):
        fields = {
            name: getattr(asset, name)
            for name in cls.model_fields
            if name not in {"uri", "project_revision"}
        }
        return cls(**fields, uri=f"asset:{asset.id}", project_revision=revision)


class ProductCreate(Mutation):
    sku: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    specs: dict[str, str] = Field(max_length=100)
    source_ref: Text


class ProductRead(BaseModel):
    id: UUID
    sku: str
    specs: dict[str, str]
    source_ref: str
    verified_at: datetime | None
    project_revision: int

    @classmethod
    def from_product(cls, product, revision):
        return cls(
            **{key: getattr(product, key) for key in cls.model_fields if key != "project_revision"},
            project_revision=revision,
        )


class ClaimCreate(Mutation):
    product_id: UUID
    text: Text
    evidence_ref: Text


class ClaimUpdate(Mutation):
    status: Literal["approved", "revoked"]
    reason: Text


class ClaimRead(BaseModel):
    claim_id: UUID
    product_id: UUID
    text: str
    evidence_ref: str
    status: Literal["draft", "approved", "revoked"]
    approved_by: UUID | None
    approved_at: datetime | None
    project_revision: int

    @classmethod
    def from_claim(cls, claim, revision):
        return cls(
            **{key: getattr(claim, key) for key in cls.model_fields if key != "project_revision"},
            project_revision=revision,
        )
