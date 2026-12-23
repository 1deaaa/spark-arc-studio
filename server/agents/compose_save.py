"""手动续写与重写共享的稿件基线、原子提交和可重读回执。"""
import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List
from typing import Literal

from pydantic import BaseModel, Field

from core.json_state import save_json_file_atomic
from core.manuscript_lock import manuscript_lock
from core.project_private import private_folder
from core.text_revision import RevisionConflict, TextSnapshot, commit_text, read_text_snapshot
from core.utils import get_project_stories_path, safe_join, strip_private_fields
from story.arc_compatibility import first_arc_issue
from story.file_naming import resolve_manuscript
from story.novel_parser import parse_novel_document, serialize_novel_document
from story.rename_recovery import pending_rename


def _receipt_path(user: str, project: str, request_id: str) -> Path:
    if not re.fullmatch(r"[0-9a-f]{32}", request_id):
        raise ValueError("续写编号无效")
    return private_folder(user, project, "compose") / (request_id + ".json")


class _SavedReceipt(BaseModel):
    requestId: str
    status: Literal["saved"]
    format: Literal["novel", "arc"]
    revision: str = Field(pattern="^[a-f0-9]{64}$")
    base: str = Field(pattern="^(?:[a-f0-9]{64})?$")


class _Archive(BaseModel):
    digest: str = Field(pattern="^[a-f0-9]{64}$")
    receipt: _SavedReceipt


def read_receipt(user: str, project: str, request_id: str, digest: str = "") -> dict | None:
    path = _receipt_path(user, project, request_id)
    try:
        record = _Archive.model_validate_json(path.read_bytes())
    except FileNotFoundError:
        return None
    if record.receipt.requestId != request_id:
        raise ValueError("回执编号不匹配")
    if digest and record.digest != digest:
        raise RevisionConflict(None)
    return record.receipt.model_dump()


@dataclass(frozen=True)
class ComposeTarget:
    user: str
    project: str
    name: str
    path: str
    base: TextSnapshot
    kind: str
    request_id: str | None
    digest: str
    folder: Path

    def commit(self, content: str) -> tuple[dict, bool]:
        """生成期间不持锁。最终写入时核对目标和原版本，重放不再次触发记忆。"""
        # 同一作品内不同文件也不能同时认领同一请求号。模型调用在锁外。
        with manuscript_lock(str(self.folder), "review"):
            if private_folder(self.user, self.project, "compose") != self.folder:
                raise RevisionConflict(None)
            if self.request_id:
                prior = read_receipt(self.user, self.project, self.request_id, self.digest)
                if prior:
                    return prior, False
            if _resolve(self.user, self.project, self.name, self.kind) != self.path:
                raise RevisionConflict(None)
            saved = commit_text(self.path, content, expected=self.base.revision)
            receipt = {"status": "saved", "format": self.kind, "revision": saved.revision,
                       "base": self.base.revision, "requestId": self.request_id}
            if self.request_id:
                try:
                    path = _receipt_path(self.user, self.project, self.request_id)
                    save_json_file_atomic(str(path), {"digest": self.digest, "receipt": receipt})
                except (OSError, LookupError, ValueError):
                    # 正文已经读回，不能把回执归档失败当成正文写入失败。
                    receipt["archiveFailed"] = True
            return receipt, True


def _resolve(user: str, project: str, name: str, kind: str) -> str:
    if pending_rename(get_project_stories_path(user, project)):
        raise RevisionConflict(None)
    if kind == "arc" and not name.lower().endswith(".arc"):
        name += ".arc"
    if kind == "novel" and not name.lower().endswith(".md"):
        if Path(name).suffix:
            raise ValueError("请选择小说稿件")
        name += ".md"
    try:
        return resolve_manuscript(user, project, name)
    except LookupError:
        if kind != "novel":
            raise
        # 兼容旧客户端首次创建小说文件，空基线只允许新建。
        path = safe_join(get_project_stories_path(user, project), name)
        if Path(path).exists() or Path(path).resolve() != Path(path).absolute():
            raise
        return path


def prepare_compose(user: str, project: str, kind: str, name: str, request_id: str | None,
                    expected: str | None, request: dict) -> ComposeTarget | dict:
    digest = hashlib.sha256(json.dumps([kind, request], sort_keys=True).encode()).hexdigest()
    if request_id:
        if expected is None:
            raise ValueError("重试编号必须绑定稿件版本")
        prior = read_receipt(user, project, request_id, digest)
        if prior:
            return prior
    folder = private_folder(user, project, "compose")
    path = _resolve(user, project, name, kind)
    try:
        base = read_text_snapshot(path)
    except FileNotFoundError:
        if kind != "novel":
            raise
        base = TextSnapshot("", "")
    if expected is not None and base.revision != expected:
        raise RevisionConflict(None)
    if kind == "arc" and first_arc_issue(base.content):
        raise ValueError("原稿包含无法安全回写的指令")
    return ComposeTarget(user, project, name, path, base, kind, request_id, digest, folder)


