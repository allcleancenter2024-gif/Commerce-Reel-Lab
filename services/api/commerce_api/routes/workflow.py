from typing import Literal
from uuid import UUID

from commerce_core import workflow
from commerce_core.models import Approval, RenderArtifact
from commerce_core.revisions import owned_project
from fastapi import APIRouter, Request
from fastapi.responses import FileResponse
from sqlalchemy import select

from commerce_api.job_schemas import JobRead
from commerce_api.routes.projects import SessionDep, UserDep
from commerce_api.schemas import ErrorEnvelope
from commerce_api.workflow_schemas import (
    ApprovalRequest,
    BuildTimelineRequest,
    CutRequest,
    CutWordsRequest,
    DocumentRead,
    DocumentSave,
    ExportRequest,
    RevisionRequest,
    TemplateRequest,
)

router = APIRouter(
    tags=["editing"],
    responses={code: {"model": ErrorEnvelope} for code in (401, 404, 409, 422, 429, 503)},
)


@router.get("/projects/{project_id}/storyboard", response_model=DocumentRead)
@router.get("/projects/{project_id}/timeline", response_model=DocumentRead)
def document(project_id: UUID, session: SessionDep, user: UserDep):
    return workflow.view(session, owned_project(session, user.id, project_id))


@router.post("/projects/{project_id}/storyboard", status_code=202, response_model=JobRead)
def template(project_id: UUID, payload: TemplateRequest, session: SessionDep, user: UserDep):
    return workflow.request_template(session, user.id, project_id, payload)


@router.patch("/projects/{project_id}/storyboard", response_model=DocumentRead)
@router.patch("/projects/{project_id}/timeline", response_model=DocumentRead)
def save(project_id: UUID, payload: DocumentSave, session: SessionDep, user: UserDep):
    return workflow.save(session, user.id, project_id, payload)


@router.post("/projects/{project_id}/timeline/from-storyboard", response_model=DocumentRead)
def build(project_id: UUID, payload: BuildTimelineRequest, session: SessionDep, user: UserDep):
    return workflow.build_timeline(session, user.id, project_id, payload)


@router.post("/projects/{project_id}/timeline/cut", response_model=DocumentRead)
def cut(project_id: UUID, payload: CutRequest, session: SessionDep, user: UserDep):
    return workflow.cut(session, user.id, project_id, payload)


@router.post("/projects/{project_id}/timeline/undo", response_model=DocumentRead)
def undo(project_id: UUID, payload: RevisionRequest, session: SessionDep, user: UserDep):
    return workflow.history(session, user.id, project_id, payload, "undo")


@router.post("/projects/{project_id}/timeline/redo", response_model=DocumentRead)
def redo(project_id: UUID, payload: RevisionRequest, session: SessionDep, user: UserDep):
    return workflow.history(session, user.id, project_id, payload, "redo")


@router.post("/projects/{project_id}/approve")
def approve(
    project_id: UUID, payload: ApprovalRequest, request: Request, session: SessionDep, user: UserDep
):
    return workflow.approve(session, user.id, project_id, payload, request.app.state.settings)


@router.get("/projects/{project_id}/approvals")
def approvals(project_id: UUID, session: SessionDep, user: UserDep):
    project = owned_project(session, user.id, project_id)
    rows = session.scalars(
        select(Approval).where(
            Approval.project_id == project.id,
            Approval.revision == project.revision,
            Approval.invalidated_at.is_(None),
        )
    )
    return [
        {
            "stage": row.stage,
            "revision": row.revision,
            "actor": row.actor,
            "timestamp": row.timestamp,
            "checks": row.checks,
            "job_id": row.job_id,
        }
        for row in rows
    ]


@router.get("/projects/{project_id}/renders")
def renders(project_id: UUID, session: SessionDep, user: UserDep):
    project = owned_project(session, user.id, project_id)
    rows = session.scalars(
        select(RenderArtifact)
        .where(RenderArtifact.project_id == project.id)
        .order_by(RenderArtifact.created_at.desc())
        .limit(50)
    )
    return [
        {
            "job_id": row.job_id,
            "revision": row.revision,
            "current": row.revision == project.revision,
            "qa": row.qa,
            "created_at": row.created_at,
        }
        for row in rows
    ]


@router.get("/projects/{project_id}/renders/{job_id}/preview")
def preview(project_id: UUID, job_id: UUID, request: Request, session: SessionDep, user: UserDep):
    path = workflow.preview_file(session, user.id, project_id, job_id, request.app.state.settings)
    return FileResponse(path, media_type="video/mp4")


@router.post("/projects/{project_id}/exports", status_code=201)
def export(
    project_id: UUID, payload: ExportRequest, request: Request, session: SessionDep, user: UserDep
):
    return workflow.create_export(session, user.id, project_id, payload, request.app.state.settings)


@router.get("/projects/{project_id}/exports/{export_id}")
def download(
    project_id: UUID,
    export_id: UUID,
    request: Request,
    session: SessionDep,
    user: UserDep,
    format: Literal["mp4", "srt", "txt"] = "mp4",
):
    path = workflow.export_file(
        session, user.id, project_id, export_id, format, request.app.state.settings
    )
    types = {"mp4": "video/mp4", "srt": "application/x-subrip", "txt": "text/plain"}
    return FileResponse(
        path, media_type=types[format], filename=f"commerce-reel-{export_id}.{format}"
    )


@router.post("/projects/{project_id}/timeline/cut-source", response_model=DocumentRead)
def cut_source(project_id: UUID, payload: CutWordsRequest, session: SessionDep, user: UserDep):
    return workflow.cut_words(session, user.id, project_id, payload)
