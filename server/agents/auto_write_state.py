"""自动写作持久化状态、恢复游标与输出计划。"""

from __future__ import annotations

import hashlib
import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

from core.utils import get_project_path, get_project_stories_path, safe_join
from core.text_revision import read_manuscript_snapshot
from core.json_state import json_state_lock, load_json_file, save_json_file_atomic
from story.file_naming import (
    build_display_story_path,
    build_scene_story_filename,
    canonical_chapter_display_name,
    canonical_scene_display_name,
    list_story_files,
    planned_identity,
    strip_story_filename_meta,
)


AUTO_WRITE_STATE_FILENAME = "auto_write_state.json"
STALE_AUTO_WRITE_STATUSES = {"running", "chapter_paused"}


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sanitize_name(name: str, fallback: str = "未命名") -> str:
    """通用文件名安全处理：去除特殊字符。"""
    safe = str(name or "").strip() or fallback
    return (
        safe.replace(":", "")
        .replace("：", "")
        .replace("/", "_")
        .replace("\\", "_")
        .replace("|", "_")
    )


def sanitize_chapter_title(title: str) -> str:
    return _sanitize_name(title, "未命名章节")


def sanitize_scene_title(title: str) -> str:
    return _sanitize_name(title, "未命名场景")


def normalize_planned_scene_title(chapter_num: int, scene_idx: int, scene_title: str) -> str:
    """状态预览保持可用；命名错误由生成链路正式阻断。"""
    try:
        chapter = int(chapter_num)
        scene = int(scene_idx) + 1
    except (TypeError, ValueError):
        return "?-? 命名无效"
    try:
        return canonical_scene_display_name(scene_title, chapter, scene)
    except (TypeError, ValueError):
        return f"{chapter}-{scene} 命名无效"


def normalize_planned_chapter_title(chapter_num: int, chapter_title: str) -> str:
    """按大纲索引生成稳定章节显示名。"""
    try:
        return canonical_chapter_display_name(chapter_title, int(chapter_num))
    except (TypeError, ValueError):
        return "? · 命名无效"


def build_chapter_output_filename(chapter_title: str, export_format: str = "arc") -> str:
    """章节级别文件命名（兜底用，正常情况使用 build_scene_output_filename）。"""
    safe_title = sanitize_chapter_title(chapter_title)
    extension = ".arc" if export_format == "arc" else ".md"
    return f"{safe_title}{extension}"


def build_scene_output_filename(
    chapter_num: int,
    chapter_title: str,
    scene_idx: int,
    scene_title: str,
    export_format: str = "arc",
) -> str:
    """场景级别物理文件命名：显示名 + 隐形排序元数据。"""
    safe_scene = normalize_planned_scene_title(
        int(chapter_num), scene_idx, sanitize_scene_title(scene_title)
    )
    return build_scene_story_filename(
        int(chapter_num),
        int(scene_idx) + 1,
        safe_scene,
        file_format=export_format,
    )


def get_auto_write_state_path(user_id: str, project_name: str) -> str:
    return os.path.join(
        get_project_path(user_id, project_name),
        AUTO_WRITE_STATE_FILENAME,
    )


