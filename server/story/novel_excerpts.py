"""作者主动保存的选段改编。保留来源快照，不随正文更新自动换绑。"""
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from core.project_private import private_folder
from story.idea_contract import Branch
from story.recording_guide import GuideQuery, VoiceGuide, recording_guide
from story.dialogue_cues import Cue, CueRequest, TranslationRequest, review_translations, align_cues, dialogue, tracks, update_cues
from core.text_patch import plan_patch
from story.work_search import SearchHit
from story.passage import AdaptationUse, ImpactBatch, ImpactPage, PassageImpact, PassageReference, RuleUse
from story.novel_sources import CheckedChapter, checked_chapters, SourceCheck, SourceMatches, check_selections, exact_sources
from story.novel_notes import Anchor, LinkedBook, LinkedItem, read_book, update_book, verify_anchor, verified_selection


class Passage(Anchor):
    matched: str = Field(min_length=1, max_length=8192)


class Script(BaseModel):
    model_config = ConfigDict(extra="forbid")
    intent: str = Field(default="", max_length=2048)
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


def _protected_frames(shots: list[Shot], lines: list[int]):
    """背景会收起插画，立绘仅作用于本句。保护继承后的结果，允许换一种等效的挂法。"""
    cues = {s.line: s for s in shots if s.line is not None}
    wanted = set(lines)
    bg = illustration = None
    for line in sorted(wanted | set(cues)):
        cue = cues.get(line)
        if cue and cue.bg:
            bg, illustration = cue.bg, None
        if cue and cue.illustration:
            illustration = None if cue.illustration == "clear" else cue.illustration
        if line in wanted:
            yield bg, illustration, cue.sprite if cue else None


class ExcerptWrite(Script):
    shots: Shots | None = None
    locked_lines: LockedLines | None = None
    locked_frames: LockedLines | None = None
    detach_lines: bool = Field(default=False, strict=True)
    version: int = Field(ge=0)
    anchor: Passage | None = None


