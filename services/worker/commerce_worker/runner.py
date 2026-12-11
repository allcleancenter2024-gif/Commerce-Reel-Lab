import argparse
import logging
import os
import random
import signal
import threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from commerce_core.database import engine_from_url
from commerce_core.jobs import FINAL, settle
from commerce_core.maintenance import gate_path
from commerce_core.models import Job, Outbox, Project
from commerce_core.providers import MockProvider, Rejected
from commerce_core.settings import Settings
from commerce_core.telemetry import emit
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import or_, select, text, update
from sqlalchemy.orm import Session

log = logging.getLogger("commerce.worker")
NOTIFY_KEY = "commerce:jobs:notifications"


def utcnow():
    return datetime.now(UTC)


def recover_expired(engine):
    with Session(engine) as session:
        candidates = list(
            session.execute(
                select(Job.id, Job.project_id).where(
                    Job.status.in_(["submitting", "running"]), Job.lease_expires_at < utcnow()
                )
            )
        )
    count = 0
    for identity, project_id in candidates:
        with Session(engine) as session:
            # The same project -> job order is used by cancellation and settlement.
            project = session.scalar(
                select(Project).where(Project.id == project_id).with_for_update()
            )
            job = session.scalar(
                select(Job).where(Job.id == identity).with_for_update(skip_locked=True)
            )
            if (
                job is None
                or job.lease_expires_at is None
                or job.lease_expires_at >= utcnow()
                or job.status not in {"submitting", "running"}
            ):
                continue
            if job.provider == "local":
                if job.attempt >= 3 or job.cancel_requested:
                    settle(
                        session, project, job, "cancelled" if job.cancel_requested else "failed", 0
                    )
                    job.error_code = "LOCAL_LEASE_EXPIRED"
                    if job.kind == "render" and project.revision == job.revision:
                        project.status = "storyboard_approved"
                else:
                    job.status = "queued"
                    job.error_code = "LOCAL_RETRY"
            elif job.status == "submitting":
                job.status = "submission_unknown"
                job.error_code = "SUBMISSION_UNKNOWN"
            else:
                continue
            job.lease_token = None
            job.lease_expires_at = None
            session.commit()
            count += 1
    return count


def relay_outbox(engine, redis_client):
    if redis_client is None:
        return 0
    with Session(engine) as session:
        rows = list(
            session.scalars(
                select(Outbox)
                .where(Outbox.published_at.is_(None))
                .order_by(Outbox.created_at)
                .limit(50)
                .with_for_update(skip_locked=True)
            )
        )
        try:
            for event in rows:
                redis_client.lpush(NOTIFY_KEY, str(event.job_id))
                redis_client.ltrim(NOTIFY_KEY, 0, 999)
                event.published_at = utcnow()
            session.commit()
            return len(rows)
        except RedisError:
            session.rollback()
            return 0


def heartbeat(engine, job_id, token, lease_seconds):
    with Session(engine) as session:
        changed = session.execute(
            update(Job)
            .where(
                Job.id == job_id,
                Job.lease_token == token,
                Job.status.in_(["submitting", "submitted", "running"]),
                Job.lease_expires_at > utcnow(),
            )
            .values(
                heartbeat_at=utcnow(), lease_expires_at=utcnow() + timedelta(seconds=lease_seconds)
            )
        )
        session.commit()
        return changed.rowcount == 1


