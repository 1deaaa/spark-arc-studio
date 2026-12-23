"""只按作者选择的已保存章节重编，发布和原稿导入共用一套规则。"""
from core.text_revision import read_manuscript_snapshot
from story.file_naming import resolve_manuscript
from story.manuscript import (
    MAX_BYTES, ChapterRange, Layout, Preview, RecutPlan, RecutReport, SourceSpan, import_manuscript,
)
from story.novel_parser import parse_novel_document
from story.work_inventory import manuscript_paths


def recut(user_id: str, project: str, request: RecutPlan, approval: str | None = None) -> Preview:
    """将已保存的可见正文按选择顺序串接，再沿用原稿导入的分章和发布流程。"""
    paths = manuscript_paths(user_id, project, request.units, "novel")
    spans = []
    bodies = []
    first = 1
    size = 0
    for unit, path in zip(request.units, paths, strict=True):
        target = resolve_manuscript(user_id, project, path, exact=True)
        snapshot, _ = read_manuscript_snapshot(user_id, project, target, unit_id=unit)
        body = parse_novel_document(snapshot.content)["body"]
        if not body:
            raise ValueError("所选章节缺少可见正文")
        size += len(body.encode()) + int(bool(bodies))
        if size > MAX_BYTES:
            raise ValueError("合并后超过原稿容量")
        bodies.append(body)
        end = first + len(body.splitlines()) - 1
        spans.append(SourceSpan(unit_id=unit, revision=snapshot.revision, start=first, end=end))
        first = end + 1
    layout = Layout(encoding="utf-8", starts=request.starts if request.starts is not None else
                    [span.start for span in spans], order=request.order)
    return import_manuscript(user_id, project, "\n".join(bodies).encode(), ".md", layout, approval, spans=spans)


def preview_recut(user_id: str, project: str, *, input: dict) -> RecutReport:
    """外部读取仅提供范围和版本，不返回正文、标题或确认凭据。"""
    result = recut(user_id, project, RecutPlan.model_validate(input))
    return RecutReport(lines=result.lines, duplicate=result.duplicate,
                       chapters=[ChapterRange(start=c.start, end=c.end, sources=c.sources) for c in result.chapters])
