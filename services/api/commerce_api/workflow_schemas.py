from typing import Literal
from uuid import UUID

from commerce_core.editing import EditingDocument, Template
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt


class RevisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_revision: StrictInt = Field(ge=1)


class DocumentSave(RevisionRequest):
    document: EditingDocument


class DocumentRead(BaseModel):
    model_config = ConfigDict(extra="forbid")
    project_revision: int
    snapshot_id: UUID | None
    document: EditingDocument
    can_undo: bool
    can_redo: bool


class TemplateRequest(RevisionRequest):
    template: Template = "problem_demo_result"
    replace_existing: bool = False


class BuildTimelineRequest(RevisionRequest):
    voice_asset_id: UUID | None = None
    music_asset_id: UUID | None = None


class CutRequest(RevisionRequest):
    start_ms: StrictInt = Field(ge=0)
    end_ms: StrictInt = Field(gt=0)


class ApprovalRequest(RevisionRequest):
    stage: Literal["facts_verified", "storyboard_approved", "qa_passed", "export_approved"]
    checks: dict[str, StrictBool]
    job_id: UUID | None = None


class RenderRequest(RevisionRequest):
    kind: Literal["render"]
    provider: Literal["local"] = "local"
    profile: Literal["vertical-1080p-30"] = "vertical-1080p-30"
    request_key: str = Field(default="default", min_length=1, max_length=100)


class ExportRequest(RevisionRequest):
    job_id: UUID


class CutWordsRequest(RevisionRequest):
    word_ids: list[UUID] = Field(min_length=1, max_length=100)
