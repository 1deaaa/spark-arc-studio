"""项目内稿件身份。改名沿用文件实体，原子保存前登记替换关系。"""
import hashlib
import json
import os
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from core.json_state import save_json_file_atomic
from core.manuscript_lock import manuscript_lock
from core.project_private import private_folder
from core.utils import managed_manuscript_project, verify_bound_project


Key = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class UnitIndex(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    replacements: dict[Key, tuple[Key, Key]]

    @classmethod
    def read(cls, path: Path):
        if path.absolute() != path.resolve():
            raise PermissionError("稿件身份目录不可用")
        try:
            return cls.model_validate_json(path.read_bytes())
        except FileNotFoundError:
            return cls(replacements={})

    def lookup(self) -> dict[str, str]:
        result = {}
        for unit, pair in self.replacements.items():
            for key in pair:
                if key in result:
                    raise ValueError("稿件身份记录存在冲突")
                result[key] = unit
        return result


def manuscript_file_key(instance: str, info: os.stat_result) -> str | None:
    if not info.st_ino or info.st_nlink != 1:
        return None
    # 移动会改变路径和 ctime。加入写入时间与长度，避免通常的文件号复用。
    identity = [instance, info.st_dev, info.st_ino, info.st_mtime_ns, info.st_size]
    return hashlib.sha256(json.dumps(identity).encode()).hexdigest()


class ManuscriptIdentities:
    def __init__(self, user: str, project: str):
        self.scope = user, project
        folder = private_folder(user, project, "units")
        self.instance = folder.name
        self.path = folder / "index.json"
        self.stamp = self._stamp()
        self.index = UnitIndex.read(self.path)
        self.lookup = self.index.lookup()

    def _stamp(self):
        try:
            info = self.path.stat()
            return info.st_ino, info.st_mtime_ns, info.st_size
        except FileNotFoundError:
            return None

    def verify_current(self):
        # 清单扫描期间若发生替换，不把新文件的临时实体键当作永久身份返回。
        if self.stamp != self._stamp() or self.path.parent != private_folder(*self.scope, "units"):
            raise LookupError("稿件已变化，请重新读取清单")

    def identify(self, info: os.stat_result) -> str | None:
        key = manuscript_file_key(self.instance, info)
        return self.lookup.get(key, key) if key else None


def prepare_manuscript_replacement(path: Path, temporary: Path, original: os.stat_result) -> None:
    """持有正文锁时调用。先登记两端，进程在替换前后退出均可按存在的实体读回。"""
    scope = managed_manuscript_project(path)
    if not scope:
        return
    folder = private_folder(*scope, "units")
    with manuscript_lock(str(folder), "units"):
        verify_bound_project()
        identities = ManuscriptIdentities(*scope)
        if identities.instance != folder.name:
            raise LookupError("项目已更换")
        previous = manuscript_file_key(identities.instance, original)
        replacement = manuscript_file_key(identities.instance, temporary.stat())
        if not previous or not replacement:
            return
        unit = identities.lookup.get(previous, previous)
        if replacement == previous or replacement in identities.lookup:
            raise ValueError("无法唯一确定替换稿件身份")
        identities.index.replacements[unit] = (previous, replacement)
        save_json_file_atomic(str(identities.path), identities.index.model_dump())
