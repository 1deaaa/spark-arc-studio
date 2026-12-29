"""管理员迁移前的只读盘点。清单仅陈述检查范围，不承诺数据已经备份。"""
import os
import stat
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError


class DatabaseCheck(BaseModel):
    backend: Literal["sqlite", "postgresql", "other", "unknown"]
    status: Literal["readable", "unavailable", "inactive"]


class Volume(BaseModel):
    status: Literal["listed", "missing", "partial", "unavailable"] = "listed"
    files: int = 0
    bytes: int = 0
    index_files: int = 0
    index_bytes: int = 0


class BackupInventory(BaseModel):
    format: Literal["sparkarc.backup-inventory.v1"] = "sparkarc.backup-inventory.v1"
    checked_at: datetime
    platform: DatabaseCheck
    matchbox: DatabaseCheck
    key: Literal["configured", "not_found", "unavailable"]
    site: Volume
    works: Volume
    shares: Volume
    component: Volume


def check_database(engine: Engine | None, column) -> DatabaseCheck:
    if engine is None:
        return DatabaseCheck(backend="unknown", status="inactive")
    dialect = engine.dialect.name
    result = DatabaseCheck(backend=dialect if dialect in ("sqlite", "postgresql") else "other",
                           status="unavailable")
    # SQLite 连接缺失的文件可能创建空库。这里仅探测已经存在的普通文件。
    try:
        if dialect == "sqlite":
            file = engine.url.database
            if not file or not Path(file).is_file():
                return result
        with engine.connect() as connection:
            connection.execute(select(column).limit(0)).close()
        result.status = "readable"
    except (OSError, SQLAlchemyError):
        pass
    return result


def _directory(info: os.stat_result) -> bool:
    # Windows 目录联接点也不能追踪到卷外。
    return stat.S_ISDIR(info.st_mode) and not (
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def inventory_volume(root: Path, *, works: bool = False, limit: int = 50_000) -> Volume:
    """仅统计普通文件的元数据。链接、不可读目录和超过扫描上限的范围不计入。"""
    result = Volume()
    try:
        root_info = root.lstat()
    except FileNotFoundError:
        return Volume(status="missing")
    except OSError:
        return Volume(status="unavailable")
    if not _directory(root_info):
        return Volume(status="unavailable")
    stack = [(root, False)]
    while stack:
        folder, index = stack.pop()
        try:
            with os.scandir(folder) as entries:
                for item in entries:
                    limit -= 1
                    if limit < 0:
                        result.status = "partial"
                        return result
                    try:
                        info = item.stat(follow_symlinks=False)
                    except OSError:
                        result.status = "partial"
                        continue
                    if _directory(info):
                        # 只把项目根下已知的派生索引单列，同名素材目录仍计入作品。
                        parts = folder.relative_to(root).parts
                        derived = (works and len(parts) == 3 and parts[1] == "projects"
                                   and item.name in {".graphrag", ".vector_index_lancedb"})
                        stack.append((Path(item.path), index or derived))
                    elif stat.S_ISREG(info.st_mode):
                        result.files += 1
                        result.bytes += info.st_size
                        if index:
                            result.index_files += 1
                            result.index_bytes += info.st_size
                    else:
                        result.status = "partial"
        except OSError:
            result.status = "unavailable" if folder == root else "partial"
    return result


def site_inventory() -> BackupInventory:
    from core import utils
    from core.models import BASE_DIR, User, user_engine
    from llm.agen_matchbox import matchbox
    from llm.agen_matchbox.env_utils import probe_saved_var
    from llm.agen_matchbox.models import LLMPlatform
    from llm.agen_matchbox.paths import get_mgr_home

    manager = matchbox(required=False)
    try:
        key = "configured" if probe_saved_var("LLM_KEY") else "not_found"
    except (OSError, UnicodeError):
        key = "unavailable"
    return BackupInventory(
        checked_at=datetime.now(timezone.utc),
        platform=check_database(user_engine, User.id),
        matchbox=check_database(manager.engine if manager is not None else None, LLMPlatform.id),
        key=key,
        site=inventory_volume(Path(BASE_DIR) / "data"),
        works=inventory_volume(Path(utils.USERDATA_ROOT), works=True),
        shares=inventory_volume(Path(utils.SHARES_DIR)),
        component=inventory_volume(get_mgr_home()),
    )
