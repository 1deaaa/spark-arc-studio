"""结构产物与大纲历史的统一持久化门面。"""

from __future__ import annotations

from collections import Counter
from datetime import datetime
import secrets
import json
import os
from typing import Any

from core.utils import get_project_path, get_project_outline_path
from core.text_revision import RevisionConflict, TextSnapshot, commit_text, read_text_snapshot
from core.json_state import atomic_text_writer, save_json_file_atomic
from core.manuscript_lock import manuscript_lock
from story.passage import text_digest


STRUCTURE_ARTIFACT_FILENAMES = {
    "synopsis": "梗概.txt",
    "beat_sheet": "节拍表.txt",
    "outline": "大纲.txt",
}


def get_outline_history_dir(user_id: str, project_name: str) -> str:
    """返回项目大纲历史目录，不产生文件系统副作用。"""
    return os.path.join(get_project_path(user_id, project_name), "history")


def _history_path(user_id: str, project: str) -> str:
    return os.path.join(get_outline_history_dir(user_id, project), "outline_history.json")


def _read_history(path: str) -> list[dict[str, Any]]:
    if not os.path.exists(path):
        return []
    # 损坏时拒绝写入，不把异常文件视为空历史。
    with open(path, encoding="utf-8") as file:
        entries = json.load(file)
    if not isinstance(entries, list) or not all(isinstance(row, dict) for row in entries):
        raise ValueError("大纲历史格式错误")
    counts = Counter(row.get("id") for row in entries)
    used = set(counts)
    for i, row in enumerate(entries):
        key = row.get("id")
        if type(key) is int and 0 < key < 2**53 and counts[key] == 1:
            continue
        # 旧版本存满后会反复产生 21。所有撞号项分配独立编号，拒绝旧页面的歧义请求。
        # 纯读取不改历史文件，首次写操作连同编号原子保存。
        raw = json.dumps([i, row], ensure_ascii=False, sort_keys=True)
        new_key = int(text_digest(raw)[:12], 16) + 2**49
        while new_key in used:
            new_key += 1
        row["id"] = new_key
        used.add(new_key)
    return entries


def outline_history(user_id: str, project: str) -> list[dict[str, Any]]:
    entries = _read_history(_history_path(user_id, project))
    for row in entries:
        row["markup"] = _entry_markup(row)
    return entries


def _entry_markup(row: dict[str, Any]) -> str:
    from story.outline_parser import serialize_outline_to_markup

    markup = row.get("markup")
    if not markup and isinstance(row.get("outline"), dict) and row["outline"].get("nodes"):
        return serialize_outline_to_markup(row["outline"])
    return markup if isinstance(markup, str) else ""


def delete_outline_entry(user_id: str, project: str, entry_id: int) -> bool:
    path = _history_path(user_id, project)
    with manuscript_lock(path, "notes"):
        entries = _read_history(path)
        for i, row in enumerate(entries):
            if row["id"] == entry_id:
                entries.pop(i)
                save_json_file_atomic(path, entries)
                return True
    return False


def _archive(path: str, entries: list[dict[str, Any]], markup: str, *, keep: int | None = None) -> None:
    from story.outline_parser import parse_outline_markup

    parsed = parse_outline_markup(markup)
    key = secrets.randbits(52) + 2**52
    while any(row["id"] == key for row in entries):
        key = secrets.randbits(52) + 2**52
    entry = {
        "id": key, "timestamp": datetime.now().isoformat(),
        "title": parsed.get("title", "未命名大纲"),
        "nodeCount": len(parsed.get("nodes", [])), "markup": markup,
    }
    if len(entries) >= 20 and entries[-1]["id"] == keep:
        entries.pop(-2)
    save_json_file_atomic(path, [entry, *entries[:19]])


def save_outline_to_history(user_id: str, project_name: str, markup_text: str) -> None:
    """保存大纲 Markup 文本到历史记录。"""
    path = _history_path(user_id, project_name)
    with manuscript_lock(path, "notes"):
        _archive(path, _read_history(path), markup_text)


