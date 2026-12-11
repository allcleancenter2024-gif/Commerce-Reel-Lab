"""Conservative disk reservations and sanitized operational measurements."""

import shutil
from datetime import UTC, datetime
from pathlib import Path
from statistics import median

from sqlalchemy import func, select, text

from commerce_core.backup import regular_files
from commerce_core.errors import DomainError
from commerce_core.models import AuditEvent, Job, Project


def storage_usage(session, settings, project_id=None):
    root = settings.storage_root.resolve()
    job_ids = set()
    if project_id is not None:
        job_ids = {
            str(identity)
            for identity in session.scalars(select(Job.id).where(Job.project_id == project_id))
        }
    total = 0
    for path in regular_files(root):
        parts = path.relative_to(root).parts
        if project_id is None or (
            len(parts) > 1
            and (
                (parts[0] == "originals" and parts[1] == str(project_id))
                or (parts[0] == "renders" and parts[1] in job_ids)
            )
        ):
            try:
                total += path.stat().st_size
            except FileNotFoundError:
                # A quarantined upload may have just moved to its permanent path.
                continue
    return total


def free_bytes(root):
    path = Path(root).resolve()
    while not path.exists():
        path = path.parent
    return shutil.disk_usage(path).free


def ensure_storage(session, project, settings, reservation=0):
    # Callers hold their project lock, then this global storage admission lock.
    session.execute(text("SELECT pg_advisory_xact_lock(73184622)"))
    reserved = int(session.scalar(select(func.coalesce(func.sum(Job.reserved_storage_bytes), 0))))
    local = int(
        session.scalar(
            select(func.coalesce(func.sum(Job.reserved_storage_bytes), 0)).where(
                Job.project_id == project.id
            )
        )
    )
    if storage_usage(session, settings) + reserved + reservation > settings.max_storage_bytes:
        raise DomainError(409, "STORAGE_QUOTA_EXCEEDED", "Global storage capacity reached")
    if (
        storage_usage(session, settings, project.id) + local + reservation
        > settings.max_project_total_bytes
    ):
        raise DomainError(409, "STORAGE_QUOTA_EXCEEDED", "Project storage capacity reached")
    if free_bytes(settings.storage_root) < settings.min_free_storage_bytes + reservation:
        raise DomainError(
            503, "STORAGE_PRESSURE", "Insufficient free disk space for this operation"
        )


def status(session, settings):
    jobs = list(session.scalars(select(Job)))
    projects = list(session.scalars(select(Project)))
    reviewed = set(
        session.scalars(select(AuditEvent.entity_id).where(AuditEvent.kind == "job.reconciled"))
    )
    counts = {}
    alerts = []
    now = datetime.now(UTC)
    latencies = []
    for job in jobs:
        counts[job.status] = counts.get(job.status, 0) + 1
        if job.status == "submission_unknown" or (
            job.status == "failed" and job.id not in reviewed
        ):
            alerts.append(
                {
                    "code": "JOB_FAILED" if job.status == "failed" else "SUBMISSION_UNKNOWN",
                    "job_id": str(job.id),
                    "error_code": job.error_code,
                }
            )
        if job.status not in {
            "queued",
            "succeeded",
            "failed",
            "cancelled",
            "submission_unknown",
        } and (job.lease_expires_at is None or job.lease_expires_at < now):
            alerts.append({"code": "STALE_JOB", "job_id": str(job.id)})
        if job.result and isinstance(job.result.get("latency_ms"), int):
            latencies.append(job.result["latency_ms"])
    for project in projects:
        jobs_for_project = [job for job in jobs if job.project_id == project.id]
        committed = sum(job.reserved_cost + (job.actual_cost or 0) for job in jobs_for_project)
        if project.budget_limit_minor and committed * 100 >= project.budget_limit_minor * 80:
            alerts.append(
                {"code": "BUDGET_HIGH", "project_id": str(project.id), "cost_source": "mock"}
            )
    used, available = storage_usage(session, settings), free_bytes(settings.storage_root)
    if used * 100 >= settings.max_storage_bytes * 80:
        alerts.append({"code": "STORAGE_HIGH"})
    if available < settings.min_free_storage_bytes:
        alerts.append({"code": "DISK_LOW"})
    samples = sorted(latencies)
    return {
        "jobs": counts,
        "projects": len(projects),
        "storage_bytes": used,
        "free_bytes": available,
        "reserved_storage_bytes": sum(job.reserved_storage_bytes for job in jobs),
        "latency": {
            "samples": len(samples),
            "p50_ms": median(samples) if samples else None,
            "p95_ms": samples[max(0, (len(samples) * 95 + 99) // 100 - 1)] if samples else None,
        },
        "alerts": alerts,
    }
