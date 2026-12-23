"""将个人状态绑定到实际项目目录，同名重建时撤销旧关联。"""
from pathlib import Path
from typing import Literal

from core.utils import get_user_projects_root, project_instance_key


def private_folder(user: str, project: str,
                   domain: Literal["changes", "notes", "renames", "restore", "compose", "units"]) -> Path:
    digest = project_instance_key(user, project)
    return Path(get_user_projects_root(user)).parent / ".sparkarc" / domain / digest
