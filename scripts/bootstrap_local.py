"""Generate private local DB settings without printing credentials."""

import os
import secrets
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def make_private(path: Path) -> None:
    if os.name == "nt":
        identity = subprocess.check_output(["whoami"], text=True).strip()
        subprocess.run(
            ["icacls", str(path), "/inheritance:r", "/grant:r", f"{identity}:(F)", "*S-1-5-18:(F)"],
            check=True,
            capture_output=True,
        )
    else:
        path.chmod(0o600)


def main():
    path = ROOT / ".env"
    password = secrets.token_urlsafe(32)
    test_password = secrets.token_urlsafe(32)
    content = (
        "APP_ENV=development\nPROVIDER_MODE=mock\n"
        "LIVE_PROVIDERS_ENABLED=false\nP1_FEATURES_ENABLED=false\n"
        "CRL_POSTGRES_DB=commerce_reel_lab\nCRL_POSTGRES_USER=commerce_local\n"
        f"CRL_POSTGRES_PASSWORD={password}\nCRL_TEST_POSTGRES_PASSWORD={test_password}\n"
        f"DATABASE_URL=postgresql+psycopg://commerce_local:{password}"
        "@127.0.0.1:55432/commerce_reel_lab\n"
        f"TEST_DATABASE_URL=postgresql+psycopg://commerce_test:{test_password}"
        "@127.0.0.1:55433/commerce_reel_lab_test\n"
    )
    try:
        with path.open("x", encoding="utf-8") as output:
            make_private(path)
            output.write(content)
    except FileExistsError:
        raise SystemExit(".env already exists; nothing was changed.") from None
    print("Created private .env; credentials were not printed.")


if __name__ == "__main__":
    main()
