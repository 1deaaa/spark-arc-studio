"""作者标注的知情前提。按结构地址关联，例外仅适用于指定版本的一次访问。"""
from collections import defaultdict
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator


Index = Annotated[StrictInt, Field(ge=0)]
Decision = Literal["valid", "conflict", "unknown", "exception"]


def assess(known: bool | None, basis: str) -> Decision:
    if known is True:
        return "valid"
    return "conflict" if known is False and basis.strip() else "unknown"


class Note(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    address: list[Index] = Field(min_length=2, max_length=128)
    character: str = Field(min_length=1, max_length=64)
    fact: str = Field(min_length=1, max_length=128)
    kind: Literal["requires", "learns", "denied", "unknown", "exception"]
    basis: str = Field(default="", max_length=512)
    prefix: list[Index | None] | None = Field(default=None, max_length=4096)

    @model_validator(mode="after")
    def check(self):
        if len(self.address) % 2:
            raise ValueError("地址必须定位到对白")
        if self.kind == "exception":
            if self.prefix is None or not self.basis:
                raise ValueError("请指定例外路线和作者意图")
        elif self.prefix is not None:
            raise ValueError("仅例外可以限制访问路径")
        return self

    def identity(self):
        scope = self.kind if self.kind in {"requires", "exception"} else "change"
        return (tuple(self.address), self.character, self.fact, scope, tuple(self.prefix or []))


class Observation(BaseModel):
    character: str
    fact: str
    result: Decision
    evidence_step: int | None
    basis: str
    exception: str = ""


class Knowledge:
    def __init__(self, notes: list[Note]):
        self.requirements = defaultdict(list)
        self.changes = defaultdict(list)
        self.exceptions = {}
        self.state = {}
        for note in notes:
            address = tuple(note.address)
            if note.kind == "exception":
                self.exceptions[note.identity()] = note.basis
            elif note.kind == "requires":
                self.requirements[address].append(note)
            else:
                self.changes[address].append(note)

    def visit(self, address: tuple[int, ...], step: int, steps: list[int | None]) -> list[Observation]:
        # 先检查说出这句台词时已知的事实，再记录本句揭示的新信息。
        observations = []
        prefix = tuple(steps[:step]) if self.exceptions and self.requirements.get(address) else ()
        for note in self.requirements.get(address, ()):
            key = (note.character, note.fact)
            known, source, basis = self.state.get(key, (None, None, ""))
            exception = self.exceptions.get((address, *key, "exception", prefix), "")
            observations.append(Observation(
                character=note.character, fact=note.fact, evidence_step=source, basis=basis,
                result="exception" if exception else assess(known, basis), exception=exception,
            ))
        for note in self.changes.get(address, ()):
            known = {"learns": True, "denied": False, "unknown": None}[note.kind]
            self.state[(note.character, note.fact)] = known, step, note.basis
        return observations
