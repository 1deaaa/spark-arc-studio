"""稿件与审批在同一数据卷上的跨进程写入互斥。"""
import hashlib
import os
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Literal

from filelock import FileLock, Timeout

from core import utils


@contextmanager
def manuscript_lock(path: str, domain: Literal["text", "review", "notes", "order", "rename", "runtime", "units"]) -> Iterator[None]:
    """审批可以嵌套正文提交，正文提交不反向取得审批锁。"""
    target = Path(path).resolve()
    root = Path(utils.USERDATA_ROOT).resolve()
    if target.is_relative_to(root):
        # 使用相对路径，避免不同进程的同一卷挂载位置影响锁名。
        name = os.path.normcase(target.relative_to(root).as_posix())
        folder = root / ".locks" / domain
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    else:
        # 离线命令不依赖用户目录，也不为一个已消失的旧目标重建目录。
        folder = target.parent
        if not folder.is_dir():
            raise FileNotFoundError("目标目录不存在")
        name = os.path.normcase(target.name)
    digest = hashlib.sha256(os.fsencode(name)).hexdigest()
    lock = FileLock(folder / f".sparkarc-{domain}-{digest}.lock", timeout=5, mode=0o600)
    try:
        lock.acquire()
    except Timeout:
        raise TimeoutError("另一个进程正在提交修改，请稍后重试") from None
    try:
        yield
    finally:
        lock.release()
