"""Portable, bounded media archives. Callers quiesce writers before creating them."""

import hashlib
import json
import tarfile
from pathlib import PurePosixPath

from commerce_core.storage import sha256

MAX_ARCHIVE_BYTES = 100 * 1024**3
MAX_ARCHIVE_FILES = 100000


class BackupError(Exception):
    pass


def relative_name(value):
    name = PurePosixPath(value)
    if (
        not value
        or name.is_absolute()
        or any(part in {"", ".", ".."} for part in value.split("/"))
        or any(character in value for character in ("\\", ":", "\x00"))
    ):
        raise BackupError("UNSAFE_ARCHIVE_PATH")
    return name


def regular_files(root):
    root = root.resolve()
    if not root.is_dir():
        return []
    result = []
    for path in root.rglob("*"):
        if path.is_symlink():
            raise BackupError("SYMLINK_FORBIDDEN")
        if path.is_file() and path.name != ".maintenance.json":
            if not path.resolve().is_relative_to(root):
                raise BackupError("STORAGE_BOUNDARY")
            result.append(path)
    return sorted(result)


def file_inventory(root, *, exclude_quarantine=False):
    return {
        path.relative_to(root.resolve()).as_posix(): {
            "size": path.stat().st_size,
            "sha256": sha256(path),
        }
        for path in regular_files(root)
        if not exclude_quarantine or path.relative_to(root.resolve()).parts[0] != "quarantine"
    }


def write_archive(root, output):
    with tarfile.open(fileobj=output, mode="w|gz") as archive:
        for path in regular_files(root):
            if path.relative_to(root.resolve()).parts[0] == "quarantine":
                continue
            archive.add(path, arcname=path.relative_to(root.resolve()).as_posix(), recursive=False)


def inspect_archive(source, expected, destination=None, max_bytes=MAX_ARCHIVE_BYTES):
    if len(expected) > MAX_ARCHIVE_FILES:
        raise BackupError("ARCHIVE_TOO_MANY_FILES")
    for name in expected:
        relative_name(name)
    seen, total = set(), 0
    root = destination.resolve() if destination is not None else None
    if root is not None:
        if root.exists() and any(root.iterdir()):
            raise BackupError("RESTORE_TARGET_NOT_EMPTY")
        root.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=source, mode="r|gz") as archive:
        for member in archive:
            relative_name(member.name)
            if not member.isfile() or member.issparse() or member.name in seen:
                raise BackupError("UNSAFE_ARCHIVE_ENTRY")
            if member.name not in expected or member.size != expected[member.name]["size"]:
                raise BackupError("ARCHIVE_MANIFEST_MISMATCH")
            seen.add(member.name)
            total += member.size
            if total > max_bytes or len(seen) > MAX_ARCHIVE_FILES:
                raise BackupError("ARCHIVE_LIMIT_EXCEEDED")
            digest = hashlib.sha256()
            stream = archive.extractfile(member)
            target = None
            try:
                if root is not None:
                    path = root.joinpath(*PurePosixPath(member.name).parts)
                    if not path.resolve().is_relative_to(root):
                        raise BackupError("STORAGE_BOUNDARY")
                    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                    target = path.open("xb")
                while chunk := stream.read(1024 * 1024):
                    digest.update(chunk)
                    if target is not None:
                        target.write(chunk)
            finally:
                if stream is not None:
                    stream.close()
                if target is not None:
                    target.close()
            if digest.hexdigest() != expected[member.name]["sha256"]:
                raise BackupError("ARCHIVE_HASH_MISMATCH")
    if seen != set(expected):
        raise BackupError("ARCHIVE_FILES_MISSING")
    return {"files": len(seen), "bytes": total}


def verify_bundle(folder):
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("format") != 1 or manifest.get("complete") is not True:
        raise BackupError("BACKUP_INCOMPLETE")
    names = {"database.dump", "media.tar.gz", "tombstones.json", "source-hashes.json"}
    if set(manifest["artifacts"]) != names:
        raise BackupError("BACKUP_MANIFEST_MISMATCH")
    for name in names:
        if sha256(folder / name) != manifest["artifacts"][name]:
            raise BackupError("BACKUP_HASH_MISMATCH")
    with (folder / "media.tar.gz").open("rb") as source:
        inspect_archive(source, manifest["inventory"]["files"])
    return manifest
