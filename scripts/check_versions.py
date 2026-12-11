"""Fail on release-number drift across Python, Node, API and container manifests."""

import json
import re
import tomllib
from pathlib import Path

from commerce_core.version import VERSION

ROOT = Path(__file__).resolve().parents[1]


def main():
    expected = VERSION
    assert (ROOT / "VERSION.txt").read_text().strip() == expected
    assert tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"] == expected
    for name in ("package.json", "apps/web/package.json", "packages/contracts/package.json"):
        assert json.loads((ROOT / name).read_text())["version"] == expected, name
    lock = json.loads((ROOT / "package-lock.json").read_text())
    for name in ("", "apps/web", "packages/contracts"):
        assert lock["packages"][name]["version"] == expected, name
    python_lock = tomllib.loads((ROOT / "uv.lock").read_text())
    assert (
        next(item for item in python_lock["package"] if item["name"] == "commerce-reel-lab")[
            "version"
        ]
        == expected
    )
    value = re.search(r'VERSION = "([^"]+)"', (ROOT / "apps/web/src/version.ts").read_text()).group(
        1
    )
    assert value == expected
    for name in ("infra/compose.yaml", "infra/restore.compose.yaml"):
        for found in re.findall(r"commerce-reel-lab-api:([0-9.]+)", (ROOT / name).read_text()):
            assert found == expected, name
    print("Release versions match: " + expected)


if __name__ == "__main__":
    main()
