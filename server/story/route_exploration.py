"""从稿件开头独立试跑。只复用不可变的结构，每条路线重新建立沙盒。"""
from collections import deque
from random import Random
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from story.route_assertions import Expectation, RouteAssertions
from story.route_sandbox import Sandbox, SandboxInput
from story.route_walker import ReplayError, Walker


Trait = Literal["risk", "cost", "side"]
Profile = Literal["careful", "curious", "direct", "frugal"]
PROFILES: tuple[Profile, ...] = ("careful", "curious", "direct", "frugal")
Index = Annotated[int, Field(strict=True, ge=0)]


class Signal(BaseModel, extra="forbid", strict=True):
    address: list[Index] = Field(min_length=2, max_length=128)
    option: Index
    traits: list[Trait] = Field(min_length=1, max_length=3)


class Decision(BaseModel):
    step: int
    point: int
    option: int
    tied: bool


class Junction(BaseModel):
    address: list[int]
    prompt: str
    options: list[str]


def _decide(profile: Profile, options: list[frozenset[Trait]]) -> tuple[int, bool]:
    """只依赖作者标注的可见信号。不向策略提供后续台词、场景条件或检查结果。"""
    def preference(tags):
        risk, cost, side = "risk" in tags, "cost" in tags, "side" in tags
        if profile == "curious":
            return not side, not risk
        if profile == "direct":
            return side, risk
        if profile == "frugal":
            return cost, risk
        return risk, cost

    scores = [preference(tags) for tags in options]
    best = min(scores)
    return scores.index(best), scores.count(best) > 1


