import io
import math
import struct
import wave
import zlib
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from commerce_core.models import Job, RenderArtifact
from commerce_core.workflow import CHECKS
from commerce_worker.runner import claim, recover_expired, run_once
from sqlalchemy.orm import Session

pytestmark = pytest.mark.integration


def auth(identity):
    return {"Authorization": "Bearer " + identity[1]}


def png():
    def chunk(kind, value):
        return (
            struct.pack(">I", len(value))
            + kind
            + value
            + struct.pack(">I", zlib.crc32(kind + value))
        )

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 32, 32, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress((b"\x00" + b"\x20\x80\x70" * 32) * 32))
        + chunk(b"IEND", b"")
    )


def setup(client, owner, duration=15000):
    headers = auth(owner)
    result = client.post(
        "/projects",
        headers=headers,
        json={
            "target_duration_ms": duration,
            "budget_limit_minor": 0,
            "currency": "KRW",
        },
    )
    assert result.status_code == 201
    pid = result.json()["id"]
    base = "/projects/" + pid

    def rev():
        return client.get(base, headers=headers).json()["revision"]

    def post(path, body):
        response = client.post(
            base + path, headers=headers, json={"expected_revision": rev(), **body}
        )
        assert response.status_code in (200, 201, 202), response.text
        return response.json()

    product = post(
        "/products",
        {
            "sku": "SYNTHETIC",
            "specs": {"color": "green"},
            "source_ref": "synthetic test, not a real SKU",
        },
    )
    claim = post(
        "/claims",
        {
            "product_id": product["id"],
            "text": "녹색 테스트 이미지",
            "evidence_ref": "generated synthetic fixture",
        },
    )
    response = client.patch(
        base + "/claims/" + claim["claim_id"],
        headers=headers,
        json={
            "expected_revision": rev(),
            "status": "approved",
            "reason": "Synthetic evidence reviewed",
        },
    )
    assert response.status_code == 200, response.text
    response = client.post(
        base + "/assets",
        headers=headers,
        files={"file": ("synthetic.png", png(), "image/png")},
        data={
            "expected_revision": rev(),
            "source": "synthetic fixture",
            "rights_basis": "test-generated original",
        },
    )
    assert response.status_code == 201, response.text
    asset = response.json()
    response = client.patch(
        base + "/assets/" + asset["id"] + "/rights",
        headers=headers,
        json={"expected_revision": rev(), "status": "approved", "reason": "Test-generated image"},
    )
    assert response.status_code == 200, response.text
    job = post("/storyboard", {"template": "howto"})
    assert job["cost_source"] == "local"
    assert run_once(client.app.state.engine, settings=client.app.state.settings)
    assert client.get("/jobs/" + job["id"], headers=headers).json()["status"] == "succeeded"
    doc = client.get(base + "/timeline", headers=headers).json()["document"]
    for scene in doc["scenes"]:
        scene.update(
            narration="녹색 테스트 이미지", claim_ids=[claim["claim_id"]], asset_refs=[asset["id"]]
        )
    doc["captions"] = [
        {
            "text": "녹색 테스트 이미지",
            "start_ms": 0,
            "end_ms": duration,
            "scene_id": doc["scenes"][0]["id"],
            "claim_ids": [claim["claim_id"]],
        }
    ]
    response = client.patch(
        base + "/timeline", headers=headers, json={"expected_revision": rev(), "document": doc}
    )
    assert response.status_code == 200, response.text
    post("/timeline/from-storyboard", {})
    return pid, base, rev, post, asset


