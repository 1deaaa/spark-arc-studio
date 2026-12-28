"""试演作品、项目草稿与选段改编共用的数据契约，不依赖账户或服务端。"""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class QuestStep(BaseModel):
    """试演草稿允许暂时留空。交付时由工作台与 CLI 共用的编译器核对名称和依赖。"""
    model_config = ConfigDict(extra="forbid", strict=True)
    name: str = Field(max_length=48)
    step: Literal["accept", "complete", "fail", "retry", "repeat"]
    requires: str = Field(default="", max_length=48)
    excludes: str = Field(default="", max_length=48)


class Consequence(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    quest: QuestStep | None = Field(default=None, exclude_if=lambda value: value is None)
    owned: bool = Field(default=False, exclude_if=lambda value: not value)
    cost: str = Field(max_length=48)
    reward: str = Field(max_length=48)
    event: str = Field(max_length=48)
    text: str = Field(max_length=2048)


class Branch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: str = Field(max_length=128)
    outcome: str = Field(max_length=2048)
    consequence: Consequence | None = Field(default=None, exclude_if=lambda value: value is None)


class IdeaBranch(Branch):
    lightMain: bool = Field(default=False, strict=True)


class IdeaContent(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    scene: str = Field(default="", max_length=128, exclude_if=lambda value: not value)
    seed: str = Field(min_length=1, max_length=8192)
    novel: str = Field(max_length=8192)
    # null 表示跟随正文，空字符串表示作者主动清空台词。
    dialogue: str | None = Field(max_length=8192)
    speaker: str = Field(max_length=64)
    fork: bool
    intent: str = Field(default="", max_length=2048)
    branches: list[IdeaBranch] = Field(min_length=2, max_length=2)


class IdeaFile(IdeaContent):
    format: Literal["sparkarc.idea.v1"]
    scene: str = Field(min_length=1, max_length=128)


class SequenceAct(BaseModel, extra="forbid", strict=True):
    idea: IdeaFile
    after: str | None = Field(max_length=128, description="继续到下一幕的选项，null 表示所有分支。最后一幕填 null")


class StartingItem(BaseModel, extra="forbid", strict=True):
    key: str = Field(min_length=1, max_length=128)
    value: int = Field(ge=0, le=2147483647)


class IdeaSequence(BaseModel, extra="forbid", strict=True):
    format: Literal["sparkarc.sequence.v1"]
    acts: list[SequenceAct] = Field(min_length=2, max_length=5)
    initial: list[StartingItem] = Field(max_length=32)
    intent: str = Field(max_length=2048)
