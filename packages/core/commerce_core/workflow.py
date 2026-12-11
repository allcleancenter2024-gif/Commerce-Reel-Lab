"""Versioned manual content, approval gates, and admission for local work."""

import hashlib
import json
from datetime import UTC, datetime
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import func, select, update

from commerce_core.editing import (
    EditingDocument,
    Segment,
    TranscriptWord,
    cut_interval,
    source_to_timeline,
)
from commerce_core.errors import DomainError
from commerce_core.models import (
    Approval,
    Asset,
    AuditEvent,
    Claim,
    DocumentHead,
    DocumentSnapshot,
    Export,
    Job,
    Outbox,
    Product,
    RenderArtifact,
)
from commerce_core.revisions import changed, check_revision, owned_project
from commerce_core.storage import safe_path, sha256, verified_asset

CHECKS = {
    "facts_verified": {"sources_checked", "rights_checked", "claims_checked"},
    "storyboard_approved": {"script_checked", "timing_checked"},
    "qa_passed": {
        "product_fidelity",
        "claims_verified",
        "rights_verified",
        "ai_disclosure",
        "captions_reviewed",
        "audio_reviewed",
    },
    "export_approved": {"final_reviewed", "manual_publish_only"},
}


def event(session, project, actor, kind, entity_id, details=None):
    session.add(
        AuditEvent(
            project_id=project.id,
            revision=project.revision,
            actor=actor,
            kind=kind,
            entity_id=entity_id,
            details=details or {},
        )
    )


