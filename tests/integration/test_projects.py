import secrets
from uuid import uuid4

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from commerce_api.persistence.models import Base, User
from commerce_core.version import VERSION
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

pytestmark = pytest.mark.integration
PAYLOAD = {
    "locale": "ko-KR",
    "target_duration_ms": 15000,
    "budget_limit_minor": 50000,
    "currency": "KRW",
}


def auth(identity):
    return {"Authorization": f"Bearer {identity[1]}"}


def test_create_read_owner_isolation_and_pagination(client, identities):
    owner, other, _ = identities
    ids = []
    for duration in (15000, 30000):
        response = client.post(
            "/projects", json={**PAYLOAD, "target_duration_ms": duration}, headers=auth(owner)
        )
        assert response.status_code == 201
        project = response.json()
        ids.append(project["id"])
        assert project["owner"] == str(owner[0])
        assert project["status"] == "draft" and project["revision"] == 1
        assert response.headers["location"] == f"/projects/{project['id']}"
        assert response.headers["cache-control"] == "no-store"
        assert client.get(response.headers["location"], headers=auth(owner)).json() == project
    first = client.get("/projects?limit=1", headers=auth(owner)).json()
    assert len(first["items"]) == 1 and first["has_more"]
    second = client.get("/projects?limit=1&offset=1", headers=auth(owner)).json()
    assert second["items"][0]["id"] != first["items"][0]["id"]
    assert second["has_more"] is False
    assert client.get("/projects", headers=auth(other)).json()["items"] == []
    foreign = client.get(f"/projects/{ids[0]}", headers=auth(other))
    absent = client.get(f"/projects/{uuid4()}", headers=auth(other))
    assert foreign.status_code == absent.status_code == 404
    assert foreign.json()["error"]["code"] == absent.json()["error"]["code"] == "PROJECT_NOT_FOUND"
    # Session/engine recreation proves data was stored in PostgreSQL, not an in-memory API store.
    client.app.state.engine.dispose()
    assert client.get(f"/projects/{ids[0]}", headers=auth(owner)).status_code == 200


@pytest.mark.parametrize("path", ["/projects", "/projects/00000000-0000-0000-0000-000000000000"])
def test_missing_and_invalid_credentials(client, identities, path):
    candidates = [
        {},
        {"Authorization": "Bearer invalid"},
        {"Authorization": "Bearer crl_" + secrets.token_urlsafe(32)},
        auth(identities[2]),
    ]
    for headers in candidates:
        response = client.get(path, headers=headers)
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "Bearer"
        assert response.json()["error"]["request_id"] == response.headers["x-request-id"]
    assert client.post("/projects", json=PAYLOAD).status_code == 401


def test_owner_spoofing_and_invalid_fields_are_rejected_without_echo(client, identities):
    owner, other, _ = identities
    response = client.post(
        "/projects", json={**PAYLOAD, "owner": str(other[0])}, headers=auth(owner)
    )
    assert response.status_code == 422
    assert str(other[0]) not in response.text
    for changes in (
        {"budget_limit_minor": -1},
        {"target_duration_ms": True},
        {"target_duration_ms": 60000},
        {"budget_limit_minor": 2.5},
        {"status": "exported"},
        {"revision": 50},
    ):
        assert (
            client.post("/projects", json={**PAYLOAD, **changes}, headers=auth(owner)).status_code
            == 422
        )
    for query in ("limit=0", "limit=101", "offset=-1"):
        assert client.get(f"/projects?{query}", headers=auth(owner)).status_code == 422
    assert client.get("/projects", headers=auth(owner)).json()["items"] == []


def test_database_constraints_cannot_be_bypassed(client, identities):
    owner = identities[0]
    statement = text(
        "INSERT INTO projects (id, owner, locale, target_duration_ms, "
        "budget_limit_minor, currency) "
        "VALUES (:id, :owner, 'ko-KR', :duration, :budget, 'KRW')"
    )
    for duration, budget in ((60000, 0), (15000, -1)):
        with Session(client.app.state.engine) as session, pytest.raises(IntegrityError):
            session.execute(
                statement,
                {"id": uuid4(), "owner": owner[0], "duration": duration, "budget": budget},
            )
            session.commit()


def test_auth_tokens_are_hashed_and_revocation_is_immediate(client, identities):
    owner = identities[0]
    with Session(client.app.state.engine) as session:
        user = session.scalar(select(User).where(User.id == owner[0]))
        assert user.token_digest != owner[1] and len(user.token_digest) == 64
        user.active = False
        session.commit()
    assert client.get("/projects", headers=auth(owner)).status_code == 401


def test_migration_matches_models_and_readiness(client):
    with client.app.state.engine.connect() as connection:
        migration = MigrationContext.configure(connection, opts={"compare_type": True})
        assert compare_metadata(migration, Base.metadata) == []
    assert client.get("/health").json() == {"status": "ok", "version": VERSION}
    assert client.get("/ready").status_code == 200