class OutlineConflict(Exception):
    """大纲在对照期间发生变化。"""


def read_outline(user_id: str, project: str) -> str:
    path = get_project_outline_path(user_id, project)
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as file:
        return file.read()


def restore_outline_entry(user_id: str, project: str, entry_id: int, base: str | None) -> str | None:
    path = _history_path(user_id, project)
    with manuscript_lock(path, "notes"):
        entries = _read_history(path)
        target = next((row for row in entries if row["id"] == entry_id), None)
        if target is None:
            return None
        markup = _entry_markup(target)
        if not markup.strip():
            raise ValueError("历史记录缺少大纲正文")
        current = read_outline(user_id, project)
        if base is not None and base != text_digest(current):
            raise OutlineConflict()
        if current != markup:
            if current.strip() and not any(row.get("markup") == current for row in entries):
                _archive(path, entries, current, keep=entry_id)
            save_structure_artifact(user_id, project, "outline", markup)
        return markup


def save_structure_artifact(
    user_id: str,
    project_name: str,
    artifact_name: str,
    markup_text: str,
) -> None:
    """写入结构产物，并同步记录结构版本关系。"""
    try:
        filename = STRUCTURE_ARTIFACT_FILENAMES[artifact_name]
    except KeyError as exc:
        raise ValueError(f"未知结构产物：{artifact_name}") from exc

    filepath = os.path.join(get_project_path(user_id, project_name), filename)
    artifact_existed_before = os.path.isfile(filepath) and os.path.getsize(filepath) > 0
    with atomic_text_writer(filepath) as file:
        file.write(markup_text)

    from agents.structure_state import record_structure_save

    record_structure_save(
        user_id,
        project_name,
        artifact_name,
        artifact_existed_before=artifact_existed_before,
    )


def outline_write_lock(user_id: str, project: str):
    """与编辑器保存和恢复历史共用同一把项目锁。"""
    return manuscript_lock(_history_path(user_id, project), "notes")


def commit_outline_description(user_id: str, project: str, content: str, base: str) -> TextSnapshot:
    """已核对结构的行内修改，沿用编辑器内容版本，不重建节拍和梗概的来源关系。"""
    from agents.structure_state import record_structure_save

    with outline_write_lock(user_id, project):
        path = get_project_outline_path(user_id, project)
        if os.path.islink(path) or not os.path.isfile(path):
            raise RevisionConflict(None)
        current = read_text_snapshot(path)
        if text_digest(current.content) != base:
            raise RevisionConflict(current)
        saved = commit_text(path, content, expected=current.revision)
        record_structure_save(user_id, project, "outline", artifact_existed_before=True, preserve_origin=True)
        return TextSnapshot(saved.content, text_digest(saved.content))


def save_project_outline(user_id: str, project_name: str, markup_text: str, *,
                         base: str | None = None, archive: bool = False) -> None:
    """在同一把锁内核对版本和写入。相同内容可在响应丢失后重试。"""
    path = _history_path(user_id, project_name)
    with outline_write_lock(user_id, project_name):
        current = read_outline(user_id, project_name)
        same = text_digest(current) == text_digest(markup_text)
        if base is not None and not same and text_digest(current) != base:
            raise OutlineConflict()
        if not same or base is None:
            save_structure_artifact(user_id, project_name, "outline", markup_text)
        if archive:
            _archive(path, _read_history(path), markup_text)


def save_project_synopsis(user_id: str, project_name: str, markup_text: str) -> None:
    """保存项目梗概。"""
    save_structure_artifact(user_id, project_name, "synopsis", markup_text)


def save_project_beat_sheet(user_id: str, project_name: str, markup_text: str) -> None:
    """保存项目节拍表。"""
    save_structure_artifact(user_id, project_name, "beat_sheet", markup_text)
