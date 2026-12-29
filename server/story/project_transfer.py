"""整项目副本只接续已核对的稿件关系，旧身份不能在新项目中直接使用。"""
import hashlib
import json
import os
import stat
import unicodedata
from pathlib import Path
from typing import Literal
from zipfile import ZipFile

from pydantic import BaseModel, Field

from core.json_state import save_json_file_atomic
from core.manuscript_identity import ManuscriptIdentities, manuscript_file_key
from core.project_private import WORK_MARKER
from core.utils import get_project_path, safe_join, staged_project_instance_key
from story.manuscript import MAX_MANIFEST, Identifier
from story.novel_restore import ChapterCopy, PROJECT_RECEIPT, RestoreRecord

TRANSFER = ".sparkarc/exported_units.json"


PACKAGE = ".sparkarc/author-package.json"
MAX_UPLOAD = 256 * 1024 * 1024
MAX_EXPANDED = 1024 * 1024 * 1024
MAX_ITEMS = 10000
MAX_INDEX = 8 * 1024 * 1024


class AuthorIndex(BaseModel, strict=True, extra="forbid"):
    format: Literal["sparkarc.author.v1"]
    files: dict[str, Identifier] = Field(max_length=MAX_ITEMS)


def destination(user: str, name: str, suffix: int = 0):
    while True:
        candidate = name if not suffix else f"{name}_{suffix}"
        path = get_project_path(user, candidate)
        if not os.path.lexists(path):
            return candidate, path, suffix
        suffix += 1


def _parts(info):
    name = info.filename.removesuffix("/")
    if info.orig_filename != info.filename or "\\" in name or stat.S_ISLNK(info.external_attr >> 16):
        raise ValueError("项目包包含无效路径或链接")
    parts = name.split("/")
    if len(parts) > 64 or any(not part or part.endswith((" ", ".")) or
                              any(ord(c) < 32 or c in '<>:"|?*' for c in part) or
                              part.split(".")[0].upper() in _DEVICES for part in parts):
        raise ValueError("项目包路径无法跨设备还原")
    return parts


_DEVICES = {"CON", "PRN", "AUX", "NUL"} | {f"{p}{i}" for p in ("COM", "LPT") for i in range(1, 10)}


def _members(archive: ZipFile, root: Path):
    items = archive.infolist()
    if len(items) > MAX_ITEMS or sum(info.file_size for info in items) > MAX_EXPANDED:
        raise ValueError("项目解包后超过容量或文件数量限制")
    names, dirs, files = set(), set(), set()
    for info in items:
        parts = _parts(info)
        safe_join(root, "/".join(parts))
        path = tuple(unicodedata.normalize("NFC", part).casefold() for part in parts)
        parents = {path[:end] for end in range(1, len(parts))}
        if path in names or parents & files or (not info.is_dir() and path in dirs):
            raise ValueError("项目包包含重名或文件目录冲突")
        names.add(path)
        dirs.update(parents)
        if not info.is_dir():
            if path in {("stories",), ("chr",), (".sparkarc",)}:
                raise ValueError("项目必要目录与文件同名")
            files.add(path)
        if ".graphrag" not in parts:
            yield info


