"""作者主动保存的选段改编。保留来源快照，不随正文更新自动换绑。"""
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from core.project_private import private_folder
from core.text_patch import plan_patch
from story.work_search import SearchHit, build_hit
from story.work_inventory import Manuscript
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


AssetId = Annotated[str, Field(min_length=1, max_length=128, pattern=r"^[\w.-]+$")]


class Shot(BaseModel):
    """只保存清单引用。缺少目标行的镜头保留在待重连区。"""
    model_config = ConfigDict(extra="forbid", strict=True)
    line: int | None = Field(ge=0, le=8191)
    caption: str = Field(min_length=1, max_length=8192)
    bg: AssetId | None = None
    sprite: AssetId | None = None
    illustration: AssetId | None = None

    @model_validator(mode="after")
    def validate_shot(self):
        if not (self.bg or self.sprite or self.illustration) or "\n" in self.caption:
            raise ValueError("请核对镜头和参考台词")
        return self


Shots = Annotated[list[Shot], Field(max_length=128)]


def _unbound(shots: list[Shot]) -> list[Shot]:
    return [shot.model_copy(update={"line": None}) for shot in shots]


class ExcerptWrite(Script):
    shots: Shots | None = None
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
    shots: Shots = Field(default_factory=list)
    previous_shots: Shots | None = None
    locked_lines: LockedLines = Field(default_factory=list)
    previous: DialogueSnapshot | None = None
    line_sources: dict[int, SearchHit] = Field(default_factory=dict, max_length=128)
    previous_sources: dict[int, SearchHit] = Field(default_factory=dict, max_length=128)

    @model_validator(mode="after")
    def validate_tracks(self):
        rows = self.text.split("\n")
        bound = [shot.line for shot in self.shots if shot.line is not None]
        if len(set(bound)) != len(bound) or any(i >= len(rows) or not rows[i].strip() for i in bound):
            raise ValueError("每句台词只能关联一个镜头")
        if sum(len(shot.caption) for shot in self.shots) > 32768:
            raise ValueError("待核对的镜头参考过多")
        return self


class Excerpts(LinkedBook[Excerpt]):
    items: list[Excerpt] = Field(max_length=200)


def read_excerpts(user: str, project: str) -> Excerpts:
    return read_book(private_folder(user, project, "notes") / "excerpts.json", Excerpts)


class SourceCheck(BaseModel):
    line: int | None
    status: Literal["verified", "intact", "candidate", "removed", "changed", "missing", "unavailable", "legacy"]
    display_path: str | None = None
    current: SearchHit | None = None


def _unique_position(body: str, fragment: str) -> int | None:
    if not fragment:
        return None
    start = body.find(fragment)
    return start if start >= 0 and body.find(fragment, start + 1) < 0 else None


def _check_selection(line: int | None, hit: SearchHit, manuscript: Manuscript, display: str,
                     revision: str, body: str, digest: str) -> SourceCheck:
    info = dict(line=line, display_path=display)
    if hit.body_digest == digest and body.startswith(hit.matched, hit.offset):
        return SourceCheck(**info, status="verified")

    # 只在原稿身份已确认后核对。整段连同上下文唯一命中时，不因同章其他内容的改动误报。
    start = _unique_position(body, hit.before + hit.matched + hit.after)
    if start is not None:
        left = start + len(hit.before)
        current = build_hit(manuscript, revision, body, left, left + len(hit.matched), digest)
        return SourceCheck(**info, status="intact", current=current)

    # 两侧独立锚点都唯一时才展示候选。缺一侧时不能把新增的章首或章尾误当替换内容。
    before = _unique_position(body, hit.before)
    right = _unique_position(body, hit.after)
    if before is not None and right is not None:
        left = before + len(hit.before)
        if 0 <= right - left <= 8192:
            if not body[left:right].strip():
                return SourceCheck(**info, status="removed")
            current = build_hit(manuscript, revision, body, left, right, digest)
            return SourceCheck(**info, status="candidate", current=current)
    return SourceCheck(**info, status="changed")


