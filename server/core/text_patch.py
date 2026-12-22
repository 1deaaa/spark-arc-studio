"""精确替换以原文坐标定位，避免前一个替换结果被下一项再次匹配。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class PatchPlan:
    content: str
    starts: list[int]
    result_starts: list[int]


def plan_patch(
    text: str, edits: list[tuple[str, str]], *, unique: bool = True,
    offsets: list[int | None] | None = None,
) -> PatchPlan:
    """坐标按输入顺序返回。显式位置仍须核对原文，禁止错位后回退到全局搜索。"""
    spans = []
    starts = []
    if offsets is None:
        offsets = [None] * len(edits)
    for index, ((search, replacement), offset) in enumerate(zip(edits, offsets, strict=True)):
        start = text.find(search) if offset is None else offset
        if not search or start < 0 or not text.startswith(search, start):
            raise ValueError("原文片段缺失或位置不匹配")
        if offset is None and unique and text.find(search, start + 1) >= 0:
            raise ValueError("原文片段缺失或不唯一")
        starts.append(start)
        spans.append((start, start + len(search), index, replacement))
    result = []
    result_starts = [0] * len(edits)
    cursor = shift = 0
    for start, end, index, replacement in sorted(spans):
        if cursor > start:
            raise ValueError("修改范围重叠")
        result_starts[index] = start + shift
        result.extend((text[cursor:start], replacement))
        shift += len(replacement) - (end - start)
        cursor = end
    result.append(text[cursor:])
    return PatchPlan("".join(result), starts, result_starts)


def exact_patch(text: str, edits: list[tuple[str, str]], *, unique: bool = True) -> str:
    return plan_patch(text, edits, unique=unique).content
