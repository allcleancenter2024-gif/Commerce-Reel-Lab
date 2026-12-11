"""Lease-fenced local jobs; local failures never imply uncertain paid submission."""

import time
from datetime import UTC, datetime
from uuid import UUID

from commerce_core.capacity import ensure_storage
from commerce_core.editing import EditingDocument, scaffold
from commerce_core.errors import DomainError
from commerce_core.jobs import settle
from commerce_core.models import DocumentSnapshot, Job, RenderArtifact
from commerce_core.settings import Settings
from commerce_core.workflow import (
    complete_timeline,
    content_hash,
    current,
    references,
    save_snapshot,
    valid_approval,
)
from sqlalchemy.orm import Session

from commerce_worker.rendering import RenderCancelled, render


def execute(engine, ticket, lock_owned, settings=None):
    started = time.monotonic()
    settings = settings or Settings()
    try:
        with Session(engine) as session:
            project, job = lock_owned(session, ticket)
            if job is None:
                return
            if job.cancel_requested:
                settle(session, project, job, "cancelled", 0)
                session.commit()
                return
            if project.revision != job.revision:
                raise DomainError(409, "REVISION_CONFLICT", "Project changed before local work")
            if job.kind == "storyboard_template":
                document = scaffold(job.input_data["template"], project.target_duration_ms)
                save_snapshot(session, project, document, project.owner)
                settle(session, project, job, "succeeded", 0)
                job.result = {
                    "latency_ms": round((time.monotonic() - started) * 1000),
                    "local": True,
                    "kind": job.kind,
                    "project_revision": project.revision,
                }
                session.commit()
                return
            if job.kind == "media_analysis":
                session.rollback()
                from commerce_worker.analysis import execute as analyze

                analyze(engine, ticket, lock_owned, settings)
                return
            if job.kind != "render":
                raise DomainError(422, "LOCAL_KIND_UNSUPPORTED", "Unknown local task")
            snapshot = session.get(DocumentSnapshot, UUID(job.input_data["snapshot_id"]))
            if (
                snapshot is None
                or snapshot.project_id != project.id
                or snapshot.revision != job.revision
                or content_hash(snapshot.content) != snapshot.content_hash
            ):
                raise DomainError(409, "DOCUMENT_CORRUPT", "Pinned snapshot is unavailable")
            document = EditingDocument.model_validate(snapshot.content)
            assets, _ = references(
                session, project, document, ready=True, root=settings.storage_root
            )
            complete_timeline(project, document)
            valid_approval(session, project, "facts_verified")
            valid_approval(session, project, "storyboard_approved")
            # Recheck disk reservations when a queued/retried render actually starts.
            ensure_storage(session, project, settings)
            snapshot_id, duration = snapshot.id, project.target_duration_ms
            for asset in assets.values():
                session.expunge(asset)
            job.status = "running"
            job.operation_id = "local:" + str(job.id)
            session.commit()

        def cancelled():
            with Session(engine) as check:
                row = check.get(Job, ticket["id"])
                return (
                    row is None
                    or row.cancel_requested
                    or row.lease_token != ticket["token"]
                    or row.lease_expires_at is None
                    or row.lease_expires_at <= datetime.now(UTC)
                )

        folder = (
            settings.storage_root.resolve() / "renders" / str(ticket["id"]) / str(ticket["token"])
        )
        files, qa = render(settings, document, assets, duration, folder, cancelled)
        with Session(engine) as session:
            project, job = lock_owned(session, ticket)
            if job is None:
                return
            if job.cancel_requested:
                settle(session, project, job, "cancelled", 0)
                session.commit()
                return
            # Recheck the source rights even when the result has become historical.
            references(session, project, document, ready=True, root=settings.storage_root)
            if not qa["passed"]:
                raise DomainError(422, "RENDER_QA_FAILED", "Technical output checks failed")
            artifact = RenderArtifact(
                job_id=job.id,
                project_id=project.id,
                revision=job.revision,
                snapshot_id=snapshot_id,
                files=files,
                qa=qa,
                source_hashes={str(key): value.hash for key, value in assets.items()},
            )
            session.add(artifact)
            session.flush()
            settle(session, project, job, "succeeded", 0)
            job.result = {
                "latency_ms": round((time.monotonic() - started) * 1000),
                "local": True,
                "kind": "render",
                "artifact_id": str(artifact.id),
                "qa": qa,
            }
            head, _, _ = current(session, project)
            if project.revision == job.revision and head and head.snapshot_id == snapshot_id:
                project.status = "rendered"
            session.commit()
    except Exception as error:
        with Session(engine) as session:
            project, job = lock_owned(session, ticket)
            if job is not None:
                status = "cancelled" if isinstance(error, RenderCancelled) else "failed"
                settle(session, project, job, status, 0)
                job.error_code = (
                    error.code if isinstance(error, DomainError) else "LOCAL_WORK_FAILED"
                )
                if job.kind == "render" and project.revision == job.revision:
                    project.status = "storyboard_approved"
                session.commit()
