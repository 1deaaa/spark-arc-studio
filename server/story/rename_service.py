"""文件树同级改名。展示路径用于交互，提交核对实体版本并保留原文件名元数据。"""
import hashlib
import json
import os
from contextlib import ExitStack
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, BaseModel, Field

from core.json_state import save_json_file_atomic
from core.manuscript_lock import manuscript_lock
from core.project_private import private_folder
from core.text_revision import read_text_snapshot
from core.utils import get_project_path, get_project_stories_path
from story.rename_recovery import rename_identity
from story.file_naming import (
    STORY_META_MARKER, StoryRenameConflictError, batch_rename_story_directories_with_order,
    batch_rename_story_files, build_display_story_path, parse_story_filename, sanitize_story_display_name,
)


class RenameRequest(BaseModel):
    requestId: str = Field(pattern="^[a-f0-9]{32}$")
    projectName: str
    oldPath: str = Field(validation_alias=AliasChoices("oldPath", "sourcePath", "path"))
    newPath: str = Field(validation_alias=AliasChoices("newPath", "targetPath"))
    type: Literal["story", "folder"]
    expectedRevision: str = Field(pattern="^[0-9a-f]{64}$")


def folder_revision(path: str) -> str:
    info = os.stat(path)
    identity = (os.path.normcase(os.path.realpath(path)), info.st_dev, info.st_ino,
                getattr(info, "st_birthtime_ns", None))
    return hashlib.sha256(repr(identity).encode()).hexdigest()


def _split(path: str) -> tuple[str, str]:
    parts = path.split("/")
    if any(not part or part.startswith(".") or part != part.strip() or part.endswith(".")
           or any(c in part for c in '\\:*?"<>|\0\r\n') or STORY_META_MARKER in part for part in parts):
        raise ValueError("无效稿件名称")
    return "/".join(parts[:-1]), parts[-1]


def _paths(root: Path, data: RenameRequest) -> tuple[Path, Path, str]:
    parent, old = _split(data.oldPath)
    new_parent, new = _split(data.newPath)
    directory = root / parent
    if parent != new_parent or not directory.is_dir() or directory.resolve() != directory.absolute():
        raise ValueError("仅支持当前目录内改名")
    if data.type == "folder":
        source, target = directory / old, directory / new
        if not source.is_dir():
            raise StoryRenameConflictError("目录已变化")
        display = data.newPath
    else:
        entries = [p for p in directory.iterdir() if not p.name.startswith(".") and parse_story_filename(p.name)]
        matches = [p for p in entries if build_display_story_path(parent, p.name) == data.oldPath]
        if len(matches) != 1 or not matches[0].is_file():
            raise StoryRenameConflictError("无法唯一定位原稿")
        source = matches[0]
        suffix = source.suffix
        if new.lower().endswith((".arc", ".md")) and not new.lower().endswith(suffix.lower()):
            raise ValueError("改名不能改变稿件格式")
        if new.lower().endswith(suffix.lower()):
            new = new[:-len(suffix)]
        if not new or new.endswith(".") or new != sanitize_story_display_name(new):
            raise ValueError("无效展示名")
        # 原样保留未知版本的命名元数据。
        tail = source.name[len(source.stem.split(STORY_META_MARKER, 1)[0]):]
        target = directory / (new + tail)
        display = build_display_story_path(parent, target.name)
        if any(os.path.normcase(build_display_story_path(parent, p.name)) == os.path.normcase(display)
               for p in entries):
            raise StoryRenameConflictError("目标展示名已存在")
    if source.resolve() != source.absolute() or os.path.lexists(target):
        raise StoryRenameConflictError("目标已存在或原稿不可用")
    return source, target, display


def _finish(receipt: Path, data: RenameRequest, plan: dict, root: Path) -> dict:
    # 写回执前断开时，重试只核验目标，不重放改名。
    parent, _ = _split(data.oldPath)
    leaf = plan["leaf"]
    if Path(leaf).name != leaf or leaf.startswith("."):
        raise StoryRenameConflictError("回执路径无效")
    target = root / parent / leaf
    if not target.exists() or rename_identity(target) != plan["identity"]:
        raise StoryRenameConflictError("请刷新确认改名结果")
    revision = folder_revision(str(target)) if data.type == "folder" else read_text_snapshot(str(target)).revision
    result = {"success": True, "filename": plan["display"], "revision": revision}
    save_json_file_atomic(str(receipt), {"request": data.model_dump(), "result": result})
    return result


def rename_story(user: str, data: RenameRequest) -> dict:
    project = data.projectName
    root = Path(get_project_stories_path(user, project))
    folder = private_folder(user, project, "renames")
    # 同一请求号只接受一个目标，重发只返回原回执，旧请求不重新执行移动。
    receipt = folder / (data.requestId + ".json")
    with manuscript_lock(str(folder), "review"):
        if private_folder(user, project, "renames") != folder:
            raise StoryRenameConflictError("项目已变化")
        if receipt.exists():
            saved = json.loads(receipt.read_bytes())
            if saved["request"] != data.model_dump():
                raise StoryRenameConflictError("该编号已有不同的改名请求")
            if "result" in saved:
                return saved["result"]
            return _finish(receipt, data, saved["plan"], root)
        source, target, display = _paths(root, data)
        pair = [(str(source), str(target))]
        with ExitStack() as locks:
            if data.type == "story":
                for name in sorted((str(source), str(target)), key=os.path.normcase):
                    locks.enter_context(manuscript_lock(name, "text"))
                base = read_text_snapshot(str(source)).revision
            else:
                base = folder_revision(str(source))
            if base != data.expectedRevision:
                raise StoryRenameConflictError("稿件或目录已变化")
            plan = {"leaf": target.name, "display": display, "identity": rename_identity(source)}
            save_json_file_atomic(str(receipt), {"request": data.model_dump(), "plan": plan})
            if data.type == "folder":
                batch_rename_story_directories_with_order(
                    pair, stories_path=str(root),
                    order_path=str(Path(get_project_path(user, project)) / "stories_order.json"),
                    order_rename_map={source.name: target.name},
                )
            else:
                batch_rename_story_files(pair, stories_path=str(root))
            return _finish(receipt, data, plan, root)
