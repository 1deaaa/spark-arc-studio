"""将个人状态绑定到实际项目目录，同名重建时撤销旧关联。"""
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Literal
from uuid import uuid4

from core.json_state import save_json_file_atomic
from core.manuscript_lock import manuscript_lock
from core.utils import get_project_path, get_user_projects_root, project_instance_key


WORK_MARKER = ".sparkarc-work.json"


def _lineage_file(user: str, root: Path, marker: Path) -> Path:
    # 项目文件不能指定私有目录。仅在当前账号下查找与目录实体和本地标记同时匹配的记录。
    if marker.resolve() != marker.absolute() or not marker.is_file() or marker.stat().st_size > 256:
        raise ValueError("作品标记不可用")
    token = json.loads(marker.read_bytes())
    if not isinstance(token, str) or not re.fullmatch("[0-9a-f]{32}", token):
        raise ValueError("作品标记无效")
    return _lineage_path(user, root, token)


def _lineage_path(user: str, root: Path, token: str) -> Path:
    info = root.stat()
    witness = [user, info.st_dev, info.st_ino, getattr(info, "st_birthtime_ns", None), token]
    key = hashlib.sha256(json.dumps(witness).encode()).hexdigest()
    return Path(get_user_projects_root(user)).parent / ".sparkarc" / "lineage" / (key + ".json")


def _work_key(user: str, project: str, instance: str) -> str:
    root = Path(get_project_path(user, project))
    marker = root / WORK_MARKER
    if not os.path.lexists(marker):
        return instance
    path = _lineage_file(user, root, marker)
    if path.resolve() != path.absolute():
        raise ValueError("作品关联路径不可用")
    key = json.loads(path.read_bytes())
    if not isinstance(key, str) or not re.fullmatch("[0-9a-f]{64}", key):
        raise ValueError("作品关联无效")
    return key


def rename_project_directory(user: str, project: str, new_name: str) -> None:
    """先持久化原身份，再更名。中途退出时原路径和新路径都能解析到同一作品。"""
    root = Path(get_project_path(user, project))
    target = Path(get_project_path(user, new_name))
    instance = project_instance_key(user, project)
    with manuscript_lock(str(root), "rename"):
        if os.path.lexists(target) or project_instance_key(user, project) != instance:
            raise FileExistsError("项目或目标已变化")
        marker = root / WORK_MARKER
        if not os.path.lexists(marker):
            token = uuid4().hex
            path = _lineage_path(user, root, token)
            if path.resolve() != path.absolute():
                raise ValueError("作品关联路径不可用")
            save_json_file_atomic(str(path), instance)
            save_json_file_atomic(str(marker), token)
        _work_key(user, project, instance)
        if project_instance_key(user, project) != instance:
            raise LookupError("项目已变化")
        os.rename(root, target)


def private_folder(user: str, project: str,
                   domain: Literal["changes", "notes", "renames", "restore", "compose", "units"]) -> Path:
    digest = project_instance_key(user, project)
    if domain in {"notes", "units"}:
        digest = _work_key(user, project, digest)
    return Path(get_user_projects_root(user)).parent / ".sparkarc" / domain / digest


def series_shelf_path(user: str) -> Path:
    """书架快照属于当前账号，不放入任一项目的文件树或对外导出范围。"""
    path = Path(get_user_projects_root(user)).parent / ".sparkarc" / "series-shelf.json"
    if path.resolve() != path.absolute() or path.is_symlink():
        raise OSError("设定书架路径不可用")
    return path
