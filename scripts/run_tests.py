"""Run all tests; PostgreSQL tests must not silently skip in this entry point."""

import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]


def main():
    load_dotenv(ROOT / ".env", override=False)
    os.environ["REQUIRE_INTEGRATION"] = "1"
    temp_root = ROOT / ".local" / "test-runs" / uuid4().hex
    temp_root.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "--basetemp", str(temp_root), *sys.argv[1:]],
        cwd=ROOT,
        check=False,
    )
    raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
