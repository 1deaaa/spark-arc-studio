"""按需检查工作区安装状态，只返回固定诊断码，不发起模型请求。"""
import os
from pathlib import Path
from types import SimpleNamespace
from typing import Literal

from pydantic import BaseModel


class WorkspaceCheck(BaseModel):
    storage: Literal["ready", "new", "readonly", "invalid"]
    sample: Literal["ready", "missing", "invalid", "mismatch"]
    model: Literal["configured", "missing", "unknown"]


def _model_state(user_id: str):
    try:
        from llm.agen_matchbox import matchbox
        from llm.agen_matchbox.models import is_text_generation_model

        manager = matchbox(required=False)
        if manager is None:
            return "unknown"
        models = manager.get_platform_models(user_id)
        for model in models:
            if model.get("api_key_set") and is_text_generation_model(SimpleNamespace(**model)):
                return "configured"
        return "missing"
    except Exception:
        # 模型配置服务不可用时仍提供离线创作诊断，绝不回传上游异常内容。
        return "unknown"


def check_workspace(user_id: str, project: str, *, revision: str) -> WorkspaceCheck:
    from core.utils import get_project_path, get_project_stories_path
    from story.sample import read_sample

    root = Path(get_project_path(user_id, project))
    if not root.is_dir() or root.resolve() != root.absolute():
        raise LookupError("项目不存在")
    stories = Path(get_project_stories_path(user_id, project))
    if stories.resolve() != stories.absolute() or (stories.exists() and not stories.is_dir()):
        storage = "invalid"
    elif not os.access(stories if stories.exists() else root, os.R_OK | os.W_OK | os.X_OK):
        storage = "readonly"
    else:
        storage = "ready" if stories.exists() else "new"
    try:
        versions = {read_sample(mode)[0] for mode in ("script", "novel")}
        sample = "ready" if versions == {revision} else "mismatch"
    except FileNotFoundError:
        sample = "missing"
    except (OSError, ValueError, KeyError, TypeError):
        sample = "invalid"
    return WorkspaceCheck(storage=storage, sample=sample, model=_model_state(user_id))
