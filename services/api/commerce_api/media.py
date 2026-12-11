import hashlib
import json
import os
import subprocess
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from uuid import uuid4

from commerce_core.errors import DomainError
from fastapi import UploadFile


def sniff_mime(header: bytes) -> str:
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if header.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if header[:4] == b"RIFF" and header[8:12] == b"WAVE":
        return "audio/wav"
    if len(header) >= 12 and header[4:8] == b"ftyp":
        return "video/mp4"
    raise DomainError(415, "UNSUPPORTED_MEDIA", "Only PNG, JPEG, WAV and MP4 are supported")


def safe_name(filename: str | None) -> str:
    if not filename or len(filename) > 200 or any(c in filename for c in "/\\:\x00"):
        raise DomainError(422, "UNSAFE_FILENAME", "A plain file name is required")
    if filename in {".", ".."}:
        raise DomainError(422, "UNSAFE_FILENAME", "A plain file name is required")
    return filename


def probe(path: Path, mime: str, settings) -> dict:
    args = [
        settings.ffprobe_path,
        "-v",
        "error",
        "-protocol_whitelist",
        "file",
        "-show_entries",
        "format=duration,format_name:stream=codec_type,codec_name,width,height,"
        "sample_aspect_ratio,r_frame_rate:stream_tags=rotate:stream_side_data=rotation",
        "-of",
        "json",
        str(path),
    ]
    try:
        result = subprocess.run(
            args, check=True, capture_output=True, timeout=settings.probe_timeout_seconds
        )
        if len(result.stdout) > 1024 * 1024:
            raise ValueError("Probe output exceeded limit")
        data = json.loads(result.stdout)
        streams = data.get("streams", [])
        if not streams:
            raise ValueError("No streams")
        codecs = {item.get("codec_name") for item in streams}
        if mime == "image/png" and codecs != {"png"}:
            raise ValueError("PNG mismatch")
        if mime == "image/jpeg" and codecs != {"mjpeg"}:
            raise ValueError("JPEG mismatch")
        if mime == "audio/wav" and any(item.get("codec_type") != "audio" for item in streams):
            raise ValueError("WAV mismatch")
        if mime == "video/mp4" and not any(item.get("codec_type") == "video" for item in streams):
            raise ValueError("No video")
        duration = 0
        if not mime.startswith("image/"):
            duration = int(
                (Decimal(data["format"]["duration"]) * 1000).to_integral_value(
                    rounding=ROUND_HALF_UP
                )
            )
            if duration <= 0 or duration > settings.max_media_duration_ms:
                raise DomainError(
                    422, "MEDIA_DURATION_EXCEEDED", "Media duration is outside limits"
                )
        for stream in streams:
            if stream.get("codec_type") == "video" and (
                stream.get("width", 0) <= 0 or stream.get("height", 0) <= 0
            ):
                raise DomainError(422, "INVALID_MEDIA", "Media dimensions are invalid")
            if stream.get("width", 0) * stream.get("height", 0) > settings.max_image_pixels:
                raise DomainError(
                    422, "MEDIA_DIMENSIONS_EXCEEDED", "Media dimensions exceed limits"
                )
        return {"duration_ms": duration, "streams": streams}
    except FileNotFoundError:
        raise DomainError(503, "PROBE_UNAVAILABLE", "ffprobe is not installed") from None
    except subprocess.TimeoutExpired:
        raise DomainError(422, "PROBE_TIMEOUT", "Media inspection timed out") from None
    except (subprocess.CalledProcessError, ValueError, KeyError, InvalidOperation, OverflowError):
        raise DomainError(422, "INVALID_MEDIA", "Media could not be validated") from None


def store_upload(upload: UploadFile, project_id, settings) -> tuple[Path, str, str, int, dict]:
    safe_name(upload.filename)
    root = settings.storage_root.resolve()
    quarantine = root / "quarantine" / str(project_id)
    quarantine.mkdir(parents=True, exist_ok=True)
    path = quarantine / f"{uuid4().hex}.part"
    total = 0
    digest = hashlib.sha256()
    try:
        with path.open("xb") as output:
            while chunk := upload.file.read(1024 * 1024):
                total += len(chunk)
                if total > settings.max_upload_bytes:
                    raise DomainError(413, "UPLOAD_TOO_LARGE", "Upload exceeds file size limit")
                digest.update(chunk)
                output.write(chunk)
            output.flush()
            os.fsync(output.fileno())
        with path.open("rb") as source:
            mime = sniff_mime(source.read(32))
        declared = (upload.content_type or "").lower().split(";")[0]
        allowed = {mime, "application/octet-stream"}
        if mime == "audio/wav":
            allowed.add("audio/x-wav")
        if declared not in allowed:
            raise DomainError(415, "MIME_MISMATCH", "Declared MIME does not match file signature")
        metadata = probe(path, mime, settings)
        target_dir = root / "originals" / str(project_id)
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / f"{uuid4().hex}.bin"
        path.rename(target)
        return target, digest.hexdigest(), mime, total, metadata
    finally:
        path.unlink(missing_ok=True)
