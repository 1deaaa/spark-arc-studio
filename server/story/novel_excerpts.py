"""作者主动保存的选段改编。保留来源快照，不随正文更新自动换绑。"""
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from core.project_private import private_folder
from core.text_patch import plan_patch
from story.work_search import SearchHit
from story.novel_notes import Anchor, LinkedBook, LinkedItem, read_book, update_book, verify_anchor, verified_selection


class Passage(Anchor):
    matched: str = Field(min_length=1, max_length=8192)


class Branch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: str = Field(max_length=128)
    outcome: str = Field(max_length=2048)


class Script(BaseModel):
    model_config = ConfigDict(extra="forbid")
    speaker: str = Field(max_length=128)
    text: str = Field(max_length=8192)
    fork: bool
    branches: list[Branch] = Field(min_length=2, max_length=2)


LockedLines = Annotated[list[Annotated[int, Field(strict=True, ge=0, le=8191)]], Field(max_length=128)]


class ExcerptWrite(Script):
    locked_lines: LockedLines | None = None
    detach_lines: bool = Field(default=False, strict=True)
    version: int = Field(ge=0)
    anchor: Passage | None = None


class LinePair(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    source: int = Field(ge=0)
    target: int = Field(ge=0)


class LineReview(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: int = Field(ge=1)
    action: Literal["lines"]
    anchor: Passage
    pairs: list[LinePair] = Field(min_length=1, max_length=64)


class ExcerptReview(BaseModel):
    detach_lines: bool = Field(default=False, strict=True)
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=1)
    action: Literal["review"]
    anchor: Passage
    text: str = Field(max_length=8192)


class ExcerptUndo(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=1)
    action: Literal["undo"]


class DialogueSnapshot(BaseModel):
    hit: SearchHit
    text: str


class Excerpt(Script, LinkedItem):
    locked_lines: LockedLines = Field(default_factory=list)
    previous: DialogueSnapshot | None = None
    line_sources: dict[int, SearchHit] = Field(default_factory=dict, max_length=128)
    previous_sources: dict[int, SearchHit] = Field(default_factory=dict, max_length=128)


class Excerpts(LinkedBook[Excerpt]):
    items: list[Excerpt] = Field(max_length=200)


def read_excerpts(user: str, project: str) -> Excerpts:
    return read_book(private_folder(user, project, "notes") / "excerpts.json", Excerpts)


ExcerptRequest = ExcerptWrite | ExcerptReview | ExcerptUndo | LineReview


def _rows(text: str):
    start = 0
    for line in text.split("\n"):
        yield start, line.removesuffix("\r")
        start += len(line) + 1


def _merge_lines(user: str, project: str, old: Excerpt, data: LineReview):
    locate = verified_selection(user, project, data.anchor, excerpt=True)
    sources = list(_rows(data.anchor.matched))
    targets = list(_rows(old.text))
    links = old.line_sources.copy()
    edits, offsets = [], []
    for pair in data.pairs:
        if pair.target in old.locked_lines:
            raise ValueError("此台词已锁定")
        if pair.source >= len(sources) or pair.target >= len(targets):
            raise ValueError("台词位置不存在")
        start, replacement = sources[pair.source]
        offset, current = targets[pair.target]
        if not current.strip() or not replacement.strip():
            raise ValueError("请选择非空台词")
        left = data.anchor.offset + start
        links[pair.target] = locate(left, left + len(replacement))
        edits.append((current, replacement))
        offsets.append(offset)
    return plan_patch(old.text, edits, offsets=offsets).content, links


def save_excerpt(user: str, project: str, key: UUID, data: ExcerptRequest) -> Excerpt:
    def change(old: Excerpt | None) -> Excerpt:
        if isinstance(data, (ExcerptReview, ExcerptUndo, LineReview)):
            if old is None:
                raise LookupError("未找到草稿")
            if old.locked_lines and not isinstance(data, LineReview):
                raise ValueError("整段对照或恢复前请先解除台词锁定")
            if isinstance(data, LineReview):
                hit = old.hit
                text, links = _merge_lines(user, project, old, data)
            elif isinstance(data, ExcerptReview):
                if old.line_sources and not data.detach_lines:
                    raise ValueError("整段换绑前请确认解除逐句来源")
                links = {}
                hit = verify_anchor(user, project, data.anchor, excerpt=True)
                text = data.text
            elif old.previous:
                hit, text, links = old.previous.hit, old.previous.text, old.previous_sources
            else:
                raise ValueError("没有可恢复的改编")
            if old.hit == hit and old.text == text and old.line_sources == links:
                return old
            # 只推进作者核对过的选段和台词。说话人、分支和结局取自锁内的当前版本。
            return Excerpt.model_validate({**old.model_dump(),
                "line_sources": links, "previous_sources": old.line_sources,
                "hit": hit, "text": text, "version": old.version + 1,
                "previous": DialogueSnapshot(hit=old.hit, text=old.text),
            })

        if old is None:
            if not data.anchor:
                raise ValueError("请先选择原文")
            hit = verify_anchor(user, project, data.anchor, excerpt=True)
        else:
            if data.anchor:
                raise ValueError("已保存的原文引用不可覆盖")
            hit = old.hit
        if old and old.locked_lines and old.text != data.text:
            raise ValueError("请先单独保存解锁操作")
        locked = data.locked_lines if data.locked_lines is not None else old.locked_lines if old else []
        rows = data.text.split("\n")
        if len(set(locked)) != len(locked) or any(i >= len(rows) or not rows[i].strip() for i in locked):
            raise ValueError("请核对锁定的台词")
        if old and old.line_sources and old.text != data.text and not data.detach_lines:
            raise ValueError("自由改写前请确认解除逐句来源")
        previous = old.previous if old else None
        previous_sources = old.previous_sources if old else {}
        if old and old.line_sources and old.text != data.text:
            previous = DialogueSnapshot(hit=old.hit, text=old.text)
            previous_sources = old.line_sources
        return Excerpt(id=key, version=data.version + 1, hit=hit, locked_lines=sorted(locked),
                       line_sources=old.line_sources if old and old.text == data.text else {},
                       previous_sources=previous_sources, previous=previous,
                       **data.model_dump(exclude={"anchor", "version", "detach_lines", "locked_lines"}))

    return update_book(user, project, "excerpts.json", Excerpts, key, data.version, change)
