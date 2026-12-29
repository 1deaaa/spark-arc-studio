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


def _other_chapters(user: str, project: str, word: str, history: dict[str, ChapterEvidence],
                    fresh: dict[str, ChapterEvidence]) -> dict[tuple[str, int], tuple[str, str | None]]:
    """按旧清单找来源，再核对原章。仅提示可能搬动，不认定未纳入清单的章节历史。"""
    origins = defaultdict(list)
    for path, chapter in history.items():
        for digest in chapter.signatures.values():
            origins[digest].append(path)
    targets = Counter(digest for chapter in fresh.values() for digest in chapter.signatures.values())
    candidates = defaultdict(list)
    result = {}
    for path, chapter in fresh.items():
        old = history.get(path)
        existing = set(old.signatures.values()) if old else set()
        for offset, digest in chapter.signatures.items():
            sources = origins.get(digest)
            if not sources or digest in existing:
                continue
            if len(sources) != 1 or targets[digest] > 1:
                result[path, offset] = ("repeated", None)
                continue
            source = sources[0]
            if history[source].unit_id != chapter.unit_id:
                candidates[source].append((path, offset, digest))

    # 原章可能已没有旧称，不会出现在检索页中。只为可能的来源补读，逐章复用。
    budget = 2_097_152
    for source, rows in candidates.items():
        if source in fresh:
            present = set(fresh[source].signatures.values())
        else:
            if budget <= 0:
                break
            try:
                _, _, snapshot, _ = read_inventory_source(user, project, source, history[source].unit_id)
                budget -= len(snapshot.content)
                if budget < 0:
                    break
                body = parse_novel_document(snapshot.content)["body"]
                signatures = _signatures(body, word, 2000)
                if signatures is None:
                    continue
                present = set(signatures.values())
            except (ValueError, LookupError, OSError, RecursionError):
                continue
        for path, offset, digest in rows:
            result[path, offset] = ("repeated", None) if digest in present else ("relocated", source)
    return result


def scan_history(user: str, project: str, word: str, history: dict[str, ChapterEvidence], cursor: str):
    page = search_manuscripts(user, project, query=word, scope="novel", cursor=cursor, limit=20)
    result = page.model_dump()
    if not history:
        return result
    anchors = [Anchor(**hit.model_dump(include=set(Anchor.model_fields))) for hit in page.items
               if (old := history.get(hit.path)) is None or
               (old.unit_id == hit.unit_id and old.revision != hit.revision)]
    # 预算优先保留已有章节的本章比较，其次才探索未记录的新章节。
    anchors.sort(key=lambda anchor: anchor.path not in history)
    fresh = collect_evidence(user, project, word, anchors)
    changes = {path: _compare(history[path].signatures, chapter.signatures) for path, chapter in fresh.items() if path in history}
    others = _other_chapters(user, project, word, history, fresh)
    for row in result["items"]:
        # 只返回当前命中的句子标识，供作者跨页对照。旧章证据必须仍对应同一版原稿。
        evidence = fresh.get(row["path"]) or history.get(row["path"])
        if evidence and evidence.unit_id == row["unit_id"] and evidence.revision == row["revision"]:
            if signature := evidence.signatures.get(row["offset"]):
                row["sentence_key"] = signature
        if match := others.get((row["path"], row["offset"])):
            row["comparison"], source = match
            if source:
                row["previous_chapter"] = source
        elif kind := changes.get(row["path"], {}).get(row["offset"]):
            row["comparison"] = kind
    return result