def inspect_author(archive: ZipFile, root: Path, *, extract=False, readback=False):
    """预览不创建目录。正式导入用同一套路径规则，边写暂存区边核对完整性。"""
    if readback and not extract:
        raise ValueError("读回核对需要独立暂存目录")
    members = list(_members(archive, root))
    index = None
    if not any(not m.is_dir() for m in members):
        raise ValueError("缺少作品文件")
    if PACKAGE in archive.namelist():
        if archive.getinfo(PACKAGE).file_size > MAX_INDEX:
            raise ValueError("作品清单过大")
        index = AuthorIndex.model_validate_json(archive.read(PACKAGE))
        actual = {m.filename for m in members if not m.is_dir() and m.filename != PACKAGE}
        if actual != set(index.files):
            raise ValueError("作品清单与文件不符")
    counts = {"chapters": 0, "scripts": 0, "media": 0, "other": 0}
    size = 0
    unknown = set()
    for info in members:
        name = info.filename
        if name == PACKAGE:
            continue
        path = Path(safe_join(root, name.rstrip("/")))
        if info.is_dir():
            if extract:
                path.mkdir(parents=True, exist_ok=True)
            continue
        with archive.open(info) as source:
            if extract:
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as out:
                    digest = _digest(source, out)
                if readback:
                    with path.open("rb") as restored:
                        if _digest(restored) != digest:
                            raise ValueError("暂存副本与作品包内容不一致")
            else:
                digest = _digest(source)
        if index and index.files[name] != digest:
            raise ValueError("作品文件校验失败")
        size += info.file_size
        ext = path.suffix.lower()
        if _manuscript(name):
            counts["scripts" if ext == ".arc" else "chapters"] += 1
        elif ext in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".mp3", ".ogg", ".wav", ".mp4", ".webm", ".m4a", ".avif"}:
            counts["media"] += 1
        else:
            counts["other"] += 1
            if ext not in {"", ".txt", ".md", ".json", ".yml", ".yaml", ".arc", ".csv", ".vtt"}:
                unknown.add(ext[:32])
    return {"counts": counts, "bytes": size, "indexed": index is not None,
            "unknown": sorted(unknown)[:12], "unknown_count": len(unknown)}


class SourceUnit(BaseModel, extra="forbid"):
    unit: Identifier
    digest: Identifier


class Transfer(BaseModel, extra="forbid"):
    version: Literal[1] = 1
    files: dict[str, SourceUnit]


def _manuscript(name: str) -> bool:
    parts = name.split("/")
    return (parts[0] == "stories" and name.lower().endswith((".arc", ".md"))
            and all(part and not part.startswith(".") and "\\" not in part for part in parts))


def _digest(stream, output=None):
    digest = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(block)
        if output is not None:
            output.write(block)
    return digest.hexdigest()


class ProjectExport:
    def __init__(self, user: str, project: str):
        self.root = get_project_path(user, project)
        self.size = 0
        self.identities = ManuscriptIdentities(user, project)
        self.files = {}
        self.index = AuthorIndex(format="sparkarc.author.v1", files={})

    def add(self, archive: ZipFile, path: Path, name: str):
        if name in {PACKAGE, TRANSFER, "stories/" + PROJECT_RECEIPT, WORK_MARKER}:
            return
        if path.resolve() != path.absolute():
            raise ValueError("无法确认项目文件路径")
        if len(archive.filelist) >= MAX_ITEMS or not path.is_file():
            raise ValueError("项目文件数量过多或文件不可读")
        self.size += path.stat().st_size
        if self.size > MAX_EXPANDED or archive.fp.tell() > MAX_UPLOAD:
            raise ValueError("工程大小超过限制")
        unit = self.identities.identify(path.stat()) if _manuscript(name) else None
        with path.open("rb") as source, archive.open(name, "w") as output:
            digest = _digest(source, output)
        self.index.files[name] = digest
        if unit is None:
            return
        if self.identities.identify(path.stat()) != unit:
            raise LookupError("导出时稿件已变化")
        self.files[name] = SourceUnit(unit=unit, digest=digest)

    def metadata(self, archive: ZipFile, name: str, payload: bytes):
        archive.writestr(name, payload)
        self.index.files[name] = hashlib.sha256(payload).hexdigest()

    def finish(self, archive: ZipFile):
        self.identities.verify_current()
        if self.files:
            payload = Transfer(files=self.files).model_dump_json().encode()
            if len(payload) > MAX_MANIFEST:
                raise ValueError("项目稿件索引超过容量")
            self.metadata(archive, TRANSFER, payload)
        payload = self.index.model_dump_json().encode()
        if len(payload) > MAX_INDEX:
            raise ValueError("作品清单过大")
        archive.writestr(PACKAGE, payload)
        # 导出和导入遵守相同限制，避免生成当前客户端无法恢复的作品包。
        list(_members(archive, Path(self.root)))


