"""共享剧本与 SQLite 发布使用同一批经检查的场景。"""
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .arc_compatibility import inspect_arc
from .arc_parser import iter_arc_declarations
from .conception import strip_conception_blocks
from .file_naming import list_story_files
from .work_inventory import PublicationCheck, SourceProblem
from .scene_models import SceneModel, scene_models_from_payload


class RuntimeSourceError(ValueError):
    def __init__(self, path: str, line: int, scene: str, reason: str):
        self.path, self.line, self.scene, self.reason = path, line, scene, reason
        self.problem = SourceProblem(path=path, line=line, scene=scene, reason=reason)
        super().__init__(f"{path} · {line} · {scene or '—'} · {reason}")


@dataclass
class RuntimeFile:
    path: str
    metadata: dict
    scenes: list[SceneModel]
    ignored_lines: list[int]


# 老版运行库约定忽略这些视觉指令。仅在运行库投影时逐行消隐，原稿仍按只读规则处理。
_LEGACY_VISUAL = re.compile(
    r"^(?:(?i:@presentation)\b.*|@(?:web|act)\s+(?i:bg|sprite):[^<]+)$"
)


def _read(path: Path, relative: str):
    try:
        if path.resolve() != path.absolute():
            raise RuntimeSourceError(relative, 1, "", "请使用项目内的普通文件")
        raw = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise RuntimeSourceError(relative, 1, "", "请核对文件可读性与 UTF-8 编码") from exc
    lines = raw.split("\n")
    ignored = []
    for index, line in enumerate(strip_conception_blocks(raw, preserve_lines=True).split("\n")):
        if _LEGACY_VISUAL.match(line.strip()):
            ignored.append(index + 1)
            lines[index] = ""
    return "\n".join(lines), ignored


def runtime_files(stories: str, chr_map: dict | None = None, *, existing=()):
    """逐份生成待发布场景，消费完毕才能提交，跨文件引用必须在整部作品中唯一。"""
    from .rename_recovery import pending_rename

    if pending_rename(stories):
        raise RuntimeSourceError("", 1, "", "请先核对未完成的改名")
    titles = Counter(existing)
    jumps = []
    try:
        entries = list_story_files(stories, file_format="arc", strict=True)
    except (OSError, ValueError) as exc:
        raise RuntimeSourceError("", 1, "", "请检查正文目录及访问权限") from exc
    if not entries:
        raise RuntimeSourceError("", 1, "", "未找到可发布的 ARC 剧本")
    for relative, absolute, metadata in entries:
        if not metadata:
            raise RuntimeSourceError(relative, 1, "", "请核对剧本文件名")
        source, ignored = _read(Path(absolute), relative)
        inspection = inspect_arc(source, chr_map=chr_map)
        scene = ""
        for number, kind, origin, target in iter_arc_declarations(
                strip_conception_blocks(source, preserve_lines=True)):
            if inspection.issue and number > inspection.issue.line:
                break
            if kind == "title":
                scene = target
            elif kind == "jump":
                jumps.append((relative, number, origin, target))
        if inspection.issue:
            raise RuntimeSourceError(relative, inspection.issue.line, scene, inspection.reason)
        if not inspection.scenes:
            raise RuntimeSourceError(relative, 1, "", "未找到场景，请添加以 # 开头的场景标题")
        models = scene_models_from_payload(inspection.scenes)
        titles.update(model.name for model in models)
        yield RuntimeFile(relative, metadata, models, ignored)

    for relative, number, origin, target in jumps:
        if titles[target] != 1:
            issue = "不存在" if not titles[target] else "重名"
            raise RuntimeSourceError(relative, number, origin, f"跳转目标「{target}」{issue}，请核对场景标题")


def check_publication(user_id: str, project: str) -> PublicationCheck:
    """只检查已保存剧本，完整消费迭代器以核对跨稿跳转。"""
    from core.utils import get_project_stories_path

    report = PublicationCheck(files_checked=0, scenes_checked=0, ignored_visuals={}, problem=None)
    try:
        for file in runtime_files(get_project_stories_path(user_id, project)):
            report.files_checked += 1
            report.scenes_checked += len(file.scenes)
            if file.ignored_lines:
                report.ignored_visuals[file.path] = file.ignored_lines
    except RuntimeSourceError as error:
        report.problem = error.problem
    return report
