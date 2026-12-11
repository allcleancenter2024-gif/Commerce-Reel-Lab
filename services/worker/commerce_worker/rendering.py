"""CPU renderer. Original assets are inputs only; outputs are isolated per lease."""

import json
import math
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from commerce_core.editing import frames, srt
from commerce_core.errors import DomainError
from commerce_core.storage import sha256, verified_asset


class RenderCancelled(Exception):
    pass


def command(settings, arguments, folder, cancelled, deadline):
    log = folder / "ffmpeg.log"
    with log.open("ab") as errors:
        process = subprocess.Popen(
            [
                settings.ffmpeg_path,
                "-hide_banner",
                "-v",
                "error",
                "-nostdin",
                "-y",
                "-threads",
                "2",
                "-filter_threads",
                "1",
                "-filter_complex_threads",
                "1",
                *arguments,
            ],
            cwd=folder,
            stdout=subprocess.DEVNULL,
            stderr=errors,
        )
        try:
            while process.poll() is None:
                used = sum(path.stat().st_size for path in folder.rglob("*") if path.is_file())
                if used > settings.max_render_workspace_bytes:
                    raise DomainError(
                        409, "RENDER_STORAGE_LIMIT", "Render workspace exceeded its limit"
                    )
                if shutil.disk_usage(folder).free < settings.min_free_storage_bytes:
                    raise DomainError(503, "STORAGE_PRESSURE", "Free disk space is below its limit")
                if cancelled():
                    raise RenderCancelled()
                if time.monotonic() > deadline:
                    raise DomainError(422, "RENDER_TIMEOUT", "Local render exceeded its time limit")
                time.sleep(0.15)
            if process.returncode:
                raise DomainError(422, "RENDER_FAILED", "Local media processing failed")
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()


def ass(document):
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, Back
Colour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle,
 Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Noto Sans CJK KR,64,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0
,0,100,100,0,0,1,3,1,2,90,90,240,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    def stamp(ms):
        cs = ms // 10
        return f"{cs // 360000}:{cs // 6000 % 60:02}:{cs // 100 % 60:02}.{cs % 100:02}"

    lines = []
    for caption in document.captions:
        text = caption.text.replace("\n", r"\N")
        lines.append(
            f"Dialogue: 0,{stamp(caption.start_ms)},{stamp(caption.end_ms)},"
            f"Default,,0,0,0,,{text}\n"
        )
    raw = header.splitlines()
    rows = []
    for row in raw:
        if (
            rows
            and row
            and not row.startswith(("[", "Script", "PlayRes", "Wrap", "Format:", "Style:"))
        ):
            rows[-1] += row
        else:
            rows.append(row)
    header = "\n".join(rows) + "\n"
    return header + "".join(lines)


