"""预览 Unity 行为清单，只替换逐项选中的映射。"""
import hashlib
import json
import os
from collections import defaultdict
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator

from core.json_state import save_json_file_atomic
from core.manuscript_lock import manuscript_lock
from core.text_revision import read_text_snapshot
from core.utils import get_project_path
from story.arc_compatibility import inspect_arc
from story.arc_parser import iter_arc_objects
from story.file_naming import resolve_manuscript
from story.game_bindings import Binding, Parameter, binding_changes
from story.work_inventory import inventory


class Target(Binding):
    parameters: list[Parameter] = Field(default_factory=list)
    act_description: str | None = None
    act_type: str | None = None
    act_args: dict = Field(default_factory=dict)

    @field_validator("act_name")
    @classmethod
    def validate_name(cls, value):
        if not value.strip():
            raise ValueError("缺少动作名")
        return value.strip()


class UnityManifest(BaseModel):
    version: Literal["sparkarc.unity.actions@1"] = Field(alias="schema", default="sparkarc.unity.actions@1")
    actions: list[Target] = Field(max_length=4096)


class ImportRequest(BaseModel, extra="forbid"):
    manifest: UnityManifest
    revision: str | None = Field(default=None, pattern="^[0-9a-f]{64}$")
    selected: list[str] = Field(default_factory=list, max_length=4096)


class ChangedBindings(Exception):
    pass


def binding_path(user_id: str, project: str) -> str:
    path = Path(get_project_path(user_id, project)) / "action_bindings.json"
    if not path.parent.is_dir() or path.is_symlink() or path.resolve() != path.absolute():
        raise ValueError("无效的动作映射路径")
    return str(path)


def read_bindings(path: str):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf8") as stream:
        data = json.load(stream)
    if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
        raise ValueError("项目动作清单格式无效")
    return data


def _references(user_id: str, project: str, names: set[str]):
    if not names:
        return {"references": {}, "scanned": 0, "skipped": 0}
    batch = inventory(user_id, project, offset=0, limit=512)
    found = defaultdict(list)
    total, scanned = 0, 0
    for item in batch.items:
        if item.format != "arc":
            continue
        try:
            path = resolve_manuscript(user_id, project, item.path, exact=True)
            total += os.stat(path).st_size
            if total > 8 * 1024 * 1024:
                break
            result = inspect_arc(read_text_snapshot(path).content, track_lines=True)
        except (LookupError, OSError, ValueError):
            continue
        if result.issue:
            continue
        scanned += 1
        scene = ""
        for obj in iter_arc_objects(result.scenes):
            if obj.kind == "scene":
                scene = obj.name
            elif obj.kind == "action" and obj.name in names:
                found[obj.name].append({"file": item.path, "scene": scene, "line": obj.line})
    return {"references": found, "scanned": scanned, "skipped": batch.arc_count - scanned}


def _compare(saved: list[dict], actions: list[Target]):
    old, new = defaultdict(list), defaultdict(list)
    for item in saved:
        row = Target.model_validate({**item, "act_args": item.get("act_args") or {}})
        old[row.act_name].append(row)
    for item in actions:
        if not (item.func_name or "").strip():
            raise ValueError("动作未指定目标方法")
        new[item.act_name].append(item)
    rows, available = [], {}
    for name in sorted(old.keys() | new.keys()):
        before, after = old[name], new[name]
        reasons = binding_changes(before, after)
        if len(before) == len(after) == 1:
            a, b = before[0], after[0]
            if a.act_args != b.act_args:
                reasons.append("examples")
            if (a.act_description, a.act_type) != (b.act_description, b.act_type):
                reasons.append("description")
        if not reasons:
            continue
        if len(after) == 1 and len(before) <= 1:
            available[name] = after[0]
        rows.append({"name": name, "before": before, "after": after, "reasons": reasons,
                     "selectable": name in available})
    return rows, available


def import_actions(user_id: str, project: str, request: ImportRequest):
    path = binding_path(user_id, project)
    if bool(request.selected) != bool(request.revision):
        raise ValueError("请先预览，再选择要更新的动作")
    with manuscript_lock(path, "runtime"):
        saved = read_bindings(path)
        basis = [user_id, project, saved, request.manifest.model_dump()]
        revision = hashlib.sha256(json.dumps(basis, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        if request.revision and revision != request.revision:
            raise ChangedBindings()
        rows, available = _compare(saved, request.manifest.actions)
        if request.revision:
            selected = set(request.selected)
            if not selected <= available.keys():
                raise ValueError("只能选择已预览且没有重名冲突的项目")
            existing = {item["act_name"].strip(): item for item in saved}
            for name in sorted(selected):
                item = existing.get(name)
                if item is None:
                    item = {"id": str(uuid4())}
                    saved.append(item)
                item.update(available[name].model_dump())
            save_json_file_atomic(path, saved)
            return {"applied": len(selected), "bindings": saved}
    return {"rows": rows, "revision": revision,
            **_references(user_id, project, {row["name"] for row in rows})}
