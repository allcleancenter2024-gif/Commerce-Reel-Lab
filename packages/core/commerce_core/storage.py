import hashlib
from pathlib import Path

from commerce_core.errors import DomainError


def safe_path(root: Path, uri: str) -> Path:
    path = (Path(uri) if Path(uri).is_absolute() else root / uri).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise DomainError(404, "ASSET_FILE_NOT_FOUND", "Asset file not found")
    return path


def sha256(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def verified_asset(root: Path, asset) -> Path:
    path = safe_path(root, asset.uri)
    if sha256(path) != asset.hash:
        raise DomainError(409, "ASSET_HASH_MISMATCH", "Original asset integrity check failed")
    return path
