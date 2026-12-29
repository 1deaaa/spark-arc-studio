"""项目级人工角色关系存储。

人工关系与 GraphRAG 索引分开保存，重建知识图谱不会覆盖作者确认的关系。
"""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from typing import Any

from .character_store import read_character_records
from .json_state import load_json_file, save_json_file_atomic
from .utils import get_project_path


RELATIONS_FILENAME = "character_relations.json"


def _path(user_id: str, project_name: str) -> str:
    return os.path.join(get_project_path(user_id, project_name), RELATIONS_FILENAME)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _normalize(raw: Any) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        return []
    result: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        source = str(item.get("source") or "").strip()
        target = str(item.get("target") or "").strip()
        relation = str(item.get("relation") or "").strip()
        if not source or not target or source == target or not relation:
            continue
        result.append({
            "id": str(item.get("id") or uuid.uuid4().hex),
            "source": source,
            "target": target,
            "relation": relation,
            "note": str(item.get("note") or "").strip(),
            "created_at": str(item.get("created_at") or _now()),
            "updated_at": str(item.get("updated_at") or item.get("created_at") or _now()),
        })
    return result


def read_character_relations(user_id: str, project_name: str) -> list[dict[str, Any]]:
    return _normalize(load_json_file(_path(user_id, project_name), list))


def read_character_relation_lines(
    user_id: str,
    project_name: str,
    character_id: str | int,
) -> list[str]:
    """返回指定角色的作者确认关系文本，供角色卡上下文直接注入。"""
    records = read_character_records(user_id, project_name)
    return format_relation_lines(character_id, records, read_character_relations(user_id, project_name))


def format_relation_lines(character_id: str | int, records: dict[str, dict[str, str]],
                          relations: list[dict[str, Any]]) -> list[str]:
    """批量查询时所有角色使用同一份姓名和关系快照。"""
    target_id = str(character_id)
    lines: list[str] = []
    for item in relations:
        source_id = str(item.get("source") or "")
        target_id_item = str(item.get("target") or "")
        if target_id not in {source_id, target_id_item}:
            continue
        source_name = str(records.get(source_id, {}).get("name") or "").strip()
        target_name = str(records.get(target_id_item, {}).get("name") or "").strip()
        if not source_name or not target_name:
            continue
        if source_name == target_name and source_id != target_id_item:
            source_name += f"（{source_id}）"
            target_name += f"（{target_id_item}）"
        note = f"；备注：{item['note']}" if item.get("note") else ""
        lines.append(f"- {source_name} → {target_name}：{item['relation']}{note}")
    return lines


def _validate_character_pair(user_id: str, project_name: str, source: str, target: str) -> None:
    records = read_character_records(user_id, project_name)
    if source not in records or target not in records:
        raise ValueError("角色不存在")
    if source == target:
        raise ValueError("不能连接角色自身")
    if int(source) < 0 or int(target) < 0:
        raise ValueError("系统角色不能建立人工关系")


def create_character_relation(
    user_id: str,
    project_name: str,
    *,
    source: str,
    target: str,
    relation: str,
    note: str = "",
) -> dict[str, Any]:
    source, target, relation = str(source).strip(), str(target).strip(), str(relation).strip()
    if not relation:
        raise ValueError("关系名称不能为空")
    if len(relation) > 80:
        raise ValueError("关系名称不能超过 80 个字符")
    if len(str(note)) > 500:
        raise ValueError("关系备注不能超过 500 个字符")
    _validate_character_pair(user_id, project_name, source, target)
    relations = read_character_relations(user_id, project_name)
    pair = {source, target}
    if any(
        {item["source"], item["target"]} == pair
        and item["relation"].casefold() == relation.casefold()
        for item in relations
    ):
        raise ValueError("这两个角色之间已经存在同名人工关系")
    now = _now()
    item = {
        "id": uuid.uuid4().hex,
        "source": source,
        "target": target,
        "relation": relation,
        "note": str(note).strip(),
        "created_at": now,
        "updated_at": now,
    }
    save_json_file_atomic(_path(user_id, project_name), [*relations, item])
    return item


def update_character_relation(
    user_id: str,
    project_name: str,
    relation_id: str,
    *,
    source: str,
    target: str,
    relation: str,
    note: str = "",
) -> dict[str, Any]:
    source, target, relation = str(source).strip(), str(target).strip(), str(relation).strip()
    if not relation:
        raise ValueError("关系名称不能为空")
    if len(relation) > 80 or len(str(note)) > 500:
        raise ValueError("关系名称或备注过长")
    _validate_character_pair(user_id, project_name, source, target)
    relations = read_character_relations(user_id, project_name)
    for item in relations:
        if item["id"] != relation_id:
            continue
        pair = {source, target}
        if any(
            other["id"] != relation_id
            and {other["source"], other["target"]} == pair
            and other["relation"].casefold() == relation.casefold()
            for other in relations
        ):
            raise ValueError("这两个角色之间已经存在同名人工关系")
        item.update({"source": source, "target": target, "relation": relation, "note": str(note).strip(), "updated_at": _now()})
        save_json_file_atomic(_path(user_id, project_name), relations)
        return item
    raise KeyError("人工关系不存在")


def delete_character_relation(user_id: str, project_name: str, relation_id: str) -> bool:
    relations = read_character_relations(user_id, project_name)
    next_relations = [item for item in relations if item["id"] != relation_id]
    if len(next_relations) == len(relations):
        return False
    save_json_file_atomic(_path(user_id, project_name), next_relations)
    return True


def remove_character_relations(user_id: str, project_name: str, character_id: str) -> int:
    relations = read_character_relations(user_id, project_name)
    next_relations = [
        item for item in relations
        if item["source"] != str(character_id) and item["target"] != str(character_id)
    ]
    removed = len(relations) - len(next_relations)
    if removed:
        save_json_file_atomic(_path(user_id, project_name), next_relations)
    return removed
