"""Trusted local operator commands; never restore over the live Compose project."""

import argparse
import contextlib
import json
import os
import re
import secrets
import shutil
import subprocess
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from commerce_core.backup import BackupError, verify_bundle
from commerce_core.storage import sha256
from commerce_core.version import VERSION
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".local"
BACKUPS = LOCAL / "backups"
LEDGER = LOCAL / "privacy-ledger"
RUNS = LOCAL / "restore-runs"
STATE = LOCAL / "operator" / "maintenance.json"


def private_dir(path):
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.is_symlink():
        raise BackupError("PRIVATE_DIRECTORY_SYMLINK")
    if os.name == "nt":
        identity = subprocess.check_output(["whoami"], text=True).strip()
        subprocess.run(
            [
                "icacls",
                str(path),
                "/inheritance:r",
                "/grant:r",
                f"{identity}:(OI)(CI)F",
                "*S-1-5-18:(OI)(CI)F",
            ],
            check=True,
            capture_output=True,
        )
    else:
        path.chmod(0o700)


def save_json(path, value):
    # Temporary file + replace keeps the previous ledger intact on interrupted writes.
    temporary = path.with_name(path.name + "." + uuid4().hex + ".tmp")
    with temporary.open("x", encoding="utf-8") as output:
        json.dump(value, output, ensure_ascii=False, indent=2)
        output.flush()
        os.fsync(output.fileno())
    temporary.replace(path)


def run(arguments, *, env=None, output=None, input_file=None, timeout=600):
    result = subprocess.run(
        arguments,
        cwd=ROOT,
        env=env,
        stdin=input_file,
        stdout=output if output is not None else subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
        check=False,
    )
    if result.returncode:
        # Raw database/Compose output is deliberately not echoed.
        code = re.search(rb"Operation failed: ([A-Z_]+)", result.stderr or b"")
        suffix = "_" + code.group(1).decode() if code else ""
        raise BackupError("COMMAND_FAILED" + suffix)
    return result.stdout


def compose(*arguments, **kwargs):
    return run(["docker", "compose", *arguments], **kwargs)


def side(command, *arguments, output=None, mounts=()):
    return compose(
        "run",
        "--rm",
        "--no-deps",
        "-T",
        *[part for mount in mounts for part in ("-v", mount)],
        "api",
        "python",
        "-m",
        "commerce_core.operations",
        command,
        *arguments,
        output=output,
    )


def decoded(value):
    return json.loads(value)


def resume():
    state = json.loads(STATE.read_text())
    side("gate-end", "--token", state["token"])
    if state["services"]:
        compose("up", "--no-deps", "-d", "--wait", *state["services"])
    STATE.unlink()


@contextlib.contextmanager
def maintenance_window():
    private_dir(LOCAL / "operator")
    # The operator directory has inherited private ACLs; the state file is placed there.
    global STATE
    STATE = LOCAL / "operator" / "maintenance.json"
    if STATE.exists():
        raise BackupError("MAINTENANCE_STATE_EXISTS_RUN_RESUME")
    services = compose("ps", "--status", "running", "--services").decode().splitlines()
    state = {"token": str(uuid4()), "services": [s for s in services if s in {"api", "worker"}]}
    with STATE.open("x", encoding="utf-8") as output:
        json.dump(state, output)
        output.flush()
        os.fsync(output.fileno())
    acquired = False
    try:
        side("gate-begin", "--token", state["token"])
        acquired = True
        deadline = time.monotonic() + 60
        while decoded(side("status"))["in_flight"]:
            if time.monotonic() > deadline:
                raise BackupError("JOBS_DID_NOT_DRAIN")
            time.sleep(1)
        if state["services"]:
            compose("stop", "-t", "30", *state["services"])
        yield state["token"]
    finally:
        if acquired:
            resume()
        elif STATE.exists():
            STATE.unlink()


def load_ledger(create=False):
    path = LEDGER / "ledger.json"
    if not path.exists():
        if not create or (BACKUPS.exists() and any(BACKUPS.glob("*/manifest.json"))):
            raise BackupError("LATEST_PRIVACY_LEDGER_REQUIRED")
        private_dir(LEDGER)
        save_json(path, {"id": str(uuid4()), "records": []})
    value = json.loads(path.read_text())
    UUID(value["id"])
    for plan in value["records"]:
        UUID(plan["project_id"])
    return value


def tombstones():
    return load_ledger()["records"]


def current_source_hashes():
    from scripts.snapshot_sources import sources

    return {path.relative_to(ROOT).as_posix(): sha256(path) for path in sources()}


