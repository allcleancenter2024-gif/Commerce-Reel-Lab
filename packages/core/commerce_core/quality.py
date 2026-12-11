"""Offline quality measurements. Synthetic results can never satisfy a live gate."""

import math
import unicodedata
from typing import Annotated, Literal

from pydantic import Field, StrictInt, StringConstraints, model_validator

from commerce_core.editing import StrictModel

Millis = Annotated[StrictInt, Field(ge=0, le=3600000)]
Text = Annotated[str, StringConstraints(max_length=4000)]


class Boundary(StrictModel):
    id: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    time_ms: Millis


class QualityCase(StrictModel):
    id: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    source_hash: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    origin: Literal["synthetic", "recorded"]
    sku: Annotated[str, StringConstraints(max_length=100)] | None = None
    audio_condition: Literal["clean", "noisy", "not_applicable"]
    duration_ms: Annotated[StrictInt, Field(gt=0, le=3600000)]
    reference_text: Text | None = None
    observed_text: Text | None = None
    reference_boundaries: list[Boundary] | None = Field(default=None, max_length=2000)
    observed_boundaries: list[Boundary] | None = Field(default=None, max_length=2000)
    reference_cuts_ms: list[Millis] | None = Field(default=None, max_length=1000)
    observed_cuts_ms: list[Millis] | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def validate_measurements(self):
        for left, right in (
            (self.reference_text, self.observed_text),
            (self.reference_boundaries, self.observed_boundaries),
            (self.reference_cuts_ms, self.observed_cuts_ms),
        ):
            if (left is None) != (right is None):
                raise ValueError("Reference and observed measurements must be supplied together")
        if self.reference_text is not None and not normalize(self.reference_text):
            raise ValueError("Reference transcription must contain normalized characters")
        for boundaries in (self.reference_boundaries, self.observed_boundaries):
            if boundaries is not None:
                if len({b.id for b in boundaries}) != len(boundaries):
                    raise ValueError("Duplicate boundary IDs")
                if any(b.time_ms > self.duration_ms for b in boundaries):
                    raise ValueError("Boundary exceeds source duration")
        for cuts in (self.reference_cuts_ms, self.observed_cuts_ms):
            if cuts is not None and (
                len(set(cuts)) != len(cuts) or any(t <= 0 or t >= self.duration_ms for t in cuts)
            ):
                raise ValueError("Cuts must be unique internal source boundaries")
        return self


class QualityBatch(StrictModel):
    schema_version: Literal[1] = 1
    cases: list[QualityCase] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def unique_samples(self):
        if len({case.id for case in self.cases}) != len(self.cases):
            raise ValueError("Duplicate sample IDs")
        return self


def normalize(text):
    # Preserve case, digits and symbols. Remove whitespace and Unicode punctuation only.
    return "".join(
        c
        for c in unicodedata.normalize("NFC", text)
        if not c.isspace() and not unicodedata.category(c).startswith("P")
    )


def edit_distance(reference, observed):
    # Equal edges cannot contribute edits; compare only the differing middle.
    if reference == observed:
        return 0
    start = 0
    limit = min(len(reference), len(observed))
    while start < limit and reference[start] == observed[start]:
        start += 1
    reference, observed = reference[start:], observed[start:]
    end = 0
    limit = min(len(reference), len(observed))
    while end < limit and reference[-end - 1] == observed[-end - 1]:
        end += 1
    if end:
        reference, observed = reference[:-end], observed[:-end]
    # Levenshtein distance is symmetric; keep the working row on the shorter side.
    if len(observed) > len(reference):
        reference, observed = observed, reference
    if not observed:
        return len(reference)
    previous = list(range(len(observed) + 1))
    for i, expected in enumerate(reference, 1):
        row = [i]
        for j, actual in enumerate(observed, 1):
            row.append(min(row[-1] + 1, previous[j] + 1, previous[j - 1] + (expected != actual)))
        previous = row
    return previous[-1]


