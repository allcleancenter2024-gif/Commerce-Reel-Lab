"""Bounded FFmpeg candidate detection; never edits an original or document."""

import re
import time
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from commerce_core.errors import DomainError
from commerce_core.jobs import settle
from commerce_core.models import Asset
from commerce_core.storage import sha256, verified_asset
from sqlalchemy.orm import Session

from commerce_worker.rendering import RenderCancelled, command

NUMBER = r"[0-9]+(?:\.[0-9]+)?"


def milliseconds(value, duration):
    return min(
        duration,
        max(0, int((Decimal(value) * 1000).quantize(Decimal("1"), rounding=ROUND_HALF_UP))),
    )


def candidates(log, duration):
    silence = []
    start = None
    for match in re.finditer(r"silence_(start|end): (" + NUMBER + r")", log):
        kind, raw = match.groups()
        point = milliseconds(raw, duration)
        if kind == "start":
            start = point
        elif start is not None:
            if point - start >= 500:
                silence.append({"start_ms": start, "end_ms": point})
            start = None
    if start is not None and duration - start >= 500:
        silence.append({"start_ms": start, "end_ms": duration})
    cuts = sorted(
        {milliseconds(value, duration) for value in re.findall(r"pts_time:(" + NUMBER + r")", log)}
    )
    return {
        "silence": silence[:1000],
        "scene_cuts_ms": [point for point in cuts if 0 < point < duration][:1000],
        "thresholds": {"silence_db": -35, "silence_min_ms": 500, "scene_score": "0.3"},
        "requires_review": True,
    }


def execute(engine, ticket, lock_owned, settings):
    with Session(engine) as session:
        project, job = lock_owned(session, ticket)
        if job is None:
            return
        if job.cancel_requested:
            raise RenderCancelled()
        if project.revision != job.revision:
            raise DomainError(409, "REVISION_CONFLICT", "Project changed before analysis")
        asset = session.get(Asset, UUID(job.input_data["asset_id"]))
        if asset is None or asset.project_id != project.id or asset.rights_status != "approved":
            raise DomainError(409, "RIGHTS_NOT_APPROVED", "Approved source is required")
        source = verified_asset(settings.storage_root, asset)
        duration, digest = asset.duration_ms, asset.hash
        streams = asset.probe_data["streams"]
        session.expunge(asset)
        job.status = "running"
        job.operation_id = "local:" + str(job.id)
        session.commit()

    def cancelled():
        with Session(engine) as session:
            project, job = lock_owned(session, ticket)
            return job is None or job.cancel_requested or project.revision != job.revision

    folder = settings.storage_root.resolve() / "renders" / str(ticket["id"]) / str(ticket["token"])
    folder.mkdir(parents=True, exist_ok=False)
    deadline = time.monotonic() + settings.render_timeout_seconds
    args = ["-v", "info", "-protocol_whitelist", "file,pipe", "-i", str(source)]
    has_video = any(s.get("codec_type") == "video" for s in streams)
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    if has_video:
        args += ["-map", "0:v:0", "-vf", "select='gt(scene,0.3)',showinfo"]
    else:
        args += ["-vn"]
    if has_audio:
        args += ["-map", "0:a:0", "-af", "silencedetect=noise=-35dB:d=0.5"]
    else:
        args += ["-an"]
    command(settings, [*args, "-f", "null", "-"], folder, cancelled, deadline)
    result = candidates((folder / "ffmpeg.log").read_text(errors="replace"), duration)
    files = {}
    if has_video:
        command(
            settings,
            [
                "-protocol_whitelist",
                "file,pipe",
                "-i",
                str(source),
                "-map",
                "0:v:0",
                "-map",
                "0:a:0?",
                "-vf",
                "scale=640:640:force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "28",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "96k",
                "-movflags",
                "+faststart",
                "proxy.mp4",
            ],
            folder,
            cancelled,
            deadline,
        )
        command(
            settings,
            [
                "-protocol_whitelist",
                "file,pipe",
                "-i",
                str(source),
                "-map",
                "0:v:0",
                "-an",
                "-vf",
                "scale=320:320:force_original_aspect_ratio=decrease",
                "-frames:v",
                "1",
                "thumbnail.jpg",
            ],
            folder,
            cancelled,
            deadline,
        )
        names = {"proxy": "proxy.mp4", "thumbnail": "thumbnail.jpg"}
    else:
        command(
            settings,
            [
                "-protocol_whitelist",
                "file,pipe",
                "-i",
                str(source),
                "-vn",
                "-c:a",
                "aac",
                "-b:a",
                "96k",
                "-movflags",
                "+faststart",
                "proxy.m4a",
            ],
            folder,
            cancelled,
            deadline,
        )
        names = {"proxy": "proxy.m4a"}
    for kind, name in names.items():
        path = folder / name
        files[kind] = {
            "uri": str(path.relative_to(settings.storage_root.resolve())),
            "hash": sha256(path),
        }
    # Logs contain local paths and are never exposed in the public result.
    (folder / "ffmpeg.log").unlink()
    with Session(engine) as session:
        project, job = lock_owned(session, ticket)
        if job is None:
            return
        if job.cancel_requested:
            raise RenderCancelled()
        current = session.get(Asset, asset.id)
        if (
            project.revision != job.revision
            or current is None
            or current.rights_status != "approved"
        ):
            raise DomainError(409, "REVISION_CONFLICT", "Source changed during analysis")
        verified_asset(settings.storage_root, current)
        settle(session, project, job, "succeeded", 0)
        job.result = {
            **result,
            "files": files,
            "asset_id": str(asset.id),
            "source_hash": digest,
            "local": True,
            "kind": "media_analysis",
            "audio_analyzed": has_audio,
            "video_analyzed": has_video,
        }
        session.commit()
