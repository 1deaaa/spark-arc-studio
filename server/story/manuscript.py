"""按原稿行边界预览、重排和导入小说。"""
import hashlib
import json
import os
import re
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from core.text_source import NOVEL_HEADING_RE, detect_text_encoding
from core.json_state import json_state_lock, save_json_file_atomic
from core.utils import get_project_path, get_project_stories_path
from story.passage import text_digest
from story.file_naming import STORY_META_MARKER, build_story_filename

MAX_BYTES = 16 * 1024 * 1024
MAX_MANIFEST = 8 * 1024 * 1024
ENCODINGS = {"utf-8", "utf-8-sig", "utf-16", "utf-16-le", "utf-16-be", "gb18030", "big5"}


class Boundaries(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    starts: list[int] | None = Field(default=None, max_length=2000)
    order: list[int] | None = Field(default=None, max_length=2000)


class Layout(Boundaries):
    encoding: str = "auto"


Identifier = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class RecutPlan(Boundaries):
    units: list[Identifier] = Field(min_length=1, max_length=100)


class SourceSpan(BaseModel):
    unit_id: Identifier
    revision: Identifier
    start: int = Field(ge=1)
    end: int = Field(ge=1)


class ChapterRange(BaseModel):
    start: int = Field(ge=1)
    end: int = Field(ge=1)
    sources: list[SourceSpan] = Field(default_factory=list)


class ChapterOrigin(ChapterRange):
    digest: Identifier
    edited: bool


class RecutReport(BaseModel):
    lines: int
    chapters: list[ChapterRange]
    duplicate: bool


class Chapter(ChapterRange):
    unit_id: Identifier | None = None
    body_digest: Identifier | None = None
    title: str
    preview: str
    size: int


class Preview(BaseModel):
    encoding: str
    digest: str
    chapters: list[Chapter]
    lines: int
    approval: str = ""
    duplicate: bool = False
    folder: str = ""
    committed: bool = False


def _decode(raw: bytes, encoding: str) -> tuple[str, str]:
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("稿件为空或过大")
    if encoding == "auto":
        if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
            encoding = "utf-16"
        else:
            try:
                raw.decode("utf-8-sig")
                encoding = "utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf-8"
            except UnicodeDecodeError:
                detected = detect_text_encoding(raw)
                if not detected:
                    raise ValueError("未能识别原稿编码")
                encoding = detected.encoding.replace("_", "-")
    if encoding not in ENCODINGS:
        raise ValueError("编码未识别")
    text = raw.decode(encoding)
    if not text.strip() or "\0" in text:
        raise ValueError("正文为空或包含二进制数据")
    return text, encoding


def plan(raw: bytes, suffix: str, layout: Layout) -> tuple[Preview, list[str]]:
    if suffix not in {".txt", ".md"}:
        raise ValueError("仅支持纯文本与 Markdown")
    text, encoding = _decode(raw, layout.encoding)
    if text.count("\n") + text.count("\r") > 1_000_000:
        raise ValueError("原稿行数超限")
    lines = text.splitlines(keepends=True)
    starts = layout.starts
    if starts is None:
        starts = [1]
        fence = ""
        for number, line in enumerate(lines, 1):
            title = line.strip()
            if suffix == ".md" and title.startswith(("```", "~~~")):
                if not fence or title.startswith(fence):
                    fence = "" if fence else title[:3]
                continue
            if number > 1 and not fence and (NOVEL_HEADING_RE.match(title) or
                    (suffix == ".md" and re.match(r"^#{1,6}\s+\S", title))):
                starts.append(number)
                if len(starts) > 2000:
                    raise ValueError("请手工指定章节边界")
    if (not starts or starts[0] != 1 or starts != sorted(set(starts)) or
            starts[-1] > len(lines) or len(starts) > 2000):
        raise ValueError("章节起始行无效")
    order = layout.order if layout.order is not None else starts
    if sorted(order) != starts:
        raise ValueError("目录顺序必须完整覆盖原稿")
    ends = dict(zip(starts, starts[1:] + [len(lines) + 1]))
    parts = []
    chapters = []
    for start in order:
        end = ends[start]
        part = "".join(lines[start - 1:end - 1])
        parts.append(part)
        title = lines[start - 1].strip().lstrip("#").strip()[:60] or "未命名"
        chapters.append(Chapter(start=start, end=end - 1, title=title, preview=part[:240], size=len(part)))
    return Preview(encoding=encoding, digest=hashlib.sha256(raw).hexdigest(),
                   lines=len(lines), chapters=chapters), parts


ARCHIVE_SOURCES = ".archive-sources"


def chapter_origin(user: str, project: str, unit: str, content: str) -> ChapterOrigin | None:
    """章节可以移出导入卷。只认发布时随原稿一起落盘的身份，不猜旧版目录顺序。"""
    root = Path(get_project_stories_path(user, project))
    result = None
    for folder, dirs, files in os.walk(root):
        base = Path(folder)
        dirs[:] = [name for name in dirs if (not name.startswith(".") or name == ARCHIVE_SOURCES)
                   and (base / name).resolve() == (base / name).absolute()]
        if ".import.json" not in files:
            continue
        record = base / ".import.json"
        if record.resolve() != record.absolute() or not record.is_file():
            continue
        with record.open("rb") as stream:
            raw = stream.read(MAX_MANIFEST + 1)
        if unit.encode() not in raw:
            continue
        if len(raw) > MAX_MANIFEST:
            raise ValueError("导入记录过大")
        report = Preview.model_validate_json(raw)
        for chapter in report.chapters:
            if chapter.unit_id != unit:
                continue
            if result is not None or not chapter.body_digest:
                raise ValueError("原稿来源重复或不完整")
            result = ChapterOrigin(start=chapter.start, end=chapter.end, sources=chapter.sources,
                                   digest=report.digest, edited=chapter.body_digest != text_digest(content))
    return result


def chapter_filename(number: int, title: str) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", title.replace(STORY_META_MARKER, "_"))[:32]
    return build_story_filename(f"{number:04d} {name}", file_format="novel", order=number, free=True)


@contextmanager
def publish_volume(user: str, project: str, target: Path, instance: str):
    """新卷的隐藏记录和章节必须一起可见。调用方在暂存区完成读回核对。"""
    from core.manuscript_identity import ManuscriptIdentities
    from core.manuscript_lock import manuscript_lock
    from core.utils import project_instance_key

    root = Path(get_project_path(user, project))
    stories = Path(get_project_stories_path(user, project))
    if target.parent != stories or target.name in ("", ".", "..") or stories.is_symlink():
        raise ValueError("目标卷路径无效")
    stories.mkdir(exist_ok=True)
    with manuscript_lock(str(target), "units"):
        identities = ManuscriptIdentities(user, project)
        if project_instance_key(user, project) != instance or os.path.lexists(target):
            raise FileExistsError("项目或目标已变化")
        stage = Path(tempfile.mkdtemp(dir=root, prefix=".manuscript-"))
        try:
            yield stage, identities
            identities.verify_current()
            if project_instance_key(user, project) != instance or stories.is_symlink() or os.path.lexists(target):
                raise FileExistsError("项目或目标已变化")
            os.rename(stage, target)
        finally:
            if stage.exists():
                shutil.rmtree(stage)


def import_manuscript(user_id: str, project: str, raw: bytes, suffix: str, layout: Layout,
                      approval: str | None = None, *, spans: list[SourceSpan] | None = None) -> Preview:
    from core.utils import project_instance_key
    from core.project_settings import get_workspace_mode

    root = Path(get_project_path(user_id, project))
    stories = Path(get_project_stories_path(user_id, project))
    if not root.is_dir() or root.is_symlink() or stories.is_symlink() or get_workspace_mode(user_id, project) != "novel":
        raise ValueError("需要已有的小说项目")
    preview, parts = plan(raw, suffix, layout)
    instance = project_instance_key(user_id, project)
    info = root.stat()
    identity = [user_id, project, info.st_dev, info.st_ino, getattr(info, "st_birthtime_ns", None)]
    preview.folder = "导入-" + preview.digest[:16]
    if spans:
        for chapter, part in zip(preview.chapters, parts, strict=True):
            chapter.preview = "\n".join(chapter.preview.splitlines())
            if not part.strip() or len(part.encode()) > 2_097_152:
                raise ValueError("新章为空或超过可编辑大小")
            for span in spans:
                start, end = max(chapter.start, span.start), min(chapter.end, span.end)
                if start <= end:
                    chapter.sources.append(SourceSpan(unit_id=span.unit_id, revision=span.revision,
                                                      start=start - span.start + 1, end=end - span.start + 1))
        edition = json.dumps([preview.digest, [c.model_dump(exclude={"preview"}) for c in preview.chapters]],
                             sort_keys=True).encode()
        preview.folder = "重编-" + hashlib.sha256(edition).hexdigest()[:16]
    target = stories / preview.folder
    binding = json.dumps([identity, preview.model_dump()], sort_keys=True).encode()
    preview.approval = hashlib.sha256(binding).hexdigest()
    with json_state_lock(str(target)):
        preview.duplicate = os.path.lexists(target)
        if approval is None:
            return preview
        if approval != preview.approval or preview.duplicate:
            raise FileExistsError("预览已过期或稿件已存在")
        with publish_volume(user_id, project, target, instance) as (stage, identities):
            (stage / ".original.bin").write_bytes(raw)
            for number, (chapter, part) in enumerate(zip(preview.chapters, parts, strict=True), 1):
                path = stage / chapter_filename(number, chapter.title)
                path.write_bytes(part.encode("utf-8"))
                if path.read_bytes().decode("utf-8") != part:
                    raise OSError("章节写入后校验失败")
                chapter.unit_id = identities.identify(path.stat())
                chapter.body_digest = text_digest(part)
            record = preview.model_dump(exclude={"committed", "approval"})
            save_json_file_atomic(str(stage / ".import.json"), {**record, "suffix": suffix})
        preview.committed = True
        return preview
