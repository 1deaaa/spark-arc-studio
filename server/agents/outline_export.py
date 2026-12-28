"""按大纲顺序预览和生成可继续写作的稿件，已有文件必须逐一核对版本。"""
import os
import re
from dataclasses import dataclass

from agents.structure_artifacts import read_outline
from core.text_revision import RevisionConflict, commit_text, read_text_snapshot
from core.utils import get_project_stories_path, safe_join
from story.arc_parser import serialize_to_arc
from story.file_naming import STORY_META_MARKER, list_story_files, sanitize_story_display_name, story_extension
from story.outline_parser import parse_outline_markup
from story.passage import text_digest
from story.rename_recovery import pending_rename, RecoveryConflict
from story.work_inventory import OutlineFile, OutlinePlan


@dataclass
class Target:
    info: dict
    path: str
    content: str
    comparison: dict


def _line(text: str) -> str:
    return " ".join(str(text or "").splitlines()).strip()


def _draft(chapter: dict, title: str, kind: str) -> str:
    children = chapter.get("children") or []
    description = chapter.get("description") or ""
    if kind == "novel":
        lines = [f"# {title}", description]
        for i, child in enumerate(children, 1):
            lines.extend(["## " + (_line(child.get("title")) or str(i)), child.get("description") or ""])
        return "\n\n".join(part.strip() for part in lines if part.strip()) + "\n"
    # 引言只写单行，避免大纲里的多行描述被解析成额外游戏指令。
    scenes = [{"scene": _line(row.get("title")) or f"场景 {i}", "intro": _line(row.get("description")),
               "dia": [{"chr": "旁白", "txt": "场景内容待填写"}]}
              for i, row in enumerate(children or [chapter], 1)]
    header = _line(description).replace("-->", "—") if children else ""
    return (f"<!-- {header} -->\n" if header else "") + serialize_to_arc(scenes)


def _comparison(content: str, previous: str | None) -> dict:
    """长稿从首个变化附近预览，避免两列只展示相同的开头。"""
    start = 0
    result = {"length": len(content)}
    if previous is not None:
        same = previous == content
        if not same:
            first = next((i for i, (a, b) in enumerate(zip(previous, content)) if a != b),
                         min(len(previous), len(content)))
            start = max(0, first - 60)
        result.update(previous=previous[start:start + 360], previousLength=len(previous), unchanged=same)
    return {**result, "sample": content[start:start + 360], "start": start}


def _targets(root: str, chapters: list, kind: str, *, offset=0, limit=None, preview=False) -> list[Target]:
    files = list_story_files(root, file_format=kind, strict=True) if os.path.isdir(root) else []
    existing = {}
    for relative, path, info in files:
        if "/" not in relative and info:
            existing.setdefault(info["display_name"].casefold(), []).append(path)
    names = set()
    targets = []
    for index, chapter in enumerate(chapters, 1):
        title = _line(chapter.get("title")) or f"第{index}章"
        stem = sanitize_story_display_name(title).replace(STORY_META_MARKER, "_")
        stem = re.sub(r'[<>?"*\x00-\x1f]', "_", stem).strip(" .")[:60] or str(index)
        if re.fullmatch(r"(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?", stem):
            stem = "_" + stem
        name = stem
        number = 2
        while name.casefold() in names:
            name = f"{stem} ({number})"
            number += 1
        names.add(name.casefold())
        if index <= offset:
            continue
        if limit is not None and len(targets) >= limit:
            break
        filename = name + story_extension(kind)
        matches = existing.get(name.casefold(), [])
        if len(matches) > 1:
            raise ValueError("同名正文无法唯一定位")
        path = matches[0] if matches else safe_join(root, filename)
        if os.path.realpath(path) != os.path.abspath(path) or os.path.islink(path):
            raise ValueError("不能写入链接")
        if os.path.isfile(path) and os.path.getsize(path) > 2_097_152:
            raise ValueError("已有稿件超出预览限制")
        snapshot = read_text_snapshot(path) if os.path.isfile(path) else None
        revision = snapshot.revision if snapshot else ""
        content = _draft(chapter, title, kind)
        info = {"chapter": chapter.get("chapter", index), "title": title, "filename": filename,
                "sceneCount": len(chapter.get("children") or []), "revision": revision}
        comparison = _comparison(content, snapshot.content if snapshot else None) if preview else {}
        targets.append(Target(info, path, content, comparison))
    return targets


def _source(user_id: str, project: str, kind: str):
    if kind not in ("arc", "novel"):
        raise ValueError("不支持的稿件格式")
    source = read_outline(user_id, project)
    root = get_project_stories_path(user_id, project)
    try:
        if os.path.isdir(root) and pending_rename(root):
            raise RecoveryConflict()
    except RecoveryConflict as exc:
        raise LookupError("请先处理待恢复的正文重命名") from exc
    chapters = [c for c in parse_outline_markup(source).get("nodes", []) if c.get("type") == "chapter"]
    return root, text_digest(source), chapters


def plan_outline(user_id: str, project: str, format: str, offset: int, limit: int) -> OutlinePlan:
    """外部助手只读清单，不接收写入选项，不返回正文和内部路径。"""
    root, base, chapters = _source(user_id, project, format)
    rows = _targets(root, chapters, format, offset=offset, limit=limit)
    items = [OutlineFile(chapter_index=i, filename=row.info["filename"], units=row.info["sceneCount"],
                         exists=bool(row.info["revision"]), revision=row.info["revision"] or None)
             for i, row in enumerate(rows, offset)]
    end = offset + len(rows)
    return OutlinePlan(base=base, format=format, total=len(chapters), items=items,
                       next_offset=end if end < len(chapters) else None)


def export_outline(user_id: str, project: str, data: dict) -> dict:
    kind = data.get("format", "arc")
    try:
        root, base, chapters = _source(user_id, project, kind)
    except LookupError:
        return {"success": False, "error": "rename_pending"}
    if data.get("base", base) != base:
        return {"success": False, "error": "stale"}
    if not chapters:
        raise ValueError("大纲为空")
    targets = _targets(root, chapters, kind, preview=bool(data.get("check_only")) and "download" not in data)
    existing = [t.info["filename"] for t in targets if t.info["revision"]]
    if "download" in data:
        # 下载仅返回指定的新底稿，不能通过此分支写入项目或获取任意路径的正文。
        if data.get("check_only") is not True or data.get("base") != base:
            raise ValueError("请先预览底稿")
        for target in targets:
            if target.info["filename"] == data["download"]:
                return {"success": True, "base": base, "draft": target.content}
        raise ValueError("未找到该底稿")
    if data.get("check_only"):
        return {"success": True, "base": base, "existing": existing,
                "files": [{**t.info, **t.comparison} for t in targets]}
    selected = data.get("targets")
    if selected is not None:
        if not isinstance(selected, dict) or not selected or data.get("base") != base:
            raise ValueError("请选择要创建的稿件")
        targets = [t for t in targets if t.info["filename"] in selected]
        if len(selected) != len(targets) or any(selected[t.info["filename"]] != t.info["revision"] for t in targets):
            return {"success": False, "error": "stale"}
    if any(t.info["revision"] for t in targets) and not (data.get("overwrite") is True and selected):
        return {"success": False, "error": "CONFLICT", "existing": existing}
    created = []
    for target in targets:
        try:
            commit_text(target.path, target.content, expected=target.info["revision"])
        except (RevisionConflict, OSError, ValueError):
            # 不回滚其他已成功提交的稿件，防止误删写入后立刻被编辑的正文。
            return {"success": False, "error": "interrupted", "files": created}
        created.append(target.info)
    return {"success": True, "files": created}
