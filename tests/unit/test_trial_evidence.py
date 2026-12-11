import hashlib
import io
import json
import wave

import pytest
from commerce_core.provider_validation import TrialPlan, inspect_trial
from pydantic import ValidationError


def plan_with_samples(tmp_path):
    samples = []
    for index in range(5):
        audio = io.BytesIO()
        with wave.open(audio, "wb") as output:
            output.setnchannels(1)
            output.setsampwidth(2)
            output.setframerate(8000)
            output.writeframes(bytes([index, 0]) * 8000)
        data = audio.getvalue()
        truth = json.dumps(
            {
                "duration_ms": 1000,
                "text": "검증용 합성 자료",
                "boundaries": [{"id": "end", "time_ms": 1000}],
            }
        ).encode()
        (tmp_path / f"{index}.wav").write_bytes(data)
        (tmp_path / f"{index}.json").write_bytes(truth)
        samples.append(
            {
                "id": str(index),
                "audio_path": f"{index}.wav",
                "reference_path": f"{index}.json",
                "audio_sha256": hashlib.sha256(data).hexdigest(),
                "reference_sha256": hashlib.sha256(truth).hexdigest(),
                "origin": "synthetic",
                "audio_condition": "clean",
                "rights_ref": "test fixture",
                "rights_confirmed": True,
                "human_reference_reviewed": True,
            }
        )
    return TrialPlan.model_validate(
        {
            "model": "test-model",
            "region": "test-region",
            "terms_ref": "test terms",
            "terms_confirmed": True,
            "word_timestamps_verified": True,
            "price_minor_per_minute": "0.6",
            "budget_limit_minor": 20,
            "samples": samples,
        }
    )


def test_synthetic_samples_do_not_satisfy_real_gate(tmp_path):
    plan = plan_with_samples(tmp_path)
    result = inspect_trial(plan, tmp_path)
    assert result["valid_recorded_samples"] == 0 and not result["local_evidence_ready"]


def test_integrity_duration_and_budget_are_checked(tmp_path):
    plan = plan_with_samples(tmp_path)
    # Exercise parsing for operator-labeled data; this is not real quality evidence.
    for sample in plan.samples:
        sample.origin = "recorded"
    assert inspect_trial(plan, tmp_path)["local_evidence_ready"]
    plan.budget_limit_minor = 1
    assert "TRIAL_BUDGET_EXCEEDED" in inspect_trial(plan, tmp_path)["blockers"]
    (tmp_path / "0.wav").write_bytes(b"corrupt")
    result = inspect_trial(plan, tmp_path)
    assert result["valid_recorded_samples"] == 4 and not result["local_evidence_ready"]


def test_path_escape_and_duplicate_hash_rejected(tmp_path):
    plan = plan_with_samples(tmp_path)
    plan.samples[0].origin = "recorded"
    plan.samples[0].audio_path = "../escape.wav"
    assert "SAMPLE_INTEGRITY_OR_FORMAT_INVALID" in inspect_trial(plan, tmp_path)["blockers"]
    raw = plan.model_dump()
    raw["samples"][1]["audio_sha256"] = raw["samples"][0]["audio_sha256"]
    with pytest.raises(ValidationError):
        TrialPlan.model_validate(raw)
