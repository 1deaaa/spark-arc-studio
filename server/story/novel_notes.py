"""手工标注仅引用已保存的可见小说正文，重定位须重新选择搜索结果。"""
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from core.json_state import json_state_lock, save_json_file_atomic
from core.manuscript_lock import manuscript_lock
from core.project_private import private_folder
from core.text_revision import read_text_snapshot
from story.file_naming import parse_story_filename, resolve_manuscript
from story.novel_parser import parse_novel_document
from story.work_inventory import Manuscript
from story.work_search import SearchHit, build_hit


class NoteConflict(Exception):
    pass


class Anchor(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str = Field(min_length=1, max_length=1024)
    revision: str = Field(pattern="^[a-f0-9]{64}$")
    offset: int = Field(ge=0, le=2_097_152)
    matched: str = Field(min_length=1, max_length=128)


class NoteFields(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    kind: Literal["character", "clue", "comment"]
    text: str = Field(min_length=1, max_length=1000)
    resolved: bool = False


class NoteWrite(NoteFields):
    version: int = Field(ge=0)
    anchor: Anchor | None = None


class Note(NoteFields):
    id: UUID
    version: int = Field(ge=1)
    hit: SearchHit


class Notebook(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[Note] = Field(max_length=1000)


def _verify(user: str, project: str, anchor: Anchor) -> SearchHit:
    path = resolve_manuscript(user, project, anchor.path, exact=True)
    meta = parse_story_filename(Path(path).name)
    if not meta or meta["format"] != "novel" or not anchor.matched.strip() or any(
        char in anchor.matched for char in "\r\n"
    ):
        raise ValueError("请选择小说正文中的单行文字")
    snapshot = read_text_snapshot(path)
    body = parse_novel_document(snapshot.content)["body"]
    if snapshot.revision != anchor.revision or not body.startswith(anchor.matched, anchor.offset):
        raise NoteConflict
    item = Manuscript(path=anchor.path, title=meta["display_name"], format="novel",
                      chapter_num=meta["chapter_num"], scene_num=meta["scene_num"])
    return build_hit(item, snapshot.revision, body, anchor.offset, anchor.offset + len(anchor.matched))


def _read(path: Path) -> Notebook:
    try:
        book = Notebook.model_validate_json(path.read_bytes())
    except FileNotFoundError:
        return Notebook(items=[])
    except ValidationError:
        raise OSError("无法读取批注") from None
    if len({item.id for item in book.items}) != len(book.items):
        raise OSError("批注编号重复")
    return book


def read_notes(user: str, project: str) -> Notebook:
    return _read(private_folder(user, project, "notes") / "notes.json")


def save_note(user: str, project: str, key: UUID, data: NoteWrite) -> Note:
    folder = private_folder(user, project, "notes")
    path = str(folder / "notes.json")
    with json_state_lock(path), manuscript_lock(path, "notes"):
        if private_folder(user, project, "notes") != folder:
            raise NoteConflict
        items = _read(Path(path)).items
        old = next((item for item in items if item.id == key), None)
        if (old.version if old else 0) != data.version:
            raise NoteConflict
        if old is None and (not data.anchor or len(items) >= 1000):
            raise ValueError("请检查定位和批注数量")
        if data.anchor:
            hit = _verify(user, project, data.anchor)
        else:
            hit = old.hit
        note = Note(id=key, version=data.version + 1, hit=hit, text=data.text,
                    kind=data.kind, resolved=data.resolved)
        book = Notebook(items=[note, *(item for item in items if item.id != key)])
        save_json_file_atomic(path, book.model_dump(mode="json"))
        return note
