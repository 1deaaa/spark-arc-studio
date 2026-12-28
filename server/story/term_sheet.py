"""作者圈定的跨章术语清单。仅记录定位和决定，送审状态始终向改稿簿查询。"""
from dataclasses import dataclass
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from core.project_private import private_folder
from story.change_contract import Edit, Proposal
from story.changes import ChangeBook
from story.novel_notes import Anchor, LinkedBook, NoteConflict, VersionedItem, read_book, update_book
from story.term_history import ChapterEvidence, collect_evidence, scan_history


class Mark(Anchor):
    role: Literal["plain", "speech", "narration", "quote", "other"]
    keep: bool = Field(strict=True)

    def edit(self, plan: "TermPlan") -> Edit:
        return Edit(search=self.matched, offset=self.offset,
                    replacement=plan.variants.get(self.role, plan.replacement))


FormOfAddress = Annotated[str, Field(min_length=1, max_length=128, pattern=r"^[^\r\n]+$")]


class TermPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    word: str = Field(min_length=1, max_length=128, pattern=r"^[^\r\n]+$")
    replacement: str = Field(min_length=1, max_length=128, pattern=r"^[^\r\n]+$")
    variants: dict[Literal["speech", "narration", "quote"], FormOfAddress] = Field(
        default_factory=dict, exclude_if=lambda value: not value)
    marks: list[Mark] = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def check(self):
        if not self.replacement.strip() or self.word == self.replacement or not self.word.strip():
            raise ValueError("请核对替换词")
        if any(not value.strip() or value == self.word for value in self.variants.values()):
            raise ValueError("分用法称呼不能为空或与原词相同，请用保留标记保护原句")
        versions = {}
        positions = set()
        for mark in self.marks:
            if mark.role == "other" and not mark.keep:
                raise ValueError("同名异人只能保留")
            if (mark.matched != self.word or len(mark.path) > 512
                    or versions.setdefault(mark.path, mark.revision) != mark.revision
                    or (mark.path, mark.offset) in positions):
                raise ValueError("请核对原词、位置和章节版本")
            positions.add((mark.path, mark.offset))
        self.proposals()
        return self

    def proposals(self) -> list[Proposal]:
        chapters: dict[str, list[Mark]] = {}
        for mark in self.marks:
            if not mark.keep:
                chapters.setdefault(mark.path, []).append(mark)
        return [Proposal(path=path, base=items[0].revision, group=f"{self.word[:36]} → {self.replacement[:36]}",
                         edits=[m.edit(self) for m in sorted(items, key=lambda m: m.offset)])
                for path, items in chapters.items()]


class TermSheet(TermPlan, VersionedItem):
    history: dict[str, ChapterEvidence] = Field(default_factory=dict, exclude_if=lambda value: not value)


class Terms(LinkedBook[TermSheet]):
    items: list[TermSheet] = Field(max_length=200)


def _sheets(user: str, project: str) -> list[TermSheet]:
    return read_book(private_folder(user, project, "notes") / "terms.json", Terms).items


def list_terms(user: str, project: str):
    return [dict(sheet.model_dump(exclude={"marks", "history"}), count=len(sheet.marks)) for sheet in _sheets(user, project)]


def save_term(user: str, project: str, key: UUID, plan: TermPlan):
    sheet = TermSheet(**plan.model_dump(), id=key, version=1,
                      history=collect_evidence(user, project, plan.word, plan.marks))

    try:
        return update_book(user, project, "terms.json", Terms, key, 0, lambda _: sheet)
    except NoteConflict:
        # 重试时原稿可能已经变化。以作者提交的决定为准，保留首次保存的证据。
        for old in _sheets(user, project):
            if old.id == key and old.model_dump(exclude={"history"}) == sheet.model_dump(exclude={"history"}):
                return old
        raise


def _sheet(user: str, project: str, key: UUID) -> TermSheet:
    sheet = next((item for item in _sheets(user, project) if item.id == key), None)
    if not sheet:
        raise LookupError
    return sheet


def recheck_sheet(user: str, project: str, key: UUID, cursor: str):
    sheet = _sheet(user, project, key)
    return scan_history(user, project, sheet.word, sheet.history, cursor)


