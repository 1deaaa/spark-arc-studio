"""手工标注仅引用已保存的可见小说正文，重定位须重新选择搜索结果。"""
from pathlib import Path
from typing import Callable, Generic, Literal, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from core.json_state import json_state_lock, save_json_file_atomic
from core.manuscript_lock import manuscript_lock
from core.project_private import private_folder
from core.utils import get_project_stories_path
from core.text_revision import read_manuscript_snapshot
from story.passage import text_digest
from story.file_naming import parse_story_filename, resolve_manuscript
from story.novel_parser import parse_novel_document
from story.work_inventory import Manuscript
from story.work_search import SearchHit, build_hit


class NoteConflict(Exception):
    pass


class Anchor(BaseModel):
    model_config = ConfigDict(extra="forbid")
    unit_id: str | None = Field(default=None, pattern="^[0-9a-f]{64}$")
    path: str = Field(min_length=1, max_length=1024)
    revision: str = Field(pattern="^[a-f0-9]{64}$")
    offset: int = Field(ge=0, le=2_097_152)
    matched: str = Field(min_length=1, max_length=128)


class StoryMoment(BaseModel):
    """叙事时间和主体均由作者指定，不从章节编号或称呼推断。"""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    order: int | None = Field(default=None, strict=True, ge=-1000000, le=1000000)
    strand: str = Field(default="", max_length=80)
    subject: str = Field(default="", max_length=80)
    aspect: Literal["event", "alias", "pov", "place", "object", "promise", "payoff", "goal",
                    "mistake", "lie", "reveal"] = "event"


class NoteFields(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    kind: Literal["character", "clue", "comment"]
    text: str = Field(min_length=1, max_length=1000)
    resolved: bool = False
    moment: StoryMoment | None = None


class NoteWrite(NoteFields):
    version: int = Field(ge=0)
    anchor: Anchor | None = None


class VersionedItem(BaseModel):
    id: UUID
    version: int = Field(ge=1)


class LinkedItem(VersionedItem):
    hit: SearchHit


class Note(NoteFields, LinkedItem):
    pass


Item = TypeVar("Item", bound=VersionedItem)


class LinkedBook(BaseModel, Generic[Item]):
    model_config = ConfigDict(extra="forbid")
    items: list[Item]


class Notebook(LinkedBook[Note]):
    items: list[Note] = Field(max_length=1000)


def verify_anchor(user: str, project: str, anchor: Anchor, *, excerpt: bool = False) -> SearchHit:
    return verified_selection(user, project, anchor, excerpt=excerpt)(anchor.offset, anchor.offset + len(anchor.matched))


def verified_selection(user: str, project: str, anchor: Anchor, *, excerpt: bool) -> Callable[[int, int], SearchHit]:
    """同次核对的子选段共用正文快照和摘要，不重复读稿。"""
    path = resolve_manuscript(user, project, anchor.path, exact=not excerpt)
    meta = parse_story_filename(Path(path).name)
    if not meta or meta["format"] != "novel" or not anchor.matched.strip() or (not excerpt and any(
        char in anchor.matched for char in "\r\n"
    )):
        raise ValueError("请核对选中的小说正文")
    snapshot, unit_id = read_manuscript_snapshot(user, project, path)
    body = parse_novel_document(snapshot.content)["body"]
    if anchor.unit_id and unit_id != anchor.unit_id:
        raise NoteConflict
    if snapshot.revision != anchor.revision or not body.startswith(anchor.matched, anchor.offset):
        raise NoteConflict
    relative = Path(path).relative_to(get_project_stories_path(user, project)).as_posix()
    item = Manuscript(path=relative, unit_id=unit_id, title=meta["display_name"], format="novel",
                      chapter_num=meta["chapter_num"], scene_num=meta["scene_num"])
    digest = text_digest(body)

    def locate(left: int, end: int) -> SearchHit:
        if not anchor.offset <= left < end <= anchor.offset + len(anchor.matched):
            raise ValueError("超出原文选区")
        return build_hit(item, snapshot.revision, body, left, end, digest)

    return locate


Book = TypeVar("Book", bound=LinkedBook)


def read_book(path: Path, model: type[Book]) -> Book:
    try:
        book = model.model_validate_json(path.read_bytes())
    except FileNotFoundError:
        return model(items=[])
    except ValidationError:
        raise OSError("无法读取关联记录") from None
    if len({item.id for item in book.items}) != len(book.items):
        raise OSError("关联记录编号重复")
    return book


def read_notes(user: str, project: str) -> Notebook:
    return read_book(private_folder(user, project, "notes") / "notes.json", Notebook)


def update_book(user: str, project: str, filename: Literal["notes.json", "excerpts.json", "ideas.json"],
                model: type[LinkedBook[Item]], key: UUID, version: int,
                change: Callable[[Item | None], Item]) -> Item:
    folder = private_folder(user, project, "notes")
    path = str(folder / filename)
    with json_state_lock(path), manuscript_lock(path, "notes"):
        if private_folder(user, project, "notes") != folder:
            raise NoteConflict
        book = read_book(Path(path), model)
        old = next((item for item in book.items if item.id == key), None)
        if (old.version if old else 0) != version:
            raise NoteConflict
        item = change(old)
        if item is old:
            return item
        updated = model(items=[item, *(entry for entry in book.items if entry.id != key)])
        save_json_file_atomic(path, updated.model_dump(mode="json"))
        return item


def save_note(user: str, project: str, key: UUID, data: NoteWrite) -> Note:
    def change(old: Note | None) -> Note:
        if not data.anchor and not old:
            raise ValueError("请提供批注定位")
        hit = verify_anchor(user, project, data.anchor) if data.anchor else old.hit
        # 旧客户端不知道叙事字段，缺省时保留原值，显式 null 才清除。
        moment = old.moment if old and "moment" not in data.model_fields_set else data.moment
        return Note(moment=moment, id=key, version=data.version + 1, hit=hit, text=data.text,
                    kind=data.kind, resolved=data.resolved)

    return update_book(user, project, "notes.json", Notebook, key, data.version, change)
