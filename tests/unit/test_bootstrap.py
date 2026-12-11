import importlib.util
from pathlib import Path

import pytest
from dotenv import dotenv_values
from sqlalchemy.engine import make_url


def test_bootstrap_is_private_consistent_and_never_overwrites(tmp_path, monkeypatch, capsys):
    path = Path("scripts/bootstrap_local.py")
    spec = importlib.util.spec_from_file_location("bootstrap_local", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setenv("POSTGRES_PASSWORD", "unrelated-project-password")
    module.main()
    settings = dotenv_values(tmp_path / ".env")
    url = make_url(settings["DATABASE_URL"])
    assert settings["CRL_POSTGRES_PASSWORD"] != "unrelated-project-password"
    assert url.password == settings["CRL_POSTGRES_PASSWORD"]
    assert url.username == settings["CRL_POSTGRES_USER"]
    assert url.database == settings["CRL_POSTGRES_DB"]
    test_url = make_url(settings["TEST_DATABASE_URL"])
    assert test_url.password == settings["CRL_TEST_POSTGRES_PASSWORD"]
    assert "POSTGRES_PASSWORD" not in settings
    assert settings["CRL_POSTGRES_PASSWORD"] not in capsys.readouterr().out
    previous = (tmp_path / ".env").read_bytes()
    with pytest.raises(SystemExit, match="already exists"):
        module.main()
    assert (tmp_path / ".env").read_bytes() == previous
