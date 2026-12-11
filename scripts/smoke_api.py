"""Exercise the actual Compose HTTP API, including a DB/API restart."""

import json
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from commerce_api.cli import create_user, revoke_user

ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "http://127.0.0.1:8010"


def request(method, path, token=None, payload=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(BASE_URL + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


def main():
    local = ROOT / ".local"
    local.mkdir(exist_ok=True)
    credential_dir = Path(tempfile.mkdtemp(prefix="http-smoke-", dir=local))
    users = []
    checks = []
    try:
        tokens = []
        for name in ("smoke-owner", "smoke-other"):
            key_file = credential_dir / f"{name}.key"
            users.append(create_user(name, key_file))
            tokens.append(key_file.read_text(encoding="utf-8").strip())
        owner, other = tokens
        assert request("GET", "/projects")[0] == 401
        checks.append("anonymous request denied")
        status, project = request(
            "POST",
            "/projects",
            owner,
            {
                "locale": "ko-KR",
                "target_duration_ms": 15000,
                "budget_limit_minor": 10000,
                "currency": "KRW",
            },
        )
        assert status == 201 and project["owner"] == str(users[0])
        path = f"/projects/{project['id']}"
        assert request("GET", path, owner) == (200, project)
        assert request("GET", path, other)[0] == 404
        assert request("GET", "/projects", other)[1]["items"] == []
        checks.extend(["project persisted", "foreign owner denied", "list isolated"])
        subprocess.run(
            ["docker", "compose", "restart", "api", "postgres"],
            cwd=ROOT,
            check=True,
            capture_output=True,
        )
        for _attempt in range(40):
            try:
                if request("GET", "/ready")[0] == 200:
                    break
            except (OSError, urllib.error.URLError):
                pass
            time.sleep(0.5)
        else:
            raise RuntimeError("Readiness did not recover after restart")
        assert request("GET", path, owner) == (200, project)
        checks.append("same project recovered after API/PostgreSQL restart")
        revoke_user(users[0])
        assert request("GET", path, owner)[0] == 401
        checks.append("revocation immediately enforced")
    finally:
        for user_id in users:
            revoke_user(user_id)
    result = {
        "status": "passed",
        "checks": checks,
        "provider_calls": 0,
        "note": "Synthetic project remains under revoked smoke user; no real product media.",
    }
    (local / "http-smoke-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
