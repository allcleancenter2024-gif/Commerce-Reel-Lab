"""Container-side operations. Host orchestration never exposes database credentials."""

import argparse
import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import func, select, text, update
from sqlalchemy.orm import Session

from commerce_core import maintenance, privacy
from commerce_core.backup import BackupError, file_inventory, inspect_archive, write_archive
from commerce_core.capacity import status
from commerce_core.database import engine_from_url
from commerce_core.errors import DomainError
from commerce_core.models import (
    SCHEMA_REVISION,
    Asset,
    Base,
    DocumentSnapshot,
    Job,
    Project,
    RenderArtifact,
    User,
)
from commerce_core.settings import Settings
from commerce_core.storage import safe_path, sha256, verified_asset
from commerce_core.version import VERSION
from commerce_core.workflow import complete_timeline, content_hash, current, references


def in_flight(session):
    return session.scalar(
        select(func.count())
        .select_from(Job)
        .where(Job.status.in_(["submitting", "submitted", "running"]))
    )


def counts(session):
    return {
        name: session.scalar(select(func.count()).select_from(table))
        for name, table in sorted(Base.metadata.tables.items())
    }


def inventory(session, settings):
    if in_flight(session):
        raise DomainError(409, "JOBS_ACTIVE", "Wait for running jobs before taking a backup")
    for asset in session.scalars(select(Asset)):
        verified_asset(settings.storage_root, asset)
    for artifact in session.scalars(select(RenderArtifact)):
        for value in artifact.files.values():
            if sha256(safe_path(settings.storage_root, value["uri"])) != value["hash"]:
                raise BackupError("ARTIFACT_HASH_MISMATCH")
    return {
        "schema_revision": session.scalar(text("SELECT version_num FROM alembic_version")),
        "version": VERSION,
        "created_at": datetime.now(UTC).isoformat(),
        "files": file_inventory(settings.storage_root, exclude_quarantine=True),
        "tables": counts(session),
        "project_ids": [str(identity) for identity in session.scalars(select(Project.id))],
    }


