"""结构化编辑前定位可能被解析器丢弃的 ARC 指令。"""
import re
from typing import Literal

from pydantic import BaseModel

from story.arc_parser import SCENE_METADATA_PARSERS, SCENE_METADATA_PATTERN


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


def first_arc_issue(source: str, *, allowed_metadata: frozenset[str] | None = None) -> ArcIssue | None:
    # 构思中的指令是素材。用原有换行数占位，定位仍按作者看到的行号。
    visible = re.sub(r"<conception>[\s\S]*?</conception>",
                     lambda block: "\n" * block[0].count("\n"), source)
    for line, raw in enumerate(visible.splitlines(), 1):
        token = raw.strip()
        if token.startswith("@"):
            code = _directive(token)
            if not code and allowed_metadata is not None:
                match = SCENE_METADATA_PATTERN.fullmatch(token)
                if match and match[1] not in allowed_metadata:
                    code = "unknown"
            if code:
                return ArcIssue(line=line, code=code)
    return None
