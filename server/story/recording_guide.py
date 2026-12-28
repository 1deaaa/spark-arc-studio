"""按作者选定的语言、人物和原文整理录制依据，供项目查阅及离线录制单使用。"""
from collections.abc import Iterable
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from story.dialogue_cues import Language, Recording, Track


class SheetLine(Recording):
    key: UUID
    review: bool = Field(strict=True)
    source: str = Field(min_length=1, max_length=8192)
    speaker: str = Field(max_length=128)


class RecordingSheet(BaseModel, extra="forbid"):
    format: Literal["sparkarc.recording.v1"]
    excerpt: UUID
    language: Language
    track: Track = "main"
    lines: list[SheetLine] = Field(min_length=1, max_length=256)

    @model_validator(mode="after")
    def distinct(self):
        if len({line.key for line in self.lines}) != len(self.lines):
            raise ValueError("同一录制单内有重复台词编号")
        return self


class GuideQuery(BaseModel, extra="forbid"):
    language: Language = Field(description="字幕语言，如 zh-CN")
    speaker: str | None = Field(default=None, max_length=128, description="精确匹配说话人，省略则按人物分别列出")
    term: str = Field(default="", max_length=128, description="只查原句中包含的名称或词语")
    offset: int = Field(default=0, ge=0, description="从第几个候选开始，从零计数")


class VoiceReference(BaseModel):
    field: Literal["actor", "pronunciation"]
    value: str
    speaker: str
    example: str
    key: UUID
    count: int = 1


class VoiceGuide(BaseModel):
    references: list[VoiceReference]
    total: int
    skipped: int
    matched: int
    next_offset: int | None


def _excerpt(source: str, term: str) -> str:
    start = max(0, source.find(term) - 30)
    end = start + max(96, len(term) + 60)
    return ("…" if start else "") + source[start:end] + ("…" if end < len(source) else "")


def recording_guide(query: GuideQuery, records: Iterable[tuple[UUID, Recording, bool]]) -> VoiceGuide:
    term = query.term.strip()
    speaker = query.speaker.strip() if query.speaker is not None else None
    refs = {}
    skipped = matched = 0
    for key, take, review in records:
        if review:
            skipped += 1
            continue
        if (speaker is not None and speaker != take.speaker) or term not in take.source:
            continue
        matched += 1
        for field in ("actor", "pronunciation"):
            value = getattr(take, field)
            if not value:
                continue
            group = field, take.speaker, value
            if group in refs:
                refs[group].count += 1
            else:
                refs[group] = VoiceReference(field=field, value=value, speaker=take.speaker,
                                             key=key, example=_excerpt(take.source, term))
    ordered = sorted(refs.values(), key=lambda row: (-row.count, row.speaker, row.field, row.value))
    end = query.offset + 24
    return VoiceGuide(references=ordered[query.offset:end], matched=matched, skipped=skipped,
                      total=len(ordered), next_offset=end if end < len(ordered) else None)


def guide_from_sheets(query: GuideQuery, sheets: list[RecordingSheet]) -> VoiceGuide:
    seen = set()

    def rows():
        for sheet in sheets:
            if sheet.language.lower() != query.language.lower():
                continue
            for line in sheet.lines:
                if line.key in seen:
                    raise ValueError("同一台词不能同时提供两个版本")
                seen.add(line.key)
                yield line.key, line, line.review

    return recording_guide(query, rows())