def verify_restore(session, settings, manifest, tombstones):
    if session.scalar(text("SELECT version_num FROM alembic_version")) != SCHEMA_REVISION:
        raise BackupError("RESTORE_SCHEMA_MISMATCH")
    if counts(session) != manifest["inventory"]["tables"]:
        raise BackupError("RESTORE_ROW_COUNTS_MISMATCH")
    expected = manifest["inventory"]["files"]
    actual = file_inventory(settings.storage_root)
    if actual != expected:
        raise BackupError("RESTORE_FILES_MISMATCH")
    for snapshot in session.scalars(select(DocumentSnapshot)):
        if content_hash(snapshot.content) != snapshot.content_hash:
            raise BackupError("RESTORE_SNAPSHOT_HASH_MISMATCH")
    # The isolated rehearsal never reactivates credentials or starts a worker/API.
    session.execute(update(User).values(active=False))
    session.commit()
    applied = []
    for plan in tombstones:
        identity = UUID(plan["project_id"])
        if session.get(Project, identity) is not None:
            restored_plan = privacy.deletion_plan(session, identity, restored=True)
            privacy.erase_project(session, settings, restored_plan)
        else:
            for path in privacy.erasure_files(settings.storage_root, plan):
                path.unlink(missing_ok=True)
        if session.get(Project, identity) is not None:
            raise BackupError("DELETED_PROJECT_RESURRECTED")
        applied.append(str(identity))
    candidates = list(session.scalars(select(Project).order_by(Project.created_at.desc())))
    for project in candidates:
        try:
            _, snapshot, document = current(session, project)
            assets, _ = references(
                session, project, document, ready=True, root=settings.storage_root
            )
            complete_timeline(project, document)
        except DomainError:
            continue
        if snapshot is None:
            continue
        pinned_hash = snapshot.content_hash
        original_hashes = {
            identity: sha256(verified_asset(settings.storage_root, asset))
            for identity, asset in assets.items()
        }
        from commerce_worker.rendering import render

        folder = settings.storage_root.resolve() / "restore-check" / str(uuid4())
        started = time.monotonic()
        _, qa = render(
            settings, document, assets, project.target_duration_ms, folder, lambda: False
        )
        if not qa["passed"]:
            raise BackupError("RESTORE_RENDER_QA_FAILED")
        session.expire_all()
        if session.get(DocumentSnapshot, snapshot.id).content_hash != pinned_hash:
            raise BackupError("RESTORE_EDL_CHANGED")
        if any(
            sha256(verified_asset(settings.storage_root, asset)) != original_hashes[identity]
            for identity, asset in assets.items()
        ):
            raise BackupError("RESTORE_SOURCE_CHANGED")
        return {
            "passed": True,
            "version": VERSION,
            "schema_revision": SCHEMA_REVISION,
            "row_counts_verified": True,
            "archive_files_verified": len(expected),
            "source_hashes_verified": len(assets),
            "snapshot_id": str(snapshot.id),
            "snapshot_hash": pinned_hash,
            "project_revision": project.revision,
            "same_edl_rerender": True,
            "render_qa": qa,
            "rerender_ms": round((time.monotonic() - started) * 1000),
            "disabled_restored_credentials": True,
            "applied_deletions": applied,
        }
    raise BackupError("NO_RENDERABLE_RESTORE_PROJECT")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command",
        choices=[
            "gate-begin",
            "gate-end",
            "status",
            "inventory",
            "archive",
            "extract",
            "verify-restore",
            "cleanup",
            "delete-plan",
            "delete-project",
        ],
    )
    parser.add_argument("--token", type=str)
    parser.add_argument("--project-id", type=UUID)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--plan", type=Path)
    args = parser.parse_args()
    settings = Settings()
    engine = None
    try:
        if args.command == "gate-begin":
            maintenance.begin(settings, args.token)
            result = {"maintenance": True}
        elif args.command == "gate-end":
            maintenance.finish(settings, args.token)
            result = {"maintenance": False}
        elif args.command == "extract":
            bundle = Path("/backup")
            manifest = json.loads((bundle / "manifest.json").read_text())
            with (bundle / "media.tar.gz").open("rb") as source:
                result = inspect_archive(
                    source, manifest["inventory"]["files"], settings.storage_root
                )
            control = Path("/data/control")
            control.mkdir(mode=0o700, parents=True, exist_ok=True)
            (control / "manifest.json").write_text(json.dumps(manifest))
            (control / "tombstones.json").write_bytes(Path("/privacy/tombstones.json").read_bytes())
            if os.getuid() == 0:
                for path in [control, *control.iterdir()]:
                    os.chown(path, 10001, 10001)
                    path.chmod(0o700 if path.is_dir() else 0o600)
                for path in [settings.storage_root, *settings.storage_root.rglob("*")]:
                    os.chown(path, 10001, 10001)
        else:
            engine = engine_from_url(
                settings.database_url.get_secret_value(), settings.db_pool_size
            )
            with Session(engine) as session:
                if args.command not in {"status", "verify-restore"} and not (
                    args.command == "cleanup" and not args.apply
                ):
                    maintenance.require_gate(settings, args.token)
                if args.command == "archive":
                    if in_flight(session):
                        raise BackupError("JOBS_ACTIVE")
                    write_archive(settings.storage_root, sys.stdout.buffer)
                    return
                if args.command == "status":
                    result = {
                        **status(session, settings),
                        "version": VERSION,
                        "in_flight": in_flight(session),
                        "maintenance": maintenance.gate_path(settings).exists(),
                    }
                elif args.command == "inventory":
                    result = inventory(session, settings)
                elif args.command == "cleanup":
                    result = privacy.cleanup(session, settings, apply=args.apply)
                elif args.command == "delete-plan":
                    result = privacy.deletion_plan(session, args.project_id)
                elif args.command == "delete-project":
                    plan = json.loads(args.plan.read_text())
                    if str(args.project_id) != plan["project_id"]:
                        raise BackupError("DELETION_PLAN_MISMATCH")
                    if session.get(Project, args.project_id) is not None:
                        current_plan = privacy.deletion_plan(session, args.project_id)
                        if current_plan["revision"] != plan["revision"]:
                            raise BackupError("DELETION_REVISION_CHANGED")
                    result = privacy.erase_project(session, settings, plan)
                elif args.command == "verify-restore":
                    manifest = json.loads(Path("/data/control/manifest.json").read_text())
                    tombstones = json.loads(Path("/data/control/tombstones.json").read_text())
                    result = verify_restore(session, settings, manifest, tombstones)
        print(json.dumps(result, ensure_ascii=False))
    except (BackupError, DomainError) as error:
        parser.exit(
            1, f"Operation failed: {error.code if isinstance(error, DomainError) else error}\n"
        )
    except Exception:
        parser.exit(1, "Operation failed; inspect configuration and private storage permissions.\n")
    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    main()