def check_sources(user: str, project: str, key: UUID, version: int) -> list[SourceCheck]:
    import posixpath
    from story.file_naming import build_display_story_path, parse_story_filename
    from story.novel_notes import NoteConflict
    from story.novel_parser import parse_novel_document
    from story.passage import text_digest
    from story.work_inventory import selected_manuscripts, read_inventory_source

    item = next((entry for entry in read_excerpts(user, project).items if entry.id == key), None)
    if not item:
        raise LookupError("找不到改编草稿")
    if item.version != version:
        raise NoteConflict()
    groups: dict[str, list[tuple[int | None, SearchHit]]] = {}
    results = []
    for line, hit in [(None, item.hit), *item.line_sources.items()]:
        if not hit.unit_id or not hit.body_digest:
            results.append(SourceCheck(line=line, status="legacy"))
        else:
            groups.setdefault(hit.unit_id, []).append((line, hit))

    paths = selected_manuscripts(user, project, set(groups), "novel") if groups else {}
    for unit, links in groups.items():
        entry = paths.get(unit)
        if entry and entry[1] <= 2 * 1024 * 1024:
            path, _ = entry
            try:
                _, _, snapshot, _ = read_inventory_source(user, project, path, unit)
                body = parse_novel_document(snapshot.content)["body"]
                digest = text_digest(body)
            except (OSError, LookupError, ValueError):
                pass
            else:
                display = build_display_story_path(*posixpath.split(path))
                meta = parse_story_filename(posixpath.basename(path))
                manuscript = Manuscript(path=path, unit_id=unit, title=meta["display_name"], format="novel",
                                        chapter_num=meta["chapter_num"], scene_num=meta["scene_num"])
                results.extend(_check_selection(line, hit, manuscript, display, snapshot.revision, body, digest)
                               for line, hit in links)
                continue
        status = "unavailable" if unit in paths else "missing"
        results.extend(SourceCheck(line=line, status=status) for line, _ in links)
    return results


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
                hit, shots = old.hit, old.shots
                text, links = _merge_lines(user, project, old, data)
            elif isinstance(data, ExcerptReview):
                if old.line_sources and not data.detach_lines:
                    raise ValueError("整段换绑前请确认解除逐句来源")
                links = {}
                hit = verify_anchor(user, project, data.anchor, excerpt=True)
                text = data.text
                shots = old.shots if text == old.text else _unbound(old.shots)
            elif old.previous:
                hit, text, links = old.previous.hit, old.previous.text, old.previous_sources
                # 对照后另行修改过的镜头优先保留，旧快照不可覆盖人工调整。
                shots = old.previous_shots
                if shots is None:
                    shots = old.shots if old.text == text else _unbound(old.shots)
            else:
                raise ValueError("没有可恢复的改编")
            if old.hit == hit and old.text == text and old.line_sources == links:
                return old
            # 只推进作者核对过的选段和台词。说话人、分支和结局取自锁内的当前版本。
            return Excerpt.model_validate({**old.model_dump(),
                "shots": shots, "previous_shots": old.shots,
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
        shots = data.shots
        if shots is None:
            shots = old.shots if old else []
            if old and old.text != data.text:
                shots = _unbound(shots)
        previous_shots = old.previous_shots if old and old.shots == shots else None
        previous = old.previous if old else None
        previous_sources = old.previous_sources if old else {}
        if old and old.line_sources and old.text != data.text:
            previous = DialogueSnapshot(hit=old.hit, text=old.text)
            previous_shots = old.shots if shots == _unbound(old.shots) else None
            previous_sources = old.line_sources
        return Excerpt(id=key, version=data.version + 1, hit=hit, locked_lines=sorted(locked),
                       shots=shots, previous_shots=previous_shots,
                       line_sources=old.line_sources if old and old.text == data.text else {},
                       previous_sources=previous_sources, previous=previous,
                       **data.model_dump(exclude={"anchor", "version", "detach_lines", "locked_lines", "shots"}))

    return update_book(user, project, "excerpts.json", Excerpts, key, data.version, change)
