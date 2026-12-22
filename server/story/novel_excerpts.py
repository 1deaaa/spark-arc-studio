"""作者主动保存的选段改编。保留来源快照，不随正文更新自动换绑。"""
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from core.project_private import private_folder
from story.work_search import SearchHit
from story.novel_notes import Anchor, LinkedBook, LinkedItem, read_book, update_book, verify_anchor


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


class ExcerptWrite(Script):
    version: int = Field(ge=0)
    anchor: Passage | None = None


class ExcerptReview(BaseModel):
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
    previous: DialogueSnapshot | None = None


class Excerpts(LinkedBook[Excerpt]):
    items: list[Excerpt] = Field(max_length=200)


def read_excerpts(user: str, project: str) -> Excerpts:
    return read_book(private_folder(user, project, "notes") / "excerpts.json", Excerpts)


ExcerptRequest = ExcerptWrite | ExcerptReview | ExcerptUndo


def save_excerpt(user: str, project: str, key: UUID, data: ExcerptRequest) -> Excerpt:
    def change(old: Excerpt | None) -> Excerpt:
        if isinstance(data, (ExcerptReview, ExcerptUndo)):
            if old is None:
                raise LookupError("未找到草稿")
            if isinstance(data, ExcerptReview):
                hit = verify_anchor(user, project, data.anchor, excerpt=True)
                text = data.text
            elif old.previous:
                hit, text = old.previous.hit, old.previous.text
            else:
                raise ValueError("没有可恢复的改编")
            if old.hit == hit and old.text == text:
                return old
            # 只推进作者核对过的选段和台词。说话人、分支和结局取自锁内的当前版本。
            return old.model_copy(update={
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
        return Excerpt(id=key, version=data.version + 1, hit=hit,
                       previous=old.previous if old else None,
                       **data.model_dump(exclude={"anchor", "version"}))

    return update_book(user, project, "excerpts.json", Excerpts, key, data.version, change)
