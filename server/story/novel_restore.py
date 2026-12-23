"""作者存档恢复到新卷。只读取约定的 ZIP 成员，归档路径只用于生成展示标题。"""
import hashlib
import os
from pathlib import Path
from typing import BinaryIO
from zipfile import ZipFile

from pydantic import BaseModel, Field

from core.json_state import save_json_file_atomic
from core.utils import get_project_stories_path, project_instance_key
from story.file_naming import parse_story_filename
from story.manuscript import ARCHIVE_SOURCES, MAX_MANIFEST, Identifier, Layout, chapter_filename, plan, publish_volume
from story.novel_archive import ArchiveReport, Source, validated_archive
from story.passage import text_digest


class ChapterCopy(BaseModel, extra="forbid"):
    previous_unit: Identifier | None
    digest: Identifier


class RestoredChapter(ChapterCopy):
    archive: Identifier


class RestoreRecord(BaseModel, extra="forbid"):
    archive: Identifier
    chapters: dict[Identifier, ChapterCopy]


class RestorePreview(ArchiveReport):
    archive: Identifier
    folder: str
    approval: Identifier
    duplicate: bool
    committed: bool = False
    titles: list[str] = Field(max_length=12)


PROJECT_RECEIPT = ".project-copy.json"


def _read_record(path: Path):
    if not path.is_file() or path.resolve() != path.absolute() or path.stat().st_size > MAX_MANIFEST:
        raise ValueError("恢复记录不可用")
    return RestoreRecord.model_validate_json(path.read_bytes())


def _records(root: Path):
    if not root.is_dir():
        return
    for folder, dirs, files in os.walk(root):
        base = Path(folder)
        dirs[:] = [d for d in dirs if not d.startswith(".") and (base / d).resolve() == (base / d).absolute()]
        if ".restore.json" not in files:
            continue
        yield base, _read_record(base / ".restore.json")


def restored_chapter(user: str, project: str, unit: str) -> RestoredChapter | None:
    root = Path(get_project_stories_path(user, project))
    receipt = root / PROJECT_RECEIPT
    if receipt.exists():
        record = _read_record(receipt)
        if unit in record.chapters:
            return RestoredChapter(archive=record.archive, **record.chapters[unit].model_dump())
    matches = [RestoredChapter(archive=r.archive, **r.chapters[unit].model_dump())
               for _, r in _records(root) if unit in r.chapters]
    if len(matches) > 1:
        raise ValueError("恢复记录重复")
    return matches[0] if matches else None


def restored_unit(user: str, project: str, archive: str, previous_unit: str) -> str:
    """仅按调用者选定的恢复批次查找副本。正文是否仍然相同由选段服务核对。"""
    root = Path(get_project_stories_path(user, project))
    matches = [current for _, r in _records(root) if r.archive == archive
               for current, chapter in r.chapters.items() if chapter.previous_unit == previous_unit]
    receipt = root / PROJECT_RECEIPT
    if receipt.exists() and (record := _read_record(receipt)).archive == archive:
        matches.extend(unit for unit, item in record.chapters.items() if item.previous_unit == previous_unit)
    if len(matches) != 1:
        raise LookupError("找不到唯一的恢复章节")
    return matches[0]


def _write_checked(path: Path, data: bytes, digest: str):
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("归档内容已变化")
    with path.open("xb") as output:
        output.write(data)
    if path.read_bytes() != data:
        raise OSError("恢复后读回不一致")


def _restore_original(folder: Path, source: Source, data: bytes, replacements: dict[str, str]):
    folder.mkdir(parents=True)
    _write_checked(folder / ".original.bin", data, source.digest)
    layout = Layout(encoding=source.encoding, starts=sorted(source.order), order=source.order)
    report, parts = plan(data, ".md" if source.suffix == ".md" else ".txt", layout)
    links = {link.start: link for link in source.links}
    for chapter, part in zip(report.chapters, parts, strict=True):
        if link := links.get(chapter.start):
            chapter.unit_id = replacements[link.unit_id]
            chapter.body_digest = text_digest(part)
            # 来源版本对应归档时的原件，不把旧版本改挂到新副本。
            chapter.sources = link.sources
    record = folder / ".import.json"
    save_json_file_atomic(str(record), {**report.model_dump(), "suffix": source.suffix})
    if record.stat().st_size > MAX_MANIFEST:
        raise ValueError("原稿目录过大")


def restore_archive(user: str, project: str, stream: BinaryIO, approval: str | None = None) -> RestorePreview:
    from core.project_settings import get_workspace_mode

    instance = project_instance_key(user, project)
    if get_workspace_mode(user, project) != "novel":
        raise ValueError("请先切换到小说工作区")
    root = Path(get_project_stories_path(user, project))
    if root.resolve() != root.absolute():
        raise ValueError("作品目录不可用")
    manifest, report = validated_archive(stream)
    if not manifest.chapters or any(item.size > 2_097_152 for item in manifest.chapters):
        raise ValueError("缺少章节或单章超过编辑容量")
    archive_id = text_digest(manifest.model_dump_json())
    target = root / ("恢复-" + archive_id[:16])
    titles = []
    for chapter in manifest.chapters:
        meta = parse_story_filename(Path(chapter.path).name)
        if not meta or meta["format"] != "novel":
            raise ValueError("章节名称无效")
        title = meta["display_name"]
        if meta["free"] and meta["order"] is not None:
            title = title.removeprefix(f"{meta['order']:04d} ")
        titles.append(title)
    existing = next((path for path, r in _records(root) if r.archive == archive_id), None)
    result = RestorePreview(**report.model_dump(), archive=archive_id, titles=titles[:12],
                            folder=(existing or target).relative_to(root).as_posix(),
                            approval=text_digest(instance + archive_id),
                            duplicate=os.path.lexists(target) or existing is not None)
    if approval is None:
        return result
    if result.duplicate or approval != result.approval:
        raise FileExistsError("恢复预览已变化")
    record = RestoreRecord(archive=archive_id, chapters={})
    replacements = {}
    with publish_volume(user, project, target, instance) as (stage, identities):
        with ZipFile(stream) as archive:
            for number, (member, entry) in enumerate(manifest.members(), 1):
                data = archive.read(member)
                if isinstance(entry, Source):
                    folder = stage / ARCHIVE_SOURCES / f"{number - report.chapters:05d}"
                    _restore_original(folder, entry, data, replacements)
                    continue
                path = stage / chapter_filename(number, titles[number - 1])
                _write_checked(path, data, entry.digest)
                unit = identities.identify(path.stat())
                if not unit or unit in record.chapters:
                    raise ValueError("无法建立独立的章节身份")
                if entry.unit_id:
                    replacements[entry.unit_id] = unit
                record.chapters[unit] = ChapterCopy(previous_unit=entry.unit_id, digest=entry.digest)
        receipt = stage / ".restore.json"
        save_json_file_atomic(str(receipt), record.model_dump())
        if RestoreRecord.model_validate_json(receipt.read_bytes()) != record:
            raise OSError("恢复清单未完整写入")
    result.committed = True
    return result
