from uuid import uuid4

import pytest
from commerce_core.backup import BackupError

from scripts import operate


def locations(monkeypatch, tmp_path):
    monkeypatch.setattr(operate, "BACKUPS", tmp_path / "backups")
    monkeypatch.setattr(operate, "LEDGER", tmp_path / "ledger")


def test_missing_current_ledger_is_not_recreated_when_backups_exist(monkeypatch, tmp_path):
    locations(monkeypatch, tmp_path)
    created = operate.load_ledger(create=True)
    assert operate.load_ledger()["id"] == created["id"]
    backup = operate.BACKUPS / str(uuid4())
    backup.mkdir(parents=True)
    (backup / "manifest.json").write_text("{}")
    (operate.LEDGER / "ledger.json").unlink()
    with pytest.raises(BackupError, match="LATEST_PRIVACY_LEDGER_REQUIRED"):
        operate.load_ledger(create=True)


def test_tombstones_are_canonical_and_retained(monkeypatch, tmp_path):
    locations(monkeypatch, tmp_path)
    ledger = operate.load_ledger(create=True)
    plan = {"project_id": str(uuid4()), "job_ids": [], "revision": 1}
    ledger["records"].append(plan)
    operate.save_json(operate.LEDGER / "ledger.json", ledger)
    assert operate.tombstones() == [plan]


def test_recursive_backup_removal_cannot_escape_its_root(monkeypatch, tmp_path):
    locations(monkeypatch, tmp_path)
    outside = tmp_path / str(uuid4())
    outside.mkdir()
    sentinel = outside / "keep"
    sentinel.write_text("untouched")
    with pytest.raises(BackupError, match="BOUNDARY"):
        operate.remove_bundle(outside)
    assert sentinel.read_text() == "untouched"


def test_backup_captures_current_source_instead_of_historical_snapshot(monkeypatch, tmp_path):
    from scripts import snapshot_sources

    source = tmp_path / "current.py"
    source.write_text("revision one")
    monkeypatch.setattr(operate, "ROOT", tmp_path)
    monkeypatch.setattr(snapshot_sources, "sources", lambda: [source])
    previous = operate.current_source_hashes()
    source.write_text("revision two")
    actual = operate.current_source_hashes()
    assert actual["current.py"] != previous["current.py"]