def render_novel(original: str, generated: str, rewrite: bool) -> str:
    draft = parse_novel_document(generated)
    body = draft["body"]
    if not body:
        raise ValueError("未生成小说正文，原稿未修改")
    if rewrite:
        return serialize_novel_document(body, draft["conception"])
    existing = parse_novel_document(original)
    if existing["body"]:
        body = existing["body"] + "\n\n" + body
    return serialize_novel_document(body, draft["conception"] or existing["conception"])


def _clean_generated_nodes(
    final_nodes: List[Dict[str, Any]],
    *,
    allow_visual_illustration: bool = False,
    allowed_background_ids: set[str] | None = None,
) -> List[Dict[str, Any]]:
    """
    清洗 AI 生成的节点列表，只保留叙事字段与受门禁控制的插图描述，
    防止 AI 幻觉添加的额外字段污染落盘后的 .arc 文件。
    """
    from story.arc_safety import normalize_illustration_pending, normalize_illustration_prompt

    allowed_backgrounds = {
        str(value).strip() for value in (allowed_background_ids or set()) if str(value).strip()
    }

    allowed_fields = {"id", "chr", "speaker", "txt", "opt", "optn", "dia", "presentation", "show"}

    def clean_node(node):
        if isinstance(node, dict):
            strip_private_fields(node)
            for key in list(node.keys()):
                if key not in allowed_fields:
                    del node[key]
            presentation = node.get("show") or node.get("presentation")
            prompt = ""
            pending = ""
            background_id = ""
            if allow_visual_illustration and isinstance(presentation, dict):
                prompt = normalize_illustration_prompt(presentation.get("img") or presentation.get("illustration_prompt"))
                if not prompt:
                    pending = normalize_illustration_pending(presentation.get("pending") or presentation.get("illustration_pending"))
                raw_background = presentation.get("bg")
                if isinstance(raw_background, list):
                    raw_background = raw_background[0] if raw_background else ""
                candidate_background = str(raw_background or "").strip()
                if candidate_background in allowed_backgrounds:
                    background_id = candidate_background
            safe_presentation = {}
            if prompt:
                safe_presentation["img"] = prompt
            elif pending:
                safe_presentation["pending"] = pending
            if background_id:
                safe_presentation["bg"] = background_id
            if safe_presentation:
                node["show"] = safe_presentation
                node["presentation"] = safe_presentation
            else:
                node.pop("presentation", None)
                node.pop("show", None)
            if "dia" in node:
                clean_nodes_list(node["dia"])
            if "opt" in node:
                clean_nodes_list(node["opt"])
        return node

    def clean_nodes_list(nodes):
        if isinstance(nodes, list):
            for i in range(len(nodes)):
                nodes[i] = clean_node(nodes[i])

    clean_nodes_list(final_nodes)
    return final_nodes


def render_nodes(
    user_id: str,
    project_name: str,
    arc_content: str,
    scene_name: str,
    after_node_id: int,
    final_nodes: List[Dict[str, Any]],
    rewrite: bool = False,
    thought: str = "",
    chr_map: Dict[int, str] | None = None,
) -> str:
    """沿用编剧的节点清洗和演出门禁，只变更目标场景。"""
    from story.arc_parser import parse_arc, serialize_to_arc

    story_data = parse_arc(arc_content, chr_map=chr_map)
    strip_private_fields(story_data)

    matches = [scene for scene in story_data if scene.get("scene") == scene_name]
    if len(matches) != 1:
        raise ValueError("未找到唯一目标场景，请刷新核对")
    target_scene = matches[0]

    from core.project_settings import (
        get_visual_illustration_settings,
        is_visual_illustration_enabled,
    )
    from story.arc_safety import validate_arc_visual_prompt_candidate
    from story.presentation_manifest import get_project_background_catalog

    visual_settings = get_visual_illustration_settings(user_id, project_name)
    visual_enabled = is_visual_illustration_enabled(user_id, project_name)
    allowed_background_ids = {
        item["id"] for item in get_project_background_catalog(user_id, project_name)
    }
    final_nodes = _clean_generated_nodes(
        final_nodes,
        allow_visual_illustration=visual_enabled,
        allowed_background_ids=allowed_background_ids,
    )

    def find_and_insert(nodes):
        if after_node_id == 0:
            for j, new_node in enumerate(final_nodes):
                nodes.insert(j, new_node)
            return True

        for i, dia in enumerate(nodes):
            if dia.get("id") == after_node_id:
                for j, new_node in enumerate(final_nodes):
                    nodes.insert(i + 1 + j, new_node)
                return True
            if "opt" in dia:
                for opt in dia["opt"]:
                    if "dia" in opt and find_and_insert(opt["dia"]):
                        return True
        return False

    if rewrite:
        target_scene["dia"] = final_nodes
    else:
        if not find_and_insert(target_scene.setdefault("dia", [])):
            raise FileNotFoundError(f"节点ID '{after_node_id}' 在场景中未找到")

    if thought and not target_scene.get("thought"):
        target_scene["thought"] = thought

    new_arc_content = serialize_to_arc(story_data, chr_map=chr_map)
    validate_arc_visual_prompt_candidate(
        arc_content,
        new_arc_content,
        max_per_scene=visual_settings["max_per_scene"],
        min_node_gap=visual_settings["min_node_gap"],
    )
    if first_arc_issue(new_arc_content):
        raise ValueError("生成稿无法完整解析，未写入原稿")
    return new_arc_content
