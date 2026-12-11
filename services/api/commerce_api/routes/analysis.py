from typing import Literal
from uuid import UUID

from commerce_core import media_analysis
from fastapi import APIRouter, Request
from fastapi.responses import FileResponse

from commerce_api.analysis_schemas import AnalysisRequest, ApplySilenceRequest
from commerce_api.job_schemas import JobRead
from commerce_api.routes.projects import SessionDep, UserDep
from commerce_api.schemas import ErrorEnvelope
from commerce_api.workflow_schemas import DocumentRead

router = APIRouter(
    tags=["analysis"],
    responses={code: {"model": ErrorEnvelope} for code in (401, 404, 409, 422, 429, 503)},
)


@router.post(
    "/projects/{project_id}/assets/{asset_id}/analysis", status_code=202, response_model=JobRead
)
def analyze(
    project_id: UUID,
    asset_id: UUID,
    payload: AnalysisRequest,
    request: Request,
    session: SessionDep,
    user: UserDep,
):
    return media_analysis.request_analysis(
        session, user.id, project_id, asset_id, payload, request.app.state.settings
    )


@router.post("/projects/{project_id}/analysis/{job_id}/apply-silence", response_model=DocumentRead)
def apply_silence(
    project_id: UUID,
    job_id: UUID,
    payload: ApplySilenceRequest,
    request: Request,
    session: SessionDep,
    user: UserDep,
):
    return media_analysis.apply_silence(
        session, user.id, project_id, job_id, payload, request.app.state.settings
    )


@router.get("/projects/{project_id}/analysis/{job_id}/files/{kind}")
def analysis_file(
    project_id: UUID,
    job_id: UUID,
    kind: Literal["proxy", "thumbnail"],
    request: Request,
    session: SessionDep,
    user: UserDep,
):
    path, mime = media_analysis.preview_file(
        session, user.id, project_id, job_id, kind, request.app.state.settings
    )
    return FileResponse(path, media_type=mime)
