"""只读盘点正文。文件名中的旧序号仅供定位，不能推断跨稿件关系。"""
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from story.arc_compatibility import ArcIssue, inspect_arc
from story.manuscript import ChapterOrigin
from story.novel_restore import RestoredChapter, restored_chapter
from story.passage import PassageReference


class Manuscript(BaseModel):
    unit_id: str | None = None
    path: str
    title: str
    format: Literal["novel", "arc"]
    chapter_num: int | None
    scene_num: int | None


class Inventory(BaseModel):
    project_instance: str
    workspace_mode: Literal["script", "novel"]
    novel_count: int
    arc_count: int
    items: list[Manuscript]
    next_offset: int | None


class WritingReceipt(BaseModel):
    chapter_index: int
    scene_index: int
    saved_revision: str
    chars: int
    recovery: Literal["verified", "changed", "unchecked", "missing", "ambiguous", "unmapped"]
    unit_id: str | None
    current_revision: str | None


class WritingReceipts(BaseModel):
    base: str
    status: Literal["idle", "running", "chapter_paused", "interrupted", "complete", "error"]
    total: int
    attention: int
    items: list[WritingReceipt]
    next_offset: int | None


class OutlineFile(BaseModel):
    chapter_index: int
    filename: str
    units: int
    exists: bool
    revision: str | None


class OutlinePlan(BaseModel):
    base: str
    format: Literal["novel", "arc"]
    total: int
    items: list[OutlineFile]
    next_offset: int | None


def _manuscripts(user_id: str, project: str, identities):
    from core.utils import get_project_stories_path
    from story.file_naming import list_story_files
    from story.reading_order import ReadingOrder

    root = Path(get_project_stories_path(user_id, project))
    if root.resolve() != root.absolute():
        raise PermissionError("作品目录不可用")
    order = ReadingOrder(user_id, project)
    files = list_story_files(str(root), sort_key=order.manuscript)
    for relative, absolute, meta in files:
        path = Path(absolute)
        if not meta or any(part.startswith(".") for part in relative.split("/")):
            continue
        if path.resolve() != path.absolute() or not path.is_file():
            continue
        info = path.stat()
        yield relative, meta, identities.identify(info), info
    identities.verify_current()


def inventory(user_id: str, project: str, *, offset: int, limit: int,
              unit_id: str | None = None) -> Inventory:
    page, _ = inventory_window(user_id, project, offset=offset, limit=limit, unit_id=unit_id)
    return page


def inventory_window(user_id: str, project: str, *, offset: int, limit: int,
                     unit_id: str | None = None, through: str | None = None) -> tuple[Inventory, Manuscript | None]:
    """同一次排序确定分页和截止稿。继续盘点身份以拒绝有歧义的截止位置。"""
    from core.manuscript_identity import ManuscriptIdentities
    from core.project_settings import get_workspace_mode

    identities = ManuscriptIdentities(user_id, project)
    entries = []
    end = None
    counts = {"novel": 0, "arc": 0}
    for relative, meta, identity, _ in _manuscripts(user_id, project, identities):
        if end:
            if identity == through:
                raise ValueError("截止稿件身份不唯一")
            continue
        if unit_id and unit_id != identity:
            continue
        index = counts["novel"] + counts["arc"]
        counts[meta["format"]] += 1
        include = offset <= index < offset + limit
        if include or (through and identity == through):
            item = Manuscript(unit_id=identity, path=relative, title=meta["display_name"], format=meta["format"],
                              chapter_num=meta["chapter_num"], scene_num=meta["scene_num"])
            if include:
                entries.append(item)
            if through and identity == through:
                end = item
    if through and not end:
        raise LookupError("截止稿件已不在当前项目")
    if unit_id and sum(counts.values()) > 1:
        raise ValueError("多个稿件匹配同一身份，请核对原稿")
    page = Inventory(project_instance=identities.instance, workspace_mode=get_workspace_mode(user_id, project),
                     novel_count=counts["novel"], arc_count=counts["arc"], items=entries,
                     next_offset=offset + limit if offset + limit < sum(counts.values()) else None)
    return page, end


def manuscript_versions(user_id: str, project: str) -> dict[str, str | None]:
    """仅盘点文件实体，不批量读取原文。身份重复的稿件不能证明某条记忆仍有效。"""
    from core.manuscript_identity import ManuscriptIdentities, manuscript_file_key

    identities = ManuscriptIdentities(user_id, project)
    versions = {}
    for _, _, unit, info in _manuscripts(user_id, project, identities):
        if unit:
            versions[unit] = None if unit in versions else manuscript_file_key(identities.instance, info)
    return versions


