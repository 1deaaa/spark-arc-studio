"""把选段录制编号绑定到实际走过的游戏游标，不接收音频或本机路径。"""
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, StrictBool

from story.dialogue_cues import Language, Track
from story.game_package import compile_package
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


class VoiceSlot(BaseModel):
    at: int
    step: int
    phase: Literal["main", "choice", "after"]
    key: UUID | None
    status: Literal["candidate", "missing", "review", "unassigned"]


class VoiceMap(BaseModel):
    format: Literal["sparkarc.voice-map.v1"] = "sparkarc.voice-map.v1"
    revision: str
    excerpt: UUID
    version: int
    language: str
    slots: list[VoiceSlot]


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
        phase = "main"
        track = "main"
        if visit.choices:
            phase = "choice" if line.scene == package.lines[package.entry].scene else "after"
            track = phase + ":" + choices[0]
        if track != row.track or line.text != row.source or line.speaker != (row.speaker or "旁白"):
            raise ValueError("选项、台词或说话人与录制版本不符")
        if row.key is None:
            status = "unassigned"
        elif row.review:
            status = "review"
        else:
            status = "candidate" if row.selected else "missing"
        slots.append(VoiceSlot(at=visit.at, step=step, phase=phase, key=row.key, status=status))
    return VoiceMap(revision=receipt.revision, excerpt=request.excerpt, version=request.version,
                    language=request.language, slots=slots)
