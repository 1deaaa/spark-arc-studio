"""稿内引用仅在同一份稿件内唯一。显式启用时只插入标识行，不改正文和名称跳转。"""
import re
from collections import Counter
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel

from core.text_revision import RevisionConflict, commit_text, read_text_source
from story.arc_compatibility import inspect_arc
from story.arc_parser import OPTION_TAG_PATTERN, iter_arc_objects
from story.arc_references import summarize_links
from story.presentation_audit import AssetCheck, audit_cues
from story.work_inventory import read_inventory_source


class ObjectPosition(BaseModel):
    asset: AssetCheck | None = None
    kind: Literal["scene", "option", "action", "show"]
    line: int
    name: str
    ref_id: str | None


class ObjectPage(BaseModel):
    asset_issues: int
    first_asset_issue: int | None
    unit_id: str | None
    revision: str
    total: int
    pending: int
    ambiguous_jumps: int
    missing_jumps: int
    blocked_line: int | None
    items: list[ObjectPosition]
    next_offset: int | None


def _scan(snapshot):
    inspection = inspect_arc(snapshot.content, track_lines=True)
    if inspection.issue:
        return [], inspection.issue.line
    objects = list(iter_arc_objects(inspection.scenes))
    if any(item.line is None for item in objects):
        raise ValueError("无法定位稿内对象")
    objects.sort(key=lambda item: item.line)
    counts = Counter(item.line for item in objects)
    lines = snapshot.content.split("\n")
    for item in objects:
        # 行内选项可能把正文和结束标签放在同一行，不能在其后插入选项标识。
        if not item.ref_id and (counts[item.line] > 1 or (
                item.kind == "option" and not OPTION_TAG_PATTERN.fullmatch(lines[item.line - 1].strip()))):
            return objects, item.line
    return objects, None


def preview_objects(user_id: str, project: str, *, path: str | None, unit_id: str | None, offset: int,
                    limit: int, ref_id: str | None = None, exact: bool = True) -> ObjectPage:
    path, target, snapshot, unit = read_inventory_source(user_id, project, path, unit_id, exact=exact)
    if not target.lower().endswith(".arc"):
        raise ValueError("仅支持 ARC 剧本")
    objects, blocked = _scan(snapshot)
    links = summarize_links(path, snapshot, 0, 0)
    matches = [item for item in objects if item.ref_id == ref_id] if ref_id else objects
    checks = audit_cues(user_id, project, matches)
    issues = [i for i, item in enumerate(matches)
              if item.line in checks and checks[item.line].status not in ("id", "legacy")]
    return ObjectPage(
        asset_issues=len(issues), first_asset_issue=issues[0] if issues else None,
        unit_id=unit, revision=snapshot.revision, total=len(objects), pending=sum(not o.ref_id for o in objects),
        ambiguous_jumps=links.ambiguous_jumps, missing_jumps=links.missing_jumps, blocked_line=blocked,
        items=[ObjectPosition(kind=item.kind, name=item.name, ref_id=item.ref_id, line=item.line,
                              asset=checks.get(item.line)) for item in matches[offset:offset + limit]],
        next_offset=offset + limit if offset + limit < len(matches) else None,
    )


def _without_refs(scenes):
    """只剥离解析树的引用字段，动作名和用户元数据里可能也有同名键。"""
    def visit(group):
        group.pop("ref_id", None)
        for node in group["dia"]:
            node.pop("action_refs", None)
            node.pop("show_refs", None)
            for option in node.get("opt", []):
                visit(option)

    for scene in scenes:
        visit(scene)
    return scenes


def enable_objects(user_id: str, project: str, path: str, unit_id: str, revision: str) -> str:
    _, target, baseline, _ = read_inventory_source(user_id, project, path, unit_id, exact=False)
    if not target.lower().endswith(".arc"):
        raise ValueError("仅支持 ARC 剧本")
    snapshot, raw = read_text_source(target)
    if baseline.revision != revision or snapshot.revision != revision:
        raise RevisionConflict(snapshot)
    objects, blocked = _scan(snapshot)
    if blocked:
        raise ValueError("请先核对剧本结构与标识位置")
    pending = {o.line: o for o in objects if not o.ref_id}
    if not pending:
        return revision
    rows = []
    expected = {}
    for number, match in enumerate(re.finditer(r"([^\r\n]*)(\r\n?|\n|$)", raw), 1):
        rows.append(match[0])
        item = pending.get(number)
        if not item:
            continue
        text, ending = match.groups()
        indent = text[:len(text) - len(text.lstrip())] + ("  " if item.kind == "option" else "")
        ref = uuid4().hex
        expected[ref] = (item.kind, item.name)
        rows.append(("" if ending else "\n") + f"{indent}@ref {item.kind} {ref}" + ending)
    candidate = "".join(rows)
    if len(candidate.encode()) > 2_097_152:
        raise ValueError("添加标识后超出可编辑容量")
    parsed = inspect_arc(candidate.replace("\r\n", "\n").replace("\r", "\n"))
    expected.update({o.ref_id: (o.kind, o.name) for o in objects if o.ref_id})
    if parsed.issue or {o.ref_id: (o.kind, o.name) for o in iter_arc_objects(parsed.scenes)} != expected:
        raise ValueError("无法无损写入稿内标识")
    if _without_refs(parsed.scenes) != _without_refs(inspect_arc(snapshot.content).scenes):
        raise ValueError("添加标识会改变剧本内容")
    return commit_text(target, candidate, expected=revision).revision
