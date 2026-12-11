from uuid import uuid4

import pytest
from commerce_core.editing import (
    Caption,
    EditingDocument,
    Segment,
    TranscriptWord,
    cut_interval,
    frames,
    scaffold,
    source_to_timeline,
    srt,
)
from pydantic import ValidationError


@pytest.mark.parametrize("template", ["problem_demo_result", "comparison", "howto"])
@pytest.mark.parametrize("duration", [15000, 30000])
def test_templates_are_empty_manual_skeletons(template, duration):
    doc = scaffold(template, duration)
    assert sum(item.duration_ms for item in doc.scenes) == duration
    assert all(not item.narration and not item.ai_generated for item in doc.scenes)
    assert frames(duration) in (450, 900)


def test_cut_maps_sources_and_preserves_original_word_times():
    asset = uuid4()
    doc = scaffold("howto", 15000)
    scene = doc.scenes[0]
    doc.segments = [
        Segment(
            asset_id=asset,
            scene_id=scene.id,
            source_in_ms=2000,
            source_out_ms=17000,
            timeline_in_ms=0,
            timeline_out_ms=15000,
            track=track,
        )
        for track in ("video", "voice", "music")
    ]
    word = TranscriptWord(asset_id=asset, text="원본", start_ms=3000, end_ms=4000)
    doc.words = [word]
    doc.captions = [
        Caption(
            text="자막", start_ms=1000, end_ms=4000, scene_id=scene.id, source_word_ids=[word.id]
        )
    ]
    doc = EditingDocument.model_validate(doc.model_dump())
    result = cut_interval(doc, 2000, 3000)
    assert result.words == doc.words
    assert len(result.segments) == 6
    assert source_to_timeline(result, asset, 3000, 6000, track="voice") == [
        (1000, 2000),
        (2000, 3000),
    ]
    assert all(item.needs_review for item in result.captions)
    assert result.segments[1].source_in_ms == 5000
    assert doc.segments[0].source_out_ms == 17000
    assert "00:00:01,000 --> 00:00:02,000" in srt(result)
    with pytest.raises(ValidationError):
        cut_interval(doc, 1, 14999)


@pytest.mark.parametrize("bad", [1.1, True, "1000"])
def test_time_requires_integer_milliseconds(bad):
    with pytest.raises(ValidationError):
        Caption(text="x", start_ms=bad, end_ms=2000)


@pytest.mark.parametrize("text", [r"{\pos(0,0)}", "a\r", "a\x00", r"a\N"])
def test_reject_ass_control_sequences(text):
    with pytest.raises(ValidationError):
        Caption(text=text, start_ms=0, end_ms=1000)
