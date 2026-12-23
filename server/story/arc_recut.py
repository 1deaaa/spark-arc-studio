"""选取已保存的完整场景，按作者顺序组合独立剧本。不修改项目或自动改写跳转。"""
from collections import Counter
from io import BytesIO
from typing import Literal
from zipfile import ZipFile, ZIP_DEFLATED

from pydantic import BaseModel, ConfigDict, Field

from story.arc_compatibility import inspect_arc
from story.arc_parser import iter_arc_declarations, iter_arc_objects
from story.conception import strip_conception_blocks
from story.manuscript import Identifier, MAX_BYTES
from story.passage import text_digest
from story.work_inventory import manuscript_paths, read_inventory_source, summarize_scene


class ScenePick(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    unit_id: Identifier
    revision: Identifier
    scene_index: int = Field(ge=0, description="原稿内场景序号，从零开始")


class ArcCutPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    scenes: list[ScenePick] = Field(min_length=1, max_length=256)


class SceneSpan(ScenePick):
    scene: str
    ref_id: str | None = Field(pattern="^[a-f0-9]{32}$")
    start: int = Field(ge=1)
    end: int = Field(ge=1)
    targets: list[str]


class CutScene(SceneSpan):
    output_line: int = Field(ge=1)


class CutIssue(BaseModel):
    code: Literal["duplicate", "missing", "replaced", "shared_ref", "joined", "invalid"]
    scene: str
    target: str | None = None


class CutReport(BaseModel):
    scenes: list[CutScene] = Field(max_length=256)
    issues: list[CutIssue]
    digest: str | None

    def matches(self, source: str, source_revision: str) -> bool:
        """仅检查重编稿和清单的对应关系，离线时不推断项目内原稿是否仍存在。"""
        if not self.scenes or self.digest != source_revision or any(i.code != "joined" for i in self.issues):
            return False
        headings = [(number, name) for number, kind, _, name in iter_arc_declarations(source) if kind == "title"]
        if headings != [(s.output_line, s.scene) for s in self.scenes]:
            return False
        next_line = 1
        for scene in self.scenes:
            if scene.output_line != next_line or scene.end < scene.start:
                return False
            next_line += scene.end - scene.start + 2
        return next_line == source.count("\n") + 2


def _read(user: str, project: str, unit: str, path: str | None = None):
    _, target, snapshot, _ = read_inventory_source(user, project, path, unit)
    if not target.lower().endswith(".arc"):
        raise ValueError("请选择剧本")
    inspection = inspect_arc(snapshot.content, track_lines=True)
    if inspection.issue:
        raise ValueError("请先检查原稿结构")
    lines = strip_conception_blocks(snapshot.content, preserve_lines=True, strict=True).split("\n")
    spans = []
    scenes = inspection.scenes
    for index, scene in enumerate(scenes):
        start = scene["source_line"]
        end = scenes[index + 1]["source_line"] - 1 if index + 1 < len(scenes) else len(lines)
        while end > start and not lines[end - 1].strip():
            end -= 1
        spans.append(SceneSpan(unit_id=unit, revision=snapshot.revision, scene_index=index,
                               scene=scene["scene"], ref_id=scene.get("ref_id"), start=start, end=end,
                               targets=summarize_scene(scene).targets))
    return spans, lines, scenes, len(snapshot.content.encode())


def scene_spans(user: str, project: str, unit: str) -> list[SceneSpan]:
    return _read(user, project, unit)[0]


def assemble(user: str, project: str, plan: ArcCutPlan) -> tuple[CutReport, str]:
    units = list(dict.fromkeys(pick.unit_id for pick in plan.scenes))
    paths = manuscript_paths(user, project, units, "arc")
    selected = {(pick.unit_id, pick.scene_index) for pick in plan.scenes}
    if len(selected) != len(plan.scenes):
        raise ValueError("不能重复选择同一场景")
    fragments = {}
    titles = {}
    size = 0
    for unit, path in zip(units, paths, strict=True):
        spans, lines, scenes, source_size = _read(user, project, unit, path)
        size += source_size
        if size > MAX_BYTES:
            raise ValueError("原稿总量超限")
        titles[unit] = Counter(span.scene for span in spans)
        for span, scene in zip(spans, scenes, strict=True):
            key = (unit, span.scene_index)
            if key in selected:
                refs = {item.ref_id for item in iter_arc_objects([scene]) if item.ref_id}
                fragments[key] = (span, lines[span.start - 1:span.end], refs)

    result = CutReport(scenes=[], issues=[], digest=None)
    output = []
    seen_refs = set()
    names = {}
    for pick in plan.scenes:
        part = fragments.get((pick.unit_id, pick.scene_index))
        if not part or part[0].revision != pick.revision:
            raise LookupError("原稿已变化")
        span, rows, refs = part
        if output:
            output.append("")
        result.scenes.append(CutScene(**span.model_dump(), output_line=len(output) + 1))
        if span.scene in names:
            result.issues.append(CutIssue(code="duplicate", scene=span.scene))
        if seen_refs.intersection(refs):
            result.issues.append(CutIssue(code="shared_ref", scene=span.scene))
        seen_refs.update(refs)
        names[span.scene] = span.unit_id
        output.extend(rows)

    for span in result.scenes:
        for target in span.targets:
            local = titles[span.unit_id][target]
            if target not in names:
                code = "missing"
            elif local > 1 or (local and names[target] != span.unit_id):
                # 被排除的本稿目标不能被另一稿的同名场景悄悄替代。
                code = "replaced"
            elif not local:
                code = "joined"
            else:
                continue
            result.issues.append(CutIssue(code=code, scene=span.scene, target=target))
    if any(issue.code != "joined" for issue in result.issues):
        return result, ""
    content = "\n".join(output) + "\n"
    if len(content.encode()) > 2_097_152:
        raise ValueError("新稿超出编辑容量")
    check = inspect_arc(content, require_local_targets=True)
    if check.issue or [s["scene"] for s in check.scenes] != [s.scene for s in result.scenes]:
        result.issues.append(CutIssue(code="invalid", scene=""))
        return result, ""
    result.digest = text_digest(content)
    return result, content


def preview_arc_cut(user_id: str, project: str, *, input: dict) -> CutReport:
    return assemble(user_id, project, ArcCutPlan.model_validate(input))[0]


def download_arc_cut(user: str, project: str, plan: ArcCutPlan, digest: str) -> bytes:
    report, content = assemble(user, project, plan)
    if not report.digest or digest != report.digest:
        raise LookupError("重编预览已变化")
    buffer = BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
        archive.writestr("story.arc", content)
        archive.writestr("sources.json", report.model_dump_json(indent=2))
    return buffer.getvalue()
