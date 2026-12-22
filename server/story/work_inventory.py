"""只读盘点正文。文件名中的旧序号仅供定位，不能推断跨稿件关系。"""
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from story.arc_compatibility import ArcIssue, first_arc_issue


class Manuscript(BaseModel):
    path: str
    title: str
    format: Literal["novel", "arc"]
    chapter_num: int | None
    scene_num: int | None


class Inventory(BaseModel):
    workspace_mode: Literal["script", "novel"]
    novel_count: int
    arc_count: int
    items: list[Manuscript]
    next_offset: int | None


def inventory(user_id: str, project: str, *, offset: int, limit: int) -> Inventory:
    from core.project_settings import get_workspace_mode
    from core.utils import get_project_stories_path
    from story.file_naming import list_story_files

    root = Path(get_project_stories_path(user_id, project))
    if root.resolve() != root.absolute():
        raise PermissionError("作品目录不可用")
    entries = []
    counts = {"novel": 0, "arc": 0}
    for relative, absolute, meta in list_story_files(str(root)):
        path = Path(absolute)
        if not meta or any(part.startswith(".") for part in relative.split("/")):
            continue
        if path.resolve() != path.absolute() or not path.is_file():
            continue
        index = counts["novel"] + counts["arc"]
        counts[meta["format"]] += 1
        if offset <= index < offset + limit:
            entries.append(Manuscript(path=relative, title=meta["display_name"], format=meta["format"],
                                      chapter_num=meta["chapter_num"], scene_num=meta["scene_num"]))
    return Inventory(workspace_mode=get_workspace_mode(user_id, project),
                     novel_count=counts["novel"], arc_count=counts["arc"], items=entries,
                     next_offset=offset + limit if offset + limit < sum(counts.values()) else None)


class SceneSummary(BaseModel):
    scene: str
    lines: int
    options: int
    targets: list[str]
    actions: list[str]
    backgrounds: list[str]


class ManuscriptSummary(BaseModel):
    edit_issue: ArcIssue | None = None
    path: str
    format: Literal["novel", "arc"]
    revision: str
    body_chars: int
    scenes: list[SceneSummary]
    catalog_backgrounds: list[str]
    scene_count: int
    next_offset: int | None


def _scene_summary(scene: dict) -> SceneSummary:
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
    return SceneSummary(scene=scene["scene"], lines=lines, options=options, actions=sorted(actions),
                        targets=sorted(targets), backgrounds=sorted(backgrounds))


def inspect_manuscript(user_id: str, project: str, *, path: str, offset: int, limit: int) -> ManuscriptSummary:
    from core.text_revision import read_text_snapshot
    from story.arc_parser import parse_arc
    from story.file_naming import parse_story_filename, resolve_manuscript
    from story.novel_parser import strip_conception_blocks
    from story.presentation_manifest import get_project_background_catalog
    from story.text_metrics import count_story_body_chars

    target = resolve_manuscript(user_id, project, path, exact=True)
    snapshot = read_text_snapshot(target)
    kind = parse_story_filename(Path(target).name)["format"]
    try:
        scenes = parse_arc(strip_conception_blocks(snapshot.content)) if kind == "arc" else []
    except RecursionError as exc:
        raise ValueError("正文嵌套过深") from exc
    summaries = [_scene_summary(scene) for scene in scenes[offset:offset + limit]]
    referenced = {bg for scene in summaries for bg in scene.backgrounds}
    available = get_project_background_catalog(user_id, project) if referenced else []
    return ManuscriptSummary(
        path=path, format=kind, revision=snapshot.revision,
        edit_issue=first_arc_issue(strip_conception_blocks(snapshot.content, preserve_lines=True)) if kind == "arc" else None,
        body_chars=count_story_body_chars(snapshot.content, kind, arc_scenes=scenes), scenes=summaries,
        scene_count=len(scenes), next_offset=offset + limit if offset + limit < len(scenes) else None,
        catalog_backgrounds=sorted({entry["id"] for entry in available} & referenced),
    )
