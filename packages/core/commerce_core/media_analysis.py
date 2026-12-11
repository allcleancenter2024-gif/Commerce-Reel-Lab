"""Transport-independent analysis admission, explicit EDL application and delivery checks."""

from uuid import UUID

from pydantic import ValidationError

from commerce_core.editing import cut_interval, source_to_timeline
from commerce_core.errors import DomainError
from commerce_core.models import Asset, Job
from commerce_core.revisions import check_revision, owned_project
from commerce_core.storage import verified_asset
from commerce_core.workflow import current, enqueue_local, save_snapshot, view


def source(session, project, asset_id, settings):
    asset = session.get(Asset, asset_id)
    if asset is None or asset.project_id != project.id:
        raise DomainError(404, "ASSET_NOT_FOUND", "Source not found")
    if asset.rights_status != "approved":
        raise DomainError(409, "RIGHTS_NOT_APPROVED", "Approved source is required")
    if not asset.mime.startswith(("video/", "audio/")) or not asset.duration_ms:
        raise DomainError(422, "ANALYSIS_UNSUPPORTED", "Video or audio source required")
    verified_asset(settings.storage_root, asset)
    return asset


def request_analysis(session, owner, project_id, asset_id, payload, settings):
    project = owned_project(session, owner, project_id, lock=True)
    check_revision(project, payload.expected_revision)
    asset = source(session, project, asset_id, settings)
    return enqueue_local(
        session,
        owner,
        project_id,
        project.revision,
        "media_analysis",
        {"asset_id": str(asset.id), "source_hash": asset.hash},
        settings=settings,
    )


def apply_silence(session, owner, project_id, job_id, payload, settings):
    project = owned_project(session, owner, project_id, lock=True)
    check_revision(project, payload.expected_revision)
    job = session.get(Job, job_id)
    if job is None or job.project_id != project.id:
        raise DomainError(404, "JOB_NOT_FOUND", "Analysis not found")
    if (
        job.kind != "media_analysis"
        or job.status != "succeeded"
        or job.revision != project.revision
    ):
        raise DomainError(409, "ANALYSIS_STALE", "Current completed analysis required")
    asset = source(session, project, UUID(job.input_data["asset_id"]), settings)
    if asset.hash != job.result["source_hash"]:
        raise DomainError(409, "ASSET_HASH_MISMATCH", "Source changed")
    _, _, document = current(session, project)
    intervals = []
    for index in set(payload.indices):
        if index < 0 or index >= len(job.result["silence"]):
            raise DomainError(422, "INVALID_CANDIDATE", "Candidate index is invalid")
        item = job.result["silence"][index]
        mapped = source_to_timeline(document, asset.id, item["start_ms"], item["end_ms"], "voice")
        if not mapped:
            mapped = source_to_timeline(
                document, asset.id, item["start_ms"], item["end_ms"], "video"
            )
        if not mapped:
            raise DomainError(409, "SOURCE_NOT_ON_TIMELINE", "Candidate is absent from timeline")
        intervals.extend(mapped)
    merged = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    try:
        for start, end in reversed(merged):
            document = cut_interval(document, start, end)
    except ValidationError:
        raise DomainError(422, "INVALID_CUT", "Cut leaves less than one frame") from None
    save_snapshot(session, project, document, owner)
    session.commit()
    return view(session, project)


def preview_file(session, owner, project_id, job_id, kind, settings):
    from commerce_core.storage import safe_path, sha256

    project = owned_project(session, owner, project_id)
    job = session.get(Job, job_id)
    if job is None or job.project_id != project.id:
        raise DomainError(404, "JOB_NOT_FOUND", "Analysis not found")
    if (
        job.kind != "media_analysis"
        or job.status != "succeeded"
        or job.revision != project.revision
    ):
        raise DomainError(409, "ANALYSIS_STALE", "Current completed analysis required")
    source(session, project, UUID(job.input_data["asset_id"]), settings)
    metadata = job.result.get("files", {}).get(kind)
    if metadata is None:
        raise DomainError(404, "PREVIEW_NOT_FOUND", "Preview unavailable for this source")
    path = safe_path(settings.storage_root, metadata["uri"])
    if sha256(path) != metadata["hash"]:
        raise DomainError(409, "PREVIEW_HASH_MISMATCH", "Preview integrity check failed")
    mime = (
        "image/jpeg"
        if kind == "thumbnail"
        else ("audio/mp4" if path.suffix == ".m4a" else "video/mp4")
    )
    return path, mime
