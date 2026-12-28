"""首页试演的项目私稿。未成为正式章节前无需伪造小说选区。"""
from uuid import UUID

from pydantic import Field

from core.project_private import private_folder
from story.idea_contract import IdeaContent
from story.novel_notes import LinkedBook, VersionedItem, read_book, update_book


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
        if old:
            previous = old.model_dump(exclude={"version", "id"})
            for field in ("intent", "scene"):
                if field not in data.model_fields_set and field in previous:
                    content[field] = previous[field]
            if previous == content:
                return old
        return IdeaDraft(**content, id=key, version=data.version + 1)

    return update_book(user, project, "ideas.json", IdeaBook, key, data.version, change)
