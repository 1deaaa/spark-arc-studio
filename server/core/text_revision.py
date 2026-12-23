"""为编辑器和工具共享的 UTF-8 文件提供版本核对与原子替换。"""
import hashlib
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

from core.manuscript_identity import ManuscriptIdentities, prepare_manuscript_replacement
from core.manuscript_lock import manuscript_lock
from core.utils import verify_bound_project


@dataclass(frozen=True)
class TextSnapshot:
    content: str
    revision: str


class RevisionConflict(Exception):
    def __init__(self, current: TextSnapshot | None):
        super().__init__("文件已变更，请重新比较后再保存")
        self.current = current


def read_text_snapshot(path: str) -> TextSnapshot:
    return read_text_source(path)[0]


def read_manuscript_snapshot(user: str, project: str, path: str, *,
                             unit_id: str | None = None) -> tuple[TextSnapshot, str | None]:
    """身份来自同一次打开的文件，避免路径在查询和读取之间被另一份稿件占用。"""
    identities = ManuscriptIdentities(user, project)
    snapshot, _, info = _read_source(path)
    current = identities.identify(info)
    identities.verify_current()
    if unit_id and current != unit_id:
        raise LookupError("该路径已不对应原稿")
    return snapshot, current


def read_text_source(path: str) -> tuple[TextSnapshot, str]:
    """同一次读取提供版本化编辑视图和原文，局部编辑可沿用逐行换行符。"""
    snapshot, source, _ = _read_source(path)
    return snapshot, source


def _read_source(path: str) -> tuple[TextSnapshot, str, os.stat_result]:
    with open(path, "rb") as handle:
        info = os.fstat(handle.fileno())
        raw = handle.read()
    identity = (os.path.normcase(os.path.realpath(path)), info.st_dev, info.st_ino,
                info.st_mtime_ns, info.st_ctime_ns)
    digest = hashlib.sha256(repr(identity).encode())
    digest.update(raw)
    source = raw.decode("utf-8")
    return TextSnapshot(source.replace("\r\n", "\n").replace("\r", "\n"), digest.hexdigest()), source, info


def commit_text(path: str, content: str, *, expected: str | None) -> TextSnapshot:
    """空字符串限定新建。旧客户端缺少版本时允许新建或确认相同内容。"""
    verify_bound_project()
    directory = os.path.dirname(os.path.abspath(path))
    if expected in ("", None):
        os.makedirs(directory, exist_ok=True)
    elif not os.path.isdir(directory):
        raise RevisionConflict(None)
    with manuscript_lock(path, "text"):
        verify_bound_project()
        try:
            current, _, original = _read_source(path)
        except FileNotFoundError:
            current = None
        normalized = content.replace("\r\n", "\n").replace("\r", "\n")
        if expected is None:
            if current and current.content == normalized:
                return current
            expected = ""
        if expected != (current.revision if current else ""):
            raise RevisionConflict(current)
        handle = tempfile.NamedTemporaryFile(dir=directory, delete=False, suffix=".tmp")
        temporary = handle.name
        try:
            with handle:
                handle.write(content.encode("utf-8"))
                handle.flush()
                os.fsync(handle.fileno())
            verify_bound_project()
            if expected == "":
                # 原子发布新文件，其他进程抢先创建时保留对方的结果。
                try:
                    if os.name == "nt":
                        os.rename(temporary, path)
                    else:
                        os.link(temporary, path)
                        os.unlink(temporary)
                except FileExistsError as exc:
                    raise RevisionConflict(None) from exc
            else:
                prepare_manuscript_replacement(Path(path), Path(temporary), original)
                verify_bound_project()
                # 等待身份索引锁和刷盘期间，目录操作可能已经移走了原件。
                try:
                    # Windows 上路径 stat 与句柄 fstat 对 ctime 的解释不同。
                    with open(path, "rb") as check:
                        latest = os.fstat(check.fileno())
                except FileNotFoundError:
                    raise RevisionConflict(None) from None
                if (not os.path.samestat(original, latest) or original.st_size != latest.st_size
                        or original.st_mtime_ns != latest.st_mtime_ns or original.st_ctime_ns != latest.st_ctime_ns):
                    raise RevisionConflict(read_text_snapshot(path))
                os.replace(temporary, path)
            saved = read_text_snapshot(path)
            if saved.content != normalized:
                raise RevisionConflict(saved)
            return saved
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
