import hashlib
import json
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from commerce_core.errors import DomainError
from commerce_core.models import AuditEvent, CostEntry, Job, Outbox, Project
from commerce_core.providers import MockProvider
from commerce_core.revisions import check_revision, owned_project

FINAL = {"succeeded", "failed", "cancelled"}


def ledger(session, project, job, kind, amount):
    session.add(
        CostEntry(
            project_id=project.id,
            job_id=job.id,
            currency=project.currency,
            kind=kind,
            amount_minor=amount,
            source=job.cost_source,
        )
    )


def totals(session, project):
    reserved, actual, uncertain = session.execute(
        select(
            func.coalesce(func.sum(Job.reserved_cost), 0),
            func.coalesce(func.sum(Job.actual_cost), 0),
            func.coalesce(
                func.sum(Job.reserved_cost).filter(Job.status == "submission_unknown"), 0
            ),
        ).where(Job.project_id == project.id)
    ).one()
    return {
        "budget_limit_minor": project.budget_limit_minor,
        "currency": project.currency,
        "reserved_minor": int(reserved),
        "actual_minor": int(actual),
        "uncertain_reserved_minor": int(uncertain),
        "available_minor": project.budget_limit_minor - int(reserved) - int(actual),
        "cost_source": "mock",
    }


def enqueue(session: Session, owner: UUID, project_id: UUID, payload):
    project = owned_project(session, owner, project_id, lock=True)
    check_revision(project, payload.expected_revision)
    data = payload.model_dump(exclude={"expected_revision"})
    request_hash = hashlib.sha256(
        json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    existing = session.scalar(
        select(Job).where(
            Job.project_id == project_id,
            Job.revision == project.revision,
            Job.kind == payload.kind,
            Job.request_hash == request_hash,
        )
    )
    if existing is not None:
        session.commit()
        return existing
    if session.scalar(
        select(Job.id)
        .where(Job.project_id == project_id, Job.status == "submission_unknown")
        .limit(1)
    ):
        raise DomainError(409, "SUBMISSION_UNKNOWN", "Resolve uncertain submission before new jobs")
    active = session.scalar(
        select(func.count())
        .select_from(Job)
        .where(Job.project_id == project_id, Job.status.not_in(FINAL))
    )
    if active >= 3:
        raise DomainError(429, "JOB_CAPACITY_EXCEEDED", "Project job capacity reached")
    estimate = MockProvider().estimate(data)
    if totals(session, project)["available_minor"] < estimate:
        raise DomainError(409, "BUDGET_EXCEEDED", "Insufficient unreserved budget")
    job = Job(
        project_id=project_id,
        revision=project.revision,
        kind=payload.kind,
        provider="mock",
        model="mock-probe-v1",
        request_hash=request_hash,
        input_data=data,
        status="queued",
        reserved_cost=estimate,
    )
    session.add(job)
    session.flush()
    job.input_data = {**data, "operation_key": str(job.id)}
    ledger(session, project, job, "reserve", estimate)
    session.add(Outbox(job_id=job.id))
    session.commit()
    return job


def owned_job(session, owner, job_id, *, lock=False):
    identity = session.execute(select(Job.project_id).where(Job.id == job_id)).scalar_one_or_none()
    if identity is None:
        raise DomainError(404, "JOB_NOT_FOUND", "Job not found")
    # Always project -> job lock order for cancellation, settlement, and reconciliation.
    try:
        project = owned_project(session, owner, identity, lock=lock)
    except DomainError:
        raise DomainError(404, "JOB_NOT_FOUND", "Job not found") from None
    query = select(Job).where(Job.id == job_id)
    if lock:
        query = query.with_for_update()
    return project, session.scalar(query.execution_options(populate_existing=True))


def settle(session, project: Project, job: Job, status: str, actual: int):
    if job.actual_cost is not None:
        return
    if status not in FINAL or actual < 0 or actual > job.reserved_cost:
        raise DomainError(409, "INVALID_SETTLEMENT", "Settlement exceeds reserved amount")
    ledger(session, project, job, "release", job.reserved_cost)
    ledger(session, project, job, "settle", actual)
    job.reserved_cost = 0
    job.reserved_storage_bytes = 0
    job.actual_cost = actual
    job.status = status
    job.lease_token = None
    job.lease_expires_at = None


def cancel(session, owner, job_id):
    project, job = owned_job(session, owner, job_id, lock=True)
    if job.status not in FINAL:
        job.cancel_requested = True
        if job.status == "queued":
            settle(session, project, job, "cancelled", 0)
            if job.kind == "render" and job.revision == project.revision:
                project.status = "storyboard_approved"
    session.commit()
    return job


def reconcile(session, owner, job_id, payload):
    project, job = owned_job(session, owner, job_id, lock=True)
    if job.status != "submission_unknown":
        raise DomainError(409, "NOT_UNCERTAIN", "Only uncertain submissions can be reconciled")
    settle(session, project, job, payload.status, payload.actual_cost)
    job.error_code = None
    session.add(
        AuditEvent(
            project_id=project.id,
            revision=project.revision,
            actor=owner,
            kind="job.reconciled",
            entity_id=job.id,
            details={
                "evidence_ref": payload.evidence_ref,
                "reason": payload.reason,
                "status": payload.status,
                "actual_cost": payload.actual_cost,
                "source": "mock",
            },
        )
    )
    session.commit()
    return job
