import pytest
from commerce_core.quality import QualityBatch, QualityCase, cut_counts, evaluate, normalize, p95
from pydantic import ValidationError


def sample(**values):
    return QualityCase.model_validate(
        {
            "id": "calibration",
            "source_hash": "a" * 64,
            "origin": "synthetic",
            "audio_condition": "clean",
            "duration_ms": 5000,
            **values,
        }
    )


def test_korean_cer_normalization_and_weighted_aggregation():
    first = sample(reference_text="가 나, 다!", observed_text="가나다라")
    second = sample(id="second", reference_text="가나다라마바사", observed_text="가나다라마바사")
    report = evaluate(QualityBatch(cases=[first, second]))
    cer = report["groups"]["synthetic"]["clean"]["cer"]
    assert cer["edits"] == 1 and cer["reference_characters"] == 10
    assert cer["value"] == 0.1 and cer["passed"] is True
    assert normalize("가 ") == "가"
    assert report["groups"]["recorded"]["clean"]["cer"]["passed"] is None
    assert not report["g0_passed"]


def test_sync_missing_boundaries_cannot_be_hidden_by_good_p95():
    case = sample(
        reference_boundaries=[{"id": "a", "time_ms": 1000}, {"id": "b", "time_ms": 2000}],
        observed_boundaries=[{"id": "a", "time_ms": 1000}],
    )
    sync = evaluate(QualityBatch(cases=[case]))["groups"]["synthetic"]["clean"]["sync"]
    assert sync["p95_ms"] == 0 and sync["passed"] is False
    assert p95(list(range(1, 21))) == 19


def test_cut_matching_is_one_to_one_maximum_and_inclusive():
    assert cut_counts([100, 700], [500, 1200]) == {"tp": 2, "fp": 0, "fn": 0}
    assert cut_counts([1000], [900, 1100]) == {"tp": 1, "fp": 1, "fn": 0}
    assert cut_counts([1000], [1501]) == {"tp": 0, "fp": 1, "fn": 1}


@pytest.mark.parametrize(
    "values",
    [
        {"reference_text": " ", "observed_text": ""},
        {"reference_text": "가"},
        {"duration_ms": True},
        {"reference_cuts_ms": [0], "observed_cuts_ms": []},
        {"reference_cuts_ms": [100, 100], "observed_cuts_ms": []},
        {"reference_boundaries": [{"id": "a", "time_ms": 5001}], "observed_boundaries": []},
    ],
)
def test_invalid_or_unpaired_evidence_rejected(values):
    with pytest.raises(ValidationError):
        sample(**values)


def test_empty_measurements_never_pass_and_no_transcript_in_report():
    report = evaluate(QualityBatch(cases=[sample(reference_cuts_ms=[], observed_cuts_ms=[])]))
    assert report["groups"]["synthetic"]["clean"]["cuts"]["passed"] is None
    assert report["g2_passed"] is False


def test_all_missing_timing_fails_instead_of_passing_or_skipping():
    case = sample(reference_boundaries=[{"id": "a", "time_ms": 1000}], observed_boundaries=[])
    sync = evaluate(QualityBatch(cases=[case]))["groups"]["synthetic"]["clean"]["sync"]
    assert sync["p95_ms"] is None and sync["passed"] is False


def test_optimized_distance_matches_full_matrix_for_all_short_strings():
    from itertools import product

    from commerce_core.quality import edit_distance

    strings = [""] + [
        "".join(chars) for length in range(1, 5) for chars in product("가나", repeat=length)
    ]
    for reference in strings:
        for observed in strings:
            matrix = [[0] * (len(observed) + 1) for _ in range(len(reference) + 1)]
            for i in range(len(reference) + 1):
                matrix[i][0] = i
            for j in range(len(observed) + 1):
                matrix[0][j] = j
            for i, expected in enumerate(reference, 1):
                for j, actual in enumerate(observed, 1):
                    matrix[i][j] = min(
                        matrix[i - 1][j] + 1,
                        matrix[i][j - 1] + 1,
                        matrix[i - 1][j - 1] + (expected != actual),
                    )
            assert edit_distance(reference, observed) == matrix[-1][-1]


def test_distance_long_edges_and_asymmetric_inputs():
    from commerce_core.quality import edit_distance

    assert edit_distance("가" * 1999 + "나" + "다" * 2000, "가" * 1999 + "라" + "다" * 2000) == 1
    assert edit_distance("가" * 4000, "") == 4000
    assert edit_distance("", "가" * 4000) == 4000
