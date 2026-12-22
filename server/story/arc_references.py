"""分页列出同一项目内保存的 ARC 场景标题与跳转声明，不推定跨文件绑定。"""
import posixpath
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ReferenceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scene: str = Field(min_length=1, max_length=512, description="精确场景名")
    cursor: str = Field(default="0:0", pattern=r"^[0-9]{1,9}:[0-9]{1,9}$", description="上页 next_cursor")
    limit: int = Field(default=50, ge=1, le=100, description="每页引用数")


class Reference(BaseModel):
    path: str
    display_path: str
    revision: str
    line: int
    kind: Literal["title", "jump"]
    source_scene: str | None
    local_titles: int


class ReferencePage(BaseModel):
    items: list[Reference] = Field(default_factory=list)
    scanned: int = 0
    skipped: list[str] = Field(default_factory=list)
    next_cursor: str | None = None


def _declarations(source: str, scene: str):
    from story.arc_parser import iter_arc_declarations
    from story.conception import strip_conception_blocks

    visible = strip_conception_blocks(source, preserve_lines=True)
    matches = [(number, kind, current if len(current) <= 512 else None)
               for number, kind, current, name in iter_arc_declarations(visible)
               if kind in {"title", "jump"} and name == scene]
    return sum(kind == "title" for _, kind, _ in matches), matches


def scene_references(user_id: str, project: str, *, scene: str, cursor: str, limit: int) -> ReferencePage:
    from core.text_revision import read_text_snapshot
    from story.file_naming import build_display_story_path, resolve_manuscript
    from story.work_inventory import inventory

    if not scene.strip() or scene != scene.strip() or len(scene.splitlines()) != 1:
        raise ValueError("需要单行场景名")
    offset, start = map(int, cursor.split(":"))
    batch = inventory(user_id, project, offset=offset, limit=50)
    page = ReferencePage()
    for index, item in enumerate(batch.items, offset):
        if item.format != "arc":
            continue
        try:
            path = resolve_manuscript(user_id, project, item.path, exact=True)
            snapshot = read_text_snapshot(path)
        except (LookupError, OSError, ValueError):
            page.skipped.append(item.path)
            continue
        page.scanned += 1
        titles, matches = _declarations(snapshot.content, scene)
        display = build_display_story_path(*posixpath.split(item.path))
        for line, kind, origin in matches:
            if index == offset and line < start:
                continue
            if len(page.items) == limit:
                page.next_cursor = f"{index}:{line}"
                return page
            page.items.append(Reference(path=item.path, display_path=display, revision=snapshot.revision,
                                        line=line, kind=kind, source_scene=origin, local_titles=titles))
    if batch.next_offset is not None:
        page.next_cursor = f"{batch.next_offset}:0"
    return page
