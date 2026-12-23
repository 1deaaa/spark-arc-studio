"""整项目副本只接续已核对的稿件关系，旧身份不能在新项目中直接使用。"""
import hashlib
import json
import os
from pathlib import Path
from typing import Literal
from zipfile import ZipFile

from pydantic import BaseModel

from core.json_state import save_json_file_atomic
from core.manuscript_identity import ManuscriptIdentities, manuscript_file_key
from core.project_private import WORK_MARKER
from core.utils import safe_join, staged_project_instance_key
from story.manuscript import MAX_MANIFEST, Identifier
from story.novel_restore import ChapterCopy, PROJECT_RECEIPT, RestoreRecord

TRANSFER = ".sparkarc/exported_units.json"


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
        self.identities = ManuscriptIdentities(user, project)
        self.files = {}

    def add(self, archive: ZipFile, path: Path, name: str):
        if name in {TRANSFER, "stories/" + PROJECT_RECEIPT, WORK_MARKER}:
            return
        if path.resolve() != path.absolute():
            raise ValueError("无法确认项目文件路径")
        if not _manuscript(name):
            archive.write(path, name)
            return
        unit = self.identities.identify(path.stat())
        with path.open("rb") as source, archive.open(name, "w") as output:
            digest = _digest(source, output)
        if unit is None:
            return
        if self.identities.identify(path.stat()) != unit:
            raise LookupError("导出时稿件已变化")
        self.files[name] = SourceUnit(unit=unit, digest=digest)

    def finish(self, archive: ZipFile):
        self.identities.verify_current()
        if self.files:
            payload = Transfer(files=self.files).model_dump_json().encode()
            if len(payload) > MAX_MANIFEST:
                raise ValueError("项目稿件索引超过容量")
            archive.writestr(TRANSFER, payload)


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
