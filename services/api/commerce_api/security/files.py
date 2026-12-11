"""Restrict newly created local credential files before writing secrets."""

import os
import subprocess
from pathlib import Path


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
