"""把选段录制编号绑定到实际走过的游戏游标，不接收音频或本机路径。"""
from collections import Counter
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, StrictBool

from story.dialogue_cues import Language, Track
from story.game_package import CursorChange, GamePackage, PackageError, compile_package, cursor_change
from story.game_runtime import TrialPath, replay_path


class VoiceLine(BaseModel, extra="forbid"):
    key: UUID | None
    source: str = Field(min_length=1, max_length=8192)
    speaker: str = Field(max_length=128)
    track: Track
    review: StrictBool
    selected: StrictBool


class VoiceRequest(BaseModel, extra="forbid"):
    source: str = Field(min_length=1, max_length=65536)
    excerpt: UUID
    version: int = Field(strict=True, ge=1)
    language: Language
    path: TrialPath
    rows: list[VoiceLine] = Field(min_length=1, max_length=768)


class VoiceSlot(BaseModel, extra="forbid"):
    at: int = Field(ge=0, strict=True)
    step: int = Field(ge=0, strict=True)
    phase: Literal["main", "choice", "after"]
    key: UUID | None
    status: Literal["candidate", "missing", "review", "unassigned"]


class VoiceMap(BaseModel, extra="forbid"):
    format: Literal["sparkarc.voice-map.v1"]
    revision: str = Field(pattern="^[0-9a-f]{64}$")
    excerpt: UUID
    version: int = Field(ge=1, strict=True)
    language: Language
    slots: list[VoiceSlot] = Field(min_length=1, max_length=768)


def _phase(package: GamePackage, at: int, branched: bool) -> Literal["main", "choice", "after"]:
    if not branched:
        return "main"
    return "choice" if package.lines[at].scene == package.lines[package.entry].scene else "after"


def bind_voices(request: VoiceRequest) -> VoiceMap:
    """只接受选段编译器的线性开场、一次命名选择和可选后续。"""
    choices = request.path.choices
    if choices and (len(choices) != 1 or not isinstance(choices[0], str)):
        raise ValueError("请指定唯一的选项名称")
    package, receipt = compile_package(request.source)
    trial = replay_path(package, receipt, request.path)
    if trial.status != "end" or len(trial.visits) != len(request.rows):
        raise ValueError("路线未走完或录制行数不符")
    slots = []
    keys = set()
    visited = set()
    for step, (visit, row) in enumerate(zip(trial.visits, request.rows, strict=True)):
        line = package.lines[visit.at]
        if visit.at in visited or (row.key is not None and row.key in keys):
            raise ValueError("游标或录制编号重复")
        visited.add(visit.at)
        keys.add(row.key)
        phase = _phase(package, visit.at, bool(visit.choices))
        track = phase + ":" + choices[0] if visit.choices else "main"
        if track != row.track or line.text != row.source or line.speaker != (row.speaker or "旁白"):
            raise ValueError("选项、台词或说话人与录制版本不符")
        if row.key is None:
            status = "unassigned"
        elif row.review:
            status = "review"
        else:
            status = "candidate" if row.selected else "missing"
        slots.append(VoiceSlot(at=visit.at, step=step, phase=phase, key=row.key, status=status))
    return VoiceMap(format="sparkarc.voice-map.v1", revision=receipt.revision, excerpt=request.excerpt, version=request.version,
                    language=request.language, slots=slots)


class VoiceFile(BaseModel):
    at: int
    key: UUID | None
    state: Literal["matched", "absent", "ambiguous", "unusable", "missing", "review", "unassigned"]
    filename: str | None = None


class VoiceCheck(BaseModel):
    revision: str
    language: str
    complete: bool
    files: list[VoiceFile]


def check_voice_route(package: GamePackage, mapping: VoiceMap) -> None:
    """位置表只证明静态连线，不代替游戏逻辑对事件、任务和存档的验证。"""
    package.verify_identity()
    if mapping.revision != package.revision:
        raise PackageError("配音位置表与游戏版本不同")
    visited = set()
    keys = set()
    branched = False
    if mapping.slots[0].at != package.entry:
        raise PackageError("配音路线没有从开场开始")
    for i, slot in enumerate(mapping.slots):
        if slot.step != i or slot.at >= len(package.lines) or slot.at in visited:
            raise PackageError("配音位置越界、重复或顺序错误")
        if slot.phase != _phase(package, slot.at, branched):
            raise PackageError("配音轨道与游戏位置不符")
        if (slot.key is None) != (slot.status == "unassigned") or (slot.key is not None and slot.key in keys):
            raise PackageError("录制编号缺失或重复")
        visited.add(slot.at)
        keys.add(slot.key)
        line = package.lines[slot.at]
        next_at = mapping.slots[i + 1].at if i + 1 < len(mapping.slots) else -1
        if line.choices:
            if branched or line.advance or next_at < 0 or sum(e.to == next_at for e in line.choices) != 1:
                raise PackageError("配音路线的选项无法唯一确定")
            branched = True
        elif not line.advance or line.advance.to != next_at:
            raise PackageError("配音路线断开或缺少结尾")


