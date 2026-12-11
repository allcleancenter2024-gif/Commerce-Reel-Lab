import hashlib
import io
import tarfile
from uuid import uuid4

import pytest
from commerce_core.backup import BackupError, file_inventory, inspect_archive, write_archive
from commerce_core.errors import DomainError
from commerce_core.maintenance import begin, finish, gate_path


def tar_bytes(name="originals/a.bin", data=b"source", kind=tarfile.REGTYPE):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w:gz") as archive:
        entry = tarfile.TarInfo(name)
        entry.size = len(data) if kind == tarfile.REGTYPE else 0
        entry.type = kind
        entry.linkname = "/outside"
        archive.addfile(entry, io.BytesIO(data) if entry.size else None)
    stream.seek(0)
    return stream


def test_archive_roundtrip_and_gate_exclusion(tmp_path):
    root = tmp_path / "source"
    root.mkdir()
    (root / "original.bin").write_bytes(b"immutable")
    (root / ".maintenance.json").write_text("private operation token")
    unfinished = root / "quarantine" / "project"
    unfinished.mkdir(parents=True)
    (unfinished / "upload.part").write_bytes(b"unfinished private upload")
    expected = file_inventory(root, exclude_quarantine=True)
    assert ".maintenance.json" not in expected
    archive = io.BytesIO()
    write_archive(root, archive)
    archive.seek(0)
    restored = tmp_path / "restore"
    assert inspect_archive(archive, expected, restored) == {"files": 1, "bytes": 9}
    assert file_inventory(restored) == expected


@pytest.mark.parametrize("name", ["../escape", "/absolute", "a/../b", "C:/drive", "a\\b"])
def test_archive_rejects_path_escape(name, tmp_path):
    with pytest.raises(BackupError):
        inspect_archive(tar_bytes(name), {name: {"size": 6, "sha256": "x"}}, tmp_path / "restore")
    assert not (tmp_path / "escape").exists()


@pytest.mark.parametrize(
    "kind", [tarfile.SYMTYPE, tarfile.LNKTYPE, tarfile.FIFOTYPE, tarfile.DIRTYPE]
)
def test_archive_rejects_non_regular_entries(kind):
    with pytest.raises(BackupError):
        inspect_archive(tar_bytes(kind=kind), {"originals/a.bin": {"size": 0, "sha256": "x"}})


def test_archive_hash_missing_and_expansion_limit():
    good = {"originals/a.bin": {"size": 6, "sha256": hashlib.sha256(b"source").hexdigest()}}
    with pytest.raises(BackupError, match="LIMIT"):
        inspect_archive(tar_bytes(), good, max_bytes=5)
    with pytest.raises(BackupError, match="HASH"):
        inspect_archive(tar_bytes(), {"originals/a.bin": {"size": 6, "sha256": "bad"}})
    with pytest.raises(BackupError, match="MISSING"):
        inspect_archive(tar_bytes(), {**good, "missing": {"size": 0, "sha256": "x"}})


def test_gate_is_exclusive_and_owner_bound(tmp_path):
    from types import SimpleNamespace

    settings = SimpleNamespace(storage_root=tmp_path)
    first, other = str(uuid4()), str(uuid4())
    begin(settings, first)
    with pytest.raises(DomainError):
        begin(settings, other)
    with pytest.raises(DomainError):
        finish(settings, other)
    assert gate_path(settings).exists()
    finish(settings, first)
    assert not gate_path(settings).exists()


def test_workspace_capacity_must_be_covered_by_reservation():
    from commerce_core.settings import Settings
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            database_url="postgresql+psycopg://unused/test_test",
            render_reservation_bytes=1048576,
        )