def default_auto_write_state() -> Dict[str, Any]:
    return {
        "runId": "",
        "status": "idle",
        "mode": "chapter_by_chapter",
        "exportFormat": "arc",
        "requestedStartChapterIndex": 0,
        "requestedStartSceneIndex": 0,
        "totalChapters": 0,
        "totalScenes": 0,
        "currentChapterIndex": None,
        "currentChapterTitle": "",
        "currentSceneIndex": None,
        "currentSceneTitle": "",
        "phase": "",
        "phaseMessage": "",
        "phaseToolName": "",
        "phaseEvent": "",
        "phaseError": "",
        "phaseResult": "",
        "phaseAttempt": 0,
        "phaseMaxAttempts": 0,
        # 调研 / 落盘语义（write_started 置位前一切都是调研）与机器可读失败原因。
        # write_started=True 仅代表“落盘工具已被调用”，落盘本身仍是单次原子写入。
        "writeStarted": False,
        "backendReason": "",
        "backendCode": "",
        # 本场落盘完成后的统计（落盘瞬间计算，非流式测速）：
        # lastSceneChars=本场可见正文字数，lastSceneElapsed=本场耗时秒，
        # lastSceneSpeed=字数/耗时。工具调用是非流式的，不存在逐字测速。
        "lastSceneChars": 0,
        "lastSceneElapsed": 0,
        "lastSceneSpeed": 0,
        "lastScenePreview": "",
        "lastCompletedChapterIndex": None,
        "lastCompletedChapterTitle": "",
        "nextChapterIndex": 0,
        "availableResumeChapterIndex": None,
        "availableResumeSceneIndex": None,
        "availableRestartChapterIndex": None,
        "lastSavedFilename": "",
        "generatedFiles": [],         # 保留兼容（章节级）
        "generatedSceneFiles": [],     # 场景级文件列表
        "savedScenes": [],             # 已读回的正文版本与逻辑位置
        "lastError": "",
        "startedAt": "",
        "updatedAt": "",
        "completedAt": "",
        # 实时流式统计（SSE 观察者模式下由前端从 progress-stream 获取，
        # 轮询模式下此处提供最近一次更新的快照）
        "streamingPreview": "",
        "streamingSpeed": 0,
        "streamingChars": 0,
        "streamingElapsed": 0,
        # 自动写作后的轻量质量回流信息；不阻断写作，只为后续修订与排查提供状态。
        "autoReviewEnabled": False,
        "fromDirector": False,
        "lastReviewDecision": "",
        "lastReviewGrade": "",
        "lastReviewTarget": "",
        "lastReviewTicketCount": 0,
        "lastReviewError": "",
        # 用户是否已确认该状态（关闭遮罩 / 手动中断后标记为 True，下次不再弹出）
        "acknowledged": False,
    }


def _normalize_state_display_filename(value: Any) -> str:
    raw = str(value or "").strip()
    if not raw:
        return ""
    directory, filename = os.path.split(raw.replace("\\", "/"))
    visible = strip_story_filename_meta(filename)
    return f"{directory}/{visible}" if directory else visible


def _sanitize_state_display_names(state: Dict[str, Any]) -> Dict[str, Any]:
    state["lastSavedFilename"] = _normalize_state_display_filename(state.get("lastSavedFilename"))
    for key in ("generatedFiles", "generatedSceneFiles"):
        values = state.get(key)
        if isinstance(values, list):
            state[key] = list(dict.fromkeys(
                _normalize_state_display_filename(item) for item in values if str(item or "").strip()
            ))
    return state


def load_auto_write_state(user_id: str, project_name: str) -> Dict[str, Any]:
    state_path = get_auto_write_state_path(user_id, project_name)
    data = load_json_file(state_path, default_auto_write_state) or {}
    state = default_auto_write_state()
    state.update(data)
    return _sanitize_state_display_names(state)


def save_auto_write_state(user_id: str, project_name: str, state: Dict[str, Any]) -> Dict[str, Any]:
    state_path = get_auto_write_state_path(user_id, project_name)
    os.makedirs(os.path.dirname(state_path), exist_ok=True)

    normalized_state = default_auto_write_state()
    normalized_state.update(state or {})
    _sanitize_state_display_names(normalized_state)
    normalized_state["updatedAt"] = _utc_now_iso()

    save_json_file_atomic(state_path, normalized_state)

    return normalized_state


class AutoWriteRunConflict(Exception):
    """调用者所见轮次已失效。"""


def patch_auto_write_state(
    user_id: str, project_name: str, *, expected_run_id: str | None = None, **fields: Any
) -> Dict[str, Any]:
    state_path = get_auto_write_state_path(user_id, project_name)
    with json_state_lock(state_path):
        state = load_auto_write_state(user_id, project_name)
        if expected_run_id is not None and state["runId"] != expected_run_id:
            raise AutoWriteRunConflict("自动写作轮次已变化，请刷新进度。")
        state.update(fields)
        return save_auto_write_state(user_id, project_name, state)