def content_hash(content):
    return hashlib.sha256(
        json.dumps(content, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def current(session, project):
    head = session.get(DocumentHead, project.id)
    if head is None:
        return head, None, EditingDocument()
    snapshot = session.get(DocumentSnapshot, head.snapshot_id)
    if snapshot is None or snapshot.project_id != project.id:
        raise DomainError(409, "DOCUMENT_CORRUPT", "Document snapshot is unavailable")
    if content_hash(snapshot.content) != snapshot.content_hash:
        raise DomainError(409, "DOCUMENT_CORRUPT", "Document integrity check failed")
    return head, snapshot, EditingDocument.model_validate(snapshot.content)


def view(session, project):
    head, snapshot, document = current(session, project)
    return {
        "project_revision": project.revision,
        "snapshot_id": snapshot.id if snapshot else None,
        "document": document.model_dump(mode="json"),
        "can_undo": bool(head and head.undo_ids),
        "can_redo": bool(head and head.redo_ids),
    }


def references(session, project, document, *, ready=False, root=None):
    asset_ids = {identity for scene in document.scenes for identity in scene.asset_refs}
    asset_ids |= {segment.asset_id for segment in document.segments}
    asset_ids |= {word.asset_id for word in document.words}
    claim_ids = {identity for scene in document.scenes for identity in scene.claim_ids}
    claim_ids |= {identity for caption in document.captions for identity in caption.claim_ids}
    assets = {
        asset.id: asset
        for asset in session.scalars(
            select(Asset).where(Asset.project_id == project.id, Asset.id.in_(asset_ids))
        )
    }
    claims = {
        claim.claim_id: claim
        for claim in session.scalars(
            select(Claim).where(Claim.project_id == project.id, Claim.claim_id.in_(claim_ids))
        )
    }
    if set(assets) != asset_ids:
        raise DomainError(404, "ASSET_NOT_FOUND", "A referenced asset is unavailable")
    if set(claims) != claim_ids:
        raise DomainError(404, "CLAIM_NOT_FOUND", "A referenced claim is unavailable")
    scenes = {scene.id: scene for scene in document.scenes}
    if sum(scene.duration_ms for scene in document.scenes) > project.target_duration_ms:
        raise DomainError(422, "SCENE_DURATION_MISMATCH", "Scenes exceed target duration")
    for segment in document.segments:
        asset = assets[segment.asset_id]
        if segment.timeline_out_ms > project.target_duration_ms:
            raise DomainError(422, "TIMELINE_TOO_LONG", "Timeline exceeds target duration")
        if segment.track == "video":
            if not asset.mime.startswith(("image/", "video/")):
                raise DomainError(422, "INVALID_VISUAL_ASSET", "Visual track needs image or video")
        elif not any(stream.get("codec_type") == "audio" for stream in asset.probe_data["streams"]):
            raise DomainError(422, "INVALID_AUDIO_ASSET", "Audio track needs an audio stream")
        if not asset.mime.startswith("image/") and segment.source_out_ms > asset.duration_ms:
            raise DomainError(422, "SOURCE_RANGE_EXCEEDED", "Segment exceeds source duration")
        if (
            ready
            and segment.track == "video"
            and (
                segment.scene_id not in scenes
                or segment.asset_id not in scenes[segment.scene_id].asset_refs
            )
        ):
            raise DomainError(
                409, "SCENE_ASSET_MISMATCH", "Visual segments must match their scenes"
            )
    for word in document.words:
        if not any(
            s.get("codec_type") == "audio" for s in assets[word.asset_id].probe_data["streams"]
        ):
            raise DomainError(422, "INVALID_AUDIO_ASSET", "Source words require audio")
        if word.end_ms > assets[word.asset_id].duration_ms:
            raise DomainError(422, "WORD_RANGE_EXCEEDED", "Word exceeds original source duration")
    for caption in document.captions:
        if caption.end_ms > project.target_duration_ms:
            raise DomainError(422, "CAPTION_TOO_LONG", "Caption exceeds target duration")
        if ready:
            linked = set(caption.claim_ids)
            if caption.scene_id is not None:
                linked |= set(scenes[caption.scene_id].claim_ids)
            if not linked:
                raise DomainError(409, "CLAIM_REQUIRED", "Caption needs reviewed claim references")
            if caption.needs_review:
                raise DomainError(409, "CAPTION_REVIEW_REQUIRED", "Review captions changed by cuts")
    if ready:
        if not document.scenes or not assets:
            raise DomainError(409, "CONTENT_REQUIRED", "Scenes and source assets are required")
        if not session.scalar(select(Product.id).where(Product.project_id == project.id).limit(1)):
            raise DomainError(409, "PRODUCT_REQUIRED", "A product is required")
        for scene in document.scenes:
            if scene.narration.strip() and not scene.claim_ids:
                raise DomainError(
                    409, "CLAIM_REQUIRED", "Narration needs reviewed claim references"
                )
        if any(asset.rights_status != "approved" for asset in assets.values()):
            raise DomainError(
                409, "RIGHTS_NOT_APPROVED", "Referenced asset rights are not approved"
            )
        if any(claim.status != "approved" for claim in claims.values()):
            raise DomainError(409, "CLAIM_NOT_APPROVED", "Referenced claims are not approved")
        if root is not None:
            for asset in assets.values():
                verified_asset(root, asset)
    return assets, claims


def complete_timeline(project, document):
    visual = sorted(
        (segment for segment in document.segments if segment.track == "video"),
        key=lambda segment: segment.timeline_in_ms,
    )
    cursor = 0
    for segment in visual:
        if segment.timeline_in_ms != cursor:
            raise DomainError(409, "TIMELINE_GAP", "Visual track must be continuous")
        cursor = segment.timeline_out_ms
    if cursor != project.target_duration_ms:
        raise DomainError(409, "DURATION_MISMATCH", "Visual duration must equal the project target")
    if sum(scene.duration_ms for scene in document.scenes) != project.target_duration_ms:
        raise DomainError(409, "SCENE_DURATION_MISMATCH", "Scene duration must equal the target")
    if {segment.scene_id for segment in visual} != {scene.id for scene in document.scenes}:
        raise DomainError(409, "SCENE_UNUSED", "Every scene must appear on the visual track")


def save_snapshot(session, project, document, actor, *, undo_ids=None, redo_ids=None):
    head, previous, before = current(session, project)
    references(session, project, document)
    old_words = {word.id: word for word in before.words}
    # A removed word ID remains immutable if reintroduced from an older snapshot.
    if document.words:
        for content in session.scalars(
            select(DocumentSnapshot.content).where(DocumentSnapshot.project_id == project.id)
        ):
            for value in content.get("words", []):
                old_words.setdefault(UUID(value["id"]), TranscriptWord.model_validate(value))
    for word in document.words:
        old = old_words.get(word.id)
        if old and (old.asset_id, old.start_ms, old.end_ms) != (
            word.asset_id,
            word.start_ms,
            word.end_ms,
        ):
            raise DomainError(
                409, "WORD_TIME_IMMUTABLE", "Use a new word ID to correct source timing"
            )
    if previous is None:
        empty = before.model_dump(mode="json")
        previous = DocumentSnapshot(
            project_id=project.id,
            revision=project.revision,
            content=empty,
            content_hash=content_hash(empty),
        )
        session.add(previous)
        session.flush()
    old_undo = list(head.undo_ids) if head else []
    changed(project)
    for item in [*document.segments, *document.captions]:
        item.revision = project.revision
    content = document.model_dump(mode="json")
    snapshot = DocumentSnapshot(
        project_id=project.id,
        revision=project.revision,
        parent_id=previous.id,
        content=content,
        content_hash=content_hash(content),
    )
    session.add(snapshot)
    session.flush()
    if head is None:
        head = DocumentHead(
            project_id=project.id, snapshot_id=snapshot.id, undo_ids=[], redo_ids=[]
        )
        session.add(head)
    head.snapshot_id = snapshot.id
    head.undo_ids = (undo_ids if undo_ids is not None else [*old_undo, str(previous.id)])[-100:]
    head.redo_ids = (redo_ids if redo_ids is not None else [])[-100:]
    event(session, project, actor, "document.saved", snapshot.id)
    session.flush()
    return snapshot


def save(session, owner, project_id, payload):
    project = owned_project(session, owner, project_id, lock=True)
    check_revision(project, payload.expected_revision)
    save_snapshot(session, project, payload.document, owner)
    session.commit()
    return view(session, project)


def history(session, owner, project_id, payload, direction):
    project = owned_project(session, owner, project_id, lock=True)
    check_revision(project, payload.expected_revision)
    head, previous, _ = current(session, project)
    stack = list(head.undo_ids if direction == "undo" else head.redo_ids) if head else []
    if not stack:
        raise DomainError(409, "HISTORY_EMPTY", "No history is available")
    target = session.get(DocumentSnapshot, UUID(stack[-1]))
    if (
        target is None
        or target.project_id != project.id
        or content_hash(target.content) != target.content_hash
    ):
        raise DomainError(409, "DOCUMENT_CORRUPT", "History integrity check failed")
    if direction == "undo":
        undo, redo = stack[:-1], [*head.redo_ids, str(previous.id)]
    else:
        undo, redo = [*head.undo_ids, str(previous.id)], stack[:-1]
    save_snapshot(
        session,
        project,
        EditingDocument.model_validate(target.content),
        owner,
        undo_ids=undo,
        redo_ids=redo,
    )
    session.commit()
    return view(session, project)


def build_timeline(session, owner, project_id, payload):
    project = owned_project(session, owner, project_id, lock=True)
    check_revision(project, payload.expected_revision)
    _, _, document = current(session, project)
    assets, _ = references(session, project, document)
    document.segments = []
    cursor = 0
    for scene in document.scenes:
        asset = next(
            (
                assets[item]
                for item in scene.asset_refs
                if assets[item].mime.startswith(("image/", "video/"))
            ),
            None,
        )
        if asset is None:
            raise DomainError(409, "VISUAL_REQUIRED", "Select a visual asset for every scene")
        document.segments.append(
            Segment(
                asset_id=asset.id,
                scene_id=scene.id,
                source_in_ms=0,
                source_out_ms=scene.duration_ms,
                timeline_in_ms=cursor,
                timeline_out_ms=cursor + scene.duration_ms,
                track="video",
            )
        )
        cursor += scene.duration_ms
    for track, identity in (("voice", payload.voice_asset_id), ("music", payload.music_asset_id)):
        if identity:
            asset = session.scalar(
                select(Asset).where(Asset.id == identity, Asset.project_id == project.id)
            )
            if asset is None:
                raise DomainError(404, "ASSET_NOT_FOUND", "Audio asset not found")
            if asset.duration_ms <= 0 or not any(
                stream.get("codec_type") == "audio" for stream in asset.probe_data["streams"]
            ):
                raise DomainError(422, "INVALID_AUDIO_ASSET", "Choose an audio source")
            duration = min(asset.duration_ms, project.target_duration_ms)
            if duration < 34:
                raise DomainError(422, "INVALID_AUDIO_ASSET", "Audio must span a video frame")
            document.segments.append(
                Segment(
                    asset_id=identity,
                    source_in_ms=0,
                    source_out_ms=duration,
                    timeline_in_ms=0,
                    timeline_out_ms=duration,
                    track=track,
                )
            )
    save_snapshot(session, project, document, owner)
    session.commit()
    return view(session, project)


def cut(session, owner, project_id, payload):
    project = owned_project(session, owner, project_id, lock=True)
    check_revision(project, payload.expected_revision)
    _, _, document = current(session, project)
    try:
        result = cut_interval(document, payload.start_ms, payload.end_ms)
    except ValidationError:
        raise DomainError(
            422, "INVALID_CUT", "Cut leaves a segment shorter than one frame"
        ) from None
    save_snapshot(session, project, result, owner)
    session.commit()
    return view(session, project)


def valid_approval(session, project, stage, job_id=None):
    row = session.scalar(
        select(Approval).where(
            Approval.project_id == project.id,
            Approval.revision == project.revision,
            Approval.stage == stage,
            Approval.invalidated_at.is_(None),
        )
    )
    if row is None or (job_id is not None and row.job_id != job_id):
        raise DomainError(409, "APPROVAL_REQUIRED", f"Current {stage} approval is required")
    return row


def artifact_for_job(session, project, job_id):
    artifact = session.scalar(
        select(RenderArtifact).where(
            RenderArtifact.project_id == project.id, RenderArtifact.job_id == job_id
        )
    )
    head, _, _ = current(session, project)
    if (
        artifact is None
        or artifact.revision != project.revision
        or not head
        or artifact.snapshot_id != head.snapshot_id
    ):
        raise DomainError(409, "RENDER_STALE", "A render for the current revision is required")
    job = session.get(Job, job_id)
    if job.status != "succeeded" or not artifact.qa.get("passed"):
        raise DomainError(409, "RENDER_QA_FAILED", "Render technical checks have not passed")
    return artifact


def verify_artifact(root, artifact, formats=("mp4", "srt", "txt")):
    for kind in formats:
        metadata = artifact.files[kind]
        if sha256(safe_path(root, metadata["uri"])) != metadata["hash"]:
            raise DomainError(409, "EXPORT_HASH_MISMATCH", "Render artifact integrity check failed")


def approve(session, owner, project_id, payload, settings):
    project = owned_project(session, owner, project_id, lock=True)
    check_revision(project, payload.expected_revision)
    if payload.stage in {"facts_verified", "storyboard_approved"} and payload.job_id is not None:
        raise DomainError(422, "UNEXPECTED_RENDER_JOB", "This approval is not render-bound")
    required = CHECKS[payload.stage]
    if not required.issubset(payload.checks) or any(
        payload.checks[key] is not True for key in required
    ):
        raise DomainError(422, "CHECKS_REQUIRED", "All required human checks must be confirmed")
    _, _, document = current(session, project)
    references(session, project, document, ready=True, root=settings.storage_root)
    if payload.stage != "facts_verified":
        valid_approval(session, project, "facts_verified")
        complete_timeline(project, document)
    if payload.stage in {"qa_passed", "export_approved"}:
        valid_approval(session, project, "storyboard_approved")
        if payload.job_id is None:
            raise DomainError(422, "RENDER_JOB_REQUIRED", "Select the render being reviewed")
        artifact = artifact_for_job(session, project, payload.job_id)
        verify_artifact(settings.storage_root, artifact)
    if payload.stage == "export_approved":
        valid_approval(session, project, "qa_passed", payload.job_id)
    existing = session.scalar(
        select(Approval).where(
            Approval.project_id == project.id,
            Approval.revision == project.revision,
            Approval.stage == payload.stage,
            Approval.invalidated_at.is_(None),
        )
    )
    if existing and existing.job_id != payload.job_id:
        session.execute(
            update(Approval)
            .where(
                Approval.project_id == project.id,
                Approval.revision == project.revision,
                Approval.stage.in_(["qa_passed", "export_approved"]),
                Approval.invalidated_at.is_(None),
            )
            .values(invalidated_at=datetime.now(UTC))
        )
        existing = None
    if not existing:
        session.add(
            Approval(
                project_id=project.id,
                revision=project.revision,
                stage=payload.stage,
                actor=owner,
                checks=payload.checks,
                job_id=payload.job_id,
            )
        )
        project.status = payload.stage
        event(
            session,
            project,
            owner,
            "project.approved",
            project.id,
            {"stage": payload.stage, "job_id": str(payload.job_id) if payload.job_id else None},
        )
    session.commit()
    return {"revision": project.revision, "status": project.status, "stage": payload.stage}


def enqueue_local(session, owner, project_id, revision, kind, data, settings=None):
    project = owned_project(session, owner, project_id, lock=True)
    check_revision(project, revision)
    digest = content_hash({"kind": kind, **data})
    existing = session.scalar(
        select(Job).where(
            Job.project_id == project.id,
            Job.revision == project.revision,
            Job.kind == kind,
            Job.request_hash == digest,
        )
    )
    if existing:
        session.commit()
        return existing
    if session.scalar(
        select(Job.id)
        .where(Job.project_id == project.id, Job.status == "submission_unknown")
        .limit(1)
    ):
        raise DomainError(409, "SUBMISSION_UNKNOWN", "Resolve uncertain submission before new work")
    active = session.scalar(
        select(func.count())
        .select_from(Job)
        .where(
            Job.project_id == project.id, Job.status.not_in(["succeeded", "failed", "cancelled"])
        )
    )
    if active >= 3:
        raise DomainError(429, "JOB_CAPACITY_EXCEEDED", "Project job capacity reached")
    storage_reservation = 0
    if kind in {"render", "media_analysis"}:
        from commerce_core.capacity import ensure_storage

        storage_reservation = settings.render_reservation_bytes
        ensure_storage(session, project, settings, storage_reservation)
    job = Job(
        reserved_storage_bytes=storage_reservation,
        project_id=project.id,
        revision=project.revision,
        kind=kind,
        provider="local",
        model="manual-template-v1" if kind == "storyboard_template" else "ffmpeg-cpu-v1",
        request_hash=digest,
        input_data=data,
        reserved_cost=0,
        status="queued",
    )
    session.add(job)
    session.flush()
    session.add(Outbox(job_id=job.id))
    from commerce_core.jobs import ledger

    ledger(session, project, job, "reserve", 0)
    if kind == "render":
        session.execute(
            update(Approval)
            .where(
                Approval.project_id == project.id,
                Approval.stage.in_(["qa_passed", "export_approved"]),
                Approval.invalidated_at.is_(None),
            )
            .values(invalidated_at=datetime.now(UTC))
        )
        project.status = "generating"
    session.commit()
    return job


def request_template(session, owner, project_id, payload):
    project = owned_project(session, owner, project_id, lock=True)
    check_revision(project, payload.expected_revision)
    _, _, document = current(session, project)
    if document.scenes and not payload.replace_existing:
        raise DomainError(
            409, "DOCUMENT_EXISTS", "Use an explicit replacement to reset the document"
        )
    return enqueue_local(
        session,
        owner,
        project_id,
        payload.expected_revision,
        "storyboard_template",
        {"template": payload.template},
    )


def request_render(session, owner, project_id, payload, settings):
    project = owned_project(session, owner, project_id, lock=True)
    check_revision(project, payload.expected_revision)
    _, snapshot, document = current(session, project)
    references(session, project, document, ready=True, root=settings.storage_root)
    complete_timeline(project, document)
    valid_approval(session, project, "facts_verified")
    valid_approval(session, project, "storyboard_approved")
    return enqueue_local(
        session,
        owner,
        project_id,
        payload.expected_revision,
        "render",
        {
            "snapshot_id": str(snapshot.id),
            "profile": payload.profile,
            "request_key": payload.request_key,
        },
        settings=settings,
    )


def create_export(session, owner, project_id, payload, settings):
    project = owned_project(session, owner, project_id, lock=True)
    check_revision(project, payload.expected_revision)
    valid_approval(session, project, "facts_verified")
    valid_approval(session, project, "storyboard_approved")
    valid_approval(session, project, "qa_passed", payload.job_id)
    valid_approval(session, project, "export_approved", payload.job_id)
    artifact = artifact_for_job(session, project, payload.job_id)
    _, _, document = current(session, project)
    references(session, project, document, ready=True, root=settings.storage_root)
    verify_artifact(settings.storage_root, artifact)
    row = session.scalar(
        select(Export).where(
            Export.project_id == project.id,
            Export.artifact_id == artifact.id,
            Export.revision == project.revision,
        )
    )
    if row is None:
        row = Export(
            project_id=project.id,
            artifact_id=artifact.id,
            revision=project.revision,
            file_hash=artifact.files["mp4"]["hash"],
            profile="vertical-1080p-30",
            actor=owner,
        )
        session.add(row)
        session.flush()
        event(session, project, owner, "export.created", row.id)
    session.commit()
    return {
        "id": row.id,
        "revision": row.revision,
        "file_hash": row.file_hash,
        "profile": row.profile,
    }


def export_file(session, owner, project_id, export_id, kind, settings):
    project = owned_project(session, owner, project_id, lock=True)
    row = session.scalar(
        select(Export).where(Export.id == export_id, Export.project_id == project.id)
    )
    if row is None:
        raise DomainError(404, "EXPORT_NOT_FOUND", "Export not found")
    artifact = session.get(RenderArtifact, row.artifact_id)
    if row.revision != project.revision:
        raise DomainError(409, "RENDER_STALE", "Export belongs to an earlier revision")
    valid_approval(session, project, "facts_verified")
    valid_approval(session, project, "storyboard_approved")
    valid_approval(session, project, "qa_passed", artifact.job_id)
    valid_approval(session, project, "export_approved", artifact.job_id)
    artifact_for_job(session, project, artifact.job_id)
    _, _, document = current(session, project)
    references(session, project, document, ready=True, root=settings.storage_root)
    verify_artifact(settings.storage_root, artifact, (kind,))
    if artifact.files["mp4"]["hash"] != row.file_hash:
        raise DomainError(409, "EXPORT_HASH_MISMATCH", "Export hash does not match its approval")
    path = safe_path(settings.storage_root, artifact.files[kind]["uri"])
    project.status = "exported"
    event(session, project, owner, "export.downloaded", row.id, {"format": kind})
    session.commit()
    return path


def preview_file(session, owner, project_id, job_id, settings):
    project = owned_project(session, owner, project_id)
    artifact = artifact_for_job(session, project, job_id)
    _, _, document = current(session, project)
    references(session, project, document, ready=True, root=settings.storage_root)
    verify_artifact(settings.storage_root, artifact, ("preview",))
    return safe_path(settings.storage_root, artifact.files["preview"]["uri"])


def cut_words(session, owner, project_id, payload):
    project = owned_project(session, owner, project_id, lock=True)
    check_revision(project, payload.expected_revision)
    _, _, document = current(session, project)
    words = {word.id: word for word in document.words}
    intervals = []
    for identity in payload.word_ids:
        if identity not in words:
            raise DomainError(404, "WORD_NOT_FOUND", "Source word not found")
        word = words[identity]
        mapped = source_to_timeline(document, word.asset_id, word.start_ms, word.end_ms, "voice")
        if not mapped:
            mapped = source_to_timeline(
                document, word.asset_id, word.start_ms, word.end_ms, "video"
            )
        if not mapped:
            raise DomainError(
                409, "WORD_NOT_ON_TIMELINE", "Source word is absent from the timeline"
            )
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
