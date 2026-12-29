"""从实际走过的剧情节点推导宿主接入范围，不执行引擎方法。"""
import math
import re
from collections import defaultdict
from typing import Literal

from pydantic import BaseModel, Field

from story.game_package import GamePackage, SceneRule


class Parameter(BaseModel, strict=True):
    name: str | None = None
    default_value: str | int | float | bool | list[str] | None = None
    type: Literal["string", "int", "bool", "float", "double", "string[]"]
    optional: bool = False

    def accepts(self, raw: str) -> bool:
        if self.type == "string":
            return True
        value = raw.strip()
        if self.type == "bool":
            return value.lower() in {"true", "false"}
        if self.type == "int":
            return bool(re.fullmatch(r"[+-]?[0-9]+", value)) and -2147483648 <= int(value) <= 2147483647
        if self.type in ("float", "double"):
            if not value.isascii() or "_" in value:
                return False
            try:
                number = float(value)
            except ValueError:
                return False
            return math.isfinite(number) and (self.type == "double" or abs(number) <= 3.4028235e38)
        return False


class Binding(BaseModel, strict=True):
    act_name: str = Field(min_length=1)
    func_name: str | None = None
    handler_type: str | None = None
    parameters: list[Parameter]

    def mismatch(self, args: list[str]) -> str | None:
        if len(self.parameters) == 1 and self.parameters[0].type == "string[]":
            return None
        if len(args) > len(self.parameters) or any(not p.optional for p in self.parameters[len(args):]):
            return "argument_count"
        if any(not p.accepts(arg) for p, arg in zip(self.parameters, args)):
            return "argument_type"
        return None


def binding_changes(old: list[Binding], new: list[Binding]) -> list[str]:
    if len(old) > 1 or len(new) > 1:
        return ["duplicate"]
    if not old or not new:
        return (["added"] if new else ["removed"]) if old or new else []
    a, b = old[0], new[0]
    reasons = []
    if a.parameters != b.parameters:
        reasons.append("parameters")
    if (a.handler_type, a.func_name) != (b.handler_type, b.func_name):
        reasons.append("method")
    return reasons


class ActionUse(BaseModel):
    targets: list[Binding]
    scenes: list[str]
    lines: list[int]
    routes: list[str]


class ActionImpact(BaseModel):
    action: str
    reasons: list[Literal["added", "removed", "duplicate", "parameters", "method", "calls", "coverage"]]
    before: ActionUse | None
    after: ActionUse


class Gate(BaseModel):
    event: str
    once: str
    reads: list[str]
    writes: list[str]
    routes: list[str]

    @classmethod
    def from_rule(cls, rule: SceneRule, routes: set[str]):
        return cls(event=rule.event, once=rule.once, routes=sorted(routes),
                   reads=[f"{t.key} {t.op} {t.value}" for t in rule.tests],
                   writes=[f"{c.key} {c.op} {c.value}" if c.op != "unset" else f"{c.key} unset"
                           for c in rule.changes])


class GateImpact(BaseModel):
    scene: str
    before: Gate | None
    after: Gate | None


class EventInput(BaseModel):
    """按入口区分同名信号。这里只记录模拟验收，不代表宿主已发出信号。"""
    event: str
    scene: str
    entry: int
    source_line: int | None
    waiting_routes: list[str]
    received_routes: list[str]


class EventGap(BaseModel):
    line: int
    missing: Literal["waiting", "received", "both"]


class EventCoverage(BaseModel):
    total: int
    paired: int
    examples: list[EventGap] = Field(max_length=5)

    @classmethod
    def from_inputs(cls, inputs: list[EventInput]):
        if not inputs:
            return None
        paired = 0
        examples = []
        for item in inputs:
            if item.waiting_routes and item.received_routes:
                paired += 1
            elif item.source_line is not None and len(examples) < 5:
                missing = "received" if item.waiting_routes else "waiting" if item.received_routes else "both"
                examples.append(EventGap(line=item.source_line, missing=missing))
        return cls(total=len(inputs), paired=paired, examples=examples)


class BindingImpact(BaseModel):
    basis: Literal["inventory", "manifest", "delivery"]
    actions: list[ActionImpact]
    gates: list[GateImpact]
    retest: list[str]
    retired_routes: list[str]
    summary: str
    event_inputs: list[EventInput] = Field(default_factory=list)


class HostSample(BaseModel):
    """交接单中首次走到这句的位置，不表示玩家实际选过该路线。"""
    route: int = Field(ge=0, lt=128)
    step: int = Field(ge=0, lt=4096)
    choices: int = Field(ge=0, lt=4096)
    events: int = Field(ge=0, le=128)