def acknowledge_auto_write(user_id: str, project_name: str, run_id: str) -> None:
    with json_state_lock(get_auto_write_state_path(user_id, project_name)):
        state = load_auto_write_state(user_id, project_name)
        if state["runId"] != run_id or state["status"] in {"idle", "running"}:
            raise AutoWriteRunConflict("任务仍在运行或轮次已变化，请刷新进度。")
        state["acknowledged"] = True
        save_auto_write_state(user_id, project_name, state)


def repair_stale_auto_write_states(userdata_root: str | None = None) -> int:
    """把进程退出遗留的活跃状态原子修正为可恢复的中断状态。"""
    if userdata_root is None:
        from core import utils as core_utils

        userdata_root = core_utils.USERDATA_ROOT

    root = os.path.abspath(userdata_root)
    if not os.path.isdir(root):
        return 0

    repaired = 0
    for directory, _, filenames in os.walk(root):
        if AUTO_WRITE_STATE_FILENAME not in filenames:
            continue
        state_path = os.path.join(directory, AUTO_WRITE_STATE_FILENAME)
        with json_state_lock(state_path):
            state = load_json_file(state_path, default_auto_write_state)
            if not isinstance(state, dict) or state.get("status") not in STALE_AUTO_WRITE_STATUSES:
                continue
            state["status"] = "interrupted"
            state["lastError"] = "服务进程已退出，原自动写作线程无法继续；可从已保存进度恢复。"
            state["updatedAt"] = _utc_now_iso()
            save_json_file_atomic(state_path, state)
            repaired += 1
    return repaired


def begin_auto_write_run(
    user_id: str,
    project_name: str,
    *,
    mode: str,
    export_format: str,
    start_chapter_index: int,
    start_scene_index: int = 0,
    total_chapters: int = 0,
    total_scenes: int = 0,
    from_director: bool = False,
    run_id: str | None = None,
) -> Dict[str, Any]:
    run_id = run_id or str(uuid.uuid4())
    return save_auto_write_state(
        user_id,
        project_name,
        {
            "runId": run_id,
            "status": "running",
            "mode": mode,
            "exportFormat": export_format,
            "requestedStartChapterIndex": start_chapter_index,
            "requestedStartSceneIndex": start_scene_index,
            "totalChapters": total_chapters,
            "totalScenes": total_scenes,
            "fromDirector": from_director,
            "currentChapterIndex": None,
            "currentChapterTitle": "",
            "currentSceneIndex": None,
            "currentSceneTitle": "",
            "phase": "",
            "phaseMessage": "",
            "phaseToolName": "",
            "lastCompletedChapterIndex": None,
            "lastCompletedChapterTitle": "",
            "nextChapterIndex": start_chapter_index,
            "availableResumeChapterIndex": start_chapter_index,
            "availableResumeSceneIndex": start_scene_index,
            "availableRestartChapterIndex": start_chapter_index,
            "lastSavedFilename": "",
            "generatedFiles": [],
            "lastError": "",
            "lastReviewDecision": "",
            "lastReviewGrade": "",
            "lastReviewTarget": "",
            "lastReviewTicketCount": 0,
            "lastReviewError": "",
            "startedAt": _utc_now_iso(),
            "completedAt": "",
            "acknowledged": False,
        },
    )


