"""结构化编辑前定位可能被解析器丢弃的 ARC 指令。"""
import re
from collections import Counter
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel

from story.arc_parser import (
    OPTION_TAG_PATTERN, REFERENCE_PATTERN, SCENE_METADATA_PARSERS, SCENE_METADATA_PATTERN,
    iter_arc_declarations, iter_arc_objects, parse_arc,
)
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
            if key == "priority" and (not re.fullmatch(r"[+-]?[0-9]+", value.strip())
                                      or not -2147483648 <= parsed <= 2147483647):
                return "invalid"
        except (ValueError, OverflowError, RecursionError):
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


_BRANCH_TAG = re.compile(r'</?choice>|' + OPTION_TAG_PATTERN.pattern + r'|</opt>|</?(?:choice|opt)\b', re.ASCII)
_EXTENSION_TAG = re.compile(r'</?[a-zA-Z][\w.:-]*(?:\s+[^<>]*)?/?>')


def _branch_structure(nodes):
    """按序读回解析结果的分支边界，保留空选项和同名选项。"""
    for node in nodes:
        if node.get("opt"):
            yield "<choice>"
            for option in node["opt"]:
                yield ("option", option["optn"])
                yield from _branch_structure(option["dia"])
                yield "</opt>"
            yield "</choice>"


def _branch_issue(visible: str, scenes: list[dict]) -> ArcIssue | None:
    expected = (event for scene in scenes for event in _branch_structure(scene["dia"]))
    last = 1
    for last, raw in enumerate(visible.split("\n"), 1):
        token = raw.strip()
        if token.startswith("__CHOICE_"):
            return ArcIssue(line=last, code="invalid")
        if _EXTENSION_TAG.fullmatch(token) and not _BRANCH_TAG.fullmatch(token):
            return ArcIssue(line=last, code="unknown")
        for tag in _BRANCH_TAG.finditer(token):
            event = ("option", tag[1]) if tag[1] is not None else tag[0]
            if event != next(expected, None):
                return ArcIssue(line=last, code="invalid")
    return ArcIssue(line=last, code="invalid") if next(expected, None) is not None else None


def inspect_arc(source: str, *, allowed_metadata: frozenset[str] | None = None,
                require_local_targets: bool = False, chr_map: dict | None = None,
                track_lines: bool = False) -> ArcInspection:
    """读取、回放和发布共用一次解析。原文声明与解析结果比对，防止重复键被覆盖。"""
    malformed = None
    try:
        visible = strip_conception_blocks(source, preserve_lines=True, strict=True)
    except InvalidConception as exc:
        # 稿件盘点仍可展示问题前的场景，回放与发布按 issue 停止。
        malformed = ArcIssue(line=exc.line, code="invalid")
        visible = strip_conception_blocks("\n".join(source.split("\n")[:exc.line - 1]), preserve_lines=True)
    try:
        scenes = parse_arc(visible, chr_map=chr_map, track_lines=track_lines)
        parsed = Counter(_parsed_keys(scenes))
    except (ValueError, RecursionError):
        return ArcInspection([], ArcIssue(line=1, code="invalid"), "无法解析场景或选项嵌套过深")

    if malformed:
        return ArcInspection(scenes, malformed, "构思标签没有正确配对")

    objects = Counter((item.kind, item.ref_id) for item in iter_arc_objects(scenes) if item.ref_id)
    seen = set()
    for line, raw in enumerate(visible.split("\n"), 1):
        token = raw.strip()
        if token.startswith("@ref"):
            match = REFERENCE_PATTERN.fullmatch(token)
            if not match or match[2] in seen or objects[match.groups()] != 1:
                return ArcInspection(scenes, ArcIssue(line=line, code="invalid"), "稿内标识格式、位置或唯一性无效")
            seen.add(match[2])
            continue
        if token.startswith("@"):
            code = _directive(token)
            if not code and allowed_metadata is not None:
                match = SCENE_METADATA_PATTERN.fullmatch(token)
                if match and match[1] not in allowed_metadata:
                    code = "unknown"
            if code:
                return ArcInspection(scenes, ArcIssue(line=line, code=code), "含不支持的指令或场景元数据")

    if len(seen) != sum(objects.values()):
        return ArcInspection(scenes, ArcIssue(line=1, code="invalid"), "稿内标识必须独占一行")
    if issue := _branch_issue(visible, scenes):
        return ArcInspection(scenes, issue, "标签无法完整保留，请检查扩展、选项文本、分支层级和配对")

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
