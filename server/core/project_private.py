"""将个人状态绑定到实际项目目录，同名重建时撤销旧关联。"""
import hashlib
import json
from pathlib import Path
from typing import Literal

from core.utils import get_project_path, get_user_projects_root


def private_folder(user: str, project: str, domain: Literal["changes", "notes", "renames", "restore", "compose"]) -> Path:
    root = Path(get_project_path(user, project))
    if not root.is_dir() or root.resolve() != root.absolute():
        raise LookupError("项目不存在")
    info = root.stat()
    # 保持旧审批记录的键算法，避免升级后丢失未处理提案。
    identity = [user, str(root), info.st_dev, info.st_ino, getattr(info, "st_birthtime_ns", None)]
    digest = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    return Path(get_user_projects_root(user)).parent / ".sparkarc" / domain / digest
