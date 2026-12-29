"""对交付文件做离线检查。不会反射、执行或加载游戏代码。"""
from typing import Literal

from pydantic import BaseModel, Field, RootModel, model_validator

from story.game_bindings import Binding, BindingImpact, BindingTrace, Parameter
from story.game_package import (
    Action, Counter, CursorChange, GamePackage, PackageError, PackageRecord, SourceMap, compile_package, cursor_change,
)
from story.route_sandbox import Name, SandboxInput
from story.game_runtime import GameCursor, STEP_LIMIT, TrialPath, match_choice
from story.route_check import Route
from story.arc_recut import CutReport, ScenePick


class ReviewLabels(PackageRecord):
    """本地清单里的展示名只用于作者试演，不参与宿主动作绑定或路线判定。"""
    counters: dict[Name, Name] = Field(default_factory=dict, max_length=1024)
    events: dict[Name, Name] = Field(default_factory=dict, max_length=1024)
    actions: dict[Name, Name] = Field(default_factory=dict, max_length=1024)
    marks: dict[Name, Name] = Field(default_factory=dict, max_length=1024)

    def for_story(self, package: GamePackage) -> dict[str, dict[str, str]]:
        # 同一个游戏的清单可以服务多章，交付时只带本章使用的名称。
        rules = package.rules or []
        used = {
            "counters": {item.key for rule in rules for item in (*rule.tests, *rule.changes)},
            "events": {rule.event for rule in rules},
            "marks": {edge.mark for line in package.lines for edge in (line.choices or [line.advance]) if edge},
            "actions": {action.name for line in package.lines for action in line.actions},
        }
        result = {}
        for group, keys in used.items():
            names = {k: v for k, v in getattr(self, group).items() if k in keys}
            if names:
                result[group] = names
        return result


class Manifest(BaseModel, strict=True):
    version: Literal["sparkarc.unity.actions@1", "sparkarc.game.actions@1"] = Field(alias="schema")
    actions: list[Binding]
    review_labels: ReviewLabels = Field(default_factory=ReviewLabels)


class Save(PackageRecord):
    revision: str
    at: int
    marks: list[str]
    counters: list[Counter] = Field(default_factory=list, max_length=32)
    pending: bool = False


class OriginalLine(ScenePick):
    line: int


class Issue(BaseModel):
    origin: OriginalLine | None = Field(default=None, exclude_if=lambda value: value is None)
    code: str
    line_index: int | None = None
    source_line: int | None = None
    action: str | None = None
    route_id: str | None = None
    step: int | None = None


class GameRoute(Route, extra="forbid", strict=True):
    id: str = Field(min_length=1, max_length=128)
    ending: str = ""
    stop: Literal["played", "blocked", "missing", "event"] | None = None
    stop_scene: str = ""
    initial: list[Counter] = Field(default_factory=list, max_length=32)
    actions: list[Action]
    marks: list[str]
    events: list[Name] = Field(default_factory=list, max_length=128)
    counters: list[Counter] = Field(default_factory=list, max_length=32)

    def trial_path(self) -> TrialPath:
        return TrialPath(choices=self.choices, events=self.events, initial={pair.key: pair.value for pair in self.initial})

    @model_validator(mode="after")
    def validate_target(self):
        if bool(self.stop) != bool(self.stop_scene) or not (self.stop or self.ending):
            raise ValueError("请给出结局片段，或指定预期停留的场景和原因")
        if len({item.key for item in self.initial}) != len(self.initial):
            raise ValueError("初始计数器重名")
        return self


class GameRoutes(RootModel):
    root: list[GameRoute] = Field(min_length=1, max_length=128)


class RouteReceipt(BaseModel):
    id: str
    steps: int = 0
    choices: int = 0
    actions: int = 0
    marks: list[str] = Field(default_factory=list)
    completed: bool = False
    stopped: str | None = Field(default=None, exclude_if=lambda value: value is None)


class SaveReview(BaseModel):
    previous_revision: str
    change: CursorChange
    recommendation: Literal["compare", "keep", "test_copy", "new_slot", "blocked"]
    candidate_at: int | None = Field(default=None, exclude_if=lambda value: value is None)
    fresh_entry: int | None = Field(default=None, exclude_if=lambda value: value is None)


class CheckReport(BaseModel):
    save_review: SaveReview | None = Field(default=None, exclude_if=lambda value: value is None)
    bindings: BindingImpact | None = Field(default=None, exclude_if=lambda value: value is None)
    revision: str
    source_revision: str | None = None
    source_check: Literal["not_checked", "verified", "runtime_only", "mismatch"] = "not_checked"
    calls: int
    save_checked: bool
    issues: list[Issue]
    routes: list[RouteReceipt] = Field(default_factory=list)


