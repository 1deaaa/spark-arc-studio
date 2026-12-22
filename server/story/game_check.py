"""对交付文件做离线检查。不会反射、执行或加载游戏代码。"""
import math
import re
from typing import Literal

from pydantic import BaseModel, Field

from story.game_package import GamePackage, PackageError, PackageRecord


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


class Issue(BaseModel):
    code: str
    line_index: int | None = None
    action: str | None = None


class CheckReport(BaseModel):
    revision: str
    calls: int
    save_checked: bool
    issues: list[Issue]


def inspect_package(package: GamePackage, manifest: Manifest, save: Save | None) -> CheckReport:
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
    marks = set()
    for index, line in enumerate(package.lines):
        if bool(line.choices) == bool(line.advance):
            raise PackageError(f"节点 {index} 出口不唯一或缺失")
        for edge in line.choices or [line.advance]:
            if not -1 <= edge.to < size:
                raise PackageError(f"节点 {index} 跳转越界")
            if edge.mark:
                marks.add(edge.mark)
        for action in line.actions:
            report.calls += 1
            target = bindings.get(action.name)
            code = target.mismatch(action.args) if target else "missing_action"
            if code:
                report.issues.append(Issue(code=code, line_index=index, action=action.name))
    if save:
        if save.revision != package.revision:
            report.issues.append(Issue(code="stale_save"))
        elif not -1 <= save.at < size or not marks.issuperset(save.marks):
            report.issues.append(Issue(code="invalid_save"))
    return report