def term_review(user: str, project: str, key: UUID, send: int | None = None):
    sheet = _sheet(user, project, key)
    proposals = sheet.proposals()
    book = ChangeBook(user, project)
    if send is not None:
        if not 0 <= send < len(proposals):
            raise ValueError("未找到所选章节")
        return book.submit_term(proposals[send])
    return {"sheet": sheet.model_dump(exclude={"history"}), "receipts": book.term_receipts(proposals)}


class TermSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    keys: list[UUID] = Field(min_length=2, max_length=6)


@dataclass
class ChapterPlan:
    path: str
    kept: int
    proposal: Proposal | None = None
    separate: tuple[Proposal, ...] = ()
    issue: Literal["versions", "overlap", "protected", "limit", "kept"] | None = None


def _combine_chapter(path: str, rows: list[tuple[Mark, TermSheet]], separate: tuple[Proposal, ...]) -> ChapterPlan:
    kept = sum(mark.keep for mark, _ in rows)
    if not separate:
        return ChapterPlan(path, kept, issue="kept")
    if len({mark.revision for mark, _ in rows}) != 1:
        return ChapterPlan(path, kept, issue="versions")

    edits: list[Edit] = []
    protected_until = 0
    changed_until = 0
    for mark, sheet in sorted(rows, key=lambda pair: pair[0].offset):
        end = mark.offset + len(mark.matched)
        if mark.keep:
            if mark.offset < changed_until:
                return ChapterPlan(path, kept, issue="protected")
            protected_until = max(protected_until, end)
            continue
        if mark.offset < protected_until:
            return ChapterPlan(path, kept, issue="protected")
        edit = mark.edit(sheet)
        if mark.offset < changed_until:
            if edits[-1] == edit:
                continue
            return ChapterPlan(path, kept, issue="overlap")
        edits.append(edit)
        changed_until = end
    if len(edits) > 32:
        return ChapterPlan(path, kept, issue="limit")
    # 单章只有一份清单的改动时，复用原始编号和送审进度。
    for single in separate:
        if single.edits == edits:
            return ChapterPlan(path, kept, single, tuple(p for p in separate if p != single))
    words = sorted({edit.search for edit in edits})
    merged = Proposal(path=path, base=separate[0].base, group=" · ".join(words)[:80], edits=edits)
    return ChapterPlan(path, kept, merged, separate)


def term_batch(user: str, project: str, selection: TermSelection, send: str | None = None):
    """按章复用已存清单，预览和提交都从作者的当前项目重算，不接收客户端编辑内容。"""
    wanted = set(selection.keys)
    if len(wanted) != len(selection.keys):
        raise ValueError("重复清单")
    sheets = [s for s in _sheets(user, project) if s.id in wanted]
    if len(sheets) != len(wanted):
        raise LookupError
    groups: dict[str, list[tuple[Mark, TermSheet]]] = {}
    separate: dict[str, list[Proposal]] = {}
    for sheet in sheets:
        for mark in sheet.marks:
            groups.setdefault(mark.path, []).append((mark, sheet))
        for proposal in sheet.proposals():
            separate.setdefault(proposal.path, []).append(proposal)
    chapters = [_combine_chapter(path, rows, tuple(separate.get(path, ()))) for path, rows in groups.items()]
    book = ChangeBook(user, project)
    if send is not None:
        for chapter in chapters:
            if chapter.proposal and book.term_key(chapter.proposal) == send:
                return book.submit_term(chapter.proposal, separate=chapter.separate)
        raise LookupError

    proposals = [p for chapter in chapters if chapter.proposal for p in (chapter.proposal, *chapter.separate)]
    receipts = {book.term_key(p): receipt for p, receipt in zip(proposals, book.term_receipts(proposals), strict=True)}
    items = []
    for chapter in chapters:
        item = {"path": chapter.path, "kept": chapter.kept, "issue": chapter.issue}
        if chapter.proposal:
            key = book.term_key(chapter.proposal)
            receipt = receipts[key]
            if not receipt and any(receipts[book.term_key(p)] for p in chapter.separate):
                item["issue"] = "separate"
            item.update(key=key, edits=chapter.proposal.edits, receipt=receipt)
        items.append(item)
    return {"items": items}
