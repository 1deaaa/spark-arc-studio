"""从稿件开头独立试跑。只复用不可变的结构，每条路线重新建立沙盒。"""
from collections import deque
from random import Random
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from story.route_assertions import Expectation, RouteAssertions
from story.route_sandbox import Sandbox, SandboxInput
from story.route_walker import ReplayError, Walker


class Exploration(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    rules: Literal["arc.v1"] = "arc.v1"
    mode: Literal["sample", "unseen", "search"] = "unseen"
    seed: int = Field(default=1, ge=0, le=2147483647)
    routes: int = Field(default=12, ge=1, le=32)
    depth: int = Field(default=256, ge=1, le=1024)


class Trial(BaseModel):
    steps: list[int | None] = Field(default_factory=list)
    reason: Literal["end", "loop", "depth", "budget", "external", "numeric", "invalid",
                    "missing", "blocked", "event", "unsupported", "played"]
    scene: str = ""
    detail: str = ""
    focus: int = 0
    failed: list[int] = Field(default_factory=list)


class Survey(BaseModel):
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
    options, endings = _inventory(scenes)
    visited, taken, finished = set(), set(), set()
    pending = deque([()])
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
        trial = Trial(reason="depth")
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
            if node.get("act"):
                trial.reason = "external"
                trial.detail = next(iter(node["act"]))[:128]
                break
            count = len(node.get("opt") or [])
            choice = None
            if count:
                if step < len(prefix):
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
            assertions.observe(step, scene["scene"], node, frame)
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
