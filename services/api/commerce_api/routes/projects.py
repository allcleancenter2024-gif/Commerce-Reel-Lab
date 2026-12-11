from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from commerce_api.application import projects
from commerce_api.persistence.database import get_session
from commerce_api.persistence.models import User
from commerce_api.schemas import ErrorEnvelope, ProjectCreate, ProjectList, ProjectRead
from commerce_api.security.auth import current_user

router = APIRouter(
    prefix="/projects",
    tags=["projects"],
    responses={
        401: {"model": ErrorEnvelope},
        422: {"model": ErrorEnvelope},
        503: {"model": ErrorEnvelope},
    },
)
SessionDep = Annotated[Session, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]


@router.post("", status_code=201, response_model=ProjectRead)
def create_project(payload: ProjectCreate, response: Response, session: SessionDep, user: UserDep):
    project = projects.create_project(session, user.id, payload)
    response.headers["Location"] = f"/projects/{project.id}"
    return project


@router.get("", response_model=ProjectList)
def list_projects(
    session: SessionDep,
    user: UserDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=100000)] = 0,
):
    items, has_more = projects.list_owned_projects(session, user.id, limit, offset)
    return ProjectList(
        items=[ProjectRead.model_validate(item) for item in items],
        limit=limit,
        offset=offset,
        has_more=has_more,
    )


@router.get("/{project_id}", response_model=ProjectRead, responses={404: {"model": ErrorEnvelope}})
def get_project(project_id: UUID, session: SessionDep, user: UserDep):
    return projects.get_owned_project(session, user.id, project_id)