def claim(engine, lease_seconds):
    with Session(engine) as session:
        job = session.scalar(
            select(Job)
            .where(
                Job.status.in_(["queued", "submitted", "running"]),
                Job.available_at <= utcnow(),
                or_(Job.lease_expires_at.is_(None), Job.lease_expires_at < utcnow()),
            )
            .order_by(Job.created_at)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if job is None:
            return None
        submit = job.status == "queued"
        if submit:
            job.status = "submitting"
            job.attempt += 1
        else:
            job.status = "running"
        token = uuid4()
        job.lease_token = token
        job.heartbeat_at = utcnow()
        job.lease_expires_at = utcnow() + timedelta(seconds=lease_seconds)
        data = {
            "id": job.id,
            "kind": job.kind,
            "provider": job.provider,
            "project_id": job.project_id,
            "token": token,
            "attempt": job.attempt,
            "input": dict(job.input_data),
            "operation_id": job.operation_id,
            "submit": submit,
        }
        session.commit()
        return data


def lock_owned(session, ticket):
    project = session.scalar(
        select(Project).where(Project.id == ticket["project_id"]).with_for_update()
    )
    job = session.scalar(select(Job).where(Job.id == ticket["id"]).with_for_update())
    if job.lease_token != ticket["token"] or job.status in FINAL:
        return project, None
    if job.lease_expires_at is None or job.lease_expires_at <= utcnow():
        return project, None
    return project, job


def run_once(engine, provider=None, lease_seconds=30, settings=None):
    if settings is not None and gate_path(settings).exists():
        return False
    recover_expired(engine)
    ticket = claim(engine, lease_seconds)
    if ticket is None:
        return False
    started = time.monotonic()
    provider = provider or MockProvider()
    stopped = threading.Event()

    def renew():
        while not stopped.wait(lease_seconds / 3):
            try:
                if not heartbeat(engine, ticket["id"], ticket["token"], lease_seconds):
                    return
            except Exception:
                return

    thread = threading.Thread(target=renew, daemon=True)
    thread.start()
    accepted = not ticket["submit"]
    try:
        if ticket["provider"] == "local":
            from commerce_worker.local import execute

            if ticket["kind"] in {"render", "media_analysis"}:
                with engine.connect() as cpu:
                    acquired = cpu.scalar(text("SELECT pg_try_advisory_lock(73184621)"))
                    cpu.commit()
                    if not acquired:
                        with Session(engine) as session:
                            project, job = lock_owned(session, ticket)
                            if job is not None:
                                job.status = "queued"
                                job.attempt = max(0, job.attempt - int(ticket["submit"]))
                                job.lease_token = None
                                job.lease_expires_at = None
                                job.available_at = utcnow() + timedelta(seconds=1)
                                session.commit()
                        return True
                    try:
                        execute(engine, ticket, lock_owned, settings)
                    finally:
                        cpu.execute(text("SELECT pg_advisory_unlock(73184621)"))
                        cpu.commit()
            else:
                execute(engine, ticket, lock_owned, settings)
            return True
        with Session(engine) as session:
            project, job = lock_owned(session, ticket)
            if job is None:
                return True
            if job.cancel_requested and ticket["submit"]:
                settle(session, project, job, "cancelled", 0)
                session.commit()
                return True
        operation_id = ticket["operation_id"]
        if ticket["submit"]:
            operation_id = provider.submit(ticket["input"], ticket["attempt"])
            accepted = True
            with Session(engine) as session:
                project, job = lock_owned(session, ticket)
                if job is None:
                    return True
                job.operation_id = operation_id
                job.status = "submitted"
                session.commit()
        with Session(engine) as session:
            project, job = lock_owned(session, ticket)
            if job is None:
                return True
            cancel_requested = job.cancel_requested
        if cancel_requested:
            actual = provider.cancel(operation_id)
            status, result = "cancelled", None
        else:
            outcome = provider.poll(operation_id, ticket["input"])
            actual, result = outcome.actual_cost, provider.normalize(outcome.result)
            status = "succeeded"
        with Session(engine) as session:
            project, job = lock_owned(session, ticket)
            if job is not None:
                settle(session, project, job, status, actual)
                job.result = {
                    **(result or {}),
                    "latency_ms": round((time.monotonic() - started) * 1000),
                }
                job.error_code = None
                session.commit()
    except Rejected as error:
        with Session(engine) as session:
            project, job = lock_owned(session, ticket)
            if job is not None:
                retryable = error.code in {429, 500, 502, 503, 504} and not accepted
                if retryable and job.attempt < 3 and not job.cancel_requested:
                    job.status = "queued"
                    job.available_at = utcnow() + timedelta(
                        seconds=2**job.attempt + random.uniform(0, 1)
                    )
                    job.lease_token = None
                    job.lease_expires_at = None
                    job.error_code = f"PROVIDER_{error.code}"
                elif not accepted:
                    settle(session, project, job, "failed", 0)
                    job.error_code = f"PROVIDER_{error.code}"
                else:
                    job.status = "submission_unknown"
                    job.error_code = "SUBMISSION_UNKNOWN"
                    job.lease_token = None
                    job.lease_expires_at = None
                session.commit()
    except Exception:
        with Session(engine) as session:
            project, job = lock_owned(session, ticket)
            if job is not None:
                if ticket["provider"] == "local":
                    settle(session, project, job, "failed", 0)
                    job.error_code = "LOCAL_WORK_FAILED"
                    if job.kind == "render" and job.revision == project.revision:
                        project.status = "storyboard_approved"
                else:
                    job.status = "submission_unknown"
                    job.error_code = "SUBMISSION_UNKNOWN"
                    job.lease_token = None
                    job.lease_expires_at = None
                session.commit()
    finally:
        stopped.set()
        thread.join(timeout=1)
        with Session(engine) as session:
            record = session.get(Job, ticket["id"])
            if record is not None:
                emit(
                    "job.processed",
                    job_id=str(record.id),
                    kind=record.kind,
                    provider=record.provider,
                    status=record.status,
                    error_code=record.error_code,
                    latency_ms=round((time.monotonic() - started) * 1000),
                )
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--healthcheck", action="store_true")
    args = parser.parse_args()
    heartbeat_path = Path(os.environ.get("WORKER_HEARTBEAT_PATH", "/tmp/commerce-worker-heartbeat"))
    if args.healthcheck:
        raise SystemExit(
            0
            if heartbeat_path.exists() and time.time() - heartbeat_path.stat().st_mtime < 90
            else 1
        )
    logging.basicConfig(level=logging.INFO)
    settings = Settings()
    engine = engine_from_url(settings.database_url.get_secret_value(), settings.db_pool_size)
    redis_client = Redis.from_url(
        os.environ.get("REDIS_URL", "redis://redis:6379/0"),
        socket_timeout=2,
        socket_connect_timeout=2,
    )
    stop = threading.Event()
    for signum in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signum, lambda *_: stop.set())
    try:
        while not stop.is_set():
            heartbeat_path.touch()
            relay_outbox(engine, redis_client)
            worked = run_once(engine, settings=settings)
            try:
                redis_client.lpop(NOTIFY_KEY)
            except RedisError:
                pass
            if not worked:
                stop.wait(0.5)
    finally:
        redis_client.close()
        engine.dispose()


if __name__ == "__main__":
    main()
