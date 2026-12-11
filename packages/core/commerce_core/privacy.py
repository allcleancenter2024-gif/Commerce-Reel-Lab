"""Offline project erasure and age-qualified orphan cleanup."""

from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from sqlalchemy import delete, select

from commerce_core.backup import regular_files
from commerce_core.errors import DomainError
from commerce_core.jobs import FINAL
from commerce_core.models import (
    Approval,
    Asset,
    AuditEvent,
    Claim,
    CostEntry,
    DocumentHead,
    DocumentSnapshot,
    Export,
    Job,
    Outbox,
    Product,
    Project,
    RenderArtifact,
)


def deletion_plan(session, project_id, *, restored=False):
    project_id = UUID(str(project_id))
    project = session.get(Project, project_id)
    if project is None:
        raise DomainError(404, "PROJECT_NOT_FOUND", "Project not found")
    jobs = list(session.scalars(select(Job).where(Job.project_id == project_id)))
    if not restored and any(job.status not in FINAL for job in jobs):
        raise DomainError(
            409, "JOBS_UNRESOLVED", "Resolve active or uncertain jobs before deletion"
        )
    return {
        "project_id": str(project_id),
        "revision": project.revision,
        "job_ids": [str(job.id) for job in jobs],
        "created_at": datetime.now(UTC).isoformat(),
    }


def erasure_files(root, plan):
    root = root.resolve()
    project_id = str(UUID(plan["project_id"]))
    targets = [root / "originals" / project_id, root / "quarantine" / project_id]
    targets += [root / "renders" / str(UUID(identity)) for identity in plan["job_ids"]]
    result = []
    for target in targets:
        if target.is_symlink() or not target.resolve().is_relative_to(root):
            raise DomainError(409, "STORAGE_BOUNDARY", "Unsafe erasure target")
        result.extend(regular_files(target))
    return result


def erase_project(session, settings, plan):
    project_id = UUID(plan["project_id"])
    requested = {UUID(identity) for identity in plan["job_ids"]}
    actual = set(session.scalars(select(Job.id).where(Job.project_id == project_id)))
    if session.get(Project, project_id) is not None and requested != actual:
        raise DomainError(409, "DELETION_PLAN_MISMATCH", "Project job references changed")
    if session.scalar(
        select(Job.id).where(Job.id.in_(requested), Job.project_id != project_id).limit(1)
    ):
        raise DomainError(409, "DELETION_PLAN_MISMATCH", "Plan crosses a project boundary")
    files = erasure_files(settings.storage_root, plan)  # Validate all paths before DB mutation.
    identities = [UUID(identity) for identity in plan["job_ids"]]
    # Only this project's rows are removed, in foreign-key order.
    for model in (Export, Approval, RenderArtifact, DocumentHead, DocumentSnapshot, CostEntry):
        session.execute(delete(model).where(model.project_id == project_id))
    session.execute(delete(Outbox).where(Outbox.job_id.in_(identities)))
    for model in (Job, AuditEvent, Claim, Product, Asset):
        session.execute(delete(model).where(model.project_id == project_id))
    session.execute(delete(Project).where(Project.id == project_id))
    session.commit()
    for path in files:
        path.unlink(missing_ok=True)
    # Empty directories contain no private data; leave nonempty unexpected paths for audit.
    return {"project_id": str(project_id), "removed_files": len(files), "deleted": True}


def cleanup(session, settings, *, apply=False, older_than_hours=24):
    if older_than_hours < 24:
        raise DomainError(
            422, "RETENTION_TOO_SHORT", "Orphan grace period must be at least 24 hours"
        )
    root = settings.storage_root.resolve()
    referenced = {Path(asset.uri).resolve() for asset in session.scalars(select(Asset))}
    for artifact in session.scalars(select(RenderArtifact)):
        for value in artifact.files.values():
            path = Path(value["uri"])
            referenced.add((path if path.is_absolute() else root / path).resolve())
    for job in session.scalars(
        select(Job).where(Job.kind == "media_analysis", Job.status == "succeeded")
    ):
        for value in (job.result or {}).get("files", {}).values():
            path = Path(value["uri"])
            referenced.add((path if path.is_absolute() else root / path).resolve())
    active = {str(job.id) for job in session.scalars(select(Job).where(Job.status.not_in(FINAL)))}
    cutoff = datetime.now(UTC).timestamp() - older_than_hours * 3600
    candidates = []
    for path in regular_files(root):
        parts = path.relative_to(root).parts
        if parts[0] not in {"originals", "renders", "quarantine"}:
            continue
        if path.resolve() in referenced or path.stat().st_mtime > cutoff:
            continue
        if parts[0] == "renders" and len(parts) > 1 and parts[1] in active:
            continue
        candidates.append(path)
    size = sum(path.stat().st_size for path in candidates)
    if apply:
        for path in candidates:
            if not path.resolve().is_relative_to(root) or path.is_symlink():
                raise DomainError(409, "STORAGE_BOUNDARY", "Unsafe cleanup target")
            path.unlink()
    return {
        "dry_run": not apply,
        "files": len(candidates),
        "bytes": size,
        "grace_hours": older_than_hours,
    }
