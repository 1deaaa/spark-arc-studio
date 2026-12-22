"""版本恢复只更换运行库和随快照保存的演出资源，原稿与编辑器缓冲独立。"""
import hashlib
import json
import os
import re
import shutil
import sqlite3
import tempfile
import uuid
from contextlib import closing, contextmanager
from pathlib import Path

from core.json_state import save_json_file_atomic
from core.project_private import private_folder
from core.utils import get_project_path
from story.presentation_manifest import (
    ASSET_ROOT, MANIFEST_FILENAME, get_snapshot_asset_path, runtime_lock, snapshot_sidecar_dir,
)

DB = "stories.db"
PARTS = (MANIFEST_FILENAME, ASSET_ROOT, DB)


class RestoreConflict(ValueError):
    """操作基线已变化或有未完成的恢复。"""


def _digest(path: Path) -> str | None:
    if path.resolve() != path.absolute():
        raise RestoreConflict("恢复范围包含链接，请先核对项目目录")
    if not path.exists():
        return None
    if path.is_file():
        with path.open("rb") as file:
            digest = hashlib.sha256()
            for chunk in iter(lambda: file.read(1024 * 1024), b""):
                digest.update(chunk)
            return digest.hexdigest()
    if not path.is_dir():
        raise RestoreConflict("快照中存在不支持的文件")
    children = [(child.name, _digest(child)) for child in sorted(path.iterdir())]
    return hashlib.sha256(json.dumps(children).encode()).hexdigest()


def _check_database(path: Path):
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
            if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
                raise RestoreConflict("运行库完整性检查失败")
            db.execute("SELECT scene_name, dlg_json FROM stories LIMIT 1").fetchone()
    except sqlite3.Error as exc:
        raise RestoreConflict("无法读取该版本的剧情运行库") from exc


def _sources(snapshot: Path) -> dict[str, Path]:
    if not snapshot.is_file():
        raise LookupError("版本快照不存在")
    sidecar = Path(snapshot_sidecar_dir(str(snapshot)))
    if not sidecar.exists() and not sidecar.is_symlink():
        return {DB: snapshot}
    manifest = sidecar / MANIFEST_FILENAME
    if not manifest.is_file():
        raise RestoreConflict("演出资源快照缺少清单")
    return {MANIFEST_FILENAME: manifest, ASSET_ROOT: sidecar / ASSET_ROOT, DB: snapshot}


def _check_assets(snapshot: Path):
    path = Path(snapshot_sidecar_dir(str(snapshot))) / MANIFEST_FILENAME
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
        for asset in manifest["assets"].values():
            if not Path(get_snapshot_asset_path(str(snapshot), asset["path"])).is_file():
                raise RestoreConflict("演出快照缺少登记的资源文件")
    except (KeyError, TypeError, AttributeError, json.JSONDecodeError) as exc:
        raise RestoreConflict("演出资源清单损坏") from exc


def _move(source: Path, target: Path):
    target.parent.mkdir(parents=True, exist_ok=True)
    os.replace(source, target)


