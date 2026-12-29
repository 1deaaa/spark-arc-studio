"""按作品清单检索可见正文。分页限制单次扫描量，不依赖索引和模型。"""
import posixpath
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from story.text_metrics import ArcPassage, iter_arc_passages
from story.passage import line_column, text_digest
from story.work_inventory import Manuscript, inventory_window, read_inventory_source


class SearchInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=128, description="在可见正文中查找的字面短语")
    before: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}:[0-9a-f]{64}:[0-9]{1,9}$",
                               description="仅限 novel，截止稿件的 unit_id:revision:正文码点位置，不含该位置")
    scope: Literal["all", "novel", "arc"] = Field(default="all", description="仅查小说 novel、剧本 arc 或全部 all")
    cursor: str = Field(default="0:0", pattern=r"^[0-9]{1,9}:[0-9]{1,9}$", description="上页返回的 next_cursor")
    windows: int = Field(default=1, ge=1, le=3, description="遇到空页时连续检查的窗口数上限，每窗最多 50 份")
    limit: int = Field(default=20, ge=1, le=50, description="最多返回的命中数量")


class ArcLocation(BaseModel):
    kind: Literal["intro", "option", "dialogue"]
    scene_index: int
    scene: str
    choices: list[str]
    ordinal: int | None
    speaker: str | None
    start: int
    length: int


class SearchHit(Manuscript):
    arc: ArcLocation | None = None
    body_digest: str | None = None
    offset: int
    display_path: str
    revision: str
    line: int
    column: int
    before: str
    matched: str
    after: str


def build_hit(item: Manuscript, revision: str, body: str, left: int, end: int, digest: str | None) -> SearchHit:
    from story.file_naming import build_display_story_path

    line, column = line_column(body, left)
    return SearchHit(
        **item.model_dump(), revision=revision, offset=left, body_digest=digest,
        display_path=build_display_story_path(*posixpath.split(item.path)),
        line=line, column=column,
        before=body[max(0, left - 48):left], matched=body[left:end], after=body[end:end + 48],
    )


class SearchPage(BaseModel):
    items: list[SearchHit] = Field(default_factory=list)
    scanned: int = 0
    skipped: list[str] = Field(default_factory=list)
    next_cursor: str | None = None


def _visible_text(content: str, kind: str) -> tuple[str, list[ArcPassage]]:
    if kind == "novel":
        from story.novel_parser import parse_novel_document

        return parse_novel_document(content)["body"], []
    from story.arc_parser import parse_arc
    from story.conception import strip_conception_blocks
    passages = list(iter_arc_passages(parse_arc(strip_conception_blocks(content))))
    return "\n".join(part.text for part in passages), passages


def _arc_context(hit: SearchHit, passage: ArcPassage, start: int) -> None:
    # ARC 可见正文相邻的两句可能来自互斥选项。保留全稿坐标，摘录只展示命中段。
    left = hit.offset - start
    end = left + len(hit.matched)
    if passage.text[left:end] != hit.matched:
        raise ValueError("剧本检索位置与可见正文不一致")
    hit.before = passage.text[max(0, left - 48):left]
    hit.after = passage.text[end:end + 48]
    hit.arc = ArcLocation(kind=passage.kind, scene_index=passage.scene_index, scene=passage.scene,
                          choices=list(passage.choices), ordinal=passage.ordinal, speaker=passage.speaker,
                          start=start, length=len(passage.text))


def search_manuscripts(user_id: str, project: str, *, query: str, scope: str, cursor: str, limit: int,
                       before: str | None = None, windows: int = 1) -> SearchPage:
    from agents.text_search import compile_search_pattern, escape_search_literal, search_first_match
    from core.text_revision import read_manuscript_snapshot
    from story.file_naming import resolve_manuscript

    if not query.strip() or "\n" in query or "\r" in query:
        raise ValueError("请输入单行检索词")
    pattern = compile_search_pattern(escape_search_literal(query))
    offset, start = map(int, cursor.split(":"))
    if before is not None and (scope != "novel" or not before):
        raise ValueError("阅读截止位置只适用于小说")
    through, version, position = before.split(":") if before else (None, None, None)
    # 只盘点一次清单，遇到有结果的窗口仍按原来的边界分页。
    window_size = 50
    batch, end = inventory_window(user_id, project, offset=offset, limit=window_size * windows, through=through)
    boundary = None
    if end:
        if end.format != "novel":
            raise ValueError("截止稿不是小说")
        _, _, snapshot, _ = read_inventory_source(user_id, project, end.path, end.unit_id)
        visible, _ = _visible_text(snapshot.content, end.format)
        if snapshot.revision != version or not 0 <= int(position) <= len(visible):
            raise ValueError("阅读截止位置与保存版本不一致")
        # 命中仍需用完整正文摘要回到原稿，检索与上下文只接收读过的前缀。
        boundary = snapshot, visible[:int(position)], text_digest(visible)
    page = SearchPage()
    for index, item in enumerate(batch.items, offset):
        if page.items and (index - offset) % window_size == 0:
            page.next_cursor = f"{index}:0"
            return page
        if scope != "all" and scope != item.format:
            continue
        try:
            passages = []
            if boundary and item.unit_id == through:
                snapshot, body, digest = boundary
            else:
                path = resolve_manuscript(user_id, project, item.path, exact=True)
                snapshot, _ = read_manuscript_snapshot(user_id, project, path, unit_id=item.unit_id)
                body, passages = _visible_text(snapshot.content, item.format)
                digest = text_digest(body) if item.format == "novel" else None
            pos = start if index == offset else 0
            page.scanned += 1
            part = part_start = 0
            while match := search_first_match(pattern, body, pos=pos):
                if len(page.items) >= limit:
                    page.next_cursor = f"{index}:{match.start()}"
                    return page
                left, pos = match.span()
                hit = build_hit(item, snapshot.revision, body, left, pos, digest)
                if passages:
                    while left >= part_start + len(passages[part].text):
                        part_start += len(passages[part].text) + 1
                        part += 1
                    _arc_context(hit, passages[part], part_start)
                page.items.append(hit)
        except (ValueError, LookupError, OSError, RecursionError):
            page.skipped.append(item.path)
    if batch.next_offset is not None:
        page.next_cursor = f"{batch.next_offset}:0"
    return page
