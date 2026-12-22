"""只读盘点正文。文件名中的旧序号仅供定位，不能推断跨稿件关系。"""
from pathlib import Path
from typing import Literal

from pydantic import BaseModel


class Manuscript(BaseModel):
    path: str
    title: str
    format: Literal["novel", "arc"]
    chapter_num: int | None
    scene_num: int | None


class Inventory(BaseModel):
    workspace_mode: Literal["script", "novel"]
    novel_count: int
    arc_count: int
    items: list[Manuscript]
    next_offset: int | None


def inventory(user_id: str, project: str, *, offset: int, limit: int) -> Inventory:
    from core.project_settings import get_workspace_mode
    from core.utils import get_project_stories_path
    from story.file_naming import list_story_files

    root = Path(get_project_stories_path(user_id, project))
    if root.resolve() != root.absolute():
        raise PermissionError("作品目录不可用")
    entries = []
    counts = {"novel": 0, "arc": 0}
    for relative, absolute, meta in list_story_files(str(root)):
        path = Path(absolute)
        if not meta or any(part.startswith(".") for part in relative.split("/")):
            continue
        if path.resolve() != path.absolute() or not path.is_file():
            continue
        index = counts["novel"] + counts["arc"]
        counts[meta["format"]] += 1
        if offset <= index < offset + limit:
            entries.append(Manuscript(path=relative, title=meta["display_name"], format=meta["format"],
                                      chapter_num=meta["chapter_num"], scene_num=meta["scene_num"]))
    return Inventory(workspace_mode=get_workspace_mode(user_id, project),
                     novel_count=counts["novel"], arc_count=counts["arc"], items=entries,
                     next_offset=offset + limit if offset + limit < sum(counts.values()) else None)
