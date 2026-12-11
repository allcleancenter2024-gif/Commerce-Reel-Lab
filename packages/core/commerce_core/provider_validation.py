"""Trial evidence contracts and local WAV/reference integrity checks, without API calls."""

import hashlib
import io
import wave
from decimal import ROUND_CEILING, Decimal
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, StrictBool, StrictInt, StringConstraints, model_validator

from commerce_core.editing import StrictModel
from commerce_core.quality import Boundary, normalize

Label = Annotated[str, StringConstraints(max_length=2000)]


class GroundTruth(StrictModel):
    locale: Literal["ko-KR"] = "ko-KR"
    duration_ms: Annotated[StrictInt, Field(gt=0, le=120000)]
    text: Annotated[str, StringConstraints(min_length=1, max_length=4000)]
    boundaries: list[Boundary] = Field(default_factory=list, max_length=2000)
    cuts_ms: list[Annotated[StrictInt, Field(gt=0)]] = Field(default_factory=list, max_length=1000)

    @model_validator(mode="after")
    def validate_reference(self):
        if not normalize(self.text):
            raise ValueError("Reference text is empty after normalization")
        if len({b.id for b in self.boundaries}) != len(self.boundaries):
            raise ValueError("Duplicate reference boundary IDs")
        if any(b.time_ms > self.duration_ms for b in self.boundaries):
            raise ValueError("Reference boundary exceeds duration")
        if len(set(self.cuts_ms)) != len(self.cuts_ms) or any(
            t >= self.duration_ms for t in self.cuts_ms
        ):
            raise ValueError("Invalid reference cuts")
        return self


class TrialSample(StrictModel):
    id: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    audio_path: Annotated[str, StringConstraints(min_length=1, max_length=500)]
    reference_path: Annotated[str, StringConstraints(min_length=1, max_length=500)]
    audio_sha256: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    reference_sha256: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    origin: Literal["recorded", "synthetic"]
    audio_condition: Literal["clean", "noisy"]
    rights_ref: Label = ""
    rights_confirmed: StrictBool = False
    human_reference_reviewed: StrictBool = False


class TrialPlan(StrictModel):
    schema_version: Literal[1] = 1
    provider: Literal["openai"] = "openai"
    role: Literal["stt"] = "stt"
    model: Annotated[str, StringConstraints(max_length=100)] = ""
    region: Annotated[str, StringConstraints(max_length=100)] = ""
    terms_ref: Label = ""
    terms_confirmed: StrictBool = False
    currency: Literal["USD", "KRW", "EUR", "JPY"] = "USD"
    price_minor_per_minute: Annotated[
        str, StringConstraints(pattern=r"^[0-9]{1,9}(?:\.[0-9]{1,9})?$")
    ] = "0"
    budget_limit_minor: Annotated[StrictInt, Field(ge=0, le=1000000)] = 0
    requires_word_timestamps: StrictBool = True
    word_timestamps_verified: StrictBool = False
    samples: list[TrialSample] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def unique_samples(self):
        if len({s.id for s in self.samples}) != len(self.samples):
            raise ValueError("Duplicate sample IDs")
        if len({s.audio_sha256 for s in self.samples}) != len(self.samples):
            raise ValueError("Repeated source cannot count as another sample")
        return self


def bounded_read(path, limit):
    with path.open("rb") as stream:
        content = stream.read(limit + 1)
    if len(content) > limit:
        raise ValueError("Evidence exceeds size limit")
    return content


def evidence_file(root, relative):
    item = Path(relative)
    if item.is_absolute() or ".." in item.parts:
        raise ValueError("Evidence must remain inside the trial directory")
    path = (root / item).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError("Evidence unavailable")
    return path


def inspect_trial(plan, root):
    blockers = []
    if not plan.model or not plan.region:
        blockers.append("MODEL_OR_REGION_MISSING")
    if not plan.terms_confirmed or not plan.terms_ref.strip():
        blockers.append("PROVIDER_TERMS_UNVERIFIED")
    if plan.requires_word_timestamps and not plan.word_timestamps_verified:
        blockers.append("WORD_TIMESTAMPS_UNVERIFIED")
    if Decimal(plan.price_minor_per_minute) <= 0 or plan.budget_limit_minor <= 0:
        blockers.append("PRICE_OR_BUDGET_MISSING")
    valid = duration_ms = 0
    for sample in plan.samples:
        if (
            sample.origin != "recorded"
            or not sample.rights_confirmed
            or not sample.human_reference_reviewed
            or not sample.rights_ref.strip()
        ):
            blockers.append("SAMPLE_RIGHTS_OR_REFERENCE_UNVERIFIED")
            continue
        try:
            audio = evidence_file(root, sample.audio_path)
            reference = evidence_file(root, sample.reference_path)
            # The trial path deliberately starts with PCM WAV, independently of any SDK.
            audio_bytes = bounded_read(audio, 25 * 1024 * 1024)
            reference_bytes = bounded_read(reference, 1024 * 1024)
            if (
                hashlib.sha256(audio_bytes).hexdigest() != sample.audio_sha256
                or hashlib.sha256(reference_bytes).hexdigest() != sample.reference_sha256
            ):
                raise ValueError("Evidence hash mismatch")
            truth = GroundTruth.model_validate_json(reference_bytes)
            with wave.open(io.BytesIO(audio_bytes), "rb") as recording:
                frame_count = recording.getnframes()
                if not 8000 <= recording.getframerate() <= 192000:
                    raise ValueError("Unsupported sample rate")
                measured = Decimal(frame_count * 1000) / recording.getframerate()
                expected_bytes = frame_count * recording.getnchannels() * recording.getsampwidth()
                if len(recording.readframes(frame_count)) != expected_bytes:
                    raise ValueError("Truncated audio data")
                if abs(measured - truth.duration_ms) > 1:
                    raise ValueError("Reference duration differs from recording")
                if recording.getnchannels() > 2 or recording.getsampwidth() not in (1, 2, 3, 4):
                    raise ValueError("Unsupported trial audio")
            if plan.requires_word_timestamps and not truth.boundaries:
                raise ValueError("Timing reference required")
            duration_ms += truth.duration_ms
            valid += 1
        except (OSError, ValueError, EOFError, wave.Error):
            blockers.append("SAMPLE_INTEGRITY_OR_FORMAT_INVALID")
    if valid < 5:
        blockers.append("FIVE_VALID_RECORDED_SAMPLES_REQUIRED")
    # Bound a trial estimate conservatively per sample, using decimal minor units.
    estimate = sum(
        int(
            (Decimal(120000) / 60000 * Decimal(plan.price_minor_per_minute)).to_integral_value(
                rounding=ROUND_CEILING
            )
        )
        for _ in plan.samples
    )
    if estimate > plan.budget_limit_minor:
        blockers.append("TRIAL_BUDGET_EXCEEDED")
    return {
        "valid_recorded_samples": valid,
        "source_duration_ms": duration_ms,
        "conservative_estimate_minor": estimate,
        "currency": plan.currency,
        "blockers": sorted(set(blockers)),
        "local_evidence_ready": not blockers,
    }


def load_trial(path):
    plan = TrialPlan.model_validate_json(bounded_read(path, 1024 * 1024))
    return plan, inspect_trial(plan, path.parent)
