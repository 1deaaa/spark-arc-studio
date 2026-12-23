"""作者标注的知情前提。按结构地址关联，例外仅适用于指定版本的一次访问。"""
from collections import defaultdict
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator


Index = Annotated[StrictInt, Field(ge=0)]
Decision = Literal["valid", "conflict", "unknown", "exception"]
Perspective = Literal["belief", "canon", "player", "narrator", "hypothesis"]
Subject = tuple[Perspective, str, str]


def assess(known: bool | None, basis: str) -> Decision:
    if known is True:
        return "valid"
    return "conflict" if known is False and basis.strip() else "unknown"


class Note(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    address: list[Index] = Field(min_length=2, max_length=128)
    character: str = Field(min_length=1, max_length=64)
    perspective: Perspective = "belief"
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
        return self

    def subject(self) -> Subject:
        return self.perspective, self.character, self.fact

    def identity(self):
        scope = self.kind if self.kind in {"requires", "exception"} else "change"
        return (tuple(self.address), *self.subject(), scope, None if self.prefix is None else tuple(self.prefix))


class Observation(BaseModel):
    perspective: Perspective = "belief"
    character: str
    fact: str
    result: Decision
    evidence_step: int | None
    first_step: int | None = None
    basis: str
    exception: str = ""


class Trail(BaseModel):
    known: bool | None = None
    first_step: int | None = None
    evidence_step: int | None = None
    basis: str = ""
    uses: int = 0
    conflicts: int = 0
    unknowns: int = 0


class Impact(BaseModel):
    perspective: Perspective
    character: str
    fact: str
    group: Literal["conflict", "review", "unknown", "unchanged"]
    baseline: Trail | None
    current: Trail | None
    baseline_step: int | None
    current_step: int | None
    shared: bool


class Knowledge:
    def __init__(self, notes: list[Note]):
        self.requirements = defaultdict(list)
        self.changes = defaultdict(list)
        self.exceptions = {}
        self.state: dict[Subject, Trail] = {}
        self.sources = {}
        self.dependencies = defaultdict(dict)
        self.visits = defaultdict(int)
        for note in notes:
            address = tuple(note.address)
            if note.kind == "exception":
                self.exceptions[note.identity()] = note.basis
            elif note.kind == "requires":
                self.requirements[address].append(note)
            else:
                self.changes[address].append(note)

    def _applicable(self, notes, step, steps):
        selected = {}
        for note in notes:
            if note.prefix is None:
                selected.setdefault(note.subject(), note)
            elif len(note.prefix) == step and note.prefix == steps[:step]:
                selected[note.subject()] = note
        return selected.values()

    def visit(self, address: tuple[int, ...], step: int, steps: list[int | None]) -> list[Observation]:
        # 先检查说出这句台词时已知的事实，再记录本句揭示的新信息。
        observations = []
        prefix = tuple(steps[:step]) if self.exceptions and self.requirements.get(address) else ()
        self.visits[address] += 1
        visit = (address, self.visits[address])
        for note in self._applicable(self.requirements.get(address, ()), step, steps):
            key = note.subject()
            trail = self.state.setdefault(key, Trail())
            exception = self.exceptions.get((address, *key, "exception", prefix), "")
            result = "exception" if exception else assess(trail.known, trail.basis)
            trail.uses += 1
            trail.conflicts += int(result == "conflict")
            trail.unknowns += int(result == "unknown")
            self.dependencies[key][visit] = (step, result, self.sources.get(key), trail.basis, exception)
            observations.append(Observation(
                perspective=note.perspective, character=note.character, fact=note.fact,
                evidence_step=trail.evidence_step, first_step=trail.first_step, basis=trail.basis,
                result=result, exception=exception,
            ))
        for note in self._applicable(self.changes.get(address, ()), step, steps):
            known = {"learns": True, "denied": False, "unknown": None}[note.kind]
            if note.perspective in {"narrator", "hypothesis"}:
                known = None
            key = note.subject()
            trail = self.state.setdefault(key, Trail())
            if known and trail.first_step is None:
                trail.first_step = step
            trail.known, trail.evidence_step, trail.basis = known, step, note.basis
            self.sources[key] = (visit, known)
        return observations


def compare_knowledge(before: Knowledge, after: Knowledge, common_steps: int) -> list[Impact]:
    """按结构地址与访问次数配对。分支长短不同不能靠第几步判断是否同一句。"""
    result = []
    for key in sorted(before.state.keys() | after.state.keys()):
        left, right = before.state.get(key), after.state.get(key)
        a, b = before.dependencies.get(key, {}), after.dependencies.get(key, {})
        # 优先展示当前路线仍可到达的冲突，再定位来源变动或已消失的前提。
        target = next((v for v in b if b[v][1] == "conflict"), None)
        if target is None:
            target = next((v for v in b if v not in a or b[v][1:] != a[v][1:]), None)
        if target is None:
            target = next((v for v in a if v not in b), None)
        changed = (not left or not right or left.known != right.known or left.basis != right.basis
                   or before.sources.get(key) != after.sources.get(key) or target is not None)
        if right and right.conflicts:
            group = "conflict"
        elif right and (right.unknowns or right.known is None):
            group = "unknown"
        else:
            group = "review" if changed else "unchanged"
        shared = bool(key[0] == "canon" and left and right and right.known and left.known and right.basis
                      and right.basis == left.basis and right.evidence_step == left.evidence_step
                      and right.evidence_step is not None and right.evidence_step <= common_steps
                      and not (left.conflicts or right.conflicts or left.unknowns or right.unknowns))
        result.append(Impact(perspective=key[0], character=key[1], fact=key[2], group=group, shared=shared,
                             baseline=left, current=right, baseline_step=a[target][0] if target in a else None,
                             current_step=b[target][0] if target in b else None))
    return result
