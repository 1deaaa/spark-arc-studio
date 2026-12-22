"""按 Web 结构规则重放 ARC。遍历不会执行动作、条件或写入存档。"""
from collections import Counter, defaultdict
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from story.arc_compatibility import first_arc_issue
from story.arc_parser import parse_arc
from story.route_knowledge import Index, Knowledge, Note, Observation


class ReplayError(ValueError):
    """结构回放中断，调用方决定如何展示。"""


class Walker:
    """每层记录对话序号和进入该层的选项序号，离开子层后恢复父层。"""

    def __init__(self, scenes: list[dict], entry: str = ""):
        self.scenes = scenes
        self.targets = defaultdict(list)
        for i, scene in enumerate(scenes):
            self.targets[scene["scene"]].append(i)
        self.entered = []
        self.stack = []
        self._enter(self._resolve(entry) if entry else 0)
        self._locate()

    def _resolve(self, name: str) -> int:
        matches = self.targets[name]
        if len(matches) != 1:
            raise ReplayError(("ambiguous_target:" if matches else "missing_target:") + name)
        return matches[0]

    def _enter(self, index: int):
        self.scene = index
        self.stack.clear()
        if index < len(self.scenes):
            if len(self.entered) >= 16384:
                raise ReplayError("step_limit")
            scene = self.scenes[index]
            self.entered.append(scene["scene"])
            self.stack.append((scene["dia"], 0, None))

    def _locate(self):
        self.node = None
        while self.stack:
            lines, index, _ = self.stack[-1]
            if index < len(lines):
                self.node = lines[index]
                return
            self.stack.pop()
            if self.stack:
                self._increment()
            else:
                self._enter(self.scene + 1)

    def _increment(self):
        lines, index, via = self.stack[-1]
        self.stack[-1] = (lines, index + 1, via)

    def advance(self, choice: int | None):
        if self.node is None:
            raise ReplayError("past_end")
        options = self.node.get("opt") or []
        if options:
            if choice is None or not 0 <= choice < len(options):
                raise ReplayError("invalid_choice")
            self.stack.append((options[choice]["dia"], 0, choice))
        elif choice is not None:
            raise ReplayError("unexpected_choice")
        elif self.node.get("next"):
            self._enter(self._resolve(self.node["next"]))
        else:
            self._increment()
        self._locate()

    def address(self):
        return (self.scene, *(value for _, index, via in self.stack for value in (via, index) if value is not None))


class Recording(BaseModel):
    model_config = ConfigDict(extra="forbid")
    format: Literal["sparkarc.route.v1"]
    revision: str = Field(min_length=1, max_length=128)
    steps: list[Index | None] = Field(max_length=4096)
    notes: list[Note] = Field(default_factory=list, max_length=128)

    @model_validator(mode="after")
    def check_notes(self):
        if len({item.identity() for item in self.notes}) != len(self.notes):
            raise ValueError("同一位置的事实或例外重复")
        counts = Counter(tuple(item.address) for item in self.notes if item.kind == "requires")
        if any(count > 8 for count in counts.values()):
            raise ValueError("单句最多检查八个知情前提")
        return self


class Stop(BaseModel):
    step: int
    address: tuple[int, ...]
    visit: int
    choices: int
    exit: Literal["choice", "jump", "advance"]
    waiting: bool
    observations: list[Observation]


class ReplayReport(BaseModel):
    revision: str
    state: Literal["line", "end", "invalid", "stale"]
    error: str | None = None
    conflicts: int = 0
    unknowns: int = 0
    stops: list[Stop] = Field(default_factory=list)
    next_offset: int | None = None


def replay(source: str, revision: str, recording: Recording, offset: int, limit: int) -> ReplayReport:
    if recording.revision != revision:
        return ReplayReport(revision=revision, state="stale", error="revision_mismatch")
    issue = first_arc_issue(source)
    if issue:
        return ReplayReport(revision=revision, state="invalid", error=f"arc_{issue.code}:{issue.line}")
    try:
        scenes = parse_arc(source)
        walker = Walker(scenes)
    except (ValueError, RecursionError):
        return ReplayReport(revision=revision, state="invalid", error="parse_failed")
    report = ReplayReport(revision=revision, state="line")
    knowledge = Knowledge(recording.notes)
    visits = defaultdict(int)
    for step in range(len(recording.steps) + 1):
        node = walker.node
        if node is None:
            report.state = "end" if step == len(recording.steps) else "invalid"
            if report.state == "invalid":
                report.error = "past_end"
            break
        address = walker.address()
        visits[address] += 1
        observations = knowledge.visit(address, step, recording.steps)
        for item in observations:
            if item.result == "conflict":
                report.conflicts += 1
            elif item.result == "unknown":
                report.unknowns += 1
        if offset <= step < offset + limit:
            scene = scenes[walker.scene]
            count = len(node.get("opt") or [])
            report.stops.append(Stop(
                observations=observations, step=step, address=address, visit=visits[address], choices=count,
                exit="choice" if count else "jump" if node.get("next") else "advance",
                waiting=any(scene.get(key) for key in ("conditions", "effects", "trigger_event")),
            ))
        elif step == offset + limit:
            report.next_offset = step
        if step < len(recording.steps):
            try:
                walker.advance(recording.steps[step])
            except ReplayError as exc:
                report.state = "invalid"
                report.error = str(exc).split(":", 1)[0]
                break
    return report


def replay_manuscript(user_id: str, project: str, *, path: str, input: dict, offset: int, limit: int,
                      exact: bool = True):
    from core.text_revision import read_text_snapshot
    from story.file_naming import resolve_manuscript

    target = resolve_manuscript(user_id, project, path, exact=exact)
    if not target.lower().endswith(".arc"):
        raise ValueError("需要 ARC 稿件")
    snapshot = read_text_snapshot(target)
    return replay(snapshot.content, snapshot.revision, Recording.model_validate(input), offset, limit)