def _output_plan(user_id: str, project_name: str, outline: dict, export_format: str, *,
                 verify: list[dict] | None = None):
    """只读扫描一次正文。状态轮询只查文件名，作者打开恢复面板才按回执读取内容。"""
    root = get_project_stories_path(user_id, project_name)
    indexed: dict[tuple[int, int], list[str]] = {}
    if os.path.exists(root):
        for relative, _, parsed in list_story_files(root, file_format=export_format, strict=True):
            key = planned_identity(parsed)
            if key:
                indexed.setdefault(key, []).append(relative)

    receipts = {(item.get("chapterIndex"), item.get("sceneIndex")): item for item in verify or []
                if isinstance(item, dict)}
    # 优先核对离中断位置最近的稿件。超出上限时保留未核对状态，不能视为失效或缺稿。
    recent = set(list(receipts)[-128:])
    remaining = 8 * 1024 * 1024

    def check(paths, position, item):
        nonlocal remaining
        receipt = receipts.get(position)
        if len(paths) > 1:
            return "ambiguous"
        if not paths:
            return "missing" if receipt else "pending"
        if not receipt:
            return "existing"
        if position not in recent or not receipt.get("revision"):
            return "unchecked"
        try:
            path = safe_join(root, paths[0])
            if not os.path.isfile(path) or os.path.islink(path):
                return "unchecked"
            size = os.path.getsize(path)
            if size > remaining:
                return "unchecked"
            remaining -= size
            current, unit_id = read_manuscript_snapshot(user_id, project_name, path)
        except (OSError, LookupError, ValueError):
            return "unchecked"
        unchanged = receipt["revision"] == current.revision
        # 旧回执只有版本号。版本变化时仅凭大纲位置或同名文件不能认定是原稿。
        if unit_id and (unit_id == receipt.get("unitId") or (unchanged and not receipt.get("unitId"))):
            item["openTarget"] = {
                "path": build_display_story_path(*os.path.split(paths[0])),
                "unitId": unit_id, "revision": current.revision,
            }
        return "verified" if unchanged else "changed"

    chapters, scenes = [], []
    nodes = [node for node in outline.get("nodes") or [] if node.get("type") == "chapter"]
    for index, chapter in enumerate(nodes):
        number = chapter.get("chapter", index + 1)
        title = normalize_planned_chapter_title(number, chapter.get("title", f"Chapter {number}"))
        group = {"chapterIndex": index, "chapterNumber": number, "chapterTitle": title}
        first, exists = "", False
        for i, scene in enumerate(chapter.get("children") or []):
            label = normalize_planned_scene_title(int(number), i, scene.get("title", f"场景 {i + 1}"))
            expected = strip_story_filename_meta(build_scene_output_filename(number, title, i, label, export_format))
            if i == 0:
                first = expected
            paths = indexed.get((int(number), i + 1), [])
            exists |= bool(paths)
            filename = strip_story_filename_meta(os.path.basename(paths[0])) if paths else expected
            item = {**group, "sceneIndex": i, "sceneTitle": label, "filename": filename, "exists": bool(paths)}
            if verify is not None:
                item["recovery"] = check(paths, (index, i), item)
            scenes.append(item)
        chapters.append({**group, "filename": first or build_chapter_output_filename(title, export_format),
                         "exists": exists})
    return chapters, scenes


def build_auto_write_chapter_plan(user_id: str, project_name: str, outline: Dict[str, Any],
                                  export_format: str = "arc") -> List[Dict[str, Any]]:
    return _output_plan(user_id, project_name, outline, export_format)[0]


def build_auto_write_scene_plan(user_id: str, project_name: str, outline: Dict[str, Any],
                                export_format: str = "arc") -> List[Dict[str, Any]]:
    return _output_plan(user_id, project_name, outline, export_format)[1]


def auto_write_format(user_id: str, project: str) -> str:
    from core.project_settings import get_workspace_mode

    return "novel" if get_workspace_mode(user_id, project) == "novel" else "arc"


def project_write_state(user_id: str, project: str, *, verify_saved: bool = False) -> dict:
    """写作台与外部只读命令共享当前大纲、项目模式和回执核验。"""
    from story.outline_parser import parse_outline_markup

    path = safe_join(get_project_path(user_id, project), "大纲.txt")
    exists = os.path.isfile(path)
    outline = {"nodes": []}
    if exists:
        with open(path, encoding="utf-8") as handle:
            outline = parse_outline_markup(handle.read())
    return {**build_auto_write_state_payload(user_id, project, outline, auto_write_format(user_id, project),
                                             verify_saved=verify_saved), "outlineExists": exists}


