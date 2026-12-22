"""提取和隐藏创作构思，不依赖项目目录或应用服务。"""
import re

CONCEPTION_BLOCK = re.compile(
    r"<conception(?!\s*/>)(?:\s[^>]*)?>([\s\S]*?)(?:</conception\s*>|$)",
    re.IGNORECASE,
)
_EMPTY = re.compile(r"<conception\s*/>\s*", re.IGNORECASE)
_MARKER = re.compile(r"</?conception\b", re.IGNORECASE)
_CLOSE = re.compile(r"</conception\s*>$", re.IGNORECASE)


class InvalidConception(ValueError):
    def __init__(self, line: int):
        self.line = line
        super().__init__(f"第 {line} 行的构思标签没有正确配对")


def strip_conception_blocks(raw: str, *, preserve_lines: bool = False, strict: bool = False) -> str:
    """查询时隐藏未闭合构思直到文末，发布时要求标签完整，避免吞掉后续正文。"""
    def mask(match: re.Match) -> str:
        return "\n" * match[0].count("\n") if preserve_lines else ""

    def remove(match: re.Match) -> str:
        if strict and (not _CLOSE.search(match[0]) or _MARKER.search(match[1])):
            raise InvalidConception(match.string.count("\n", 0, match.start()) + 1)
        return mask(match)

    visible = CONCEPTION_BLOCK.sub(remove, _EMPTY.sub(mask, raw))
    if strict and (marker := _MARKER.search(visible)):
        raise InvalidConception(visible.count("\n", 0, marker.start()) + 1)
    return visible
