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


def _visible_links(source: str):
    from story.arc_parser import iter_arc_declarations
    from story.conception import strip_conception_blocks

    visible = strip_conception_blocks(source, preserve_lines=True)
    for declaration in iter_arc_declarations(visible):
        if declaration[1] in {"title", "jump"}:
            yield declaration


def _declarations(source: str, scene: str):
    matches = [(number, kind, current if len(current) <= 512 else None)
               for number, kind, current, name in _visible_links(source) if name == scene]
    return sum(kind == "title" for _, kind, _ in matches), matches


class LinkCandidate(BaseModel):
    line: int
    kind: Literal["title", "jump"]
    name: str
    status: Literal["unique", "ambiguous", "missing"]
    local_titles: int
    candidate_lines: list[int]


class LinkPreview(BaseModel):
    path: str
    revision: str
    basis: Literal["exact_local_title"] = "exact_local_title"
    declarations: int
    duplicate_names: int
    missing_jumps: int
    ambiguous_jumps: int
    items: list[LinkCandidate]
    next_offset: int | None


def preview_links(user_id: str, project: str, *, path: str, offset: int, limit: int) -> LinkPreview:
    """按单稿游戏包的作用域预览旧名称。候选行只在本次快照内有效。"""
    from core.text_revision import read_text_snapshot
    from story.file_naming import resolve_manuscript

    target = resolve_manuscript(user_id, project, path, exact=True)
    if not path.lower().endswith(".arc"):
        raise ValueError("场景引用预览仅适用于 ARC 剧本")
    snapshot = read_text_snapshot(target)
    return summarize_links(path, snapshot, offset, limit)


def summarize_links(path, snapshot, offset: int, limit: int) -> LinkPreview:
    titles: dict[str, list[int]] = {}
    links = [(line, kind, name) for line, kind, _, name in _visible_links(snapshot.content)]
    for line, kind, name in links:
        if kind == "title":
            titles.setdefault(name, []).append(line)

    missing = ambiguous = 0
    items = []
    for index, (line, kind, name) in enumerate(links):
        candidates = titles.get(name, [])
        if kind == "jump":
            missing += not candidates
            ambiguous += len(candidates) > 1
        if offset <= index < offset + limit:
            status = "missing" if not candidates else "unique" if len(candidates) == 1 else "ambiguous"
            items.append(LinkCandidate(line=line, kind=kind, name=name, status=status,
                                       local_titles=len(candidates), candidate_lines=candidates[:10]))
    return LinkPreview(path=path, revision=snapshot.revision, declarations=len(links),
                       duplicate_names=sum(len(lines) > 1 for lines in titles.values()),
                       missing_jumps=missing, ambiguous_jumps=ambiguous, items=items,
                       next_offset=offset + limit if offset + limit < len(links) else None)


def scan_arc_references(user_id: str, project: str, cursor: str, limit: int, page, row_type, collect):
    """每页只遍历一批稿件。收集器按原稿行号升序返回，无法可靠检查的稿件返回 None。"""
    from core.text_revision import read_text_snapshot
    from story.file_naming import build_display_story_path, resolve_manuscript
    from story.work_inventory import inventory

    offset, start = map(int, cursor.split(":"))
    batch = inventory(user_id, project, offset=offset, limit=50)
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
        matches = collect(snapshot.content)
        if matches is None:
            page.skipped.append(item.path)
            continue
        display = build_display_story_path(*posixpath.split(item.path))
        for line, fields in matches:
            if index == offset and line < start:
                continue
            if len(page.items) == limit:
                page.next_cursor = f"{index}:{line}"
                return page
            page.items.append(row_type(path=item.path, display_path=display, revision=snapshot.revision,
                                       line=line, **fields))
    if batch.next_offset is not None:
        page.next_cursor = f"{batch.next_offset}:0"
    return page


def scene_references(user_id: str, project: str, *, scene: str, cursor: str, limit: int) -> ReferencePage:
    if not scene.strip() or scene != scene.strip() or len(scene.splitlines()) != 1:
        raise ValueError("需要单行场景名")

    def collect(content):
        titles, matches = _declarations(content, scene)
        return ((line, dict(kind=kind, source_scene=origin, local_titles=titles)) for line, kind, origin in matches)

    return scan_arc_references(user_id, project, cursor, limit, ReferencePage(), Reference, collect)
