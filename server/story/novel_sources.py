"""按稿件身份和正文快照核对选段，供改编、批注和修订共用。"""
from typing import Literal

from pydantic import BaseModel

from story.work_inventory import Manuscript
from story.work_search import SearchHit, build_hit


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
        current = build_hit(manuscript, revision, body, hit.offset, hit.offset + len(hit.matched), digest)
        return SourceCheck(**info, status="verified", current=current)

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


class SourceMatches(BaseModel):
    items: list[SearchHit]
    more: bool


def _read_source(user: str, project: str, unit: str, path: str):
    import posixpath
    from story.file_naming import parse_story_filename
    from story.novel_parser import parse_novel_document
    from story.passage import text_digest
    from story.work_inventory import read_inventory_source

    _, _, snapshot, _ = read_inventory_source(user, project, path, unit)
    body = parse_novel_document(snapshot.content)["body"]
    meta = parse_story_filename(posixpath.basename(path))
    manuscript = Manuscript(path=path, unit_id=unit, title=meta["display_name"], format="novel",
                            chapter_num=meta["chapter_num"], scene_num=meta["scene_num"])
    return manuscript, snapshot.revision, body, text_digest(body)


def exact_sources(user: str, project: str, hit: SearchHit, start: int, revision: str | None) -> SourceMatches:
    from story.novel_notes import NoteConflict
    from story.work_inventory import selected_manuscripts

    unit = hit.unit_id
    if not unit or not hit.body_digest or not hit.matched.strip():
        raise ValueError("缺少原稿身份或原句")
    entry = selected_manuscripts(user, project, {unit}, "novel").get(unit)
    if not entry or entry[1] > 2 * 1024 * 1024:
        raise LookupError("原稿不可用")
    manuscript, current, body, digest = _read_source(user, project, unit, entry[0])
    if (start or revision) and revision != current:
        raise NoteConflict()
    items = []
    # 保留重叠命中，翻页从上次命中的下一个字符开始，不按原行号猜测。
    while (left := body.find(hit.matched, start)) >= 0:
        if len(items) == 5:
            return SourceMatches(items=items, more=True)
        items.append(build_hit(manuscript, current, body, left, left + len(hit.matched), digest))
        start = left + 1
    return SourceMatches(items=items, more=False)


def check_selections(user: str, project: str, selections: list[tuple[int | None, SearchHit]]) -> list[SourceCheck]:
    groups: dict[str, list[tuple[int | None, SearchHit]]] = {}
    results = []
    for line, hit in selections:
        if not hit.unit_id or not hit.body_digest:
            results.append(SourceCheck(line=line, status="legacy"))
        else:
            groups.setdefault(hit.unit_id, []).append((line, hit))

    for chapter in checked_chapters(user, project, groups):
        results.extend(chapter.checks)
    return results


class CheckedChapter(BaseModel):
    unit: str
    path: str | None = None
    revision: str | None = None
    digest: str | None = None
    length: int = 0
    checks: list[SourceCheck]


def checked_chapters(user: str, project: str, groups: dict[str, list[tuple[int | None, SearchHit]]]):
    """每稿只读一次。请求选段和已存改编按同一份正文校验，处理完一章即可释放正文。"""
    import posixpath
    from story.file_naming import build_display_story_path
    from story.work_inventory import selected_manuscripts

    paths = selected_manuscripts(user, project, set(groups), "novel") if groups else {}
    for unit, links in groups.items():
        entry = paths.get(unit)
        if entry and entry[1] <= 2 * 1024 * 1024:
            path, _ = entry
            try:
                manuscript, revision, body, digest = _read_source(user, project, unit, path)
            except (OSError, LookupError, ValueError):
                pass
            else:
                display = build_display_story_path(*posixpath.split(path))
                checks = [_check_selection(line, hit, manuscript, display, revision, body, digest)
                          if hit.body_digest else SourceCheck(line=line, status="legacy") for line, hit in links]
                yield CheckedChapter(unit=unit, path=path, revision=revision, digest=digest,
                                     length=len(body), checks=checks)
                continue
        status = "unavailable" if unit in paths else "missing"
        yield CheckedChapter(unit=unit, checks=[SourceCheck(line=line, status=status) for line, _ in links])
