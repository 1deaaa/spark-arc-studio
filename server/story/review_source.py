"""将改稿对象限定为作品正文或单个普通角色的设定文本。"""
from dataclasses import dataclass
import re

from core.character_store import read_profile_snapshot
from core.text_revision import TextSnapshot, read_text_source
from story.file_naming import resolve_manuscript


@dataclass(frozen=True)
class ReviewSource:
    storage: str
    snapshot: TextSnapshot
    raw: str
    character_name: str | None = None


MAX_PROFILE_REVIEW_BYTES = 2 * 1024 * 1024


def profile_id(target: str) -> str | None:
    # 冒号不属于合法稿件路径，角色标识绝不传给文件系统。
    match = re.fullmatch(r"character:(0|[1-9][0-9]{0,17})", target)
    return match[1] if match else None


def read_review_source(user: str, project: str, target: str) -> ReviewSource:
    cid = profile_id(target)
    if cid is not None:
        path, snapshot, name = read_profile_snapshot(user, project, cid)
        if len(snapshot.content.encode()) > MAX_PROFILE_REVIEW_BYTES:
            raise ValueError("角色设定超出送审上限")
        return ReviewSource(path, snapshot, snapshot.content, name)
    path = resolve_manuscript(user, project, target)
    snapshot, raw = read_text_source(path)
    return ReviewSource(path, snapshot, raw)
