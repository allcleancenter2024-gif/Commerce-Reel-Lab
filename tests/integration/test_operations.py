import os
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from commerce_core import maintenance, privacy
from commerce_core.capacity import status
from commerce_core.errors import DomainError
from commerce_core.models import Asset, Job, Project
from commerce_core.telemetry import emit
from commerce_core.workflow import CHECKS
from commerce_worker.runner import run_once
from sqlalchemy import select
from sqlalchemy.orm import Session
from test_editing import auth, setup

pytestmark = pytest.mark.integration


def test_maintenance_blocks_writes_and_worker_but_not_reads(client, identities):
    owner = identities[0]
    token = str(uuid4())
    maintenance.begin(client.app.state.settings, token)
    try:
        response = client.post(
            "/projects",
            headers=auth(owner),
            json={"target_duration_ms": 15000, "budget_limit_minor": 0, "currency": "KRW"},
        )
        assert response.status_code == 503 and response.json()["error"]["code"] == "MAINTENANCE"
        assert client.get("/projects", headers=auth(owner)).status_code == 200
        assert not run_once(client.app.state.engine, settings=client.app.state.settings)
    finally:
        maintenance.finish(client.app.state.settings, token)


def approved_project(client, identities):
    owner = identities[0]
    pid, base, rev, post, asset = setup(client, owner)
    for stage in ("facts_verified", "storyboard_approved"):
        post("/approve", {"stage": stage, "checks": dict.fromkeys(CHECKS[stage], True)})
    return owner, pid, base, rev, post, asset


def test_storage_reservation_admission_release_and_cpu_slot(client, identities):
    owner, pid, base, rev, post, _ = approved_project(client, identities)
    settings = client.app.state.settings
    settings.max_project_total_bytes = 1
    response = client.post(
        base + "/jobs", headers=auth(owner), json={"expected_revision": rev(), "kind": "render"}
    )
    assert response.status_code == 409
    settings.max_project_total_bytes = 2147483648
    job = post("/jobs", {"kind": "render"})
    with Session(client.app.state.engine) as session:
        stored = session.get(Job, UUID(job["id"]))
        assert stored.reserved_storage_bytes == settings.render_reservation_bytes
    from sqlalchemy import text

    with client.app.state.engine.connect() as blocker:
        blocker.execute(text("SELECT pg_advisory_lock(73184621)"))
        blocker.commit()
        assert run_once(client.app.state.engine, settings=settings)
        with Session(client.app.state.engine) as session:
            pending = session.get(Job, UUID(job["id"]))
            assert pending.status == "queued" and pending.attempt == 0
        blocker.execute(text("SELECT pg_advisory_unlock(73184621)"))
        blocker.commit()
    response = client.post("/jobs/" + job["id"] + "/cancel", headers=auth(owner))
    assert response.json()["status"] == "cancelled"
    with Session(client.app.state.engine) as session:
        assert session.get(Job, UUID(job["id"])).reserved_storage_bytes == 0
    another = post("/jobs", {"kind": "render", "request_key": "capacity-change"})
    settings.max_project_total_bytes = 1
    assert run_once(client.app.state.engine, settings=settings)
    failed = client.get("/jobs/" + another["id"], headers=auth(owner)).json()
    assert failed["status"] == "failed" and failed["error_code"] == "STORAGE_QUOTA_EXCEEDED"
    assert failed["reserved_storage_bytes"] == 0
    settings.max_project_total_bytes = 2147483648


def test_erasure_and_orphan_cleanup_preserve_referenced_sources(client, identities):
    pid, _, _, _, _ = setup(client, identities[0])
    settings = client.app.state.settings
    root = settings.storage_root
    stale = root / "quarantine" / "old.part"
    stale.parent.mkdir(exist_ok=True)
    stale.write_bytes(b"abandoned")
    old = (datetime.now(UTC) - timedelta(hours=25)).timestamp()
    os.utime(stale, (old, old))
    with Session(client.app.state.engine) as session:
        asset = session.scalar(select(Asset).where(Asset.project_id == UUID(pid)))
        from pathlib import Path

        source = Path(asset.uri)
        os.utime(source, (old, old))
        assert privacy.cleanup(session, settings)["files"] == 1
        privacy.cleanup(session, settings, apply=True)
        assert not stale.exists() and source.exists()
        scoped = root / "quarantine" / pid
        scoped.mkdir(parents=True, exist_ok=True)
        (scoped / "unfinished.part").write_bytes(b"private upload")
        plan = privacy.deletion_plan(session, pid)
        result = privacy.erase_project(session, settings, plan)
        assert (
            result["deleted"] and not source.exists() and not (scoped / "unfinished.part").exists()
        )
        assert session.get(Project, UUID(pid)) is None
        # A durable operator plan makes a partially completed deletion retryable.
        assert privacy.erase_project(session, settings, plan)["deleted"]


