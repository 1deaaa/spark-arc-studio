"""作者私存的小说原稿与章节归档，保留未清洗的字节和导入顺序。"""
import hashlib
import json
import os
import tempfile
import zipfile
from pathlib import Path
from typing import BinaryIO, Literal

from pydantic import BaseModel, ConfigDict, Field

from core.utils import get_project_stories_path
from story.reading_order import ReadingOrder
from story.manuscript import ARCHIVE_SOURCES, MAX_BYTES, MAX_MANIFEST, Identifier, Layout, Preview, SourceSpan, plan

MAX_TOTAL = 128 * 1024 * 1024
MAX_ENTRIES = 10_000
FORMAT = "sparkarc.novel-archive.v2"


class ArchiveConflict(Exception):
    """导出期间原稿或章节发生变化。"""


class Entry(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    path: str = Field(min_length=1, max_length=4096)
    size: int = Field(ge=0, le=MAX_TOTAL)
    digest: str = Field(pattern=r"^[0-9a-f]{64}$")


class ArchivedChapter(Entry):
    unit_id: Identifier | None = None


class Link(BaseModel, extra="forbid"):
    unit_id: Identifier
    start: int = Field(ge=1)
    sources: list[SourceSpan] = Field(default_factory=list)


class Source(Entry):
    links: list[Link] = Field(default_factory=list, max_length=2000)
    encoding: str
    order: list[int] = Field(min_length=1, max_length=2000)
    suffix: Literal[".md", ".txt", ".bin"]


class Manifest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    format: Literal["sparkarc.novel-archive.v1", "sparkarc.novel-archive.v2"]
    chapters: list[ArchivedChapter] = Field(max_length=MAX_ENTRIES)
    sources: list[Source] = Field(max_length=MAX_ENTRIES)

    def append(self, entry: ArchivedChapter | Source) -> str:
        if isinstance(entry, Source):
            self.sources.append(entry)
            return _member("originals", len(self.sources), entry.suffix)
        self.chapters.append(entry)
        return _member("chapters", len(self.chapters), ".md")

    def members(self):
        for index, entry in enumerate(self.chapters, 1):
            yield _member("chapters", index, ".md"), entry
        for index, source in enumerate(self.sources, 1):
            yield _member("originals", index, source.suffix), source


def _member(folder: str, index: int, suffix: str) -> str:
    return f"{folder}/{index:05d}{suffix}"


class ArchiveReport(BaseModel):
    format: str
    chapters: int
    originals: int
    bytes_checked: int
    identified: int = 0
    linked: int = 0


def _raise_io(error: OSError):
    raise error


def _files(root: Path, order: ReadingOrder) -> dict[str, os.stat_result]:
    if not root.is_dir() or root.resolve() != root.absolute():
        raise LookupError("小说目录不存在")
    chapters, originals = [], []
    for folder, dirs, files in os.walk(root, onerror=_raise_io):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") or d == ARCHIVE_SOURCES)
        relative = Path(folder).relative_to(root)
        chapters.extend((relative / name).as_posix() for name in files
                        if ARCHIVE_SOURCES not in relative.parts and not name.startswith(".") and name.lower().endswith(".md"))
        if ".import.json" in files or ".original.bin" in files:
            originals.extend((relative / leaf).as_posix() for leaf in (".import.json", ".original.bin"))
    paths = sorted(chapters, key=order.manuscript) + originals
    if not paths:
        raise LookupError("没有可归档的小说")
    if len(paths) > MAX_ENTRIES:
        raise ValueError("文件数量超限")
    result = {}
    for name in paths:
        path = root / name
        if path.resolve() != path.absolute() or not path.is_file():
            raise ValueError("文件不可用")
        result[name] = path.stat()
    return result


def _read(path: Path, limit: int) -> bytes:
    if path.resolve() != path.absolute() or not path.is_file():
        raise ArchiveConflict
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("存档大小超限")
    return data


def _signature(files):
    return [(key, info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
            for key, info in files.items()]


def _write(root: Path, output: BinaryIO, user: str, project: str):
    from core.manuscript_identity import ManuscriptIdentities

    identities = ManuscriptIdentities(user, project)
    files = _files(root, ReadingOrder(user, project))
    units = {name: identities.identify(info) for name, info in files.items() if name.lower().endswith(".md")}
    known = set(units.values())
    manifest = Manifest(format=FORMAT, chapters=[], sources=[])
    remaining = MAX_TOTAL
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_STORED) as archive:
        for name in files:
            path = root / name
            if path.name == ".import.json":
                continue
            source = path.name == ".original.bin"
            data = _read(path, min(MAX_BYTES, remaining) if source else remaining)
            remaining -= len(data)
            digest = hashlib.sha256(data).hexdigest()
            if source:
                meta = json.loads(_read(path.with_name(".import.json"), MAX_MANIFEST))
                report = Preview.model_validate(meta)
                if digest != report.digest:
                    raise ValueError("原始文件与导入记录不一致")
                entry = Source(path=path.parent.relative_to(root).as_posix(), size=len(data), digest=digest,
                               links=[Link(start=c.start, unit_id=c.unit_id, sources=c.sources)
                                      for c in report.chapters if c.unit_id and c.unit_id in known],
                               order=[c.start for c in report.chapters], encoding=report.encoding,
                               suffix=meta.get("suffix", ".bin"))
            else:
                data.decode("utf-8")
                entry = ArchivedChapter(path=name, size=len(data), digest=digest, unit_id=units[name])
            archive.writestr(manifest.append(entry), data)
        payload = manifest.model_dump_json(indent=2).encode()
        if len(payload) > MAX_MANIFEST:
            raise ValueError("存档清单过大")
        archive.writestr("manifest.json", payload)
    if _signature(files) != _signature(_files(root, ReadingOrder(user, project))):
        raise ArchiveConflict
    try:
        identities.verify_current()
    except LookupError as exc:
        raise ArchiveConflict from exc


def create_archive(user_id: str, project: str) -> BinaryIO:
    root = Path(get_project_stories_path(user_id, project))
    output = tempfile.SpooledTemporaryFile(max_size=4 * 1024 * 1024)
    try:
        _write(root, output, user_id, project)
        verify_archive(output)
        output.seek(0)
        return output
    except BaseException:
        output.close()
        raise


def verify_archive(stream: BinaryIO) -> ArchiveReport:
    """按清单逐个读回，不解压到文件系统，也不输出正文与作品路径。"""
    return validated_archive(stream)[1]


def validated_archive(stream: BinaryIO) -> tuple[Manifest, ArchiveReport]:
    stream.seek(0, os.SEEK_END)
    if stream.tell() > MAX_TOTAL + MAX_MANIFEST + 4 * 1024 * 1024:
        raise ValueError("存档过大")
    try:
        with zipfile.ZipFile(stream) as archive:
            entries = archive.infolist()
            if (len(entries) > MAX_ENTRIES + 1 or len(entries) != len(set(archive.namelist()))
                    or any(e.compress_type != zipfile.ZIP_STORED or e.flag_bits & 1 for e in entries)
                    or archive.getinfo("manifest.json").file_size > MAX_MANIFEST):
                raise ValueError("存档结构无效")
            manifest = Manifest.model_validate_json(archive.read("manifest.json"))
            units = [chapter.unit_id for chapter in manifest.chapters if chapter.unit_id]
            known = set(units)
            linked = set()
            if len(known) != len(units) or (manifest.format != FORMAT and units):
                raise ValueError("存档章节身份不明确")
            for source in manifest.sources:
                starts = set()
                order = set(source.order)
                for link in source.links:
                    if (link.unit_id not in known or link.unit_id in linked or link.start in starts
                            or link.start not in order or any(span.start > span.end for span in link.sources)):
                        raise ValueError("原稿来源记录冲突")
                    starts.add(link.start)
                    linked.add(link.unit_id)
            members = list(manifest.members())
            if not members or set(archive.namelist()) != {"manifest.json", *(name for name, _ in members)}:
                raise ValueError("存档内容不完整")
            checked = 0
            for name, entry in members:
                checked += entry.size
                if checked > MAX_TOTAL or archive.getinfo(name).file_size != entry.size:
                    raise ValueError("文件大小不一致")
                data = archive.read(name)
                if hashlib.sha256(data).hexdigest() != entry.digest:
                    raise ValueError("文件内容不一致")
                if isinstance(entry, Source):
                    layout = Layout(encoding=entry.encoding, starts=sorted(entry.order), order=entry.order)
                    plan(data, ".md" if entry.suffix == ".md" else ".txt", layout)
                else:
                    data.decode("utf-8")
            return manifest, ArchiveReport(format=manifest.format, chapters=len(manifest.chapters),
                                           originals=len(manifest.sources), bytes_checked=checked,
                                           identified=len(known), linked=len(linked))
    except (zipfile.BadZipFile, KeyError, NotImplementedError, OverflowError) as exc:
        raise ValueError("存档无法读取") from exc