def p95(values):
    return sorted(values)[math.ceil(len(values) * 95 / 100) - 1] if values else None


def cut_counts(reference, observed):
    # Earliest compatible pairing maximizes one-to-one matches on sorted timestamps.
    truth, predicted = sorted(reference), sorted(observed)
    i = j = matched = 0
    while i < len(truth) and j < len(predicted):
        if abs(truth[i] - predicted[j]) <= 500:
            matched += 1
            i += 1
            j += 1
        elif predicted[j] < truth[i]:
            j += 1
        else:
            i += 1
    return {"tp": matched, "fp": len(predicted) - matched, "fn": len(truth) - matched}


def summarize(cases):
    edits = characters = 0
    errors = []
    matched_boundaries = expected_boundaries = unexpected_boundaries = 0
    counts = {"tp": 0, "fp": 0, "fn": 0}
    cut_samples = text_samples = timing_samples = 0
    for case in cases:
        if case.reference_text is not None:
            reference, observed = normalize(case.reference_text), normalize(case.observed_text)
            edits += edit_distance(reference, observed)
            characters += len(reference)
            text_samples += 1
        if case.reference_boundaries is not None:
            truth = {b.id: b.time_ms for b in case.reference_boundaries}
            actual = {b.id: b.time_ms for b in case.observed_boundaries}
            expected_boundaries += len(truth)
            matched_boundaries += len(truth.keys() & actual.keys())
            unexpected_boundaries += len(actual.keys() - truth.keys())
            errors.extend(abs(truth[k] - actual[k]) for k in truth.keys() & actual.keys())
            timing_samples += 1
        if case.reference_cuts_ms is not None:
            measured = cut_counts(case.reference_cuts_ms, case.observed_cuts_ms)
            counts = {key: counts[key] + measured[key] for key in counts}
            cut_samples += 1
    denominator = 2 * counts["tp"] + counts["fp"] + counts["fn"]
    sync = p95(errors)
    return {
        "samples": len(cases),
        "cer": {
            "samples": text_samples,
            "edits": edits,
            "reference_characters": characters,
            "value": edits / characters if characters else None,
            "passed": edits * 10 <= characters if characters else None,
        },
        "sync": {
            "samples": timing_samples,
            "expected": expected_boundaries,
            "matched": matched_boundaries,
            "unexpected": unexpected_boundaries,
            "p95_ms": sync,
            "passed": (
                sync is not None
                and sync <= 250
                and matched_boundaries == expected_boundaries
                and unexpected_boundaries == 0
            )
            if expected_boundaries or unexpected_boundaries
            else None,
        },
        "cuts": {
            "samples": cut_samples,
            **counts,
            "f1": 2 * counts["tp"] / denominator if denominator else None,
            "passed": 200 * counts["tp"] >= 85 * denominator if denominator else None,
        },
    }


def evaluate(batch):
    # Do not return transcript text, SKU names, local paths, or boundary IDs.
    groups = {}
    for origin in ("synthetic", "recorded"):
        groups[origin] = {}
        for condition in ("clean", "noisy", "not_applicable"):
            selected = [
                c for c in batch.cases if c.origin == origin and c.audio_condition == condition
            ]
            groups[origin][condition] = summarize(selected)
    return {
        "schema_version": 1,
        "kind": "offline_quality_measurement",
        "normalization": "NFC; remove Unicode punctuation and whitespace; preserve case/symbols",
        "sync_quantile": "nearest-rank p95; exact boundary IDs; missing/extra IDs fail coverage",
        "cut_tolerance_ms": 500,
        "groups": groups,
        "source_hashes": sorted({c.source_hash for c in batch.cases}),
        "g0_passed": False,
        "g1_passed": False,
        "g2_passed": False,
        "gate_note": "Measurements do not verify rights, providers, SKU review or release gates",
    }