def add_tone(client, owner, base, rev, duration, frequency=440):
    content = io.BytesIO()
    with wave.open(content, "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(8000)
        output.writeframes(
            b"".join(
                struct.pack("<h", int(3000 * math.sin(2 * math.pi * frequency * index / 8000)))
                for index in range(duration * 8)
            )
        )
    result = client.post(
        base + "/assets",
        headers=auth(owner),
        files={"file": ("tone.wav", content.getvalue(), "audio/wav")},
        data={
            "expected_revision": rev(),
            "source": "Synthetic tone",
            "rights_basis": "Test-generated",
        },
    )
    assert result.status_code == 201, result.text
    asset = result.json()
    result = client.patch(
        base + "/assets/" + asset["id"] + "/rights",
        headers=auth(owner),
        json={"expected_revision": rev(), "status": "approved", "reason": "Test-generated tone"},
    )
    assert result.status_code == 200, result.text
    return asset


def approve(post, stage, job=None):
    return post(
        "/approve",
        {
            "stage": stage,
            "checks": dict.fromkeys(CHECKS[stage], True),
            **({"job_id": job} if job else {}),
        },
    )


def test_history_conflicts_access_and_approval_invalidation(client, identities):
    owner, other, _ = identities
    pid, base, rev, post, asset = setup(client, owner)
    initial = client.get(base + "/timeline", headers=auth(owner)).json()
    assert client.get(base + "/timeline", headers=auth(other)).status_code == 404
    assert (
        client.patch(
            base + "/timeline",
            headers=auth(owner),
            json={"expected_revision": rev() - 1, "document": initial["document"]},
        ).status_code
        == 409
    )
    invalid = __import__("copy").deepcopy(initial["document"])
    invalid["scenes"][0]["duration_ms"] = 1
    assert (
        client.patch(
            base + "/timeline",
            headers=auth(owner),
            json={"expected_revision": rev(), "document": invalid},
        ).status_code
        == 422
    )
    approve(post, "facts_verified")
    approve(post, "storyboard_approved")
    before = rev()
    undone = post("/timeline/undo", {})
    assert rev() == before + 1 and not undone["document"]["segments"]
    assert client.get(base + "/approvals", headers=auth(owner)).json() == []
    redone = post("/timeline/redo", {})
    assert redone["document"]["segments"] and rev() == before + 2
    assert not redone["can_redo"]
    # Invalid audio selection must be a domain error, not an internal server error.
    response = client.post(
        base + "/timeline/from-storyboard",
        headers=auth(owner),
        json={"expected_revision": rev(), "voice_asset_id": asset["id"]},
    )
    assert response.status_code == 422
    assert (
        client.post(
            base + "/jobs", headers=auth(owner), json={"kind": "render", "expected_revision": rev()}
        ).status_code
        == 409
    )


@pytest.mark.parametrize("duration", [15000, 30000])
def test_actual_render_approval_export_and_tamper_gates(client, identities, duration):
    owner, other, _ = identities
    pid, base, rev, post, asset = setup(client, owner, duration)
    if duration == 30000:
        voice = add_tone(client, owner, base, rev, duration)
        music = add_tone(client, owner, base, rev, duration, 220)
        post(
            "/timeline/from-storyboard",
            {"voice_asset_id": voice["id"], "music_asset_id": music["id"]},
        )
    approve(post, "facts_verified")
    approve(post, "storyboard_approved")
    job = post("/jobs", {"kind": "render"})
    assert run_once(client.app.state.engine, settings=client.app.state.settings)
    result = client.get("/jobs/" + job["id"], headers=auth(owner)).json()
    assert result["status"] == "succeeded", result
    assert result["result"]["qa"]["passed"]
    if duration == 30000:
        assert -16.5 <= result["result"]["qa"]["integrated_lufs"] <= -13.5
        assert result["result"]["qa"]["true_peak_dbtp"] <= -0.9
    else:
        assert (
            result["result"]["qa"]["integrated_lufs"] is None
        )  # Silence is never reported as speech.
    assert (
        client.get(base + "/renders/" + job["id"] + "/preview", headers=auth(owner)).status_code
        == 200
    )
    assert (
        client.post(
            base + "/exports",
            headers=auth(owner),
            json={"expected_revision": rev(), "job_id": job["id"]},
        ).status_code
        == 409
    )
    approve(post, "qa_passed", job["id"])
    approve(post, "export_approved", job["id"])
    export = post("/exports", {"job_id": job["id"]})
    path = base + "/exports/" + export["id"]
    assert client.get(path, headers=auth(other)).status_code == 404
    assert client.get(path, headers=auth(owner)).content[4:8] == b"ftyp"
    assert "녹색 테스트 이미지" in client.get(path + "?format=srt", headers=auth(owner)).text
    assert "녹색 테스트 이미지" in client.get(path + "?format=txt", headers=auth(owner)).text
    with Session(client.app.state.engine) as session:
        artifact = session.query(RenderArtifact).filter_by(job_id=UUID(job["id"])).one()
        output = client.app.state.settings.storage_root / artifact.files["mp4"]["uri"]
        output.write_bytes(b"tampered")
    assert client.get(path, headers=auth(owner)).status_code == 409
    response = client.patch(
        base + "/assets/" + asset["id"] + "/rights",
        headers=auth(owner),
        json={"expected_revision": rev(), "status": "revoked", "reason": "test"},
    )
    assert response.status_code == 200
    assert client.get(path + "?format=txt", headers=auth(owner)).status_code == 409


def test_expired_local_submission_retries_without_unknown_charge(client, identities):
    owner = identities[0]
    response = client.post(
        "/projects",
        headers=auth(owner),
        json={"target_duration_ms": 15000, "budget_limit_minor": 0, "currency": "KRW"},
    )
    pid = response.json()["id"]
    response = client.post(
        "/projects/" + pid + "/storyboard", headers=auth(owner), json={"expected_revision": 1}
    )
    jid = response.json()["id"]
    ticket = claim(client.app.state.engine, 30)
    assert str(ticket["id"]) == jid
    with Session(client.app.state.engine) as session:
        job = session.get(Job, UUID(jid))
        job.lease_expires_at = datetime.now(UTC) - timedelta(seconds=1)
        session.commit()
    assert recover_expired(client.app.state.engine) == 1
    assert run_once(client.app.state.engine, settings=client.app.state.settings)
    result = client.get("/jobs/" + jid, headers=auth(owner)).json()
    assert result["status"] == "succeeded" and result["actual_cost"] == 0


def test_source_words_cut_history_and_time_immutability(client, identities):
    owner = identities[0]
    _, base, rev, post, _ = setup(client, owner)
    voice = add_tone(client, owner, base, rev, 1000)
    post("/timeline/from-storyboard", {"voice_asset_id": voice["id"]})
    document = client.get(base + "/timeline", headers=auth(owner)).json()["document"]
    from uuid import uuid4

    word_id = str(uuid4())
    document["words"] = [
        {"id": word_id, "asset_id": voice["id"], "text": "시험", "start_ms": 100, "end_ms": 500}
    ]
    response = client.patch(
        base + "/timeline",
        headers=auth(owner),
        json={"expected_revision": rev(), "document": document},
    )
    assert response.status_code == 200, response.text
    original_word = response.json()["document"]["words"][0]
    cut = post("/timeline/cut-source", {"word_ids": [word_id]})
    assert cut["document"]["words"][0] == original_word
    assert max(s["timeline_out_ms"] for s in cut["document"]["segments"]) == 14600
    assert cut["document"]["captions"][0]["needs_review"]
    post("/timeline/undo", {})
    assert (
        client.get(base + "/timeline", headers=auth(owner)).json()["document"]["segments"][0][
            "timeline_out_ms"
        ]
        == 5000
    )
    current = client.get(base + "/timeline", headers=auth(owner)).json()["document"]
    current["words"] = []
    response = client.patch(
        base + "/timeline",
        headers=auth(owner),
        json={"expected_revision": rev(), "document": current},
    )
    assert response.status_code == 200
    current["words"] = [{**original_word, "start_ms": 200}]
    response = client.patch(
        base + "/timeline",
        headers=auth(owner),
        json={"expected_revision": rev(), "document": current},
    )
    assert response.status_code == 409
