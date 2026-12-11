from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session, object_session

from commerce_core.errors import DomainError
from commerce_core.models import Approval, Project


def owned_project(session: Session, owner: UUID, project_id: UUID, *, lock: bool = False):
    query = select(Project).where(Project.id == project_id, Project.owner == owner)
    if lock:
        query = query.with_for_update()
    project = session.scalar(query.execution_options(populate_existing=True))
    if project is None:
        raise DomainError(404, "PROJECT_NOT_FOUND", "Project not found")
    return project


def check_revision(project: Project, expected: int):
    if project.revision != expected:
        raise DomainError(409, "REVISION_CONFLICT", "Project changed; reload the current revision")


def changed(project: Project):
    # Conservative invalidation until later stages implement finer-grained approvals.
    session = object_session(project)
    if session is not None:
        session.execute(
            update(Approval)
            .where(Approval.project_id == project.id, Approval.invalidated_at.is_(None))
            .values(invalidated_at=datetime.now(UTC))
        )
    project.revision += 1
    project.status = "draft"
