"""录制单使用独立台词标识。原句被改写时保留录制依据，待作者逐项确认。"""
from collections import Counter
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from story.idea_contract import Branch

Language = Annotated[str, Field(pattern=r"^[a-zA-Z]{2,8}(-[a-zA-Z0-9]{1,8}){0,3}$")]


class RecordingFields(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    translation: str = Field(default="", max_length=2048)
    actor: str = Field(default="", max_length=80)
    pronunciation: str = Field(default="", max_length=320)
    duration_ms: int | None = Field(default=None, strict=True, ge=300, le=120000)


class Recording(RecordingFields):
    source: str
    speaker: str


Track = Annotated[str, Field(min_length=1, max_length=136)]


def tracks(text: str, branches: list[Branch]) -> dict[str, str]:
    # 交换选项顺序不能交换译稿。保留暂时关闭的支线，改名或重名时改由作者重新绑定。
    result = {"main": text}
    labels = Counter(branch.label.strip() for branch in branches)
    for branch in branches:
        label = branch.label.strip()
        if not label or labels[label] != 1:
            continue
        result["choice:" + label] = branch.outcome
        if branch.consequence:
            result["after:" + label] = branch.consequence.text
    return result


class Cue(BaseModel, extra="forbid"):
    track: Track = Field(default="main", exclude_if=lambda value: value == "main")
    key: UUID
    line: int | None
    takes: dict[Language, Recording] = Field(default_factory=dict, max_length=16)


class CueEdit(RecordingFields):
    key: UUID


class CueRequest(BaseModel, extra="forbid"):
    action: Literal["recording"]
    track: Track = "main"
    version: int = Field(ge=1)
    language: Language
    edits: list[CueEdit] = Field(max_length=256)
    rebind: UUID | None = None
    target: int | None = Field(default=None, strict=True, ge=0)


def dialogue(text: str) -> dict[int, str]:
    return {i: row.strip() for i, row in enumerate(text.split("\n")) if row.strip()}


def _align_lines(cues: list[Cue], before: str, after: str, *, precise: bool = False) -> list[Cue]:
    if not cues or precise or before == after:
        return cues
    old, new = dialogue(before), dialogue(after)
    if old == new:
        return cues
    counts = Counter(old.values()) + Counter(new.values())
    positions = {text: i for i, text in new.items() if counts[text] == 2}
    result = []
    for cue in cues:
        # 整段替换可能重排，只有两边各一次的原句可以沿用。已有孤立译稿必须手动重连。
        target = positions.get(old.get(cue.line)) if cue.line is not None else None
        if target is not None or cue.takes:
            result.append(cue.model_copy(update={"line": target}))
    return result


def align_cues(cues: list[Cue], before: dict[str, str], after: dict[str, str], *, precise: bool = False) -> list[Cue]:
    grouped: dict[str, list[Cue]] = {}
    for cue in cues:
        grouped.setdefault(cue.track, []).append(cue)
    aligned = {}
    for track, lines in grouped.items():
        for cue in _align_lines(lines, before.get(track, ""), after.get(track, ""), precise=precise and track == "main"):
            aligned[cue.key] = cue
    return [aligned[cue.key] for cue in cues if cue.key in aligned]


def update_cues(cues: list[Cue], content: dict[str, str], speaker: str, request: CueRequest) -> list[Cue]:
    track = request.track
    rows = dialogue(content.get(track, ""))
    if track != "main":
        speaker = ""
    if not rows or len(rows) > 256:
        raise ValueError("请选择一至二百五十六句台词")
    saved = {cue.key: cue.model_copy(deep=True) for cue in cues}
    if request.rebind is not None or request.target is not None:
        source = saved.get(request.rebind)
        if request.edits or not source or source.line is not None or request.target not in rows:
            raise ValueError("请单独重连未定位的译稿")
        current = next((cue for cue in cues if cue.track == track and cue.line == request.target), None)
        if current:
            if current.takes:
                raise ValueError("目标已有录制资料，不能覆盖")
            del saved[current.key]
        source.line = request.target
        source.track = track
    if len({edit.key for edit in request.edits}) != len(request.edits):
        raise ValueError("同一份录制单中的台词重复")
    for edit in request.edits:
        cue = saved.get(edit.key)
        if not cue or cue.track != track or cue.line not in rows:
            raise ValueError("台词已移动，请核对后再导入")
        cue.takes[request.language.lower()] = Recording(source=rows[cue.line], speaker=speaker.strip(),
                                                       **edit.model_dump(exclude={"key"}))
    bound = {cue.line for cue in saved.values() if cue.track == track}
    return [*saved.values(), *(Cue(key=uuid4(), track=track, line=line) for line in rows if line not in bound)]


class TranslationEdit(BaseModel, extra="forbid"):
    key: UUID
    language: Language
    track: Track
    source: str = Field(min_length=1, max_length=8192)
    speaker: str = Field(max_length=128)
    translation: str = Field(min_length=1, max_length=2048)


class TranslationRequest(BaseModel, extra="forbid"):
    action: Literal["translations"]
    excerpt: UUID
    version: int = Field(ge=1, strict=True)
    edits: list[TranslationEdit] = Field(min_length=1, max_length=512)


def review_translations(cues: list[Cue], content: dict[str, str], speaker: str,
                        edits: list[TranslationEdit]) -> list[Cue]:
    """仅更新作者核对过的原句和译文，录制字段始终取自已保存版本。"""
    saved = {cue.key: cue.model_copy(deep=True) for cue in cues}
    rows = {track: dialogue(text) for track, text in content.items()}
    seen = set()
    for edit in edits:
        cue = saved.get(edit.key)
        pair = edit.key, edit.language
        if pair in seen or not cue or cue.line is None or cue.track != edit.track:
            raise ValueError("重复或未定位的录制条目")
        seen.add(pair)
        take = cue.takes.get(edit.language)
        who = speaker.strip() if cue.track == "main" else ""
        current = rows.get(cue.track, {}).get(cue.line)
        if not take or current != edit.source or who != edit.speaker or not edit.translation.strip():
            raise ValueError("当前版本与译文建议不匹配")
        if (take.source, take.speaker) == (current, who):
            raise ValueError("只接受待复核的录制条目")
        cue.takes[edit.language] = take.model_copy(update={
            "source": current, "speaker": who, "translation": edit.translation.strip(),
        })
    return list(saved.values())
