"""将改稿对象限定为作品正文、大纲、世界观或单个普通角色的设定文本。"""
from dataclasses import dataclass
import re
from pathlib import Path

from typing import Literal

from core.utils import get_project_outline_path, get_project_worldview_path
from story.passage import text_digest

from core.character_store import read_profile_snapshot
from core.text_revision import TextSnapshot, read_text_source
from story.file_naming import resolve_manuscript
from story.change_contract import Edit


@dataclass(frozen=True)
class ReviewSource:
    storage: str
    snapshot: TextSnapshot
    raw: str
    character_name: str | None = None
    setting: Literal["worldview", "outline"] | None = None


OUTLINE_TARGET = "setting:outline"
WORLDVIEW_TARGET = "setting:worldview"
MAX_PROFILE_REVIEW_BYTES = 2 * 1024 * 1024


def followup_phrase(edit: Edit) -> dict[str, str] | None:
    """保留原提案，另给跨章核对一个只含变化部分的候选。单字和增删不用作短语。"""
    old, new = edit.search, edit.replacement
    start = 0
    while start < min(len(old), len(new)) and old[start] == new[start]:
        start += 1
    tail = 0
    while tail < min(len(old), len(new)) - start and old[-tail-1] == new[-tail-1]:
        tail += 1
    if not (start or tail):
        return None
    left, right = old[start:len(old)-tail], new[start:len(new)-tail]
    if any(not 2 <= len(word) <= 128 or word.strip() != word or not any(c.isalnum() for c in word)
           for word in (left, right)):
        return None
    return {"search": left, "replacement": right}


def setting_changes(original: str, content: str, *, offset: int = 0, line_offsets: list[int] | None = None) -> list[Edit]:
    """保留变动处所在的短语。年龄从十六岁到十七岁时，不把单字「六」送去全文核对。"""
    before, after = original.split("\n"), content.split("\n")
    if len(before) != len(after):
        raise ValueError("整行增删请直接保存")
    edits = []
    separators = "：:，,；;。！？!?\t"
    for index, (old, new) in enumerate(zip(before, after, strict=True)):
        if old != new:
            start = 0
            for i, (a, b) in enumerate(zip(old, new)):
                if a != b:
                    break
                if a in separators:
                    start = i + 1
            tail = 0
            for i, (a, b) in enumerate(zip(reversed(old[start:]), reversed(new[start:]))):
                if a != b:
                    break
                if a in separators:
                    tail = i + 1
            search = old[start:len(old) - tail]
            replacement = new[start:len(new) - tail]
            if not search.strip() or not replacement.strip():
                raise ValueError("整段增删请直接保存")
            line_start = offset if line_offsets is None else line_offsets[index]
            edits.append(Edit(offset=line_start + start, search=search, replacement=replacement))
            if len(edits) > 32:
                raise ValueError("一次最多送审 32 行")
        offset += len(old) + 1
    if not edits:
        raise ValueError("设定未改动")
    return edits


def outline_description(source: str, group: int, unit: int) -> tuple[str, list[int]]:
    """保留每行对应的原稿位置，不能用拼接后的段落坐标跨过空行、缩进或元数据。"""
    from story.outline_parser import parse_outline_markup

    positions = {}
    parse_outline_markup(source, scene_lines=positions)
    lines = []
    offsets = []
    cursor = 0
    for number, line in enumerate(source.split("\n"), 1):
        entry = positions.get(number)
        if entry and (entry.group, entry.unit) == (group, unit):
            lines.append(line.strip())
            offsets.append(cursor + len(line) - len(line.lstrip()))
        cursor += len(line) + 1
    return "\n".join(lines), offsets


def profile_id(target: str) -> str | None:
    # 冒号不属于合法稿件路径，角色标识绝不传给文件系统。
    match = re.fullmatch(r"character:(0|[1-9][0-9]{0,17})", target)
    return match[1] if match else None


def read_review_source(user: str, project: str, target: str) -> ReviewSource:
    if target in (WORLDVIEW_TARGET, OUTLINE_TARGET):
        outline = target == OUTLINE_TARGET
        path = get_project_outline_path(user, project) if outline else get_project_worldview_path(user, project)
        if Path(path).is_symlink() or not Path(path).is_file() or Path(path).stat().st_size > MAX_PROFILE_REVIEW_BYTES:
            raise ValueError("设定或大纲文件不可用或超出送审上限")
        snapshot, raw = read_text_source(path)
        if outline:
            # 与大纲编辑器、历史恢复共享内容版本；写入也须走结构服务。
            snapshot = TextSnapshot(snapshot.content, text_digest(snapshot.content))
            return ReviewSource(path, snapshot, raw, setting="outline")
        return ReviewSource(path, snapshot, raw, setting="worldview")
    cid = profile_id(target)
    if cid is not None:
        path, snapshot, name = read_profile_snapshot(user, project, cid)
        if len(snapshot.content.encode()) > MAX_PROFILE_REVIEW_BYTES:
            raise ValueError("角色设定超出送审上限")
        return ReviewSource(path, snapshot, snapshot.content, name)
    path = resolve_manuscript(user, project, target)
    snapshot, raw = read_text_source(path)
    return ReviewSource(path, snapshot, raw)
