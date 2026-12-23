"""按 Web 结构规则重放 ARC。遍历不会执行动作、条件或写入存档。"""
from collections import Counter, defaultdict
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from story.arc_compatibility import inspect_arc
from story.route_assertions import Expectation, RouteAssertions, Verdict
from story.route_sandbox import Frame, Sandbox, SandboxInput
from story.route_knowledge import Index, Knowledge, Note, Observation, Impact, WritingFacts, compare_knowledge, writing_facts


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


class RouteSample(BaseModel):
    model_config = ConfigDict(extra="forbid")
    format: Literal["sparkarc.route.v1"]
    revision: str = Field(min_length=1, max_length=128)
    steps: list[Index | None] = Field(max_length=4096)
    sandbox: SandboxInput | None = None
    notes: list[Note] = Field(default_factory=list, max_length=128)

    @model_validator(mode="after")
    def check_notes(self):
        if len({item.identity() for item in self.notes}) != len(self.notes):
            raise ValueError("同一位置的事实或例外重复")
        counts = Counter(tuple(item.address) for item in self.notes if item.kind == "requires")
        if any(count > 8 for count in counts.values()):
            raise ValueError("单句最多检查八个知情前提")
        return self


class Recording(RouteSample):
    checks: list[Expectation] = Field(default_factory=list, max_length=32)
    baseline: RouteSample | None = Field(default=None, description="同版对照路线，独立重放标注和沙盒输入")
    writing_scope: Literal["current", "common"] | None = None


class Stop(BaseModel):
    step: int
    address: tuple[int, ...]
    visit: int
    choices: int
    exit: Literal["choice", "jump", "advance"]
    waiting: bool
    observations: list[Observation]
    sandbox: Frame | None = None


class ReplayReport(BaseModel):
    revision: str
    state: Literal["line", "end", "invalid", "stale"]
    error: str | None = None
    conflicts: int = 0
    unknowns: int = 0
    stops: list[Stop] = Field(default_factory=list)
    next_offset: int | None = None
    paused_at: int | None = None
    pause: Frame | None = None
    impacts: list[Impact] | None = None
    verdicts: list[Verdict] | None = None
    writing: WritingFacts | None = None


def replay(source: str, revision: str, recording: Recording, offset: int, limit: int) -> ReplayReport:
    baseline = recording.baseline
    if recording.revision != revision or (baseline and baseline.revision != revision):
        return ReplayReport(revision=revision, state="stale", error="revision_mismatch")
    result = inspect_arc(source)
    issue = result.issue
    if issue:
        return ReplayReport(revision=revision, state="invalid", error=f"arc_{issue.code}:{issue.line}")
    current = Knowledge(recording.notes)
    checks = RouteAssertions(recording.checks, recording.sandbox or SandboxInput()) if recording.checks else None
    report = _walk(result.scenes, recording, current, offset, limit, checks)
    if report.state == "invalid" or report.pause:
        return report
    if checks:
        report.verdicts = checks.results(report.state == "end")
    common = 0
    if baseline:
        previous = Knowledge(baseline.notes)
        reference = _walk(result.scenes, baseline, previous, 0, 0)
        if reference.state == "invalid" or reference.pause:
            return ReplayReport(revision=revision, state="invalid", error="baseline_incomplete")
        for first, second in zip(baseline.steps, recording.steps):
            if first != second:
                break
            common += 1
        report.impacts = compare_knowledge(previous, current, common)
    if recording.writing_scope:
        last = len(recording.steps) - int(report.state == "end")
        through = last if recording.writing_scope == "current" else min(last, common)
        report.writing = writing_facts(revision, recording.writing_scope, through, current, report.impacts)
    return report


def _walk(scenes: list[dict], recording: RouteSample, knowledge: Knowledge, offset: int, limit: int,
          checks: RouteAssertions | None = None):
    revision = recording.revision
    try:
        if (recording.sandbox or checks) and any(not scene["dia"] for scene in scenes):
            return ReplayReport(revision=revision, state="invalid", error="empty_sandbox_scene")
        walker = Walker(scenes)
    except (ValueError, RecursionError):
        return ReplayReport(revision=revision, state="invalid", error="parse_failed")
    report = ReplayReport(revision=revision, state="line")
    inputs = checks.initial if checks else recording.sandbox
    sandbox = Sandbox(inputs) if inputs else None
    entering = True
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
        scene = scenes[walker.scene]
        frame = sandbox.enter(scene, entering) if sandbox else None
        ready = frame is None or frame.status == "ready"
        observations = knowledge.visit(address, step, recording.steps) if ready else []
        for item in observations:
            if item.result == "conflict":
                report.conflicts += 1
            elif item.result == "unknown":
                report.unknowns += 1
        if ready and step < len(recording.steps):
            previous = len(walker.entered)
            try:
                walker.advance(recording.steps[step])
            except ReplayError as exc:
                report.state = "invalid"
                report.error = str(exc).split(":", 1)[0]
            else:
                entering = walker.node is None or previous != len(walker.entered)
                if sandbox and frame and entering:
                    sandbox.leave(scene, frame)
        if checks and frame and frame.status == "ready":
            checks.observe(step, scene["scene"], node, frame)
        if frame and frame.status != "ready":
            report.paused_at = step
            report.pause = frame
        if offset <= step < offset + limit:
            count = len(node.get("opt") or [])
            report.stops.append(Stop(
                observations=observations, step=step, address=address, visit=visits[address], choices=count,
                exit="choice" if count else "jump" if node.get("next") else "advance",
                sandbox=frame,
                waiting=frame.status != "ready" if frame else any(scene.get(key) for key in ("conditions", "effects", "trigger_event")),
            ))
        elif step == offset + limit:
            report.next_offset = step
        if report.state == "invalid" or report.pause:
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