class Exploration(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    rules: Literal["arc.v1"] = "arc.v1"
    mode: Literal["sample", "unseen", "search", "players"] = "unseen"
    seed: int = Field(default=1, ge=0, le=2147483647)
    routes: int = Field(default=12, ge=1, le=32)
    depth: int = Field(default=256, ge=1, le=1024)
    signals: list[Signal] = Field(default_factory=list, max_length=256, exclude_if=lambda v: not v)

    @model_validator(mode="after")
    def check_signals(self):
        if self.signals and self.mode != "players":
            raise ValueError("选项提示只能用于纸面演练")
        if len({(*s.address, s.option) for s in self.signals}) != len(self.signals):
            raise ValueError("同一个选项只能提交一组提示")
        return self


class Trial(BaseModel):
    profile: Profile | None = Field(default=None, exclude_if=lambda value: value is None)
    decisions: list[Decision] = Field(default_factory=list, exclude_if=lambda value: not value)
    last_text: str = Field(default="", exclude_if=lambda value: not value)
    steps: list[int | None] = Field(default_factory=list)
    reason: Literal["end", "loop", "depth", "budget", "external", "numeric", "invalid",
                    "missing", "blocked", "event", "unsupported", "played"]
    scene: str = ""
    detail: str = ""
    focus: int = 0
    failed: list[int] = Field(default_factory=list)


class Witness(BaseModel):
    check: int
    trial: int
    step: int
    scene: str
    excerpt: str
    quantity: int | None = None


class Evidence(BaseModel):
    complete: bool
    witnesses: list[Witness]


class Survey(BaseModel):
    evidence: Evidence | None = Field(default=None, exclude_if=lambda value: value is None)
    junctions: list[Junction] = Field(default_factory=list, exclude_if=lambda value: not value)
    config: Exploration
    trials: list[Trial] = Field(default_factory=list)
    coverage: dict[str, tuple[int, int]] = Field(default_factory=dict)
    limited: bool = False
    unvisited: list[str] = Field(default_factory=list)


def _inventory(scenes):
    options = {}
    endings = set()
    stack = [(scene["dia"], (i,), i == len(scenes) - 1) for i, scene in enumerate(scenes)]
    while stack:
        lines, prefix, tail = stack.pop()
        for index, node in enumerate(lines):
            address = (*prefix, index)
            last = tail and index == len(lines) - 1
            choices = node.get("opt") or []
            if last and not choices and not node.get("next"):
                endings.add(address)
            for number, choice in enumerate(choices):
                key = (*address, number)
                options[key] = str(choice.get("optn", ""))[:100]
                if choice["dia"]:
                    stack.append((choice["dia"], key, last))
                elif last:
                    endings.add(address)
    return options, endings


def explore(scenes: list[dict], config: Exploration, initial: SandboxInput,
            checks: list[Expectation]) -> Survey:
    survey = Survey(config=config)
    earliest: dict[int, Witness] = {}
    options, endings = _inventory(scenes)
    visited, taken, finished = set(), set(), set()
    players = config.mode == "players"
    signals = {(*s.address, s.option): frozenset(s.traits) for s in config.signals}
    if any(key not in options for key in signals):
        raise ValueError("选项位置与当前稿件不符")
    points: dict[tuple[int, ...], int] = {}
    pending = deque([()] * (len(PROFILES) if players else 1))
    rng = Random(config.seed)
    budget = 4096
    if not scenes or any(not scene["dia"] for scene in scenes):
        survey.trials.append(Trial(reason="invalid", detail="empty_sandbox_scene"))
        pending.clear()

    while pending and budget and len(survey.trials) < config.routes:
        prefix = pending.popleft()
        walker = Walker(scenes)
        sandbox = Sandbox(initial)
        assertions = RouteAssertions(checks, initial)
        trial = Trial(reason="depth", profile=PROFILES[len(survey.trials)] if players else None)
        survey.trials.append(trial)
        seen = set()
        entering = True
        while walker.node is not None:
            step = len(trial.steps)
            address = walker.address()
            scene = scenes[walker.scene]
            node = walker.node
            trial.scene = scene["scene"][:128]
            trial.focus = step
            if not budget or step >= config.depth:
                trial.reason = "budget" if not budget else "depth"
                break
            budget -= 1
            state = (address, entering, frozenset((k, type(v), v) for k, v in sandbox.values.items()),
                     frozenset(sandbox.played), sandbox.consumed, frozenset(assertions.matches))
            if state in seen:
                trial.reason = "loop"
                break
            seen.add(state)
            frame = sandbox.enter(scene, entering)
            if frame.status != "ready":
                trial.reason = "numeric" if frame.numeric_limit else frame.status
                trial.detail = frame.key or frame.field
                break
            visited.add(walker.scene)
            if players:
                trial.last_text = str(node.get("txt", ""))[:320]
            if node.get("act"):
                trial.reason = "external"
                trial.detail = next(iter(node["act"]))[:128]
                break
            count = len(node.get("opt") or [])
            choice = None
            if count:
                if trial.profile:
                    if address not in points:
                        points[address] = len(survey.junctions)
                        survey.junctions.append(Junction(address=list(address), prompt=trial.last_text,
                            options=[str(option.get("optn", ""))[:256] for option in node["opt"]]))
                    choice, tied = _decide(trial.profile, [signals.get((*address, i), frozenset()) for i in range(count)])
                    trial.decisions.append(Decision(step=step, point=points[address], option=choice, tied=tied))
                elif step < len(prefix):
                    choice = prefix[step]
                elif config.mode == "sample":
                    choice = rng.randrange(count)
                else:
                    # 只保留预算内可能重新访问的分岔，避免复制整棵树。
                    room = config.routes - len(survey.trials) - len(pending)
                    start = rng.randrange(count) if config.mode == "unseen" else 0
                    candidates = []
                    seen_choices = []
                    for j in range(count):
                        option = (start + j) % count
                        if config.mode == "unseen" and (*address, option) in taken:
                            seen_choices.append(option)
                        else:
                            candidates.append(option)
                            if len(candidates) > room:
                                break
                    candidates.extend(seen_choices[:room + 1 - len(candidates)])
                    choice = candidates[0]
                    for other in candidates[1:]:
                        pending.append((*trial.steps, other))
                    if len(candidates) < count:
                        survey.limited = True
            try:
                entering = walker.transition(choice, sandbox, frame)
            except ReplayError as exc:
                trial.reason = "invalid"
                trial.detail = str(exc)[:128]
                break
            if frame.status != "ready":
                trial.reason = "numeric" if frame.numeric_limit else frame.status
                trial.detail = frame.field
                break
            # 即使后续因外部事件等中断，已真实读到的违规句仍可回看。
            for index in assertions.observe(step, scene["scene"], node, frame):
                if index in earliest and earliest[index].step <= step:
                    continue
                check = checks[index]
                text = node["txt"]
                start = text.index(check.key)
                quantity = frame.before.get(check.value) if check.kind == "requires_item" else None
                earliest[index] = Witness(
                    check=index, trial=len(survey.trials) - 1, step=step, scene=trial.scene,
                    excerpt=text[max(0, start - 48):start + len(check.key) + 48],
                    quantity=quantity if type(quantity) is int else None,
                )
            trial.steps.append(choice)
            if choice is not None:
                taken.add((*address, choice))
            if walker.node is None:
                finished.add(address)
                trial.reason = "end"
                results = assertions.results(True)
                trial.failed = [i for i, verdict in enumerate(results) if not verdict.passed]
                trial.focus = min((results[i].step for i in trial.failed), default=step)
                break
        if config.mode == "sample" and options and len(survey.trials) < config.routes:
            pending.append(())
    survey.limited |= bool(pending)
    if any(check.kind in ("excludes", "requires_item") for check in checks):
        # 固定输入下，只有完整展开所有终止路线才声称最短；抽样、循环和外部动作均保留未知。
        survey.evidence = Evidence(
            complete=config.mode == "search" and not survey.limited and all(t.reason == "end" for t in survey.trials),
            witnesses=sorted(earliest.values(), key=lambda item: (item.step, item.check)),
        )
    survey.coverage = {
        "scenes": (len(visited), len(scenes)),
        "options": (len(taken), len(options)),
        "endings": (len(finished), len(endings)),
        "checks": (len(checks) if finished else 0, len(checks)),
    }
    for key, label in options.items():
        if key not in taken:
            survey.unvisited.append(f"{scenes[key[0]]['scene'][:80]} · {label}")
            if len(survey.unvisited) == 12:
                break
    return survey
