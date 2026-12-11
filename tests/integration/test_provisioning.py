import pytest
from alembic import command
from alembic.config import Config
from commerce_api.cli import create_user, revoke_user
from sqlalchemy import inspect


@pytest.mark.integration
def test_cli_provisions_and_revokes_without_overwriting_credentials(client, tmp_path, capsys):
    token_file = tmp_path / "access.key"
    user_id = create_user("검수자", token_file)
    token = token_file.read_text(encoding="utf-8").strip()
    assert token not in capsys.readouterr().out
    with pytest.raises(FileExistsError):
        create_user("다른 사용자", token_file)
    assert token_file.read_text(encoding="utf-8").strip() == token
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/projects", headers=headers).status_code == 200
    revoke_user(user_id)
    assert client.get("/projects", headers=headers).status_code == 401


@pytest.mark.integration
def test_migration_downgrade_upgrade_and_schema_mismatch_readiness(client):
    config = Config("services/api/alembic.ini")
    command.downgrade(config, "base")
    assert "projects" not in inspect(client.app.state.engine).get_table_names()
    missing = client.get("/ready")
    assert missing.status_code == 503
    assert "SELECT" not in missing.text
    command.upgrade(config, "head")
    assert client.get("/ready").status_code == 200
