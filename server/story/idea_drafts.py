"""首页试演的项目私稿。未成为正式章节前无需伪造小说选区。"""
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from core.project_private import private_folder
from story.novel_excerpts import Branch
from story.novel_notes import LinkedBook, VersionedItem, read_book, update_book


class IdeaBranch(Branch):
    lightMain: bool = Field(default=False, strict=True)


class IdeaContent(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    seed: str = Field(min_length=1, max_length=8192)
    novel: str = Field(max_length=8192)
    # null 表示跟随正文，空字符串表示作者主动清空台词。
    dialogue: str | None = Field(max_length=8192)
    speaker: str = Field(max_length=64)
    fork: bool
    branches: list[IdeaBranch] = Field(min_length=2, max_length=2)


class IdeaWrite(IdeaContent):
    version: int = Field(ge=0)


class IdeaDraft(IdeaContent, VersionedItem):
    pass


class IdeaBook(LinkedBook[IdeaDraft]):
    items: list[IdeaDraft] = Field(max_length=200)


def read_ideas(user: str, project: str) -> IdeaBook:
    return read_book(private_folder(user, project, "notes") / "ideas.json", IdeaBook)


def save_idea(user: str, project: str, key: UUID, data: IdeaWrite) -> IdeaDraft:
    def change(old: IdeaDraft | None) -> IdeaDraft:
        content = data.model_dump(exclude={"version"})
        if old and old.model_dump(exclude={"version", "id"}) == content:
            return old
        return IdeaDraft(**content, id=key, version=data.version + 1)

    return update_book(user, project, "ideas.json", IdeaBook, key, data.version, change)
