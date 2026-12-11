import io
import wave

import pytest
from commerce_worker.runner import run_once
from test_editing import auth, setup

pytestmark = pytest.mark.integration


def test_analysis_silence_apply_history_and_access(client, identities):
    owner, other, _ = identities
    _, base, rev, post, _ = setup(client, owner)
    content = io.BytesIO()
    with wave.open(content, "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(8000)
        output.writeframes(b"\x00\x00" * 8000)
    response = client.post(
        base + "/assets",
        headers=auth(owner),
        files={"file": ("silence.wav", content.getvalue(), "audio/wav")},
        data={
            "expected_revision": rev(),
            "source": "synthetic silence",
            "rights_basis": "test generated",
        },
    )
    assert response.status_code == 201, response.text
    asset = response.json()
    endpoint = base + "/assets/" + asset["id"] + "/analysis"
    assert (
        client.post(endpoint, headers=auth(other), json={"expected_revision": rev()}).status_code
        == 404
    )
    assert (
        client.post(endpoint, headers=auth(owner), json={"expected_revision": rev()}).status_code
        == 409
    )
    response = client.patch(
        base + "/assets/" + asset["id"] + "/rights",
        headers=auth(owner),
        json={"expected_revision": rev(), "status": "approved", "reason": "synthetic"},
    )
    assert response.status_code == 200
    document = client.get(base + "/timeline", headers=auth(owner)).json()["document"]
    document["segments"].append(
        {
            "asset_id": asset["id"],
            "source_in_ms": 0,
            "source_out_ms": 1000,
            "timeline_in_ms": 2000,
            "timeline_out_ms": 3000,
            "track": "voice",
        }
    )
    response = client.patch(
        base + "/timeline",
        headers=auth(owner),
        json={"expected_revision": rev(), "document": document},
    )
    assert response.status_code == 200, response.text
    document = response.json()["document"]
    before = rev()
    job = post("/assets/" + asset["id"] + "/analysis", {})
    assert job["reserved_storage_bytes"] > 0
    assert post("/assets/" + asset["id"] + "/analysis", {})["id"] == job["id"]
    assert run_once(client.app.state.engine, settings=client.app.state.settings)
    result = client.get("/jobs/" + job["id"], headers=auth(owner)).json()
    assert result["status"] == "succeeded", result
    assert result["result"]["silence"] == [{"start_ms": 0, "end_ms": 1000}]
    assert result["actual_cost"] == 0 and result["reserved_storage_bytes"] == 0
    preview = base + "/analysis/" + job["id"] + "/files/proxy"
    assert client.get(preview, headers=auth(other)).status_code == 404
    assert client.get(preview, headers=auth(owner)).status_code == 200
    assert rev() == before
    apply = "/analysis/" + job["id"] + "/apply-silence"
    assert (
        client.post(
            base + apply, headers=auth(other), json={"expected_revision": rev(), "indices": [0]}
        ).status_code
        == 404
    )
    assert (
        client.post(
            base + apply, headers=auth(owner), json={"expected_revision": rev(), "indices": [-1]}
        ).status_code
        == 422
    )
    cut = post(apply, {"indices": [0]})
    assert client.get(preview, headers=auth(owner)).status_code == 409
    assert rev() == before + 1
    assert max(s["timeline_out_ms"] for s in cut["document"]["segments"]) == 14000
    assert (
        client.post(
            base + apply, headers=auth(owner), json={"expected_revision": rev(), "indices": [0]}
        ).status_code
        == 409
    )
    undone = post("/timeline/undo", {})

    def geometry(value):
        return [
            {k: v for k, v in segment.items() if k != "revision"} for segment in value["segments"]
        ]

    assert geometry(undone["document"]) == geometry(document)
    redone = post("/timeline/redo", {})
    assert geometry(redone["document"]) == geometry(cut["document"])


def test_synthetic_video_scene_proxy_and_thumbnail(client, identities, tmp_path):
    import subprocess

    owner = identities[0]
    _, base, rev, post, _ = setup(client, owner)
    path = tmp_path / "two-cuts.mp4"
    subprocess.run(
        [
            client.app.state.settings.ffmpeg_path,
            "-hide_banner",
            "-v",
            "error",
            "-nostdin",
            "-f",
            "lavfi",
            "-i",
            "color=black:s=64x64:r=30:d=1",
            "-f",
            "lavfi",
            "-i",
            "color=white:s=64x64:r=30:d=1",
            "-filter_complex",
            "[0:v][1:v]concat=n=2:v=1:a=0[v]",
            "-map",
            "[v]",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(path),
        ],
        check=True,
        timeout=30,
    )
    response = client.post(
        base + "/assets",
        headers=auth(owner),
        files={"file": ("cuts.mp4", path.read_bytes(), "video/mp4")},
        data={
            "expected_revision": rev(),
            "source": "synthetic black-white cuts",
            "rights_basis": "test generated",
        },
    )
    assert response.status_code == 201, response.text
    asset = response.json()
    response = client.patch(
        base + "/assets/" + asset["id"] + "/rights",
        headers=auth(owner),
        json={"expected_revision": rev(), "status": "approved", "reason": "synthetic"},
    )
    assert response.status_code == 200
    job = post("/assets/" + asset["id"] + "/analysis", {})
    assert run_once(client.app.state.engine, settings=client.app.state.settings)
    result = client.get("/jobs/" + job["id"], headers=auth(owner)).json()
    assert result["status"] == "succeeded", result
    assert result["result"]["scene_cuts_ms"] == [1000]
    assert not result["result"]["audio_analyzed"]
    assert result["result"]["silence"] == []
    for kind in ("proxy", "thumbnail"):
        response = client.get(
            base + "/analysis/" + job["id"] + "/files/" + kind, headers=auth(owner)
        )
        assert response.status_code == 200
        assert len(response.content) > 100
    response = client.patch(
        base + "/assets/" + asset["id"] + "/rights",
        headers=auth(owner),
        json={"expected_revision": rev(), "status": "revoked", "reason": "test revoke"},
    )
    assert response.status_code == 200
    assert (
        client.get(
            base + "/analysis/" + job["id"] + "/files/proxy", headers=auth(owner)
        ).status_code
        == 409
    )