def merged_voice_slots(package: GamePackage, maps: list[VoiceMap]) -> list[VoiceSlot]:
    """同版同语种才可共用目录。开场只交付一次，不能用后交的路线覆盖已复核的位置。"""
    first = maps[0]
    by_cursor: dict[int, VoiceSlot] = {}
    by_key: dict[UUID, int] = {}
    for item in maps:
        if (first.excerpt, first.version, first.language.lower()) != (item.excerpt, item.version, item.language.lower()):
            raise PackageError("请选择同一份改编、版本和语言的位置表")
        check_voice_route(package, item)
        for slot in item.slots:
            previous = by_cursor.get(slot.at)
            if previous and previous != slot:
                raise PackageError(f"游戏游标 {slot.at} 对应的录制编号、顺序或复核状态冲突")
            if slot.key is not None and by_key.setdefault(slot.key, slot.at) != slot.at:
                raise PackageError(f"游戏游标 {slot.at} 的录制编号已用于另一处")
            by_cursor[slot.at] = slot
    return list(by_cursor.values())


class CaptionLine(BaseModel, extra="forbid"):
    at: int = Field(ge=0, strict=True)
    text: str = Field(min_length=1, max_length=2048)


class GameCaptions(BaseModel, extra="forbid"):
    format: Literal["sparkarc.captions.v1"]
    revision: str = Field(pattern="^[0-9a-f]{64}$")
    language: Language
    lines: list[CaptionLine] = Field(min_length=1, max_length=1536)


class CaptionCheck(BaseModel):
    revision: str
    language: Language
    translated: int
    original: int


def check_captions(package: GamePackage, captions: GameCaptions) -> CaptionCheck:
    """允许只交付选定路线。没有字幕的游标由引擎继续显示原文。"""
    package.verify_identity()
    if captions.revision != package.revision:
        raise PackageError("字幕与游戏版本不同")
    seen = set()
    for row in captions.lines:
        if row.at >= len(package.lines) or row.at in seen or not row.text.strip():
            raise PackageError(f"字幕位置 {row.at} 越界、重复或译文为空")
        seen.add(row.at)
    return CaptionCheck(revision=package.revision, language=captions.language,
                        translated=len(seen), original=len(package.lines) - len(seen))


class CaptionQuestion(BaseModel):
    at: int
    reason: Literal["rewritten", "ambiguous", "structure", "not_found"]
    candidate: int | None = None


class CaptionReview(BaseModel):
    revision: str
    language: Language
    change: CursorChange
    kept: list[int]
    review: list[CaptionQuestion]
    written: bool = False


def plan_captions(previous: GamePackage, current: GamePackage,
                  captions: GameCaptions) -> tuple[CaptionReview, GameCaptions | None]:
    """只有原位置仍可靠且原句未变才沿用。结构变更后的唯一同文也仅供作者核对。"""
    check_captions(previous, captions)
    current.verify_identity()
    change = cursor_change(previous, current)
    matches: dict[tuple[str, str, str], list[int]] = {}
    counts = Counter()
    if change == "structure":
        counts.update((line.scene, line.speaker, line.text) for line in previous.lines)
        for at, line in enumerate(current.lines):
            matches.setdefault((line.scene, line.speaker, line.text), []).append(at)
    kept: list[CaptionLine] = []
    review: list[CaptionQuestion] = []
    for row in captions.lines:
        old = previous.lines[row.at]
        if change != "structure":
            if old.text == current.lines[row.at].text:
                kept.append(row)
            else:
                review.append(CaptionQuestion(at=row.at, reason="rewritten", candidate=row.at))
            continue
        identity = old.scene, old.speaker, old.text
        possible = matches.get(identity, [])
        if len(possible) == 1 and counts[identity] == 1:
            review.append(CaptionQuestion(at=row.at, reason="structure", candidate=possible[0]))
        else:
            review.append(CaptionQuestion(at=row.at, reason="ambiguous" if possible else "not_found"))
    report = CaptionReview(revision=current.revision, language=captions.language, change=change,
                           kept=[row.at for row in kept], review=review)
    if not kept:
        return report, None
    return report, captions.model_copy(update={"revision": current.revision, "lines": kept})
