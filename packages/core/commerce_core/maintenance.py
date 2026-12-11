"""An owner-token gate stored outside the archive payload."""

import json
from datetime import UTC, datetime
from uuid import UUID

from commerce_core.errors import DomainError


def gate_path(settings):
    return settings.storage_root.resolve() / ".maintenance.json"


def begin(settings, token):
    UUID(token)
    path = gate_path(settings)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x", encoding="utf-8") as output:
            json.dump({"token": token, "created_at": datetime.now(UTC).isoformat()}, output)
    except FileExistsError:
        raise DomainError(
            409, "MAINTENANCE_BUSY", "A maintenance operation already owns the gate"
        ) from None


def finish(settings, token):
    path = gate_path(settings)
    if not path.exists():
        return
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("token") != token:
        raise DomainError(409, "MAINTENANCE_OWNER_MISMATCH", "Maintenance owner does not match")
    path.unlink()


def require_gate(settings, token):
    path = gate_path(settings)
    if not path.exists() or json.loads(path.read_text(encoding="utf-8")).get("token") != token:
        raise DomainError(409, "MAINTENANCE_REQUIRED", "The maintenance gate must be owned")
