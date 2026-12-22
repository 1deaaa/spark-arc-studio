"""受管项目的改名日志。恢复只搬回可核验的同一对象，不用历史副本覆盖新稿。"""
import hashlib
import json
import os
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from core import utils
from core.json_state import save_json_file_atomic
from core.manuscript_lock import manuscript_lock


class RecoveryConflict(Exception):
    pass


class Move(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    source: str
    target: str
    temporary: str
    identity: str


class Journal(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str = Field(pattern="^[a-f0-9]{32}$")
    moves: list[Move] = Field(min_length=1)
    before: str | None
    after: str | None


def _digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def rename_identity(path: Path) -> str:
    info = path.stat()
    if not info.st_ino or path.resolve() != path.absolute():
        raise RecoveryConflict("无法确定稿件身份")
    key = [info.st_dev, info.st_ino]
    if path.is_file():
        # Windows 复用旧文件名时，创建时间可能继承自前一个同名文件。
        with path.open("rb") as handle:
            digest = hashlib.file_digest(handle, "sha256").hexdigest()
        key.extend([info.st_size, info.st_mtime_ns, digest])
    elif not path.is_dir():
        raise RecoveryConflict("只支持普通稿件和目录")
    return _digest(key)


def _location(root: Path) -> Path | None:
    data = Path(utils.USERDATA_ROOT).resolve()
    if not root.is_relative_to(data):
        return None
    # 日志独立于作品导出，项目或正文目录被重建后旧日志不再生效。
    key = _digest([root.relative_to(data).as_posix(), rename_identity(root.parent), rename_identity(root),
                   getattr(root.parent.stat(), "st_birthtime_ns", None), getattr(root.stat(), "st_birthtime_ns", None)])
    return data / ".recovery" / "rename" / (key + ".json")


def _order(path: Path) -> str:
    try:
        return _digest(json.loads(path.read_bytes()))
    except FileNotFoundError:
        return _digest({})


def _relative(root: Path, name: str) -> str:
    path = Path(name)
    if path.resolve() != path.absolute():
        raise RecoveryConflict("路径已变化")
    return path.relative_to(root).as_posix()


@contextmanager
def record_moves(stories_path: str | None, plan: list[tuple[str, str, str]], order_update: tuple[str, dict] | None):
    """顺序清单锁先于改名锁持有，进程退出会保留已刷盘的日志。"""
    root = Path(stories_path).absolute() if stories_path else None
    path = _location(root) if root else None
    if not path:
        yield None
        return
    with manuscript_lock(str(path), "rename"):
        if path.exists() or _location(root) != path:
            raise RecoveryConflict("项目已变化或有待恢复的改名")
        if not plan:
            yield None
            return
        moves = [Move(source=_relative(root, source), target=_relative(root, target),
                      temporary=_relative(root, temporary), identity=rename_identity(Path(source)))
                 for source, target, temporary in plan]
        if len({move.identity for move in moves}) != len(moves):
            raise RecoveryConflict("改名计划包含同一文件的多个引用")
        entry = Journal(id=uuid4().hex, moves=moves,
                        before=_order(Path(order_update[0])) if order_update else None,
                        after=_digest(order_update[1]) if order_update else None)
        save_json_file_atomic(str(path), entry.model_dump())
        yield path
        path.unlink()


def _read(path: Path) -> Journal:
    try:
        return Journal.model_validate_json(path.read_bytes())
    except ValueError:
        raise RecoveryConflict("改名日志损坏") from None


def pending_rename(stories_path: str) -> dict | None:
    root = Path(stories_path).absolute()
    path = _location(root)
    if not path or not path.exists():
        return None
    with manuscript_lock(str(path), "rename"):
        if not path.exists():
            return None
        entry = _read(path)
        return {"id": entry.id, "count": len(entry.moves)}


def _locate(root: Path, moves: list[Move]) -> dict[str, str]:
    expected = {move.identity: move for move in moves}
    locations = {}
    for name in {name for move in moves for name in (move.source, move.target, move.temporary)}:
        path = root / name
        if _relative(root, str(path)) != name:
            raise RecoveryConflict("路径不匹配")
        if not os.path.lexists(path):
            continue
        identity = rename_identity(path)
        move = expected.get(identity)
        if not move or identity in locations or name not in (move.source, move.target, move.temporary):
            raise RecoveryConflict("稿件或目标位置已变化")
        locations[identity] = name
    if len(locations) != len(moves):
        raise RecoveryConflict("缺少待恢复的稿件")
    return locations


def recover_rename(user: str, project: str, expected: str) -> str:
    root = Path(utils.get_project_stories_path(user, project)).absolute()
    path = _location(root)
    order = Path(utils.get_project_path(user, project)) / "stories_order.json"
    if not path:
        raise RecoveryConflict("项目不可用")
    with manuscript_lock(str(order), "order"), manuscript_lock(str(path), "rename"):
        if _location(root) != path or not path.exists():
            raise RecoveryConflict("恢复点已变化")
        entry = _read(path)
        if entry.id != expected:
            raise RecoveryConflict("恢复点已变化")
        locations = _locate(root, entry.moves)
        current = _order(order) if entry.before else None
        if current == entry.after and all(locations[m.identity] == m.target for m in entry.moves):
            path.unlink()
            return "committed"
        if current != entry.before:
            raise RecoveryConflict("顺序清单已发生其他修改")
        # 中途再次退出后仍从相同日志推导剩余步骤，循环改名先腾空所有目标。
        for origin, destination in (("target", "temporary"), ("temporary", "source")):
            for move in entry.moves:
                name = locations[move.identity]
                if name != getattr(move, origin):
                    continue
                target = getattr(move, destination)
                if rename_identity(root / name) != move.identity or os.path.lexists(root / target):
                    raise RecoveryConflict("恢复期间目标已变化")
                os.replace(root / name, root / target)
                locations[move.identity] = target
        final = _locate(root, entry.moves)
        if any(final[m.identity] != m.source for m in entry.moves):
            raise RecoveryConflict("原路径未全部恢复")
        path.unlink()
        return "restored"
