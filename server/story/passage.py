"""小说选段引用。只携带稿件身份、可见正文摘要与码点范围，不携带原文或本地路径。"""
import hashlib
import posixpath
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PassageReference(BaseModel):
    model_config = ConfigDict(extra="forbid")
    unit_id: str = Field(pattern="^[0-9a-f]{64}$", description="小说稿件身份")
    body_digest: str = Field(pattern="^[0-9a-f]{64}$", description="选段时的可见正文摘要")
    offset: int = Field(ge=0, le=2_097_152, description="选段开头的码点偏移，从零开始")
    length: int = Field(ge=1, le=8192, description="选段的码点数")


class PassageQuery(PassageReference):
    archive: str | None = Field(default=None, pattern="^[0-9a-f]{64}$", description="显式选择作者 ZIP 恢复批次，按归档前的 unit_id 回查副本")


class PassageLocation(BaseModel):
    status: Literal["verified", "changed"]
    unit_id: str
    path: str
    display_path: str
    revision: str
    line: int | None = None
    column: int | None = None
    end_line: int | None = None


def text_digest(content: str) -> str:
    normalized = content.replace("\r\n", "\n").replace("\r", "\n")
    return hashlib.sha256(normalized.encode()).hexdigest()


def line_column(body: str, offset: int) -> tuple[int, int]:
    return body.count("\n", 0, offset) + 1, offset - body.rfind("\n", 0, offset)


def locate_passage(user_id: str, project: str, *, unit_id: str, body_digest: str, offset: int, length: int,
                   archive: str | None = None) -> PassageLocation:
    from story.file_naming import build_display_story_path
    from story.novel_parser import parse_novel_document
    from story.work_inventory import read_inventory_source

    if archive:
        from story.novel_restore import restored_unit
        unit_id = restored_unit(user_id, project, archive, unit_id)
    path, _, snapshot, _ = read_inventory_source(user_id, project, None, unit_id)
    if not path.lower().endswith(".md"):
        raise ValueError("仅支持小说正文")
    body = parse_novel_document(snapshot.content)["body"]
    identity = dict(unit_id=unit_id, path=path, display_path=build_display_story_path(*posixpath.split(path)),
                    revision=snapshot.revision)
    if text_digest(body) != body_digest:
        return PassageLocation(status="changed", **identity)
    end = offset + length
    if offset < 0 or length < 1 or end > len(body):
        raise ValueError("选段超出正文范围")
    line, column = line_column(body, offset)
    return PassageLocation(status="verified", **identity, line=line, column=column,
                           end_line=line + body.count("\n", offset, end - 1))


class RuleUse(BaseModel):
    branch: int
    field: Literal["cost", "reward", "event", "quest", "requires", "excludes"]
    name: str


class AdaptationUse(BaseModel):
    excerpt: str
    version: int
    source_line: int
    whole: bool
    lines: list[int]
    locked: list[int]
    rules: list[RuleUse]


class PassageImpact(BaseModel):
    status: Literal["verified", "changed"]
    revision: str
    unchecked: int = 0
    uses: list[AdaptationUse] = Field(default_factory=list)


class ImpactBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    input: list[PassageReference] = Field(min_length=1, max_length=50, description="按检索顺序提供选段引用数组，最多 50 条")


class ImpactPage(BaseModel):
    items: list[PassageImpact | Literal["unavailable", "invalid"]]
