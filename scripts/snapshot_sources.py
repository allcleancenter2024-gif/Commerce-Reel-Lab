"""Record or verify source hashes without including secrets or build outputs."""

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs/qa/reports/WORKSPACE_SOURCE_SHA256.json"


def sources():
    explicit = [
        "pyproject.toml",
        "VERSION.txt",
        "CHANGELOG.md",
        "uv.lock",
        "package.json",
        "package-lock.json",
        "compose.yaml",
        ".dockerignore",
        ".gitignore",
        "playwright.config.ts",
        "infra/env.example",
        "AGENTS.md",
        "Development_Plan_v2.md",
        "Development_Instructions_v2.md",
        "README.md",
    ]
    result = {ROOT / item for item in explicit}
    extensions = {
        ".py",
        ".mjs",
        ".ts",
        ".tsx",
        ".css",
        ".json",
        ".ini",
        ".mako",
        ".yaml",
        ".yml",
        ".html",
        ".svg",
        ".dockerfile",
    }
    for directory in (
        "services",
        "packages/core",
        "packages/contracts",
        "apps/web",
        "scripts",
        "tests",
        "infra",
        ".github",
        "docs/stages",
    ):
        for path in (ROOT / directory).rglob("*"):
            if any(
                part in {"node_modules", "dist", "__pycache__", ".local"}
                for part in path.relative_to(ROOT).parts
            ):
                continue
            if path.is_file() and path.suffix.lower() in extensions:
                result.add(path)
    return sorted(result)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    manifest = {
        path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sources()
    }
    if args.check:
        stored = json.loads(OUTPUT.read_text(encoding="utf-8"))
        if stored != manifest:
            raise SystemExit("Source snapshot drift; review changes before updating the report.")
        print("Source snapshot matches.")
    else:
        OUTPUT.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"Recorded {len(manifest)} source/reference hashes.")


if __name__ == "__main__":
    main()