class LineRewrite(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: int = Field(ge=1)
    action: Literal["rewrite"]
    target: int = Field(ge=0, le=8191)
    text: str = Field(min_length=1, max_length=8192, pattern=r"^[^\r\n]+$")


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


class RelinkSource(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: int = Field(ge=1)
    action: Literal["relink"]
    line: int | None = Field(ge=0)
    anchor: Passage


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


class StageReference(BaseModel):
    """仅保存一次排演需要的依据，不嵌套原稿、构思、撤回记录或媒体文件。"""
    version: int = Field(ge=1)
    speaker: str
    text: str
    fork: bool
    branches: list[Branch]
    shots: Shots
    cues: list[Cue]


class PinReference(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["reference"]
    version: int = Field(ge=1)
    operation: Literal["pin", "clear"]


class Excerpt(Script, LinkedItem):
    reference: StageReference | None = Field(default=None, exclude_if=lambda value: value is None)
    cues: list[Cue] = Field(default_factory=list, max_length=512, exclude_if=lambda value: not value)
    shots: Shots = Field(default_factory=list)
    previous_shots: Shots | None = None
    locked_lines: LockedLines = Field(default_factory=list)
    locked_frames: LockedLines = Field(default_factory=list)
    previous: DialogueSnapshot | None = None
    line_sources: dict[int, SearchHit] = Field(default_factory=dict, max_length=128)
    previous_sources: dict[int, SearchHit] = Field(default_factory=dict, max_length=128)

    @model_validator(mode="after")
    def validate_tracks(self):
        rows = self.text.split("\n")
        available = {label: dialogue(text) for label, text in tracks(self.text, self.branches).items()}
        active = [(cue.track, cue.line) for cue in self.cues if cue.line is not None]
        if (len(set(active)) != len(active) or len({cue.key for cue in self.cues}) != len(self.cues)
                or any(i not in available.get(track, {}) for track, i in active)):
            raise ValueError("请核对录制单的台词位置")
        if sum(len(t.source) + len(t.translation) + len(t.pronunciation)
               for cue in self.cues for t in cue.takes.values()) > 262144:
            raise ValueError("录制资料超出单份改编限制")
        bound = [shot.line for shot in self.shots if shot.line is not None]
        if len(set(self.locked_frames)) != len(self.locked_frames) or any(
                i >= len(rows) or not rows[i].strip() for i in self.locked_frames):
            raise ValueError("请核对保护画面所在的台词")
        if len(set(bound)) != len(bound) or any(i >= len(rows) or not rows[i].strip() for i in bound):
            raise ValueError("每句台词只能关联一个镜头")
        if sum(len(shot.caption) for shot in self.shots) > 32768:
            raise ValueError("待核对的镜头参考过多")
        return self


class Excerpts(LinkedBook[Excerpt]):
    items: list[Excerpt] = Field(max_length=200)


def read_excerpts(user: str, project: str) -> Excerpts:
    return read_book(private_folder(user, project, "notes") / "excerpts.json", Excerpts)


def excerpt_voice_guide(user: str, project: str, query: GuideQuery) -> VoiceGuide:
    def rows():
        for item in read_excerpts(user, project).items:
            if not item.cues:
                continue
            parts = {k: dialogue(v) for k, v in tracks(item.text, item.branches if item.fork else []).items()}
            for cue in item.cues:
                take = cue.takes.get(query.language.lower())
                if take is None:
                    continue
                speaker = item.speaker.strip() if cue.track == "main" else ""
                source = parts.get(cue.track, {}).get(cue.line)
                yield cue.key, take, source != take.source or speaker != take.speaker

    return recording_guide(query, rows())


def _checked_excerpt(user: str, project: str, key: UUID, version: int) -> Excerpt:
    from story.novel_notes import NoteConflict

    item = next((entry for entry in read_excerpts(user, project).items if entry.id == key), None)
    if not item:
        raise LookupError("找不到改编草稿")
    if item.version != version:
        raise NoteConflict()
    return item


class RecordingPreview(Script):
    version: int = Field(ge=1)


def _saved_cues(item: Excerpt, script: Script) -> list[Cue]:
    return align_cues(item.cues, tracks(item.text, item.branches), tracks(script.text, script.branches))


def preview_recordings(user: str, project: str, key: UUID, script: RecordingPreview) -> dict[UUID, int | None]:
    """预演整段保存的录制位置。仅返回已有编号与行号，逐句重写走自身的精确定位协议。"""
    item = _checked_excerpt(user, project, key, script.version)
    return {cue.key: cue.line for cue in _saved_cues(item, script) if cue.takes}


def _origin(item: Excerpt, line: int | None) -> SearchHit:
    hit = item.hit if line is None else item.line_sources.get(line)
    if not hit or not hit.unit_id or not hit.body_digest:
        raise LookupError("没有可定位的来源")
    return hit


def source_matches(user: str, project: str, key: UUID, version: int, line: int | None,
                   start: int, revision: str | None) -> SourceMatches:
    item = _checked_excerpt(user, project, key, version)
    return exact_sources(user, project, _origin(item, line), start, revision)


def check_sources(user: str, project: str, key: UUID, version: int) -> list[SourceCheck]:
    item = _checked_excerpt(user, project, key, version)
    checks = check_selections(user, project, [(None, item.hit), *item.line_sources.items()])
    # 保留旧的演出协议，原句没有变化时不把同一句作为候选改写返回。
    for check in checks:
        if check.status == "verified":
            check.current = None
    return checks


ExcerptRequest = ExcerptWrite | RelinkSource | ExcerptReview | ExcerptUndo | LineReview | LineRewrite | CueRequest | TranslationRequest | PinReference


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


def _rewrite_line(old: Excerpt, data: LineRewrite):
    rows = list(_rows(old.text))
    if data.target in old.locked_lines or data.target >= len(rows):
        raise ValueError("台词不存在或已锁定")
    offset, current = rows[data.target]
    if not current.strip() or not data.text.strip():
        raise ValueError("请选择非空台词")
    links = old.line_sources.copy()
    if current == data.text:
        return old.text, links
    # 仅这句改为独立创作，保留其它句子的出处和每一处画面挂点。
    links.pop(data.target, None)
    return plan_patch(old.text, [(current, data.text)], offsets=[offset]).content, links


def save_excerpt(user: str, project: str, key: UUID, data: ExcerptRequest) -> Excerpt:
    def change(old: Excerpt | None) -> Excerpt:
        if isinstance(data, RelinkSource):
            if old is None:
                raise LookupError("未找到草稿")
            prior = _origin(old, data.line)
            if data.anchor.unit_id != prior.unit_id or data.anchor.matched != prior.matched:
                raise ValueError("只能重连同稿同文")
            hit = verify_anchor(user, project, data.anchor, excerpt=True)
            if prior == hit:
                return old
            # 仅重定位已有出处，不重排镜头、重算录音或占用上一次台词改编的恢复点。
            location = ({"hit": hit} if data.line is None else
                        {"line_sources": {**old.line_sources, data.line: hit}})
            return old.model_copy(update={**location, "version": old.version + 1})
        if isinstance(data, PinReference):
            if old is None:
                raise LookupError("未找到草稿")
            if data.operation == "clear" and old.reference is None:
                return old
            reference = StageReference.model_validate(old, from_attributes=True) if data.operation == "pin" else None
            return old.model_copy(update={"reference": reference, "version": old.version + 1})
        if isinstance(data, (CueRequest, TranslationRequest)):
            if old is None:
                raise LookupError("未找到草稿")
            content = tracks(old.text, old.branches if old.fork else [])
            if isinstance(data, TranslationRequest):
                if data.excerpt != key:
                    raise ValueError("请打开原改编核对译文")
                cues = review_translations(old.cues, content, old.speaker, data.edits)
            else:
                cues = update_cues(old.cues, content, old.speaker, data)
            if cues == old.cues:
                return old
            return Excerpt.model_validate({**old.model_dump(), "cues": cues, "version": old.version + 1})
        if isinstance(data, (ExcerptReview, ExcerptUndo, LineReview, LineRewrite)):
            if old is None:
                raise LookupError("未找到草稿")
            if (old.locked_lines or old.locked_frames) and not isinstance(data, (LineReview, LineRewrite)):
                raise ValueError("整段对照或恢复前请先解除台词和画面保护")
            if isinstance(data, (LineReview, LineRewrite)):
                hit, shots = old.hit, old.shots
                text, links = (_rewrite_line(old, data) if isinstance(data, LineRewrite)
                               else _merge_lines(user, project, old, data))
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
                "cues": align_cues(old.cues, tracks(old.text, old.branches), tracks(text, old.branches),
                                   precise=isinstance(data, (LineReview, LineRewrite))),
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
        if old and (old.locked_lines or old.locked_frames) and old.text != data.text:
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
        protected = data.locked_frames if data.locked_frames is not None else old.locked_frames if old else []
        if old and old.locked_frames:
            before = list(_protected_frames(old.shots, old.locked_frames))
            if before != list(_protected_frames(shots, old.locked_frames)):
                raise ValueError("改动会影响已保护的画面，请先单独保存解锁操作")
        previous_shots = old.previous_shots if old and old.shots == shots else None
        previous = old.previous if old else None
        previous_sources = old.previous_sources if old else {}
        if old and old.line_sources and old.text != data.text:
            previous = DialogueSnapshot(hit=old.hit, text=old.text)
            previous_shots = old.shots if shots == _unbound(old.shots) else None
            previous_sources = old.line_sources
        return Excerpt(id=key, version=data.version + 1, hit=hit, locked_lines=sorted(locked),
                       reference=old.reference if old else None,
                       cues=_saved_cues(old, data) if old else [],
                       shots=shots, previous_shots=previous_shots, locked_frames=sorted(protected),
                       line_sources=old.line_sources if old and old.text == data.text else {},
                       previous_sources=previous_sources, previous=previous,
                       intent=old.intent if old and "intent" not in data.model_fields_set else data.intent,
                       **data.model_dump(exclude={"anchor", "version", "detach_lines", "locked_lines", "locked_frames", "shots", "intent"}))

    return update_book(user, project, "excerpts.json", Excerpts, key, data.version, change)


def passage_impact(user_id: str, project: str, *, unit_id: str, body_digest: str, offset: int, length: int) -> PassageImpact:
    reference = PassageReference(unit_id=unit_id, body_digest=body_digest, offset=offset, length=length)
    result = inspect_passages(user_id, project, input=[reference]).items[0]
    if result == "unavailable":
        raise LookupError("原稿不可用")
    if result == "invalid":
        raise ValueError("选段超出正文范围")
    return result


def inspect_passages(user_id: str, project: str, *, input: list[dict | PassageReference]) -> ImpactPage:
    references = ImpactBatch(input=input).input
    positions: dict[str, list[int]] = {}
    for index, ref in enumerate(references):
        positions.setdefault(ref.unit_id, []).append(index)
    groups = {unit: [] for unit in positions}
    links = []
    legacy = {}
    for item in read_excerpts(user_id, project).items:
        for line, hit in [(None, item.hit), *item.line_sources.items()]:
            if hit.unit_id in groups:
                groups[hit.unit_id].append((len(links), hit))
                links.append((item, line))
            elif not hit.unit_id:
                legacy[hit.path] = legacy.get(hit.path, 0) + 1

    page = ImpactPage(items=["unavailable"] * len(references))
    for chapter in checked_chapters(user_id, project, groups):
        if not chapter.revision:
            continue
        for index in positions[chapter.unit]:
            ref = references[index]
            if chapter.digest != ref.body_digest:
                page.items[index] = PassageImpact(status="changed", revision=chapter.revision)
            elif ref.offset + ref.length > chapter.length:
                page.items[index] = "invalid"
            else:
                page.items[index] = _impact_at(ref, chapter, links, legacy.get(chapter.path, 0))
    return page


def _impact_at(ref: PassageReference, chapter: CheckedChapter,
               links: list[tuple[Excerpt, int | None]], unchecked: int) -> PassageImpact:
    result = PassageImpact(status="verified", revision=chapter.revision, unchecked=unchecked)
    grouped = {}
    for check in chapter.checks:
        hit = check.current
        if (check.status not in ("verified", "intact") or not hit or hit.body_digest != ref.body_digest
                or check.line is None):
            result.unchecked += 1
            continue
        left = max(ref.offset - hit.offset, 0)
        right = min(ref.offset + ref.length - hit.offset, len(hit.matched))
        if left >= right:
            continue
        item, line = links[check.line]
        if item.id not in grouped:
            grouped[item.id] = AdaptationUse(excerpt=str(item.id), version=item.version, source_line=hit.line,
                                             whole=False, lines=[], locked=[], rules=[])
        use = grouped[item.id]
        if line is None:
            use.whole = True
            use.source_line = hit.line
        else:
            use.lines.append(line + 1)
            if line in item.locked_lines:
                use.locked.append(line + 1)
        if not item.fork:
            continue
        for index, branch in enumerate(item.branches, 1):
            change = branch.consequence
            if not change:
                continue
            values = dict(cost=change.cost, reward=change.reward, event=change.event)
            if change.quest:
                values.update(quest=change.quest.name, requires=change.quest.requires, excludes=change.quest.excludes)
            for field, raw in values.items():
                name = raw.strip()
                # 改「银」也应提示「银钥匙」。仅命中名称自身与选区相交的出现位置。
                if name and hit.matched.find(name, max(0, left - len(name) + 1), right + len(name) - 1) >= 0:
                    rule = RuleUse(branch=index, field=field, name=name)
                    if rule not in use.rules:
                        use.rules.append(rule)
    for use in grouped.values():
        use.lines.sort()
        use.locked.sort()
    result.uses = list(grouped.values())
    return result
