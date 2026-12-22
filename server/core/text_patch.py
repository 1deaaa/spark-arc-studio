"""精确替换以原文坐标定位，避免前一个替换结果被下一项再次匹配。"""


def exact_patch(text: str, edits: list[tuple[str, str]], *, unique: bool = True) -> str:
    spans = []
    for search, replacement in edits:
        start = text.find(search)
        if not search or start < 0 or (unique and text.find(search, start + 1) >= 0):
            raise ValueError("原文片段缺失或不唯一")
        spans.append((start, start + len(search), replacement))
    result = []
    cursor = 0
    for start, end, replacement in sorted(spans):
        if cursor > start:
            raise ValueError("修改范围重叠")
        result.extend((text[cursor:start], replacement))
        cursor = end
    result.append(text[cursor:])
    return "".join(result)