def render(settings, document, assets, duration_ms, folder, cancelled):
    cache = Path(
        os.environ.get("XDG_CACHE_HOME", str(Path(tempfile.gettempdir()) / "commerce-font-cache"))
    )
    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.environ["XDG_CACHE_HOME"] = str(cache)
    deadline = time.monotonic() + settings.render_timeout_seconds
    folder.mkdir(parents=True, exist_ok=False)
    originals = {key: verified_asset(settings.storage_root, value) for key, value in assets.items()}
    (folder / "captions.ass").write_text(ass(document), encoding="utf-8")
    (folder / "captions.srt").write_text(srt(document), encoding="utf-8")
    (folder / "narration.txt").write_text(
        "\n\n".join(scene.narration for scene in document.scenes) + "\n", encoding="utf-8"
    )
    visual = sorted(
        (segment for segment in document.segments if segment.track == "video"),
        key=lambda item: item.timeline_in_ms,
    )
    clips = []
    for index, segment in enumerate(visual):
        asset = assets[segment.asset_id]
        count = frames(segment.timeline_out_ms) - frames(segment.timeline_in_ms)
        if count < 1:
            raise DomainError(422, "FRAME_RANGE_EMPTY", "Segment has no output frame")
        filename = f"clip-{index:03}.mp4"
        args = ["-protocol_whitelist", "file,pipe"]
        if asset.mime.startswith("image/"):
            args += ["-loop", "1", "-framerate", "30"]
        else:
            args += ["-ss", f"{segment.source_in_ms / 1000:.3f}"]
        args += [
            "-i",
            str(originals[asset.id]),
            "-an",
            "-vf",
            "scale=1080:1920:force_original_aspect_ratio=increase,"
            "crop=1080:1920,setsar=1,fps=30,setpts=PTS-STARTPTS,"
            "tpad=stop_mode=clone:stop_duration=0.04",
            "-frames:v",
            str(count),
            "-c:v",
            "libx264",
            "-threads",
            "2",
            "-preset",
            "veryfast",
            "-crf",
            "22",
            "-pix_fmt",
            "yuv420p",
            filename,
        ]
        command(settings, args, folder, cancelled, deadline)
        clips.append(f"file '{filename}'")
    (folder / "concat.txt").write_text("\n".join(clips) + "\n", encoding="ascii")
    command(
        settings,
        ["-f", "concat", "-safe", "1", "-i", "concat.txt", "-c", "copy", "visual.mp4"],
        folder,
        cancelled,
        deadline,
    )
    duration = duration_ms / 1000
    args = ["-i", "visual.mp4", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
    filters = []
    tracks = {"voice": [], "music": []}
    audio = [item for item in document.segments if item.track != "video"]
    for index, segment in enumerate(audio, 2):
        args += ["-protocol_whitelist", "file,pipe", "-i", str(originals[segment.asset_id])]
        label = f"a{index}"
        filters.append(
            f"[{index}:a]atrim=start={segment.source_in_ms / 1000:.3f}:"
            f"end={segment.source_out_ms / 1000:.3f},asetpts=PTS-STARTPTS,"
            f"aresample=48000,aformat=channel_layouts=stereo,"
            f"adelay={segment.timeline_in_ms}:all=1[{label}]"
        )
        tracks[segment.track].append(label)
    filters.append(f"[1:a]atrim=duration={duration},asplit=2[svoice][smusic]")
    for track in ("voice", "music"):
        labels = [f"s{track}", *tracks[track]]
        joined = "".join(f"[{label}]" for label in labels)
        filters.append(f"{joined}amix=inputs={len(labels)}:normalize=0[{track}]")
    filters += [
        "[voice]asplit=2[voiceout][side]",
        "[music]volume=0.18[mquiet]",
        "[mquiet][side]sidechaincompress=threshold=0.02:ratio=8:attack=20:release=250[duck]",
        "[voiceout][duck]amix=inputs=2:normalize=0,"
        "loudnorm=I=-16:TP=-1:LRA=11,aresample=48000[aout]",
        "[0:v]ass=filename=captions.ass[vout]",
    ]
    (folder / "filters.txt").write_text(";\n".join(filters), encoding="ascii")
    args += [
        "-filter_complex_script",
        "filters.txt",
        "-map",
        "[vout]",
        "-map",
        "[aout]",
        "-c:v",
        "libx264",
        "-threads",
        "2",
        "-preset",
        "veryfast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-r",
        "30",
        "-frames:v",
        str(frames(duration_ms)),
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        "48000",
        "-ac",
        "2",
        "-t",
        str(duration),
        "-movflags",
        "+faststart",
        "final.mp4",
    ]
    command(settings, args, folder, cancelled, deadline)
    command(
        settings,
        [
            "-i",
            "final.mp4",
            "-vf",
            "scale=270:480,drawtext=text='REVIEW ONLY':fontsize=24:"
            "fontcolor=white:box=1:boxcolor=black@0.7:x=(w-tw)/2:y=30",
            "-c:v",
            "libx264",
            "-threads",
            "2",
            "-preset",
            "veryfast",
            "-crf",
            "27",
            "-c:a",
            "aac",
            "-b:a",
            "64k",
            "-movflags",
            "+faststart",
            "preview.mp4",
        ],
        folder,
        cancelled,
        deadline,
    )
    probe = subprocess.run(
        [
            settings.ffprobe_path,
            "-v",
            "error",
            "-show_format",
            "-show_streams",
            "-of",
            "json",
            str(folder / "final.mp4"),
        ],
        capture_output=True,
        timeout=max(0.1, min(settings.probe_timeout_seconds, deadline - time.monotonic())),
        check=True,
    )
    data = json.loads(probe.stdout)
    video = next(item for item in data["streams"] if item["codec_type"] == "video")
    sound = next(item for item in data["streams"] if item["codec_type"] == "audio")
    checks = {
        "dimensions": (video["width"], video["height"]) == (1080, 1920),
        "fps": video["r_frame_rate"] == "30/1",
        "frames": int(video["nb_frames"]) == frames(duration_ms),
        "video_codec": video["codec_name"] == "h264",
        "pixel_format": video["pix_fmt"] == "yuv420p",
        "sample_aspect_ratio": video["sample_aspect_ratio"] == "1:1",
        "audio_codec": sound["codec_name"] == "aac",
        "audio_layout": sound.get("channels") == 2 and sound["sample_rate"] == "48000",
        "duration": abs(float(data["format"]["duration"]) - duration) <= 1 / 30,
    }
    loudness = subprocess.run(
        [
            settings.ffmpeg_path,
            "-hide_banner",
            "-nostdin",
            "-i",
            str(folder / "final.mp4"),
            "-af",
            "loudnorm=I=-16:TP=-1:LRA=11:print_format=json",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        timeout=max(0.1, deadline - time.monotonic()),
        check=True,
    ).stderr.decode(errors="replace")
    measurement = json.loads(loudness[loudness.rfind("{") : loudness.rfind("}") + 1])
    integrated, peak = float(measurement["input_i"]), float(measurement["input_tp"])
    audible = math.isfinite(integrated)
    warnings = [] if audible else ["SILENT_AUDIO_REQUIRES_HUMAN_REVIEW"]
    if audible and not (-16.5 <= integrated <= -13.5 and peak <= -0.9):
        warnings.append("LOUDNESS_REQUIRES_HUMAN_REVIEW")
    qa = {
        "passed": all(checks.values()),
        "checks": checks,
        "duration_ms": duration_ms,
        "integrated_lufs": integrated if audible else None,
        "true_peak_dbtp": peak if math.isfinite(peak) else None,
        "warnings": warnings,
        "source": "local_ffmpeg",
        "human_review_required": True,
    }
    names = {
        "mp4": "final.mp4",
        "srt": "captions.srt",
        "txt": "narration.txt",
        "ass": "captions.ass",
        "preview": "preview.mp4",
    }
    files = {
        kind: {
            "uri": str((folder / name).relative_to(settings.storage_root.resolve())),
            "hash": sha256(folder / name),
        }
        for kind, name in names.items()
    }
    # Keep only deliverables and small diagnostics; intermediate full-HD clips are disposable.
    for path in [*folder.glob("clip-*.mp4"), folder / "visual.mp4"]:
        path.unlink()
    return files, qa
