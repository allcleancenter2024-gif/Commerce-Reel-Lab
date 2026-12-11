"""Transport-independent editable document and integer time invariants."""

from copy import deepcopy
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StringConstraints, model_validator

from commerce_core.errors import DomainError

Millis = Annotated[StrictInt, Field(ge=0, le=3600000)]
PositiveMillis = Annotated[StrictInt, Field(gt=0, le=3600000)]
PlainText = Annotated[str, StringConstraints(max_length=2000)]
Template = Literal["problem_demo_result", "comparison", "howto"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Scene(StrictModel):
    id: UUID = Field(default_factory=uuid4)
    visual: PlainText = ""
    narration: PlainText = ""
    duration_ms: PositiveMillis = Field(ge=34)
    caption_ids: list[UUID] = Field(default_factory=list, max_length=100)
    claim_ids: list[UUID] = Field(default_factory=list, max_length=100)
    asset_refs: list[UUID] = Field(default_factory=list, max_length=30)
    ai_generated: bool = False


class Segment(StrictModel):
    id: UUID = Field(default_factory=uuid4)
    asset_id: UUID
    scene_id: UUID | None = None
    source_in_ms: Millis
    source_out_ms: PositiveMillis
    timeline_in_ms: Millis
    timeline_out_ms: PositiveMillis
    track: Literal["video", "voice", "music"]
    revision: StrictInt = Field(default=0, ge=0)

    @model_validator(mode="after")
    def ranges(self):
        if self.source_out_ms <= self.source_in_ms or self.timeline_out_ms <= self.timeline_in_ms:
            raise ValueError("Intervals must have positive duration")
        if self.source_out_ms - self.source_in_ms != self.timeline_out_ms - self.timeline_in_ms:
            raise ValueError("Speed changes are not supported")
        if frames(self.timeline_out_ms) <= frames(self.timeline_in_ms):
            raise ValueError("A segment must span at least one frame")
        return self


class Caption(StrictModel):
    id: UUID = Field(default_factory=uuid4)
    text: Annotated[str, StringConstraints(min_length=1, max_length=240)]
    start_ms: Millis
    end_ms: PositiveMillis
    source_word_ids: list[UUID] = Field(default_factory=list, max_length=100)
    scene_id: UUID | None = None
    claim_ids: list[UUID] = Field(default_factory=list, max_length=100)
    locale: Literal["ko-KR", "en-US"] = "ko-KR"
    revision: StrictInt = Field(default=0, ge=0)
    needs_review: bool = False

    @model_validator(mode="after")
    def ranges(self):
        if self.end_ms <= self.start_ms:
            raise ValueError("Caption interval must be positive")
        if any(character in self.text for character in ("{", "}", "\\", "\x00", "\r")):
            raise ValueError("Subtitle control sequences are not supported")
        return self


class TranscriptWord(StrictModel):
    id: UUID = Field(default_factory=uuid4)
    asset_id: UUID
    text: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    start_ms: Millis
    end_ms: PositiveMillis
    confidence: Annotated[float, Field(ge=0, le=1)] | None = None
    origin: Literal["manual"] = "manual"

    @model_validator(mode="after")
    def ranges(self):
        if self.end_ms <= self.start_ms:
            raise ValueError("Word interval must be positive")
        return self


class EditingDocument(StrictModel):
    template: Template = "problem_demo_result"
    scenes: list[Scene] = Field(default_factory=list, max_length=30)
    segments: list[Segment] = Field(default_factory=list, max_length=96)
    captions: list[Caption] = Field(default_factory=list, max_length=300)
    words: list[TranscriptWord] = Field(default_factory=list, max_length=2000)

    @model_validator(mode="after")
    def references(self):
        for items in (self.scenes, self.segments, self.captions, self.words):
            if len({item.id for item in items}) != len(items):
                raise ValueError("Duplicate IDs are not allowed")
        scenes = {scene.id for scene in self.scenes}
        captions = {caption.id for caption in self.captions}
        words = {word.id for word in self.words}
        for scene in self.scenes:
            if not set(scene.caption_ids).issubset(captions):
                raise ValueError("Unknown caption reference")
        for item in [*self.segments, *self.captions]:
            if item.scene_id is not None and item.scene_id not in scenes:
                raise ValueError("Unknown scene reference")
        for caption in self.captions:
            if not set(caption.source_word_ids).issubset(words):
                raise ValueError("Unknown source word reference")
        for track in ("video", "voice", "music"):
            items = sorted(
                (item for item in self.segments if item.track == track),
                key=lambda item: item.timeline_in_ms,
            )
            if any(
                left.timeline_out_ms > right.timeline_in_ms
                for left, right in zip(items, items[1:], strict=False)
            ):
                raise ValueError("Segments on the same track must not overlap")
        return self


def frames(ms: int) -> int:
    return (ms * 30 + 500) // 1000


def scaffold(template: str, duration: int) -> EditingDocument:
    labels = {
        "problem_demo_result": ["문제", "시연", "결과"],
        "comparison": ["비교 기준", "차이", "정리"],
        "howto": ["준비", "사용 순서", "마무리"],
    }
    length = duration // 3
    return EditingDocument(
        template=template,
        scenes=[
            Scene(visual=label, duration_ms=length if index < 2 else duration - 2 * length)
            for index, label in enumerate(labels[template])
        ],
    )


def source_to_timeline(
    document: EditingDocument, asset_id: UUID, start: int, end: int, track: str | None = None
):
    mapped = []
    for segment in document.segments:
        if segment.asset_id != asset_id or (track is not None and segment.track != track):
            continue
        left, right = max(start, segment.source_in_ms), min(end, segment.source_out_ms)
        if right > left:
            mapped.append(
                (
                    segment.timeline_in_ms + left - segment.source_in_ms,
                    segment.timeline_in_ms + right - segment.source_in_ms,
                )
            )
    return mapped


def cut_interval(document: EditingDocument, start: int, end: int) -> EditingDocument:
    if start < 0 or end <= start:
        raise DomainError(422, "INVALID_CUT", "A positive cut interval is required")
    duration = max((segment.timeline_out_ms for segment in document.segments), default=0)
    if end > duration or end - start >= duration:
        raise DomainError(422, "INVALID_CUT", "Cut must leave some timeline content")
    delta = end - start
    result = deepcopy(document)
    result.segments = []
    for segment in document.segments:
        for left, right in (
            (segment.timeline_in_ms, min(segment.timeline_out_ms, start)),
            (max(segment.timeline_in_ms, end), segment.timeline_out_ms),
        ):
            if right <= left:
                continue
            piece = segment.model_copy(deep=True)
            piece.id = uuid4()
            piece.source_in_ms += left - segment.timeline_in_ms
            piece.source_out_ms = piece.source_in_ms + right - left
            shift = delta if left >= end else 0
            piece.timeline_in_ms, piece.timeline_out_ms = left - shift, right - shift
            result.segments.append(piece)
    result.captions = []
    for caption in document.captions:
        for left, right in (
            (caption.start_ms, min(caption.end_ms, start)),
            (max(caption.start_ms, end), caption.end_ms),
        ):
            if right <= left:
                continue
            piece = caption.model_copy(deep=True)
            piece.id = uuid4()
            shift = delta if left >= end else 0
            piece.start_ms, piece.end_ms = left - shift, right - shift
            piece.needs_review = piece.needs_review or (
                left != caption.start_ms or right != caption.end_ms
            )
            result.captions.append(piece)
    captions_by_scene = {}
    durations_by_scene = {}
    for caption in result.captions:
        captions_by_scene.setdefault(caption.scene_id, []).append(caption.id)
    for segment in result.segments:
        if segment.track == "video":
            durations_by_scene[segment.scene_id] = (
                durations_by_scene.get(segment.scene_id, 0)
                + segment.timeline_out_ms
                - segment.timeline_in_ms
            )
    for scene in result.scenes:
        scene.caption_ids = captions_by_scene.get(scene.id, [])
        length = durations_by_scene.get(scene.id, 0)
        if length:
            scene.duration_ms = length
    return EditingDocument.model_validate(result.model_dump())


def timestamp(ms: int) -> str:
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def srt(document: EditingDocument) -> str:
    captions = sorted(document.captions, key=lambda item: (item.start_ms, str(item.id)))
    return "\n\n".join(
        f"{index}\n{timestamp(item.start_ms)} --> {timestamp(item.end_ms)}\n{item.text}"
        for index, item in enumerate(captions, 1)
    ) + ("\n" if captions else "")
