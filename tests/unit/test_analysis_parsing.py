from commerce_worker.analysis import candidates


def test_silence_boundaries_and_trailing_silence():
    log = (
        "silence_start: 0\nsilence_end: 0.499\nsilence_start: 1.2345\n"
        "silence_end: 2.0\nsilence_start: 2.5"
    )
    result = candidates(log, 3000)
    assert result["silence"] == [
        {"start_ms": 1235, "end_ms": 2000},
        {"start_ms": 2500, "end_ms": 3000},
    ]
    assert result["requires_review"] is True


def test_scene_boundaries_are_unique_clamped_and_not_endpoints():
    result = candidates("pts_time:0 pts_time:1.5 pts_time:1.5 pts_time:99", 3000)
    assert result["scene_cuts_ms"] == [1500]


def test_unpaired_and_empty_output():
    assert candidates("silence_end: 1.0", 2000)["silence"] == []
    assert candidates("", 2000)["scene_cuts_ms"] == []
