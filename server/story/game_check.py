"""对交付文件做离线检查。不会反射、执行或加载游戏代码。"""
import math
import re
from typing import Literal

from pydantic import BaseModel, Field, RootModel

from story.game_package import Action, GamePackage, PackageError, PackageRecord, SourceMap, compile_package
from story.route_check import Route
from story.arc_recut import CutReport, ScenePick


class Parameter(BaseModel, strict=True):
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
    parameters: list[Parameter]

    def mismatch(self, args: list[str]) -> str | None:
        if len(self.parameters) == 1 and self.parameters[0].type == "string[]":
            return None
        if len(args) > len(self.parameters) or any(not p.optional for p in self.parameters[len(args):]):
            return "argument_count"
        if any(not p.accepts(arg) for p, arg in zip(self.parameters, args)):
            return "argument_type"
        return None


class Manifest(BaseModel, strict=True):
    version: Literal["sparkarc.unity.actions@1", "sparkarc.game.actions@1"] = Field(alias="schema")
    actions: list[Binding]


class Save(PackageRecord):
    revision: str
    at: int
    marks: list[str]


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
    ending: str = Field(min_length=1)
    actions: list[Action]
    marks: list[str]


class GameRoutes(RootModel):
    root: list[GameRoute] = Field(min_length=1, max_length=128)


class RouteReceipt(BaseModel):
    id: str
    steps: int = 0
    choices: int = 0
    actions: int = 0
    marks: list[str] = Field(default_factory=list)
    completed: bool = False


class CheckReport(BaseModel):
    revision: str
    source_revision: str | None = None
    source_check: Literal["not_checked", "verified", "runtime_only", "mismatch"] = "not_checked"
    calls: int
    save_checked: bool
    issues: list[Issue]
    routes: list[RouteReceipt] = Field(default_factory=list)


def _replay(package: GamePackage, route: GameRoute, report: CheckReport, mapping: SourceMap | None):
    """沿编译后的出口逐步核验，动作只比较声明，不执行宿主代码。"""
    result = RouteReceipt(id=route.id)
    report.routes.append(result)
    at = package.entry
    seen = False
    marks = set()

    def fail(code: str, action: str | None = None, action_index: int | None = None):
        source_line = None
        if mapping:
            location = mapping.locations[at]
            source_line = location.line if action_index is None else location.actions[action_index]
        report.issues.append(Issue(code=code, line_index=at, action=action, route_id=route.id,
                                   step=result.steps, source_line=source_line))

    for step in range(1, 4097):
        result.steps = step
        line = package.lines[at]
        seen |= route.ending in line.text
        for action_index, action in enumerate(line.actions):
            if result.actions >= len(route.actions) or action != route.actions[result.actions]:
                return fail("route_action_mismatch", action.name, action_index)
            result.actions += 1
        edge = line.advance
        if line.choices:
            if result.choices == len(route.choices):
                return fail("route_choice_required")
            matches = [item for item in line.choices if item.label == route.choices[result.choices]]
            if not matches:
                return fail("route_choice_missing")
            if len(matches) != 1:
                return fail("route_choice_ambiguous")
            edge = matches[0]
            result.choices += 1
        if edge.mark and edge.mark not in marks:
            marks.add(edge.mark)
            result.marks.append(edge.mark)
        if edge.to == -1:
            if result.choices != len(route.choices):
                return fail("route_unused_choices")
            if result.actions != len(route.actions):
                return fail("route_action_missing", route.actions[result.actions].name)
            if not seen:
                return fail("route_ending_missing")
            if marks != set(route.marks):
                return fail("route_marks_mismatch")
            result.completed = True
            return
        if step == 4096:
            return fail("route_step_limit")
        at = edge.to


def inspect_package(package: GamePackage, manifest: Manifest, save: Save | None,
                    routes: GameRoutes | None = None, *, source: str | None = None,
                    origins: CutReport | None = None) -> CheckReport:
    if origins and source is None:
        raise PackageError("检查重编来源还需提供 --source story.arc")
    if package.format != "sparkarc.game.v1" or package.revision != package.content_revision():
        raise PackageError("剧情包格式或内容版本不符，请重新编译")
    size = len(package.lines)
    if not 0 <= package.entry < size:
        raise PackageError("入口越界")
    bindings = {}
    for binding in manifest.actions:
        if binding.act_name in bindings:
            raise PackageError("清单存在重名动作，请消除歧义")
        bindings[binding.act_name] = binding
    report = CheckReport(revision=package.revision, calls=0, save_checked=save is not None, issues=[])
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
            if edge.mark:
                marks.add(edge.mark)
        for action_index, action in enumerate(line.actions):
            report.calls += 1
            target = bindings.get(action.name)
            code = target.mismatch(action.args) if target else "missing_action"
            if code:
                number = mapping.locations[index].actions[action_index] if mapping else None
                report.issues.append(Issue(code=code, line_index=index, action=action.name, source_line=number))
    if save:
        if save.revision != package.revision:
            report.issues.append(Issue(code="stale_save"))
        elif not -1 <= save.at < size or not marks.issuperset(save.marks):
            report.issues.append(Issue(code="invalid_save"))
    if routes:
        ids = set()
        for route in routes.root:
            if route.id in ids or len(set(route.marks)) != len(route.marks):
                raise PackageError("路线编号或同一路线的完成标记重复")
            ids.add(route.id)
            _replay(package, route, report, mapping)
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
