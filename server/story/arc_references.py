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
    from story.arc_parser import NEXT_TARGET_PATTERN, SCENE_TITLE_PATTERN
    from story.novel_parser import strip_conception_blocks

    visible = strip_conception_blocks(source, preserve_lines=True)
    current = ""
    titles = 0
    matches = []
    for number, line in enumerate(visible.split("\n"), 1):
        title = SCENE_TITLE_PATTERN.match(line)
        if title:
            name = title[1].strip()
            current = name if len(name) <= 512 else None
            if current == scene:
                titles += 1
                matches.append((number, "title", current))
            continue
        jump = NEXT_TARGET_PATTERN.match(line.strip())
        if jump and jump[1] == scene:
            matches.append((number, "jump", current))
    return titles, matches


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
