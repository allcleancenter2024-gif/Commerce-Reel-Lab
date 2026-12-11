"""Create a consistent backup and rehearse restore in an isolated Compose project."""

import json
import sys

from commerce_core.backup import BackupError

from scripts.operate import LOCAL, backup, private_dir, restore, save_json


def main():
    try:
        saved = backup()
        proof = restore(saved["backup_id"])
        directory = LOCAL / "operator"
        private_dir(directory)
        result = {"backup": saved, "restore": proof}
        save_json(directory / "last-restore-proof.json", result)
        print(json.dumps(result, ensure_ascii=False))
    except Exception as error:
        code = str(error) if isinstance(error, BackupError) else "INTERNAL_FAILURE"
        sys.exit("Restore rehearsal failed: " + code)


if __name__ == "__main__":
    main()
