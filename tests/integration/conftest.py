import os
import secrets
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from commerce_api.main import create_app
from commerce_api.persistence.models import User
from commerce_api.security.auth import digest_token
from commerce_api.settings import Settings
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session


@pytest.fixture
def pg_database():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        if os.environ.get("REQUIRE_INTEGRATION") == "1":
            pytest.fail("TEST_DATABASE_URL is required; integration cannot be skipped")
        pytest.skip("Set TEST_DATABASE_URL to run real PostgreSQL integration tests")
    parsed = make_url(url)
    if parsed.drivername != "postgresql+psycopg":
        pytest.fail("Integration tests require PostgreSQL psycopg")
    if not parsed.database or not parsed.database.endswith("_test"):
        pytest.fail("TEST_DATABASE_URL database must end with _test")
    if parsed.query.get("options"):
        pytest.fail("Custom search_path options are forbidden on the base test connection")
    schema = "crl_test_" + uuid4().hex
    engine = create_engine(url, connect_args={"connect_timeout": 5})
    with engine.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    scoped_url = parsed.update_query_dict({"options": f"-csearch_path={schema}"}).render_as_string(
        hide_password=False
    )
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("DATABASE_URL", scoped_url)
        config = Config("services/api/alembic.ini")
        try:
            command.upgrade(config, "head")
            yield scoped_url
        finally:
            # Only a newly generated schema in the explicitly selected test DB is removed.
            with engine.begin() as connection:
                connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
            engine.dispose()


@pytest.fixture
def client(pg_database, tmp_path):
    settings = Settings(
        _env_file=None, database_url=pg_database, app_env="test", storage_root=tmp_path / "storage"
    )
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def identities(client):
    result = []
    with Session(client.app.state.engine) as session:
        for name in ("owner", "other", "disabled"):
            token = "crl_" + secrets.token_urlsafe(32)
            user = User(
                display_name=name, token_digest=digest_token(token), active=name != "disabled"
            )
            session.add(user)
            session.flush()
            result.append((user.id, token))
        session.commit()
    return result
