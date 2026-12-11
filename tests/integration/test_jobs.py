from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from commerce_core.models import CostEntry, Job, Outbox
from commerce_core.providers import MockProvider, Rejected
from commerce_worker.runner import (
    claim,
    heartbeat,
    lock_owned,
    recover_expired,
    relay_outbox,
    run_once,
)
from redis.exceptions import ConnectionError as RedisConnectionError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

pytestmark = pytest.mark.integration


def auth(identity):
    return {"Authorization": f"Bearer {identity[1]}"}


def project(client, owner, budget=100):
    response = client.post(
        "/projects",
        headers=auth(owner),
        json={
            "target_duration_ms": 15000,
            "budget_limit_minor": budget,
            "currency": "KRW",
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def enqueue(client, owner, pid, **changes):
    return client.post(
        f"/projects/{pid}/jobs", headers=auth(owner), json={"expected_revision": 1, **changes}
    )


def costs(client, owner, pid):
    return client.get(f"/projects/{pid}/costs", headers=auth(owner)).json()


def test_idempotency_cancel_and_access_control(client, identities):
    owner, other, _ = identities
    pid = project(client, owner)
    first = enqueue(client, owner, pid)
    assert first.status_code == 202
    job = first.json()
    assert enqueue(client, owner, pid).json()["id"] == job["id"]
    assert costs(client, owner, pid)["reserved_minor"] == 10
    assert client.get(f"/jobs/{job['id']}", headers=auth(other)).status_code == 404
    assert client.post(f"/jobs/{job['id']}/cancel", headers=auth(other)).status_code == 404
    assert client.get(f"/projects/{pid}/costs", headers=auth(other)).status_code == 404
    assert enqueue(client, owner, pid, expected_revision=2).status_code == 409
    assert enqueue(client, owner, pid, kind="unsupported_live").status_code == 422
    for _ in range(2):
        response = client.post(f"/jobs/{job['id']}/cancel", headers=auth(owner))
        assert response.json()["status"] == "cancelled"
    summary = costs(client, owner, pid)
    assert summary["reserved_minor"] == summary["actual_minor"] == 0
    with Session(client.app.state.engine) as session:
        assert session.scalar(select(func.count()).select_from(Outbox)) == 1
        assert session.scalar(select(func.count()).select_from(CostEntry)) == 3
    assert run_once(client.app.state.engine) is False


def test_concurrent_budget_reservation_never_exceeds_limit(client, identities):
    owner = identities[0]
    pid = project(client, owner)
    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(
            executor.map(
                lambda key: enqueue(client, owner, pid, cost_minor=70, request_key=key),
                ["one", "two"],
            )
        )
    assert sorted(response.status_code for response in responses) == [202, 409]
    summary = costs(client, owner, pid)
    assert summary["reserved_minor"] == 70 and summary["available_minor"] == 30
    with Session(client.app.state.engine) as session:
        assert session.scalar(select(func.count()).select_from(Job)) == 1
        assert session.scalar(select(func.count()).select_from(Outbox)) == 1


def test_success_settles_mock_cost_once(client, identities):
    owner = identities[0]
    pid = project(client, owner)
    job = enqueue(client, owner, pid).json()
    assert run_once(client.app.state.engine)
    assert not run_once(client.app.state.engine)
    result = client.get(f"/jobs/{job['id']}", headers=auth(owner)).json()
    assert result["status"] == "succeeded" and result["result"]["mock"]
    assert result["attempt"] == 1 and result["operation_id"].startswith("mock:")
    summary = costs(client, owner, pid)
    assert summary["reserved_minor"] == 0 and summary["actual_minor"] == 10
    assert summary["cost_source"] == "mock" and summary["available_minor"] == 90


@pytest.mark.parametrize("scenario", ["retry_429", "retry_503"])
def test_safe_before_acceptance_retries_are_bounded(client, identities, scenario):
    owner = identities[0]
    pid = project(client, owner)
    response = enqueue(client, owner, pid, scenario=scenario)
    assert response.status_code == 202
    job_id = response.json()["id"]
    for attempt in (1, 2, 3):
        assert run_once(client.app.state.engine)
        result = client.get(f"/jobs/{job_id}", headers=auth(owner)).json()
        assert result["attempt"] == attempt
        if attempt < 3:
            assert result["status"] == "queued"
            assert costs(client, owner, pid)["reserved_minor"] == 10
            with Session(client.app.state.engine) as session:
                session.get(Job, job_id).available_at = datetime.now(UTC) - timedelta(seconds=1)
                session.commit()
    assert result["status"] == "succeeded" and result["actual_cost"] == 10


def test_unretryable_rejection_releases_reservation(client, identities):
    owner = identities[0]
    pid = project(client, owner)
    job = enqueue(client, owner, pid, scenario="reject_400").json()
    run_once(client.app.state.engine)
    result = client.get(f"/jobs/{job['id']}", headers=auth(owner)).json()
    assert result["status"] == "failed" and result["attempt"] == 1
    assert result["actual_cost"] == 0 and result["error_code"] == "PROVIDER_400"
    assert costs(client, owner, pid)["available_minor"] == 100


def test_unknown_submission_keeps_cost_and_blocks_resubmit(client, identities):
    owner = identities[0]
    pid = project(client, owner)
    job = enqueue(client, owner, pid, scenario="response_lost").json()
    run_once(client.app.state.engine)
    assert not run_once(client.app.state.engine)
    result = client.get(f"/jobs/{job['id']}", headers=auth(owner)).json()
    assert result["status"] == "submission_unknown" and result["attempt"] == 1
    assert enqueue(client, owner, pid, scenario="response_lost").json()["id"] == job["id"]
    assert enqueue(client, owner, pid, request_key="bypass").status_code == 409
    client.post(f"/jobs/{job['id']}/cancel", headers=auth(owner))
    assert costs(client, owner, pid)["uncertain_reserved_minor"] == 10
    payload = {
        "status": "failed",
        "actual_cost": 5,
        "evidence_ref": "mock-check",
        "reason": "Probe reconciliation only",
    }
    assert (
        client.post(
            f"/jobs/{job['id']}/reconcile", headers=auth(owner), json={**payload, "actual_cost": 11}
        ).status_code
        == 409
    )
    assert (
        client.post(f"/jobs/{job['id']}/reconcile", headers=auth(owner), json=payload).status_code
        == 200
    )
    assert (
        client.post(f"/jobs/{job['id']}/reconcile", headers=auth(owner), json=payload).status_code
        == 409
    )
    summary = costs(client, owner, pid)
    assert summary["actual_minor"] == 5 and summary["reserved_minor"] == 0
    assert enqueue(client, owner, pid, request_key="next").status_code == 202


def test_expired_submit_lease_cannot_be_resurrected_or_replayed(client, identities):
    owner = identities[0]
    pid = project(client, owner)
    job = enqueue(client, owner, pid).json()
    engine = client.app.state.engine
    ticket = claim(engine, 30)
    with Session(engine) as session:
        session.get(Job, job["id"]).lease_expires_at = datetime.now(UTC) - timedelta(seconds=1)
        session.commit()
    assert not heartbeat(engine, ticket["id"], ticket["token"], 30)
    assert recover_expired(engine) == 1
    assert not run_once(engine)
    with Session(engine) as session:
        assert lock_owned(session, ticket)[1] is None
    assert costs(client, owner, pid)["uncertain_reserved_minor"] == 10


def test_submitted_operation_recovers_by_polling_without_resubmit(client, identities):
    class PollOnly(MockProvider):
        def submit(self, request, attempt):
            raise AssertionError("Existing operation must never be resubmitted")

    owner = identities[0]
    pid = project(client, owner)
    job = enqueue(client, owner, pid).json()
    engine = client.app.state.engine
    claim(engine, 30)
    with Session(engine) as session:
        stored = session.get(Job, job["id"])
        stored.operation_id = "mock:already-submitted"
        stored.status = "submitted"
        stored.lease_expires_at = datetime.now(UTC) - timedelta(seconds=1)
        session.commit()
    assert run_once(engine, PollOnly())
    result = client.get(f"/jobs/{job['id']}", headers=auth(owner)).json()
    assert result["status"] == "succeeded" and result["attempt"] == 1


def test_outbox_redis_outage_recovers_without_double_charge(client, identities):
    class Offline:
        def lpush(self, *args):
            raise RedisConnectionError()

    class MemoryRedis:
        def __init__(self):
            self.messages = []

        def lpush(self, key, value):
            self.messages.append(value)

        def ltrim(self, *args):
            pass

    owner = identities[0]
    pid = project(client, owner)
    enqueue(client, owner, pid)
    engine = client.app.state.engine
    assert relay_outbox(engine, Offline()) == 0
    messages = MemoryRedis()
    assert relay_outbox(engine, messages) == 1
    assert relay_outbox(engine, messages) == 0
    assert len(messages.messages) == 1
    run_once(engine)
    assert not run_once(engine)
    assert costs(client, owner, pid)["actual_minor"] == 10


def test_errors_after_acceptance_do_not_resubmit(client, identities):
    class UncertainPoll(MockProvider):
        def poll(self, operation_id, request):
            raise Rejected(503)

    owner = identities[0]
    pid = project(client, owner)
    job = enqueue(client, owner, pid).json()
    engine = client.app.state.engine
    run_once(engine, UncertainPoll())
    result = client.get(f"/jobs/{job['id']}", headers=auth(owner)).json()
    assert result["status"] == "submission_unknown" and result["operation_id"]
    assert not run_once(engine)
    assert costs(client, owner, pid)["uncertain_reserved_minor"] == 10


def test_parallel_duplicate_requests_only_reserve_once(client, identities):
    owner = identities[0]
    pid = project(client, owner)
    with ThreadPoolExecutor(max_workers=2) as executor:
        replies = list(executor.map(lambda _: enqueue(client, owner, pid), range(2)))
    assert [reply.status_code for reply in replies] == [202, 202]
    assert replies[0].json()["id"] == replies[1].json()["id"]
    assert costs(client, owner, pid)["reserved_minor"] == 10
    with Session(client.app.state.engine) as session:
        assert session.scalar(select(func.count()).select_from(CostEntry)) == 1


def test_job_capacity_and_submitted_cancellation_preserve_cost_until_confirmation(
    client, identities
):
    owner = identities[0]
    pid = project(client, owner)
    jobs = [enqueue(client, owner, pid, request_key=str(index)).json() for index in range(3)]
    assert enqueue(client, owner, pid, request_key="fourth").status_code == 429
    engine = client.app.state.engine
    ticket = claim(engine, 30)
    with Session(engine) as session:
        job = session.get(Job, ticket["id"])
        job.status = "submitted"
        job.operation_id = "mock:cancel"
        job.lease_token = None
        job.lease_expires_at = None
        session.commit()
    response = client.post(f"/jobs/{ticket['id']}/cancel", headers=auth(owner))
    assert response.json()["cancel_requested"]
    assert costs(client, owner, pid)["reserved_minor"] == 30
    run_once(engine)
    assert client.get(f"/jobs/{ticket['id']}", headers=auth(owner)).json()["status"] == "cancelled"
    assert costs(client, owner, pid)["reserved_minor"] == 20
    assert len(jobs) == 3