class RuntimeRestore:
    def __init__(self, user: str, project: str):
        self.user = user
        self.project = project
        self.root = Path(get_project_path(user, project))
        self.folder = private_folder(user, project, "restore")
        self.journal = self.folder / "latest.json"

    @contextmanager
    def _locked(self):
        if self.folder.resolve() != self.folder.absolute() or self.journal.is_symlink():
            raise RestoreConflict("恢复目录无法核对")
        with runtime_lock(str(self.root)):
            if self.folder != private_folder(self.user, self.project, "restore"):
                raise RestoreConflict("项目已变化，请重新预览")
            if any((self.root / (DB + ext)).exists() for ext in ("-wal", "-shm", "-journal")):
                raise RestoreConflict("运行库仍有事务文件，请先停止读写并核对数据库")
            yield

    def _read(self):
        if not self.journal.is_file():
            return None
        item = json.loads(self.journal.read_text(encoding="utf-8"))
        if not isinstance(item, dict) or item.get("state") not in {"installing", "installed", "undoing", "undone"}:
            raise RestoreConflict("恢复记录损坏")
        if (not re.fullmatch(r"[a-f0-9]{32}", str(item.get("id", "")))
                or not isinstance(item.get("before"), dict) or not isinstance(item.get("after"), dict)
                or set(item["before"]) not in ({DB}, set(PARTS)) or item["after"].keys() != item["before"].keys()
                or not isinstance(item.get("version"), str) or not isinstance(item.get("token"), str)
                or not isinstance(item.get("presentation"), bool)):
            raise RestoreConflict("恢复记录无效")
        return item

    def _write(self, item, state):
        save_json_file_atomic(str(self.journal), dict(item, state=state))
        item["state"] = state

    def _plan(self, snapshot: Path, version: str, previous):
        sources = _sources(snapshot)
        before = {key: _digest(self.root / key) for key in sources}
        after = {key: _digest(path) for key, path in sources.items()}
        _check_database(snapshot)
        if ASSET_ROOT in sources:
            _check_assets(snapshot)
        # 即使撤销后文件字节完全相同，旧确认也不能再次应用。
        generation = [previous["id"], previous["state"]] if previous else None
        raw = json.dumps([self.folder.name, generation, version, before, after], sort_keys=True)
        return {"token": hashlib.sha256(raw.encode()).hexdigest(), "before": before,
                "after": after, "presentation": ASSET_ROOT in sources}

    def preview(self, snapshot: Path, version: str):
        with self._locked():
            return self._plan(snapshot, version, self._read())

    def point(self):
        with self._locked():
            item = self._read()
            if not item or item["state"] == "undone":
                return None
            return {key: item[key] for key in ("id", "version", "state", "presentation")}

    def apply(self, snapshot: Path, version: str, token: str):
        with self._locked():
            previous = self._read()
            if previous and previous["state"] in {"installing", "undoing"}:
                raise RestoreConflict("上次恢复中断，请先回到恢复前的状态")
            if previous and previous["state"] == "installed" and previous["token"] == token and previous["version"] == version:
                return {"success": True, "id": previous["id"], "replayed": True}
            plan = self._plan(snapshot, version, previous)
            if plan["token"] != token:
                raise RestoreConflict("项目或快照已变化，请重新预览")
            item = dict(plan, id=uuid.uuid4().hex, version=version)
            self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=self.folder) as temporary:
                staged = Path(temporary)
                sources = _sources(snapshot)
                if sources.keys() != plan["after"].keys():
                    raise RestoreConflict("快照资源范围已变化")
                for key, source in sources.items():
                    target = staged / key
                    target.parent.mkdir(parents=True, exist_ok=True)
                    if source.is_file():
                        shutil.copy2(source, target)
                    elif source.is_dir():
                        shutil.copytree(source, target)
                if any(_digest(staged / key) != expected for key, expected in plan["after"].items()):
                    raise RestoreConflict("暂存内容与预览不一致")
                if previous and previous["state"] == "installed":
                    archive = self.folder / previous["id"] / "record.json"
                    save_json_file_atomic(str(archive), previous)
                self._write(item, "installing")
                try:
                    for key, old in item["before"].items():
                        target = self.root / key
                        if _digest(target) != old:
                            raise RestoreConflict("安装期间项目发生变化")
                        if old is not None:
                            _move(target, self.folder / item["id"] / key)
                        if item["after"][key] is not None:
                            _move(staged / key, target)
                    if any(_digest(self.root / key) != val for key, val in item["after"].items()):
                        raise RestoreConflict("安装后读回与预览不一致")
                    self._write(item, "installed")
                except Exception:
                    self._rollback(item)
                    raise
            return {"success": True, "id": item["id"], "replayed": False}

    def _rollback(self, item):
        backup = self.folder / item["id"]
        # 逐项预检，兼容进程在移走旧文件和安装新文件之间退出。
        pending = []
        for key, before in item["before"].items():
            current = _digest(self.root / key)
            if current == before:
                continue
            if current != item["after"][key] and not (current is None and item["state"] != "installed"):
                raise RestoreConflict("恢复后项目已修改，请保留当前内容并核对恢复点")
            if _digest(backup / key) != before:
                raise RestoreConflict("恢复点内容已变化")
            pending.append(key)
        self._write(item, "undoing")
        with tempfile.TemporaryDirectory(dir=self.folder) as temporary:
            for key in pending:
                target = self.root / key
                if target.exists():
                    _move(target, Path(temporary) / key)
                if item["before"][key] is not None:
                    _move(backup / key, target)
        if any(_digest(self.root / key) != val for key, val in item["before"].items()):
            raise RestoreConflict("恢复点读回不一致")
        self._write(item, "undone")

    def undo(self, operation: str):
        with self._locked():
            item = self._read()
            if not item or item["id"] != operation:
                raise RestoreConflict("恢复点已变化，请刷新")
            if item["state"] != "undone":
                self._rollback(item)
            return {"success": True, "id": operation}
