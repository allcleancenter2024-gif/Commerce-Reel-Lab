from uuid import UUID

from commerce_core import jobs, workflow
from commerce_core.revisions import owned_project
from fastapi import APIRouter, Request

from commerce_api.job_schemas import CostSummary, JobCreate, JobRead, ReconcileRequest
from commerce_api.routes.projects import SessionDep, UserDep
from commerce_api.schemas import ErrorEnvelope
from commerce_api.workflow_schemas import RenderRequest

router = APIRouter(
    tags=["jobs"],
    responses={code: {"model": ErrorEnvelope} for code in (401, 404, 409, 422, 429, 503)},
)


@router.post("/projects/{project_id}/jobs", status_code=202, response_model=JobRead)
def enqueue(
    project_id: UUID,
    payload: JobCreate | RenderRequest,
    request: Request,
    session: SessionDep,
    user: UserDep,
):
    if payload.kind == "render":
        return workflow.request_render(
            session, user.id, project_id, payload, request.app.state.settings
        )
    return jobs.enqueue(session, user.id, project_id, payload)


@router.get("/jobs/{job_id}", response_model=JobRead)
def get_job(job_id: UUID, session: SessionDep, user: UserDep):
    return jobs.owned_job(session, user.id, job_id)[1]


@router.post("/jobs/{job_id}/cancel", status_code=202, response_model=JobRead)
def cancel(job_id: UUID, session: SessionDep, user: UserDep):
    return jobs.cancel(session, user.id, job_id)


@router.post("/jobs/{job_id}/reconcile", response_model=JobRead)
def reconcile(job_id: UUID, payload: ReconcileRequest, session: SessionDep, user: UserDep):
    return jobs.reconcile(session, user.id, job_id, payload)


@router.get("/projects/{project_id}/costs", response_model=CostSummary)
def costs(project_id: UUID, session: SessionDep, user: UserDep):
    return jobs.totals(session, owned_project(session, user.id, project_id))


@router.get("/projects/{project_id}/jobs", response_model=list[JobRead])
def list_jobs(project_id: UUID, session: SessionDep, user: UserDep):
    from commerce_core.models import Job
    from sqlalchemy import select

    owned_project(session, user.id, project_id)
    return list(
        session.scalars(
            select(Job)
            .where(Job.project_id == project_id)
            .order_by(Job.created_at.desc())
            .limit(100)
        )
    )