def manuscript_paths(user_id: str, project: str, units: list[str], kind: Literal["novel", "arc"]) -> list[str]:
    """一次扫描按调用方明确选择的身份返回路径，不从同名章节补齐。"""
    selected = set(units)
    if len(selected) != len(units):
        raise ValueError("不能重复选择稿件")
    found = selected_manuscripts(user_id, project, selected, kind)
    if None in found.values():
        raise ValueError("稿件身份有歧义")
    if len(found) != len(units):
        raise LookupError("所选稿件已变化")
    return [found[unit][0] for unit in units]


def selected_manuscripts(user_id: str, project: str, selected: set[str],
                         kind: Literal["novel", "arc"]) -> dict[str, tuple[str, int] | None]:
    """一次盘点返回路径与字节数。身份重复保留空值，供逐项核对时与缺失区分。"""
    from core.manuscript_identity import ManuscriptIdentities

    found = {}
    for path, meta, identity, info in _manuscripts(user_id, project, ManuscriptIdentities(user_id, project)):
        if identity in selected and meta["format"] == kind:
            found[identity] = None if identity in found else (path, info.st_size)
    return found


class SceneSummary(BaseModel):
    passage: PassageReference | None = None
    ref_id: str | None = None
    scene: str
    lines: int
    options: int
    targets: list[str]
    actions: list[str]
    backgrounds: list[str]


class ManuscriptSummary(BaseModel):
    restored_from: RestoredChapter | None = None
    origin: ChapterOrigin | None = None
    edit_issue: ArcIssue | None = None
    unit_id: str | None
    path: str
    format: Literal["novel", "arc"]
    revision: str
    body_chars: int
    scenes: list[SceneSummary]
    catalog_backgrounds: list[str]
    scene_count: int
    next_offset: int | None


def summarize_scene(scene: dict) -> SceneSummary:
    nodes = list(scene["dia"])
    lines = options = 0
    actions, targets, backgrounds = set(), set(), set()
    while nodes:
        node = nodes.pop()
        lines += 1
        if node.get("next"):
            targets.add(node["next"])
        actions.update(node.get("act", {}))
        background = node.get("show", {}).get("bg")
        if background:
            backgrounds.update(background if isinstance(background, list) else [background])
        for option in node.get("opt", []):
            options += 1
            nodes.extend(option["dia"])
    return SceneSummary(scene=scene["scene"], ref_id=scene.get("ref_id"), passage=scene.get("passage"),
                        lines=lines, options=options, actions=sorted(actions),
                        targets=sorted(targets), backgrounds=sorted(backgrounds))


def read_inventory_source(user_id: str, project: str, path: str | None, unit_id: str | None, *, exact=True):
    from core.text_revision import read_manuscript_snapshot
    from story.file_naming import resolve_manuscript

    if path is None:
        if not unit_id:
            raise ValueError("请提供稿件路径或身份")
        found = inventory(user_id, project, offset=0, limit=1, unit_id=unit_id)
        if not found.items:
            raise LookupError("该稿件已不在当前项目中")
        path = found.items[0].path
    target = resolve_manuscript(user_id, project, path, exact=exact)
    snapshot, current = read_manuscript_snapshot(user_id, project, target, unit_id=unit_id)
    return path, target, snapshot, current


def inspect_manuscript(user_id: str, project: str, *, path: str | None, offset: int, limit: int,
                       unit_id: str | None = None) -> ManuscriptSummary:
    from story.file_naming import parse_story_filename
    from story.manuscript import chapter_origin
    from story.presentation_manifest import get_project_background_catalog
    from story.text_metrics import count_story_body_chars

    path, target, snapshot, current = read_inventory_source(user_id, project, path, unit_id)
    kind = parse_story_filename(Path(target).name)["format"]
    inspection = inspect_arc(snapshot.content) if kind == "arc" else None
    scenes = inspection.scenes if inspection else []
    summaries = [summarize_scene(scene) for scene in scenes[offset:offset + limit]]
    referenced = {bg for scene in summaries for bg in scene.backgrounds}
    available = get_project_background_catalog(user_id, project) if referenced else []
    return ManuscriptSummary(
        restored_from=restored_chapter(user_id, project, current) if current else None,
        origin=chapter_origin(user_id, project, current, snapshot.content) if kind == "novel" and current else None,
        path=path, format=kind, revision=snapshot.revision, unit_id=current,
        edit_issue=inspection.issue if inspection else None,
        body_chars=count_story_body_chars(snapshot.content, kind, arc_scenes=scenes), scenes=summaries,
        scene_count=len(scenes), next_offset=offset + limit if offset + limit < len(scenes) else None,
        catalog_backgrounds=sorted({entry["id"] for entry in available} & referenced),
    )


class SourceProblem(BaseModel):
    path: str
    line: int
    scene: str
    reason: str


class PublicationCheck(BaseModel):
    files_checked: int
    scenes_checked: int
    ignored_visuals: dict[str, list[int]]
    problem: SourceProblem | None