def writing_receipts(user_id: str, project: str, *, offset: int, limit: int, attention_only: bool):
    """仅投影保存证据。排除生成预览、私有错误、文件名和未核实的稿件身份。"""
    from story.work_inventory import WritingReceipt, WritingReceipts

    payload = project_write_state(user_id, project, verify_saved=True)
    plan = {(row["chapterIndex"], row["sceneIndex"]): row for row in payload["sceneFiles"]}
    latest = {}
    for receipt in payload.get("savedScenes") or []:
        if not isinstance(receipt, dict):
            continue
        chapter, scene = receipt.get("chapterIndex"), receipt.get("sceneIndex")
        revision = receipt.get("revision")
        if (not all(type(n) is int and n >= 0 for n in (chapter, scene, receipt.get("chars")))
                or not isinstance(revision, str) or len(revision) != 64
                or any(c not in "0123456789abcdef" for c in revision)):
            raise ValueError("保存回执不可用")
        latest[chapter, scene] = receipt

    rows = []
    for position, receipt in sorted(latest.items()):
        item = plan.get(position, {})
        target = item.get("openTarget") or {}
        rows.append(WritingReceipt(
            chapter_index=position[0], scene_index=position[1], chars=receipt["chars"],
            saved_revision=receipt["revision"], recovery=item.get("recovery", "unmapped"),
            unit_id=target.get("unitId"), current_revision=target.get("revision"),
        ))
    # 翻页期间若轮次、保存证据或当前核验状态改变，调用方可据此丢弃旧页。
    evidence = [payload.get("runId"), payload["status"], [row.model_dump() for row in rows]]
    base = hashlib.sha256(json.dumps(evidence, sort_keys=True).encode()).hexdigest()
    attention = [row for row in rows if row.recovery != "verified"]
    selected = attention if attention_only else rows
    end = offset + limit
    return WritingReceipts(base=base, status=payload["status"], total=len(rows), attention=len(attention),
                           items=selected[offset:end], next_offset=end if end < len(selected) else None)


def build_auto_write_state_payload(
    user_id: str,
    project_name: str,
    outline: Dict[str, Any],
    export_format: str = "arc",
    *, verify_saved: bool = False,
) -> Dict[str, Any]:
    state = load_auto_write_state(user_id, project_name)
    effective_format = export_format or state.get("exportFormat") or "arc"
    chapter_plan, scene_plan = _output_plan(
        user_id, project_name, outline, effective_format,
        verify=(state.get("savedScenes") or []) if verify_saved else None,
    )
    resumable = state.get("status") in {"running", "chapter_paused", "interrupted", "error"}
    total_chapters = state.get("totalChapters") or len(chapter_plan)
    total_scenes = state.get("totalScenes") or sum(
        len(ch.get("children") or [])
        for ch in (outline.get("nodes") or [])
        if ch.get("type") == "chapter"
    )
    # ── completedScenes 计算策略 ──
    # 活跃轮次（running / chapter_paused）：使用 generatedSceneFiles 计数，
    # 避免磁盘上旧文件导致进度条提前到 100%。
    # complete：强制等于 totalScenes，保证前端进度条精确到顶。
    # 其他状态（idle / interrupted / error）：回退到磁盘文件存在性。
    status = state.get("status", "idle")
    if status == "complete":
        completed_scenes = total_scenes
    elif status in ("running", "chapter_paused"):
        completed_scenes = len(state.get("generatedSceneFiles") or [])
    else:
        completed_scenes = sum(1 for s in scene_plan if s.get("exists"))

    return {
        **state,
        # 前端期望字段（直接在 state 顶层）
        "totalChapters": total_chapters,
        "totalScenes": total_scenes,
        "completedScenes": completed_scenes,
        # 向下兼容字段
        "chapterFiles": chapter_plan,
        "chapterCount": len(chapter_plan),
        "sceneFiles": scene_plan,
        "resumable": resumable,
    }