def backup():
    private_dir(BACKUPS)
    identity = str(uuid4())
    folder = BACKUPS / identity
    private_dir(folder)
    with maintenance_window() as token:
        ledger = load_ledger(create=True)
        inventory = decoded(side("inventory", "--token", token))
        configuration = dotenv_values(ROOT / ".env")
        user = configuration["CRL_POSTGRES_USER"]
        database = configuration["CRL_POSTGRES_DB"]
        if not re.fullmatch(r"[a-zA-Z0-9_]+", user + database):
            raise BackupError("INVALID_DATABASE_IDENTIFIER")
        with (folder / "database.dump").open("xb") as output:
            compose(
                "exec",
                "-T",
                "postgres",
                "pg_dump",
                "-U",
                user,
                "-d",
                database,
                "--format=custom",
                "--no-owner",
                "--no-privileges",
                output=output,
            )
        with (folder / "media.tar.gz").open("xb") as output:
            side("archive", "--token", token, output=output)
        save_json(folder / "tombstones.json", tombstones())
        # Capture current code instead of copying a possibly historical QA snapshot.
        save_json(folder / "source-hashes.json", current_source_hashes())
        manifest = {
            "format": 1,
            "privacy_ledger_id": ledger["id"],
            "complete": True,
            "id": identity,
            "version": VERSION,
            "created_at": datetime.now(UTC).isoformat(),
            "inventory": inventory,
            "retention_days": 30,
            "writer_quiescence": True,
            "artifacts": {
                name: sha256(folder / name)
                for name in (
                    "database.dump",
                    "media.tar.gz",
                    "tombstones.json",
                    "source-hashes.json",
                )
            },
        }
        save_json(folder / "manifest.json", manifest)
        verify_bundle(folder)
    return {
        "backup_id": identity,
        "verified": True,
        "files": len(inventory["files"]),
        "version": VERSION,
    }


def bundle_path(identity):
    path = BACKUPS / str(UUID(str(identity)))
    if path.is_symlink() or path.resolve().parent != BACKUPS.resolve():
        raise BackupError("BACKUP_BOUNDARY")
    return path


def restore(identity, keep=False):
    folder = bundle_path(identity)
    manifest = verify_bundle(folder)
    if load_ledger()["id"] != manifest["privacy_ledger_id"]:
        raise BackupError("PRIVACY_LEDGER_ID_MISMATCH")
    if manifest["version"] != VERSION:
        raise BackupError("BACKUP_VERSION_REQUIRES_MIGRATION_PLAN")
    private_dir(RUNS)
    run_id = uuid4().hex
    work = RUNS / run_id
    private_dir(work)
    merged = {
        value["project_id"]: value for value in json.loads((folder / "tombstones.json").read_text())
    }
    merged.update({value["project_id"]: value for value in tombstones()})
    save_json(work / "tombstones.json", list(merged.values()))
    project = "crl-restore-" + run_id[:12]
    assert re.fullmatch(r"crl-restore-[0-9a-f]{12}", project)
    env = {
        **os.environ,
        "CRL_RESTORE_PASSWORD": secrets.token_hex(24),
        "CRL_RESTORE_BACKUP": str(folder.resolve()),
        "CRL_RESTORE_PRIVACY": str(work.resolve()),
    }
    base = ["docker", "compose", "-f", "infra/restore.compose.yaml", "-p", project]
    validated = False
    try:
        run([*base, "up", "-d", "--wait", "postgres"], env=env)
        with (folder / "database.dump").open("rb") as source:
            run(
                [
                    *base,
                    "exec",
                    "-T",
                    "postgres",
                    "pg_restore",
                    "-U",
                    "restore",
                    "-d",
                    "commerce_restore_test",
                    "--no-owner",
                    "--no-privileges",
                    "--exit-on-error",
                ],
                env=env,
                input_file=source,
            )
        run(
            [
                *base,
                "run",
                "--rm",
                "--no-deps",
                "-T",
                "--user",
                "0:0",
                "app",
                "python",
                "-m",
                "commerce_core.operations",
                "extract",
            ],
            env=env,
        )
        result = decoded(
            run(
                [
                    *base,
                    "run",
                    "--rm",
                    "--no-deps",
                    "-T",
                    "app",
                    "python",
                    "-m",
                    "commerce_core.operations",
                    "verify-restore",
                ],
                env=env,
            )
        )
        result["backup_id"] = str(identity)
        result["isolation"] = {"project": project, "host_ports": False, "internal_network": True}
        result["retained"] = keep
        save_json(work / "report.json", result)
        if keep:
            environment = (
                "\n".join(
                    key + "=" + env[key]
                    for key in ("CRL_RESTORE_PASSWORD", "CRL_RESTORE_BACKUP", "CRL_RESTORE_PRIVACY")
                )
                + "\n"
            )
            (work / "restore.env").write_text(environment, encoding="utf-8")
        validated = True
        return result
    finally:
        # Only this newly generated restore project's named volumes are removed.
        if not (keep and validated):
            run([*base, "down", "--volumes", "--remove-orphans"], env=env)