def test_unknown_job_blocks_erasure_and_emits_sanitized_alert(client, identities):
    owner = identities[0]
    response = client.post(
        "/projects",
        headers=auth(owner),
        json={"target_duration_ms": 15000, "budget_limit_minor": 10, "currency": "KRW"},
    )
    pid = response.json()["id"]
    client.post(
        "/projects/" + pid + "/jobs",
        headers=auth(owner),
        json={"expected_revision": 1, "scenario": "response_lost"},
    )
    run_once(client.app.state.engine)
    with Session(client.app.state.engine) as session:
        with pytest.raises(DomainError):
            privacy.deletion_plan(session, pid)
        report = status(session, client.app.state.settings)
        assert any(item["code"] == "SUBMISSION_UNKNOWN" for item in report["alerts"])
        assert report["reserved_storage_bytes"] == 0


def test_telemetry_does_not_emit_extra_sensitive_fields(monkeypatch):
    import io
    import logging

    stream = io.StringIO()
    logger = logging.getLogger("commerce.events")
    with monkeypatch.context() as patch:
        patch.setattr(logger, "handlers", [logging.StreamHandler(stream)])
        patch.setattr(logger, "level", logging.INFO)
        emit(
            "test",
            request_id="safe-id",
            status=200,
            authorization="secret-key",
            body="private-text",
        )
    captured = stream.getvalue()
    assert "safe-id" in captured
    assert "secret-key" not in captured and "private-text" not in captured


def test_restore_reopens_same_edl_and_applies_deletion_tombstone(client, identities):
    from commerce_core.models import User
    from commerce_core.operations import inventory, verify_restore
    from commerce_core.workflow import current

    owner = identities[0]
    survivor, _, _, _, _ = setup(client, owner)
    deleted, _, _, _, _ = setup(client, owner)
    settings = client.app.state.settings
    with Session(client.app.state.engine) as session:
        manifest = {"inventory": inventory(session, settings)}
        project = session.get(Project, UUID(survivor))
        before = current(session, project)[1].content_hash
        plan = privacy.deletion_plan(session, deleted)
        proof = verify_restore(session, settings, manifest, [plan])
        assert proof["passed"] and proof["same_edl_rerender"]
        assert proof["snapshot_hash"] == before
        assert proof["applied_deletions"] == [deleted]
        assert session.get(Project, UUID(deleted)) is None
        assert all(not value for value in session.scalars(select(User.active)))


@pytest.mark.parametrize("case", ["quota", "timeout"])
def test_ffmpeg_process_is_stopped_at_resource_boundary(client, tmp_path, case):
    import time

    from commerce_worker.rendering import command

    settings = client.app.state.settings
    settings.min_free_storage_bytes = 0
    settings.max_render_workspace_bytes = 1048576 if case == "quota" else 536870912
    folder = tmp_path / "render-boundary"
    folder.mkdir()
    deadline = time.monotonic() + (30 if case == "quota" else -1)
    with pytest.raises(DomainError) as failure:
        command(
            settings,
            [
                "-f",
                "lavfi",
                "-i",
                "testsrc2=size=1080x1920:rate=30",
                "-t",
                "5",
                "-an",
                "-c:v",
                "rawvideo",
                "-f",
                "nut",
                "bounded.nut",
            ],
            folder,
            lambda: False,
            deadline,
        )
    assert failure.value.code == ("RENDER_STORAGE_LIMIT" if case == "quota" else "RENDER_TIMEOUT")


def test_local_dispatch_error_never_creates_uncertain_submission(client, identities, monkeypatch):
    from commerce_worker import local

    owner = identities[0]
    response = client.post(
        "/projects",
        headers=auth(owner),
        json={"target_duration_ms": 15000, "budget_limit_minor": 0, "currency": "KRW"},
    )
    pid = response.json()["id"]
    response = client.post(
        "/projects/" + pid + "/storyboard", headers=auth(owner), json={"expected_revision": 1}
    )
    job_id = response.json()["id"]

    def fail(*args):
        raise RuntimeError("synthetic dispatch failure")

    monkeypatch.setattr(local, "execute", fail)
    assert run_once(client.app.state.engine, settings=client.app.state.settings)
    result = client.get("/jobs/" + job_id, headers=auth(owner)).json()
    assert result["status"] == "failed" and result["error_code"] == "LOCAL_WORK_FAILED"
    assert result["actual_cost"] == 0 and result["reserved_storage_bytes"] == 0
