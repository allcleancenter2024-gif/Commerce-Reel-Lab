from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from commerce_api.errors import ApiError
from commerce_api.persistence.models import Project
from commerce_api.schemas import ProjectCreate


def create_project(session: Session, owner: UUID, payload: ProjectCreate) -> Project:
    project = Project(owner=owner, **payload.model_dump())
    session.add(project)
    session.commit()
    session.refresh(project)
    return project


def get_owned_project(session: Session, owner: UUID, project_id: UUID) -> Project:
    project = session.scalar(
        select(Project).where(Project.id == project_id, Project.owner == owner)
    )
    if project is None:
        raise ApiError(404, "PROJECT_NOT_FOUND", "Project not found")
    return project


def list_owned_projects(session: Session, owner: UUID, limit: int, offset: int):
    projects = list(
        session.scalars(
            select(Project)
            .where(Project.owner == owner)
            .order_by(Project.created_at.desc(), Project.id.desc())
            .limit(limit + 1)
            .offset(offset)
        )
    )
    return projects[:limit], len(projects) > limit