def rehearse_copy(archive: ZipFile, user: str, target: str) -> dict:
    """在与正式导入相同的文件系统试恢复，不发布目录、不注册项目或写入数据库。"""
    from tempfile import TemporaryDirectory
    from core.utils import get_user_projects_root

    parent = Path(get_user_projects_root(user))
    parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=parent, prefix=".spark-import-") as folder:
        stage = Path(folder)
        details = inspect_author(archive, stage, extract=True, readback=True)
        copy = ProjectCopy(stage)
        copy.prepare(user, target)
        return {"files": sum(details["counts"].values()), "identities": len(copy.files),
                "indexed": details["indexed"], "bytes": details["bytes"]}


class ProjectCopy:
    def __init__(self, stage: Path):
        self.stage = stage
        self.files = {}
        self.records = {}
        # 本地改名关联不随项目副本转移。
        (stage / WORK_MARKER).unlink(missing_ok=True)
        source = stage / TRANSFER
        if not source.exists():
            return
        if source.stat().st_size > MAX_MANIFEST:
            raise ValueError("项目稿件索引超过容量")
        data = source.read_bytes()
        self.archive = hashlib.sha256(data).hexdigest()
        for name, item in Transfer.model_validate_json(data).files.items():
            if not _manuscript(name) or item.unit in self.files:
                raise ValueError("稿件索引重复或路径无效")
            path = Path(safe_join(stage, name))
            with path.open("rb") as stream:
                if _digest(stream) != item.digest:
                    raise ValueError("稿件与导出记录不符")
                self.files[item.unit] = (path.stat(), item.digest)
        source.unlink()
        # 保留未换号的记录。若发布时项目名被占用，必须从原始记录重新计算。
        for directory, _, files in os.walk(stage / "stories"):
            for name in {".import.json", ".restore.json"}.intersection(files):
                if name == ".import.json" and ".original.bin" not in files:
                    continue
                path = Path(directory) / name
                if path.stat().st_size > MAX_MANIFEST:
                    raise ValueError("稿件来源记录超过容量")
                self.records[path] = path.read_bytes()

    def prepare(self, user: str, project: str):
        if not self.files:
            return
        instance = staged_project_instance_key(user, project, self.stage)
        record = RestoreRecord(archive=self.archive, chapters={})
        mapping = {}
        for previous, (info, digest) in self.files.items():
            current = manuscript_file_key(instance, info)
            if not current or current in record.chapters:
                raise ValueError("无法唯一定位稿件副本")
            mapping[previous] = current
            record.chapters[current] = ChapterCopy(previous_unit=previous, digest=digest)
        for path, raw in self.records.items():
            if path.name == ".restore.json":
                original = RestoreRecord.model_validate_json(raw)
                original.chapters = {mapping.get(key, key): value for key, value in original.chapters.items()}
                data = original.model_dump()
            else:
                data = json.loads(raw)
                if not isinstance(data, dict) or not isinstance(data.get("chapters"), list):
                    raise ValueError("无法核对章节来源记录")
                for chapter in data["chapters"]:
                    if not isinstance(chapter, dict):
                        raise ValueError("章节来源记录损坏")
                    # 拆合来源记录的是创作当时的原件和版本，仅当前章节切换到新身份。
                    previous = chapter.get("unit_id")
                    if isinstance(previous, str) and previous in mapping:
                        chapter["unit_id"] = mapping[previous]
            save_json_file_atomic(str(path), data)
            if path.stat().st_size > MAX_MANIFEST:
                raise ValueError("更新后的稿件来源记录超过容量")
        receipt = self.stage / "stories" / PROJECT_RECEIPT
        save_json_file_atomic(str(receipt), record.model_dump())
        if receipt.stat().st_size > MAX_MANIFEST or RestoreRecord.model_validate_json(receipt.read_bytes()) != record:
            raise ValueError("无法核对项目副本记录")
