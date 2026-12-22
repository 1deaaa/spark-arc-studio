"""结构化编辑前定位可能被解析器丢弃的 ARC 指令。"""
import re
from collections import Counter
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel

from story.arc_parser import SCENE_METADATA_PARSERS, SCENE_METADATA_PATTERN, iter_arc_declarations, parse_arc
from story.conception import InvalidConception, strip_conception_blocks


class ArcIssue(BaseModel):
    line: int
    code: Literal["unknown", "invalid", "legacy"]


def _directive(token: str):
    command = token.split(maxsplit=1)[0]
    if command == "@meta":
        match = SCENE_METADATA_PATTERN.fullmatch(token)
        if not match:
            return "invalid"
        key, value = match.groups()
        parser = SCENE_METADATA_PARSERS.get(key)
        if not parser:
            return "unknown"
        if key in {"hidden", "hiden"} and value.strip().lower() not in {
            "0", "1", "true", "false", "yes", "no", "on", "off"
        }:
            return "invalid"
        try:
            parsed = parser(value)
            if key in {"conditions", "effects"} and not isinstance(parsed, (dict, list)):
                return "invalid"
            if key == "priority" and not re.fullmatch(r"[+-]?[0-9]+", value.strip()):
                return "invalid"
        except (ValueError, RecursionError):
            return "invalid"
    elif command == "@act" or command.lower() == "@show":
        match = re.fullmatch(r"@\w+\s+([a-zA-Z0-9_]+):([^<]+)", token)
        if not match or not match[2].strip():
            return "invalid"
        if command == "@act" and match[1].lower() in {"bg", "sprite"}:
            return "legacy"
    elif command == "@next":
        if not re.fullmatch(r"@next\s+[^\s<]+", token):
            return "invalid"
    elif command.lower() == "@presentation":
        return "legacy"
    elif command not in {"@intro", "@guide"}:
        return "unknown"
    return None


@dataclass
class ArcInspection:
    scenes: list[dict]
    issue: ArcIssue | None
    reason: str = ""


def _parsed_keys(scenes):
    def dialogue_keys(scene, nodes):
        for node in nodes:
            if node.get("next"):
                yield "jump", scene, node["next"]
            for name in node.get("act", {}):
                yield "action", scene, name
            for name in node.get("show", {}):
                yield "show", scene, name
            for option in node.get("opt", []):
                yield from dialogue_keys(scene, option["dia"])

    for scene in scenes:
        for key in SCENE_METADATA_PARSERS:
            if key in scene:
                yield "metadata", scene["scene"], key
        yield from dialogue_keys(scene["scene"], scene["dia"])


def inspect_arc(source: str, *, allowed_metadata: frozenset[str] | None = None,
                require_local_targets: bool = False) -> ArcInspection:
    """读取、回放和发布共用一次解析。原文声明与解析结果比对，防止重复键被覆盖。"""
    malformed = None
    try:
        visible = strip_conception_blocks(source, preserve_lines=True, strict=True)
    except InvalidConception as exc:
        # 稿件盘点仍可展示问题前的场景，回放与发布按 issue 停止。
        malformed = ArcIssue(line=exc.line, code="invalid")
        visible = strip_conception_blocks("\n".join(source.split("\n")[:exc.line - 1]), preserve_lines=True)
    try:
        scenes = parse_arc(visible)
        parsed = Counter(_parsed_keys(scenes))
    except (ValueError, RecursionError):
        return ArcInspection([], ArcIssue(line=1, code="invalid"), "无法解析场景或选项嵌套过深")

    if malformed:
        return ArcInspection(scenes, malformed, "构思标签没有正确配对")

    for line, raw in enumerate(visible.split("\n"), 1):
        token = raw.strip()
        if token.startswith("@"):
            code = _directive(token)
            if not code and allowed_metadata is not None:
                match = SCENE_METADATA_PATTERN.fullmatch(token)
                if match and match[1] not in allowed_metadata:
                    code = "unknown"
            if code:
                return ArcInspection(scenes, ArcIssue(line=line, code=code), "含不支持的指令或场景元数据")

    headers = {}
    expected = {}
    for number, kind, origin, target in iter_arc_declarations(visible):
        if kind == "title":
            if require_local_targets and target in headers:
                return ArcInspection(scenes, ArcIssue(line=number, code="invalid"),
                                     f"与第 {headers[target]} 行场景重名，请先核对跳转再改名")
            headers[target] = number
        else:
            expected.setdefault((kind, origin, target), []).append(number)
    labels = {"jump": "跳转", "action": "动作", "metadata": "场景元数据", "show": "演出"}
    for key, numbers in expected.items():
        kind, _, target = key
        if require_local_targets and kind == "jump" and target not in headers:
            return ArcInspection(scenes, ArcIssue(line=numbers[0], code="invalid"),
                                 "跳转目标不存在，请检查本文件场景标题")
        if parsed[key] != len(numbers):
            return ArcInspection(scenes, ArcIssue(line=numbers[0], code="invalid"),
                                 f"{labels[kind]}未完整解析，请检查声明位置和重复指令")
    return ArcInspection(scenes, None)


def first_arc_issue(source: str, *, allowed_metadata: frozenset[str] | None = None) -> ArcIssue | None:
    return inspect_arc(source, allowed_metadata=allowed_metadata).issue
