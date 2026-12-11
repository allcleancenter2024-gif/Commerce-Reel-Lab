"""Create private synthetic browser credentials, run Playwright, revoke access."""

import os
import struct
import subprocess
import sys
import tempfile
import wave
import zlib
from pathlib import Path

from commerce_api.cli import create_user, revoke_user

ROOT = Path(__file__).resolve().parents[1]


def main():
    local = ROOT / ".local"
    local.mkdir(exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="e2e-", dir=local))
    key_file = directory / "browser.key"
    user = create_user("browser-validation", key_file)
    try:
        sample = directory / "silence.wav"
        with wave.open(str(sample), "wb") as output:
            output.setnchannels(1)
            output.setsampwidth(2)
            output.setframerate(8000)
            output.writeframes(b"\0\0" * 8000)
        image = directory / "synthetic.png"

        def chunk(kind, value):
            return (
                struct.pack(">I", len(value))
                + kind
                + value
                + struct.pack(">I", zlib.crc32(kind + value))
            )

        image.write_bytes(
            b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", 32, 32, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress((b"\x00" + b"\x20\x80\x70" * 32) * 32))
            + chunk(b"IEND", b"")
        )
        env = {
            "E2E_IMAGE_FILE": str(image),
            **os.environ,
            "E2E_KEY_FILE": str(key_file),
            "E2E_MEDIA_FILE": str(sample),
        }
        env.pop("NO_COLOR", None)
        npm = "npm.cmd" if os.name == "nt" else "npm"
        result = subprocess.run(
            [npm, "run", "test:e2e", "--", *sys.argv[1:]], cwd=ROOT, env=env, check=False
        )
        code = result.returncode
    finally:
        revoke_user(user)
    raise SystemExit(code)


if __name__ == "__main__":
    main()