class BindingTrace:
    """收集静态调用点与实际经过的路线。被条件挡住的路线只覆盖入口。"""

    def __init__(self, *, collect_samples: bool = False):
        self.samples: dict[int, list[HostSample]] | None = {} if collect_samples else None
        self.targets: dict[str, list[Binding]] = defaultdict(list)
        self.calls = defaultdict(list)
        self.lines = defaultdict(list)
        self.played = defaultdict(dict)
        self.entered = defaultdict(set)
        self.event_lines: dict[int, int] = {}
        self.waiting: dict[int, set[str]] = defaultdict(set)
        self.received: dict[int, set[str]] = defaultdict(set)
        self.rules = {}
        self.routes = set()

    def index(self, package: GamePackage, bindings: list[Binding], mapping):
        for binding in bindings:
            self.targets[binding.act_name].append(binding)
        for index, line in enumerate(package.lines):
            for pos, action in enumerate(line.actions):
                self.calls[action.name].append((line.scene, action.args))
                if mapping:
                    self.lines[action.name].append(mapping.locations[index].actions[pos])
        self.rules = {rule.scene: rule for rule in package.rules or []
                      if rule.event or rule.once or rule.tests or rule.changes}
        if mapping:
            self.event_lines = {rule.entry: mapping.locations[rule.entry].line
                                for rule in self.rules.values() if rule.event}

    def record_samples(self, route: int, visits: list[tuple[int, int, int]]):
        if self.samples is None:
            return
        for step, (at, choices, events) in enumerate(visits):
            entries = self.samples.setdefault(at, [])
            if len(entries) < 3 and (not entries or entries[-1].route != route):
                entries.append(HostSample(route=route, step=step, choices=choices, events=events))

    def record_events(self, route: str, received: set[int], waiting: int | None):
        for entry in received:
            self.received[entry].add(route)
        if waiting is not None:
            self.waiting[waiting].add(route)

    def event_inputs(self) -> list[EventInput]:
        return [
            EventInput(event=rule.event, scene=rule.scene, entry=rule.entry,
                       source_line=self.event_lines.get(rule.entry),
                       waiting_routes=sorted(self.waiting.get(rule.entry, ())),
                       received_routes=sorted(self.received.get(rule.entry, ())))
            for rule in self.rules.values() if rule.event
        ]

    def record_action(self, route: str, scene: str, name: str, args: list[str]):
        self.played[name].setdefault(route, []).append((scene, args))

    def use(self, name: str) -> ActionUse:
        return ActionUse(targets=self.targets.get(name, []),
                         scenes=sorted({scene for scene, _ in self.calls.get(name, [])}),
                         lines=sorted(self.lines.get(name, [])), routes=sorted(self.played.get(name, {})))

    def gates(self):
        return {scene: Gate.from_rule(rule, self.entered[scene]) for scene, rule in self.rules.items()}

    def review(self, previous: "BindingTrace | None" = None, *, manifest: list[Binding] | None = None):
        basis = "delivery" if previous else "inventory"
        if manifest is not None:
            # 仅更换宿主清单时，前后都基于同一份剧情和路线。
            prior = BindingTrace()
            for target in manifest:
                prior.targets[target.act_name].append(target)
            previous, basis = prior, "manifest"
        names = self.targets.keys() | self.calls.keys()
        if previous:
            names |= previous.targets.keys() | previous.calls.keys()
        actions, gates, affected = [], [], set()
        for name in sorted(names):
            after = self.use(name)
            before = previous.use(name) if previous else None
            if basis == "manifest":
                before = after.model_copy(update={"targets": before.targets})
            reasons = binding_changes(before.targets if before else [], after.targets) if before else []
            if not before and len(after.targets) > 1:
                reasons.append("duplicate")
            if before:
                if basis == "delivery" and previous.calls.get(name) != self.calls.get(name):
                    reasons.append("calls")
                if basis == "delivery" and previous.played.get(name) != self.played.get(name):
                    reasons.append("coverage")
                if not reasons:
                    continue
                affected.update(before.routes)
            actions.append(ActionImpact(action=name, before=before, after=after, reasons=reasons))
            affected.update(after.routes)
        if basis != "manifest":
            old = previous.gates() if previous else {}
            new = self.gates()
            for scene in sorted(old.keys() | new.keys()):
                if old.get(scene) == new.get(scene):
                    continue
                gates.append(GateImpact(scene=scene, before=old.get(scene), after=new.get(scene)))
                affected.update(self.entered[scene])
                if previous:
                    affected.update(previous.entered[scene])
        retest = sorted(affected & self.routes)
        retired = sorted(affected - self.routes)
        lead = "本稿涉及" if basis == "inventory" else "接入变动涉及"
        summary = f"{lead} {len(actions)} 项动作、{len(gates)} 处场景规则。"
        if retest:
            summary += f"建议复测 {len(retest)} 条现有路线。"
        if retired:
            summary += f"另有 {len(retired)} 条旧路线已移除。"
        return BindingImpact(basis=basis, actions=actions, gates=gates, retest=retest, event_inputs=self.event_inputs(),
                             retired_routes=retired, summary=summary)
