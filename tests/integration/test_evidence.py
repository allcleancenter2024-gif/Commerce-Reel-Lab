import hashlib
import io
import wave

import pytest
from commerce_core.models import Asset, AuditEvent, Project
from sqlalchemy import select
from sqlalchemy.orm import Session

pytestmark = pytest.mark.integration


def auth(identity):
    return {"Authorization": f"Bearer {identity[1]}"}


def project(client, identity):
    response = client.post(
        "/projects",
        headers=auth(identity),
        json={
            "locale": "ko-KR",
            "target_duration_ms": 15000,
            "budget_limit_minor": 100,
            "currency": "KRW",
        },
    )
    assert response.status_code == 201
    return response.json()


def wav_bytes():
    result = io.BytesIO()
    with wave.open(result, "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(8000)
        output.writeframes(b"\x00\x00" * 8000)
    return result.getvalue()


def upload(client, identity, item, name="sample.wav", content=None, mime="audio/wav", revision=1):
    return client.post(
        f"/projects/{item['id']}/assets",
        headers=auth(identity),
        files={"file": (name, content if content is not None else wav_bytes(), mime)},
        data={
            "expected_revision": revision,
            "source": "self-recorded fixture",
            "rights_basis": "Synthetic silence created for integration test",
        },
    )


def test_upload_probe_immutable_hash_rights_and_revocation(client, identities):
    owner, other, _ = identities
    item = project(client, owner)
    response = upload(client, owner, item)
    assert response.status_code == 201, response.text
    asset = response.json()
    assert asset["duration_ms"] == 1000
    assert asset["hash"] == hashlib.sha256(wav_bytes()).hexdigest()
    assert asset["rights_status"] == "pending" and asset["project_revision"] == 2
    assert asset["uri"] == f"asset:{asset['id']}"
    path = f"/projects/{item['id']}/assets/{asset['id']}"
    assert client.get(path + "/content", headers=auth(owner)).status_code == 409
    assert client.get(path + "/content", headers=auth(other)).status_code == 404
    approved = client.patch(
        path + "/rights",
        headers=auth(owner),
        json={
            "expected_revision": 2,
            "status": "approved",
            "reason": "Fixture rights confirmed",
        },
    )
    assert approved.status_code == 200 and approved.json()["project_revision"] == 3
    original = client.get(path + "/content", headers=auth(owner))
    assert original.status_code == 200 and original.content == wav_bytes()
    with Session(client.app.state.engine) as session:
        session.get(Project, item["id"]).status = "export_approved"
        session.commit()
    revoked = client.patch(
        path + "/rights",
        headers=auth(owner),
        json={
            "expected_revision": 3,
            "status": "revoked",
            "reason": "Revocation test",
        },
    )
    assert revoked.status_code == 200 and revoked.json()["hash"] == asset["hash"]
    assert client.get(path + "/content", headers=auth(owner)).status_code == 409
    current = client.get(f"/projects/{item['id']}", headers=auth(owner)).json()
    assert current["status"] == "draft" and current["revision"] == 4
    with Session(client.app.state.engine) as session:
        assert (
            len(
                list(session.scalars(select(AuditEvent).where(AuditEvent.project_id == item["id"])))
            )
            == 3
        )


@pytest.mark.parametrize(
    "name,content,mime,status",
    [
        ("../escape.wav", None, "audio/wav", 422),
        ("fake.png", None, "image/png", 415),
        ("fake.wav", b"not media", "audio/wav", 415),
        ("remote.mp4", b"#EXTM3U\nhttp://127.0.0.1/private", "video/mp4", 415),
        ("broken.wav", b"RIFF0000WAVE" + b"garbage" * 10, "audio/wav", 422),
    ],
)
def test_upload_rejects_path_spoofing_mime_and_invalid_media(
    client, identities, name, content, mime, status
):
    item = project(client, identities[0])
    response = upload(client, identities[0], item, name, content, mime)
    assert response.status_code == status, response.text
    assert (
        client.get(f"/projects/{item['id']}", headers=auth(identities[0])).json()["revision"] == 1
    )
    assert not list(client.app.state.settings.storage_root.rglob("*.part"))


def test_upload_size_duration_revision_and_integrity_limits(client, identities):
    owner = identities[0]
    item = project(client, owner)
    settings = client.app.state.settings
    settings.max_upload_bytes = 1024
    assert upload(client, owner, item).status_code == 413
    settings.max_upload_bytes = 52428800
    settings.max_media_duration_ms = 500
    assert upload(client, owner, item).status_code == 422
    settings.max_media_duration_ms = 120000
    assert upload(client, owner, item, revision=2).status_code == 409
    asset = upload(client, owner, item).json()
    path = f"/projects/{item['id']}/assets/{asset['id']}"
    assert (
        client.patch(
            path + "/rights",
            headers=auth(owner),
            json={
                "expected_revision": 2,
                "status": "approved",
                "reason": "fixture",
            },
        ).status_code
        == 200
    )
    with Session(client.app.state.engine) as session:
        stored = session.get(Asset, asset["id"])
        from pathlib import Path

        Path(stored.uri).write_bytes(b"tampered")
    assert client.get(path + "/content", headers=auth(owner)).status_code == 409


def test_claims_are_draft_until_human_review_and_cross_project_refs_are_denied(client, identities):
    owner, other, _ = identities
    item = project(client, owner)
    foreign = project(client, other)
    response = client.post(
        f"/projects/{item['id']}/products",
        headers=auth(owner),
        json={
            "expected_revision": 1,
            "sku": "SKU-001",
            "specs": {"size": "10cm"},
            "source_ref": "fixture-spec-sheet",
        },
    )
    assert response.status_code == 201
    product = response.json()
    assert (
        client.post(
            f"/projects/{foreign['id']}/claims",
            headers=auth(other),
            json={
                "expected_revision": 1,
                "product_id": product["id"],
                "text": "size 10cm",
                "evidence_ref": "fixture-spec-sheet",
            },
        ).status_code
        == 404
    )
    claim = client.post(
        f"/projects/{item['id']}/claims",
        headers=auth(owner),
        json={
            "expected_revision": 2,
            "product_id": product["id"],
            "text": "size 10cm",
            "evidence_ref": "fixture-spec-sheet",
        },
    ).json()
    assert claim["status"] == "draft" and claim["approved_by"] is None
    path = f"/projects/{item['id']}/claims/{claim['claim_id']}"
    assert (
        client.patch(
            path,
            headers=auth(owner),
            json={
                "expected_revision": 2,
                "status": "approved",
                "reason": "stale",
            },
        ).status_code
        == 409
    )
    approved = client.patch(
        path,
        headers=auth(owner),
        json={
            "expected_revision": 3,
            "status": "approved",
            "reason": "Source checked",
        },
    )
    assert approved.status_code == 200 and approved.json()["approved_by"] == str(owner[0])
    assert (
        client.patch(
            path,
            headers=auth(other),
            json={
                "expected_revision": 4,
                "status": "revoked",
                "reason": "not allowed",
            },
        ).status_code
        == 404
    )
    revoked = client.patch(
        path,
        headers=auth(owner),
        json={
            "expected_revision": 4,
            "status": "revoked",
            "reason": "withdrawn",
        },
    )
    assert revoked.status_code == 200 and revoked.json()["approved_by"] is None


@pytest.mark.parametrize(
    "extension,mime,codec",
    [
        ("png", "image/png", "png"),
        ("jpg", "image/jpeg", "mjpeg"),
        ("mp4", "video/mp4", "libx264"),
    ],
)
def test_real_ffmpeg_image_and_video_uploads(client, identities, tmp_path, extension, mime, codec):
    import subprocess

    target = tmp_path / ("generated." + extension)
    command = [
        "ffmpeg",
        "-v",
        "error",
        "-f",
        "lavfi",
        "-i",
        "color=c=blue:s=64x96:r=30",
        "-threads",
        "1",
        "-filter_threads",
        "1",
        "-c:v",
        codec,
    ]
    command += ["-t", "1", "-pix_fmt", "yuv420p"] if extension == "mp4" else ["-frames:v", "1"]
    subprocess.run([*command, str(target)], check=True, capture_output=True, timeout=20)
    item = project(client, identities[0])
    response = upload(client, identities[0], item, target.name, target.read_bytes(), mime)
    assert response.status_code == 201, response.text
    metadata = response.json()
    assert metadata["mime"] == mime
    assert metadata["probe_data"]["streams"][0]["width"] == 64
    assert metadata["probe_data"]["streams"][0]["height"] == 96


def test_storage_quota_and_upload_capacity_leave_no_registered_files(client, identities):
    owner = identities[0]
    item = project(client, owner)
    client.app.state.settings.max_project_storage_bytes = 1024
    response = upload(client, owner, item)
    assert response.status_code == 409
    assert not list(client.app.state.settings.storage_root.rglob("*.bin"))
    slots = client.app.state.upload_slots
    slots.acquire()
    slots.acquire()
    try:
        assert upload(client, owner, item).status_code == 429
    finally:
        slots.release()
        slots.release()
    assert client.get(f"/projects/{item['id']}/assets", headers=auth(owner)).json() == []


def test_windows_multipart_name_is_ignored_and_server_path_is_used(client, identities):
    from pathlib import Path

    owner = identities[0]
    item = project(client, owner)
    response = upload(client, owner, item, name="C:\\ignored\\source.wav")
    assert response.status_code == 201
    asset = response.json()
    with Session(client.app.state.engine) as session:
        original = Path(session.get(Asset, asset["id"]).uri)
        assert original.parent.name == item["id"]
        assert original.suffix == ".bin" and "source.wav" not in str(original)
