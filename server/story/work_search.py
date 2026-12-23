"""按作品清单检索可见正文。分页限制单次扫描量，不依赖索引和模型。"""
import posixpath
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from story.passage import line_column, text_digest
from story.work_inventory import Manuscript, inventory


class SearchInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=128, description="在可见正文中查找的字面短语")
    scope: Literal["all", "novel", "arc"] = Field(default="all", description="仅查小说 novel、剧本 arc 或全部 all")
    cursor: str = Field(default="0:0", pattern=r"^[0-9]{1,9}:[0-9]{1,9}$", description="上页返回的 next_cursor")
    limit: int = Field(default=20, ge=1, le=50, description="最多返回的命中数量")


class SearchHit(Manuscript):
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


def _visible_text(content: str, kind: str) -> str:
    if kind == "novel":
        from story.novel_parser import parse_novel_document

        return parse_novel_document(content)["body"]
    from story.arc_parser import parse_arc
    from story.conception import strip_conception_blocks
    from story.text_metrics import iter_arc_body

    return "\n".join(iter_arc_body(parse_arc(strip_conception_blocks(content))))


def search_manuscripts(user_id: str, project: str, *, query: str, scope: str, cursor: str, limit: int) -> SearchPage:
    from agents.text_search import compile_search_pattern, escape_search_literal, search_first_match
    from core.text_revision import read_manuscript_snapshot
    from story.file_naming import resolve_manuscript

    if not query.strip() or "\n" in query or "\r" in query:
        raise ValueError("请输入单行检索词")
    pattern = compile_search_pattern(escape_search_literal(query))
    offset, start = map(int, cursor.split(":"))
    batch = inventory(user_id, project, offset=offset, limit=50)
    page = SearchPage()
    for index, item in enumerate(batch.items, offset):
        if scope != "all" and scope != item.format:
            continue
        try:
            path = resolve_manuscript(user_id, project, item.path, exact=True)
            snapshot, _ = read_manuscript_snapshot(user_id, project, path, unit_id=item.unit_id)
            body = _visible_text(snapshot.content, item.format)
            digest = text_digest(body) if item.format == "novel" else None
            pos = start if index == offset else 0
            page.scanned += 1
            while match := search_first_match(pattern, body, pos=pos):
                if len(page.items) >= limit:
                    page.next_cursor = f"{index}:{match.start()}"
                    return page
                left, pos = match.span()
                page.items.append(build_hit(item, snapshot.revision, body, left, pos, digest))
        except (ValueError, LookupError, OSError, RecursionError):
            page.skipped.append(item.path)
    if batch.next_offset is not None:
        page.next_cursor = f"{batch.next_offset}:0"
    return page
