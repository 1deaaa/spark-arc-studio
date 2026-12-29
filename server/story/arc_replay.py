"""按 Web 结构规则重放 ARC。遍历不会执行动作、条件或写入存档。"""
from collections import Counter, defaultdict
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from story.arc_compatibility import inspect_arc
from story.route_assertions import Expectation, RouteAssertions, Verdict
from story.route_sandbox import Frame, OpeningTrial, OutcomeLog, Sandbox, SandboxInput, suggest_opening
from story.route_knowledge import Index, Knowledge, Note, Observation, Impact, WritingFacts, compare_knowledge, writing_facts
from story.route_walker import ReplayError, Walker
from story.route_exploration import Exploration, Survey, explore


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
    track_outcomes: bool = Field(default=False, description="按实际访问记录沙盒变化和动作声明，最多 128 项，不执行动作")
    explore: Exploration | None = None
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
    survey: Survey | None = None
    verdicts: list[Verdict] | None = None
    writing: WritingFacts | None = None
    outcomes: OutcomeLog | None = None
    trial: OpeningTrial | None = None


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
    if recording.explore and report.state != "invalid":
        report.survey = explore(result.scenes, recording.explore, recording.sandbox or SandboxInput(), recording.checks)
    if report.state == "invalid" or report.pause:
        return report
    if checks and (not recording.explore or recording.steps):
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
    tracking = isinstance(recording, Recording) and recording.track_outcomes
    try:
        if (recording.sandbox or checks or tracking) and any(not scene["dia"] for scene in scenes):
            return ReplayReport(revision=revision, state="invalid", error="empty_sandbox_scene")
        walker = Walker(scenes)
    except (ValueError, RecursionError):
        return ReplayReport(revision=revision, state="invalid", error="parse_failed")
    report = ReplayReport(revision=revision, state="line")
    inputs = checks.initial if checks else recording.sandbox
    if tracking:
        report.outcomes = OutcomeLog()
        inputs = inputs or SandboxInput()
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
        consumed = sandbox.consumed if sandbox else 0
        frame = sandbox.enter(scene, entering) if sandbox else None
        ready = frame is None or frame.status == "ready"
        observations = knowledge.visit(address, step, recording.steps) if ready else []
        for item in observations:
            if item.result == "conflict":
                report.conflicts += 1
            elif item.result == "unknown":
                report.unknowns += 1
        if ready and step < len(recording.steps):
            try:
                entering = walker.transition(recording.steps[step], sandbox, frame)
            except ReplayError as exc:
                report.state = "invalid"
                report.error = str(exc).split(":", 1)[0]
        if report.outcomes is not None and frame and sandbox and report.state != "invalid":
            report.outcomes.observe(step, frame, node, sandbox.inputs.events, consumed, ready)
        if checks and frame and frame.status == "ready":
            checks.observe(step, scene["scene"], node, frame)
        if frame and frame.status != "ready":
            report.paused_at = step
            report.pause = frame
            if tracking and inputs:
                trial = suggest_opening(frame, scene, inputs)
                if trial and trial.count is not None:
                    # 旧场景可能重设数量，或新初值会卡在更早的门槛。先复走到本次访问。
                    sandbox_trial = inputs.model_copy(deep=True)
                    sandbox_trial.variables[trial.key] = trial.count
                    prefix = RouteSample(format=recording.format, revision=revision,
                                         steps=recording.steps[:step], sandbox=sandbox_trial)
                    probe = _walk(scenes, prefix, Knowledge([]), 0, 0)
                    if probe.state != "line" or (probe.pause and (
                            probe.paused_at != step or probe.pause.key == trial.key or
                            probe.pause.status not in {"event", "missing", "blocked"})):
                        trial = None
                report.trial = trial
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
