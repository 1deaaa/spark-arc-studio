"""保留清单涉及章节的旧称句摘要。比对只供作者查阅，不改变任何审阅决定。"""
from collections import Counter, defaultdict
from itertools import islice
from pathlib import Path

from pydantic import BaseModel, Field

from story.file_naming import parse_story_filename
from story.novel_notes import Anchor
from story.novel_parser import parse_novel_document
from story.passage import text_digest
from story.work_inventory import read_inventory_source
from story.work_search import search_manuscripts


class ChapterEvidence(BaseModel):
    unit_id: str
    revision: str
    signatures: dict[int, str] = Field(max_length=2000)


def _signatures(body: str, word: str, limit: int) -> dict[int, str] | None:
    from agents.text_search import compile_search_pattern, escape_search_literal, iter_search_matches
    from core.file_ingest.chunking import TokenTextSplitter

    pattern = compile_search_pattern(escape_search_literal(word))
    hits = list(islice(iter_search_matches(pattern, body), limit + 1))
    if len(hits) > limit:
        return None
    # 扫描一次句界，避免在反复出现的长段中逐条回扫。同句多处命中共用摘要。
    marks = {}
    ends = (m.end() for m in TokenTextSplitter.SENTENCE_ENDINGS.finditer(body))
    left, right = 0, next(ends, len(body))
    previous = None
    for hit in hits:
        start, end = hit.span()
        while right <= start:
            left, right = right, next(ends, len(body))
        if previous is None or start >= previous[1]:
            begin = max(left, body.rfind("\n", left, start) + 1)
            stop = body.find("\n", end, right)
            stop = max(end, right if stop < 0 else stop)
            previous = begin, stop, text_digest(body[begin:stop].strip())
        marks[start] = previous[2]
    return marks


def collect_evidence(user: str, project: str, word: str, anchors: list[Anchor]) -> dict[str, ChapterEvidence]:
    # 大清单仍可正常保存。仅整章记录，超过预算或版本已变的章回退为人工核对。
    chapters = defaultdict(list)
    for anchor in anchors:
        chapters[anchor.path].append(anchor)
    result = {}
    remaining, budget = 2000, 2_097_152
    for path, rows in islice(chapters.items(), 64):
        if remaining <= 0 or budget <= 0:
            break
        first = rows[0]
        if not first.unit_id or any(row.unit_id != first.unit_id or row.revision != first.revision for row in rows):
            continue
        try:
            _, target, snapshot, unit = read_inventory_source(user, project, path, first.unit_id)
            meta = parse_story_filename(Path(target).name)
            if not meta or meta["format"] != "novel" or snapshot.revision != first.revision:
                continue
            budget -= len(snapshot.content)
            if budget < 0:
                break
            body = parse_novel_document(snapshot.content)["body"]
            signatures = _signatures(body, word, remaining)
        except (ValueError, LookupError, OSError, RecursionError):
            continue
        if not signatures or not unit or any(row.offset not in signatures for row in rows):
            continue
        result[path] = ChapterEvidence(unit_id=unit, revision=snapshot.revision, signatures=signatures)
        remaining -= len(signatures)
    return result


def _compare(old: dict[int, str], current: dict[int, str]) -> dict[int, str]:
    before, now = Counter(old.values()), Counter(current.values())
    retained = before <= now
    places = {digest: (i, offset) for i, (offset, digest) in enumerate(sorted(old.items()))}
    changes = {}
    for i, (offset, digest) in enumerate(sorted(current.items())):
        if now[digest] > 1 or before[digest] > 1:
            changes[offset] = "repeated"
        elif digest in places:
            changes[offset] = "same" if places[digest] == (i, offset) else "shifted"
        elif retained:
            changes[offset] = "added"
    return changes


def scan_history(user: str, project: str, word: str, history: dict[str, ChapterEvidence], cursor: str):
    page = search_manuscripts(user, project, query=word, scope="novel", cursor=cursor, limit=20)
    result = page.model_dump()
    anchors = [Anchor(**hit.model_dump(include=set(Anchor.model_fields))) for hit in page.items
               if (old := history.get(hit.path)) and old.unit_id == hit.unit_id and old.revision != hit.revision]
    fresh = collect_evidence(user, project, word, anchors)
    changes = {path: _compare(history[path].signatures, chapter.signatures) for path, chapter in fresh.items()}
    for row in result["items"]:
        if kind := changes.get(row["path"], {}).get(row["offset"]):
            row["comparison"] = kind
    return result