def remove_bundle(folder):
    # Windows recursive deletion is confined to canonical UUID directories in BACKUPS.
    UUID(folder.name)
    if folder.is_symlink() or folder.resolve().parent != BACKUPS.resolve():
        raise BackupError("BACKUP_BOUNDARY")
    shutil.rmtree(folder.resolve())


def delete_project(identity):
    private_dir(LEDGER)
    ledger_path = LEDGER / (str(identity) + ".json")
    with maintenance_window() as token:
        ledger = load_ledger(create=True)
        recorded = next(
            (value for value in ledger["records"] if value["project_id"] == str(identity)), None
        )
        if recorded is not None:
            plan = recorded
            save_json(ledger_path, plan)
        else:
            plan = decoded(side("delete-plan", "--token", token, "--project-id", str(identity)))
            save_json(ledger_path, plan)
            ledger["records"].append(plan)
            save_json(LEDGER / "ledger.json", ledger)  # Durable intent precedes live deletion.
        result = decoded(
            side(
                "delete-project",
                "--token",
                token,
                "--project-id",
                str(identity),
                "--plan",
                "/privacy/plan.json",
                mounts=(str(ledger_path.resolve()) + ":/privacy/plan.json:ro",),
            )
        )
        purged = 0
        if BACKUPS.exists():
            for folder in BACKUPS.iterdir():
                if not folder.is_dir() or not (folder / "manifest.json").is_file():
                    continue
                manifest = json.loads((folder / "manifest.json").read_text())
                if str(identity) in manifest["inventory"]["project_ids"]:
                    remove_bundle(folder)
                    purged += 1
        completed = {**plan, "completed": True}
        save_json(ledger_path, completed)
        ledger["records"] = [
            completed if value["project_id"] == str(identity) else value
            for value in ledger["records"]
        ]
        save_json(LEDGER / "ledger.json", ledger)
    return {**result, "purged_backups": purged, "deletion_ledger_retained": True}


def prune(apply=False):
    cutoff = datetime.now(UTC) - timedelta(days=30)
    candidates = []
    if BACKUPS.exists():
        for folder in BACKUPS.iterdir():
            if not folder.is_dir() or not (folder / "manifest.json").is_file():
                continue
            value = json.loads((folder / "manifest.json").read_text())
            if datetime.fromisoformat(value["created_at"]) < cutoff:
                candidates.append(folder)
    if apply:
        for folder in candidates:
            remove_bundle(folder)
    return {"dry_run": not apply, "expired_backups": len(candidates), "retention_days": 30}


def main():
    global STATE
    STATE = LOCAL / "operator" / "maintenance.json"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=[
            "status",
            "backup",
            "verify",
            "restore-check",
            "cleanup",
            "delete-project",
            "prune-backups",
            "resume",
        ],
    )
    parser.add_argument("--backup-id", type=UUID)
    parser.add_argument("--project-id", type=UUID)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--keep", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "status":
            result = decoded(side("status"))
        elif args.command == "backup":
            result = backup()
        elif args.command in {"verify", "restore-check"}:
            if args.backup_id is None:
                raise BackupError("BACKUP_ID_REQUIRED")
            if args.command == "restore-check":
                result = restore(args.backup_id, args.keep)
            else:
                verify_bundle(bundle_path(args.backup_id))
                result = {"verified": True, "backup_id": str(args.backup_id)}
        elif args.command == "cleanup":
            if args.apply:
                with maintenance_window() as token:
                    result = decoded(side("cleanup", "--token", token, "--apply"))
            else:
                result = decoded(side("cleanup"))
        elif args.command == "delete-project":
            if args.project_id is None:
                raise BackupError("PROJECT_ID_REQUIRED")
            result = delete_project(args.project_id)
        elif args.command == "prune-backups":
            result = prune(args.apply)
        else:
            resume()
            result = {"resumed": True}
        print(json.dumps(result, ensure_ascii=False))
    except Exception as error:
        message = str(error) if isinstance(error, BackupError) else "OPERATOR_COMMAND_FAILED"
        parser.exit(1, f"Operation failed: {message}. No credentials were printed.\n")


if __name__ == "__main__":
    main()