def _replay(package: GamePackage, route: GameRoute, report: CheckReport, mapping: SourceMap | None,
            trace: BindingTrace | None):
    """沿编译后的出口逐步核验，动作只比较声明，不执行宿主代码。"""
    result = RouteReceipt(id=route.id)
    report.routes.append(result)
    if trace:
        trace.routes.add(route.id)
    at = package.entry
    seen = not route.ending
    marks = set()
    cursor = GameCursor(package, SandboxInput(events=route.events, variables={item.key: item.value for item in route.initial}))
    state = cursor.state
    received: set[int] = set()
    visits = [] if trace and trace.samples is not None else None

    def fail(code: str, action: str | None = None, action_index: int | None = None):
        source_line = None
        if mapping:
            location = mapping.locations[at]
            source_line = location.line if action_index is None else location.actions[action_index]
        report.issues.append(Issue(code=code, line_index=at, action=action, route_id=route.id,
                                   step=result.steps, source_line=source_line))

    def finish():
        if state.consumed != len(route.events):
            return fail("route_unused_events")
        expected = {counter.key: counter.value for counter in route.counters}
        if len(expected) != len(route.counters) or state.values != expected:
            return fail("route_counters_mismatch")
        if result.choices != len(route.choices):
            return fail("route_unused_choices")
        if result.actions != len(route.actions):
            return fail("route_action_missing", route.actions[result.actions].name)
        if not seen:
            return fail("route_ending_missing")
        if marks != set(route.marks):
            return fail("route_marks_mismatch")
        result.completed = True
        if trace:
            if visits is not None:
                trace.record_samples(len(report.routes) - 1, visits)
            trace.record_events(route.id, received, at if result.stopped == "event" else None)

    if route.initial and not cursor.rules:
        return fail("route_initial_requires_v2")
    for step in range(1, STEP_LIMIT + 1):
        result.steps = step
        at = cursor.at
        line = package.lines[at]
        if trace:
            trace.entered[line.scene].add(route.id)
        consumed = state.consumed
        frame = cursor.enter()
        if trace and state.consumed > consumed:
            received.add(at)
        if frame and frame.status != "ready":
            if route.stop == frame.status and route.stop_scene == line.scene:
                result.stopped = frame.status
                return finish()
            return fail("route_entry_" + frame.status)
        if visits is not None:
            visits.append((at, result.choices, state.consumed))
        seen |= route.ending in line.text
        for action_index, action in enumerate(line.actions):
            if trace:
                trace.record_action(route.id, line.scene, action.name, action.args)
            if result.actions >= len(route.actions) or action != route.actions[result.actions]:
                return fail("route_action_mismatch", action.name, action_index)
            result.actions += 1
        edge = line.advance
        if line.choices:
            if result.choices == len(route.choices):
                return fail("route_choice_required")
            edge, error = match_choice(line.choices, route.choices[result.choices])
            if error:
                return fail(error)
            result.choices += 1
        if not cursor.advance(edge):
            return fail("route_effect_invalid")
        if edge.mark and edge.mark not in marks:
            marks.add(edge.mark)
            result.marks.append(edge.mark)
        if edge.to == -1:
            if route.stop:
                return fail("route_stop_missing")
            return finish()
        if step == STEP_LIMIT:
            return fail("route_step_limit")


