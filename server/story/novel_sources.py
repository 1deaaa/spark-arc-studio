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


def check_selections(user: str, project: str, selections: list[tuple[int | None, SearchHit]]) -> list[SourceCheck]:
    import posixpath
    from story.file_naming import build_display_story_path, parse_story_filename
    from story.novel_parser import parse_novel_document
    from story.passage import text_digest
    from story.work_inventory import selected_manuscripts, read_inventory_source

    groups: dict[str, list[tuple[int | None, SearchHit]]] = {}
    results = []
    for line, hit in selections:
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
