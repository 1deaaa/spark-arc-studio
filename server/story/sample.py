"""内置样例按项目模式创建自由稿，只允许作者会话发布副本。"""
import hashlib
import json
import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

ROOT = Path(__file__).resolve().parents[2] / "client/src/examples/fog-harbor"


class SamplePreview(BaseModel):
    mode: Literal["script", "novel"]
    revision: str
    display_path: str
    duplicate: bool
    writable: bool
    approval: str


class SampleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    approval: str


def read_sample(mode: str) -> tuple[str, str]:
    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or manifest.get("id") != "fog-harbor" or manifest.get("license") != "CC0-1.0":
        raise ValueError("内置示例不匹配")
    name = "novel.md" if mode == "novel" else "story.arc"
    text = (ROOT / name).read_text(encoding="utf-8")
    if not text.strip():
        raise ValueError("缺少示例正文")
    revision = manifest.get("revision")
    if not isinstance(revision, str) or not revision.strip():
        raise ValueError("示例版本无效")
    return revision, text


def _plan(user_id: str, project: str):
    from core.project_settings import get_workspace_mode
    from core.utils import get_project_path, get_project_stories_path
    from story.file_naming import build_display_story_path, build_story_filename, resolve_story_file_path

    root = Path(get_project_path(user_id, project))
    stories = Path(get_project_stories_path(user_id, project))
    if not root.is_dir() or root.resolve() != root.absolute():
        raise LookupError("项目不存在")
    if stories.resolve() != stories.absolute() or (stories.exists() and not stories.is_dir()):
        raise PermissionError("正文目录不可用")
    mode = get_workspace_mode(user_id, project)
    revision, text = read_sample(mode)
    filename = build_story_filename("雾港来信", file_format="novel" if mode == "novel" else "arc", free=True)
    target = stories / filename
    display = build_display_story_path("", filename)
    existing, _, _ = resolve_story_file_path(str(stories), display)
    info = root.stat()
    binding = [user_id, project, info.st_dev, info.st_ino, getattr(info, "st_birthtime_ns", None),
               mode, revision, filename, text]
    preview = SamplePreview(mode=mode, revision=revision, display_path=display,
                            duplicate=bool(existing or os.path.lexists(target)),
                            writable=os.access(stories if stories.exists() else root, os.W_OK),
                            approval=hashlib.sha256(json.dumps(binding).encode()).hexdigest())
    return preview, target, text


def preview_sample(user_id: str, project: str) -> SamplePreview:
    return _plan(user_id, project)[0]


def copy_sample(user_id: str, project: str, approval: str) -> SamplePreview:
    from core.text_revision import RevisionConflict, commit_text

    preview, target, text = _plan(user_id, project)
    if preview.duplicate or approval != preview.approval:
        raise FileExistsError("已有同名稿件或预览已失效")
    if not preview.writable:
        raise PermissionError("正文目录不可写")
    try:
        commit_text(str(target), text, expected="")
    except RevisionConflict as exc:
        raise FileExistsError("稿件已存在") from exc
    return preview