def inspect_package(package: GamePackage, manifest: Manifest, save: Save | None,
                    routes: GameRoutes | None = None, *, source: str | None = None,
                    origins: CutReport | None = None, trace: BindingTrace | None = None) -> CheckReport:
    if origins and source is None:
        raise PackageError("检查重编来源还需提供 --source story.arc")
    if package.format != ("sparkarc.game.v2" if package.rules else "sparkarc.game.v1") or package.revision != package.content_revision():
        raise PackageError("剧情包格式或内容版本不符，请重新编译")
    size = len(package.lines)
    if not 0 <= package.entry < size:
        raise PackageError("入口越界")
    entries = {rule.entry for rule in package.rules or []}
    rules = {rule.scene: rule for rule in package.rules or []}
    if package.rules and (
        len(entries) != len(package.rules) or len(rules) != len(entries) or package.entry not in entries
        or set(rules) != {line.scene for line in package.lines}
        or any(not 0 <= rule.entry < size or package.lines[rule.entry].scene != rule.scene
               for rule in package.rules)
    ):
        raise PackageError("任务规则与场景入口不匹配")
    bindings = {}
    duplicates = set()
    for binding in manifest.actions:
        if binding.act_name in bindings:
            duplicates.add(binding.act_name)
        bindings[binding.act_name] = binding
    report = CheckReport(revision=package.revision, calls=0, save_checked=save is not None, issues=[])
    for name in sorted(duplicates):
        report.issues.append(Issue(code="duplicate_action", action=name))
    mapping = package.source_map
    if mapping:
        if len(mapping.locations) != size or mapping.checksum != mapping.fingerprint(package.revision):
            raise PackageError("原稿映射与剧情包不匹配，请重新编译")
        report.source_revision = mapping.source_revision
    if source is not None:
        rebuilt, _ = compile_package(source)
        if rebuilt.revision != package.revision or (mapping and rebuilt.source_map != mapping):
            report.source_check = "mismatch"
            report.issues.append(Issue(code="source_mismatch"))
            # 仍检查运行时问题，但不能把旧行号标到另一版原稿上。
            mapping = None
        elif mapping is None:
            report.source_check = "runtime_only"
            mapping = rebuilt.source_map
        else:
            report.source_check = "verified"
    marks = set()
    for index, line in enumerate(package.lines):
        if package.source_map:
            location = package.source_map.locations[index]
            if (len(location.choices) != len(line.choices) or len(location.actions) != len(line.actions)
                    or any(number < 1 for number in location.choices + location.actions)):
                raise PackageError(f"节点 {index} 的原稿映射无效")
        if bool(line.choices) == bool(line.advance):
            raise PackageError(f"节点 {index} 出口不唯一或缺失")
        for edge in line.choices or [line.advance]:
            if not -1 <= edge.to < size:
                raise PackageError(f"节点 {index} 跳转越界")
            if rules:
                leaving = edge.to == -1 or edge.to in entries
                if edge.mark != (rules[line.scene].once if leaving else "") or (
                    not leaving and package.lines[edge.to].scene != line.scene
                ):
                    raise PackageError(f"节点 {index} 任务出口无效")
            if edge.mark:
                marks.add(edge.mark)
        for action_index, action in enumerate(line.actions):
            report.calls += 1
            target = bindings.get(action.name)
            if action.name in duplicates:
                continue
            code = target.mismatch(action.args) if target else "missing_action"
            if code:
                number = mapping.locations[index].actions[action_index] if mapping else None
                report.issues.append(Issue(code=code, line_index=index, action=action.name, source_line=number))
    if trace:
        trace.index(package, manifest.actions, mapping)
    if save:
        if save.revision != package.revision:
            report.issues.append(Issue(code="stale_save"))
        elif (not -1 <= save.at < size or not marks.issuperset(save.marks)
              or (rules and not {"pending", "counters"}.issubset(save.model_fields_set))
              or (save.pending and save.at not in entries) or (save.counters and not rules)
              or len({item.key for item in save.counters}) != len(save.counters)):
            report.issues.append(Issue(code="invalid_save"))
    if routes:
        ids = set()
        for route in routes.root:
            if route.id in ids or len(set(route.marks)) != len(route.marks):
                raise PackageError("路线编号或同一路线的完成标记重复")
            ids.add(route.id)
            _replay(package, route, report, mapping, trace)
    if origins:
        if report.source_check != "verified" or not origins.matches(source, report.source_revision):
            report.issues.append(Issue(code="origins_mismatch"))
        else:
            by_scene = {row.scene: row for row in origins.scenes}
            for issue in report.issues:
                if issue.source_line is None or issue.line_index is None:
                    continue
                row = by_scene[package.lines[issue.line_index].scene]
                line = row.start + issue.source_line - row.output_line
                if row.start <= line <= row.end:
                    issue.origin = OriginalLine(unit_id=row.unit_id, revision=row.revision,
                                                scene_index=row.scene_index, line=line)
    return report


def review_save(previous: GamePackage, current: GamePackage, manifest: Manifest,
                save: Save | None, report: CheckReport) -> SaveReview:
    """只返回位置建议，永不生成可覆盖的存档。实际读档仍须通过运行时版本检查。"""
    old = inspect_package(previous, manifest, save)
    change = cursor_change(previous, current)
    result = SaveReview(previous_revision=previous.revision, change=change, recommendation="blocked")
    if any(issue.code != "stale_save" for issue in report.issues):
        return result
    if save is None:
        result.recommendation = "compare"
        return result
    if any(issue.code in {"stale_save", "invalid_save"} for issue in old.issues):
        report.issues.append(Issue(code="invalid_previous_save"))
        return result
    if change == "structure":
        result.recommendation = "new_slot"
        result.fresh_entry = current.entry
        return result
    result.recommendation = "keep" if change == "same" else "test_copy"
    result.candidate_at = save.at
    return result
