from __future__ import annotations

import json
import os
from typing import Any, Literal

from langchain.tools import tool
from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator

from agents.auto_write_service import load_auto_write_status, start_auto_write_background
from core.utils import get_project_path, project_instance_key
from core.project_settings import STORY_TAG_VALUE_UNSET, get_project_story_tags, get_workspace_mode, set_project_story_tags
from agents.story_terminology import get_story_terminology

from .common import ToolExecutionContext


def format_work_tracker_validation_error(tool_args: Any, error: Exception) -> str:
    """把任务板参数校验错误转换为可直接修正的工具回执。"""
    operations = tool_args.get("operations") if isinstance(tool_args, dict) else None
    findings: list[str] = []

    if isinstance(operations, list):
        for index, raw_operation in enumerate(operations):
            if not isinstance(raw_operation, dict):
                continue

            operation = str(raw_operation.get("operation") or "").strip().lower()
            single_id = str(raw_operation.get("item_id") or "").strip()
            batch_ids = raw_operation.get("item_ids")
            has_batch_ids = isinstance(batch_ids, list) and any(
                str(value or "").strip() for value in batch_ids
            )
            has_target = bool(single_id or has_batch_ids)

            if operation == "set_status":
                if not has_target:
                    findings.append(
                        f"operations[{index}] 的 set_status 缺少 item_id 或 item_ids"
                    )
                status = str(raw_operation.get("status") or "").strip().lower()
                if status not in {"pending", "in_progress", "completed", "blocked"}:
                    findings.append(
                        f"operations[{index}] 的 set_status 缺少有效 status"
                    )
            elif operation == "delete" and not has_target:
                findings.append(
                    f"operations[{index}] 的 delete 缺少 item_id 或 item_ids"
                )
            elif operation == "edit":
                if not single_id and not has_batch_ids:
                    findings.append(f"operations[{index}] 的 edit 缺少唯一 item_id")
                if not isinstance(raw_operation.get("item"), dict):
                    findings.append(f"operations[{index}] 的 edit 缺少 item")
            elif operation in {"add", "insert"}:
                item = raw_operation.get("item")
                if not isinstance(item, dict) or not str(item.get("task") or "").strip():
                    findings.append(
                        f"operations[{index}] 的 {operation} 缺少 item.task"
                    )
                if operation == "insert" and raw_operation.get("position") is None:
                    findings.append(f"operations[{index}] 的 insert 缺少 position")

    if findings:
        return (
            "任务板更新失败："
            + "；".join(findings)
            + "。每个 operations 元素都是独立对象，不能继承其他元素的 item_id、item_ids 或 status；"
            "请从当前进度板复制真实 id 后重新调用。"
        )

    detail = str(error).strip() or "参数校验失败"
    return (
        f"任务板更新失败：{detail}。"
        "每个 operations 元素都是独立对象，请完整填写该操作需要的字段后重新调用。"
    )


class TriggerAutoWriteInput(BaseModel):
    start_chapter: int = Field(default=1, description="从第几章开始写作（1=第一章）。若要续写未完成的任务，请基于已完成章节向后推算")
    start_scene: int = Field(default=1, description="在起始章内从第几个场景开始写作（1=该章第一个场景）。仅对起始章有效，后续章节总是从第 1 个场景开始")
    mode: str = Field(default="continuous_write", description="写作模式：continuous_write=连续写作全部章节（无人值守直达结束）；chapter_by_chapter=逐章写作（写完一章后暂停断开）")
    auto_review: bool = Field(default=False, description="是否在每个场景保存后自动触发 Critic 轻量审稿，并将修订工单写入 StoryMemory。默认关闭；只有用户明确要求边写边审时才开启，且不会自动改写正文。")


class WorkTrackerItemInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task: str = Field(description="任务描述。稳定任务 ID 由系统自动生成，不要自行提供 ID。")
    status: Literal["pending", "in_progress", "completed", "blocked"] = Field(default="pending", description="任务状态。")
    priority: Literal["high", "medium", "low"] = Field(default="medium", description="任务优先级。")
    notes: str = Field(default="", description="结果、失败原因、重做要求或其他备注。")


class WorkTrackerOperationItemInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task: str | None = Field(default=None, description="任务描述。add/insert 必填；edit 时仅在修改描述时传入。")
    status: Literal["pending", "in_progress", "completed", "blocked"] | None = Field(default=None, description="任务状态。通常使用 set_status 操作修改状态。")
    priority: Literal["high", "medium", "low"] | None = Field(default=None, description="任务优先级。")
    notes: str | None = Field(default=None, description="add/insert 的初始备注；edit 时用于修改备注。")


class WorkTrackerOperationInput(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "operation": "set_status",
                    "item_id": "task_x",
                    "status": "completed",
                },
                {
                    "operation": "set_status",
                    "item_id": "task_y",
                    "status": "in_progress",
                },
            ],
        },
    )

    operation: Literal["add", "insert", "edit", "delete", "set_status"] = Field(
        description=(
            "条目操作：add=末尾新增；insert=指定位置插入；edit=修改内容/优先级/备注；"
            "delete=彻底删除；set_status=只修改状态。operations 数组中的每一项都必须独立完整，"
            "不能继承相邻项的字段。"
        ),
    )
    item_id: str | None = Field(
        default=None,
        description=(
            "单个目标任务 ID，适用于 edit/delete/set_status；set_status 使用单个目标时必须提供。"
            "必须逐字复制当前进度板中的 id，不要使用任务名称、数组下标或自行编造。"
        ),
    )
    item_ids: list[str] | None = Field(
        default=None,
        description=(
            "批量目标任务 ID，适用于 delete/set_status；使用批量目标时必须传非空数组。"
            "数组中的每个 ID 都必须逐字复制当前进度板中的 id。"
        ),
    )
    item: WorkTrackerOperationItemInput | None = Field(default=None, description="add/insert 时传任务内容；edit 时只传需要修改的字段，禁止传 ID。set_status 不使用 item。备注只能通过 edit 的 item.notes 修改。")
    position: int | None = Field(default=None, ge=1, description="insert 的 1 基位置。")
    status: Literal["pending", "in_progress", "completed", "blocked"] | None = Field(
        default=None,
        description=(
            "仅供 set_status 使用的目标状态；每个 set_status 都必须同时提供 item_id 或 item_ids。"
            "标记完成请传 completed；删除任务必须使用 delete。"
        ),
    )

    @model_validator(mode="before")
    @classmethod
    def _explain_misplaced_fields(cls, value):
        if not isinstance(value, dict):
            return value
        operation = str(value.get("operation") or "").strip().lower()
        if operation == "set_status" and "notes" in value:
            raise ValueError("set_status 只允许 operation、item_id/item_ids、status；备注请另用 edit，并传 item.notes。")
        if operation == "set_status" and value.get("item") is not None:
            raise ValueError("set_status 不使用 item；只传目标 ID 和顶层 status。备注请另用 edit，并传 item.notes。")
        if operation in {"add", "insert", "edit"} and "notes" in value:
            raise ValueError(f"{operation} 的备注必须放在 item.notes，不能传顶层 notes。")
        return value

    @model_validator(mode="after")
    def _validate_operation_shape(self):
        target_ids = [str(value).strip() for value in (self.item_ids or []) if str(value).strip()]
        if self.item_id and self.item_id.strip():
            target_ids.append(self.item_id.strip())

        if self.operation in {"add", "insert"}:
            if self.item is None or not str(self.item.task or "").strip():
                raise ValueError(f"{self.operation} 操作必须提供包含 task 的 item。")
            if self.operation == "insert" and self.position is None:
                raise ValueError("insert 操作必须提供从 1 开始的 position。")
        elif self.operation == "edit":
            if len(set(target_ids)) != 1 or self.item is None:
                raise ValueError("edit 操作必须提供唯一 item_id 和待修改的 item 字段。")
        elif self.operation == "delete" and not target_ids:
            raise ValueError("delete 操作必须提供 item_id 或 item_ids。")
        elif self.operation == "set_status" and (not target_ids or self.status is None):
            raise ValueError("set_status 操作必须提供 item_id/item_ids 和 status；备注请另用 edit。")
        return self


class WorkTrackerInput(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    overwrite: bool = Field(default=False, description="仅在创建全新计划或用户明确要求重建任务板时设为 true；已有任务板的日常推进必须保持 false。")
    items: list[WorkTrackerItemInput] | None = Field(default=None, validation_alias=AliasChoices("items", "tasks", "todo_items"), description="仅 overwrite=true 时有效，用于提供新的完整任务列表。")
    operations: list[WorkTrackerOperationInput] | None = Field(
        default=None,
        description=(
            "增量操作列表，可批量执行。每个数组元素独立校验，字段不会从其他元素继承。"
            "set_status 必须在同一个元素中同时填写 item_id 或 item_ids，以及 status；"
            "edit 使用 item 包裹待修改字段（备注放在 item.notes）。"
        ),
        json_schema_extra={
            "examples": [
                [
                    {"operation": "set_status", "item_id": "task_x", "status": "completed"},
                    {"operation": "set_status", "item_id": "task_y", "status": "in_progress"},
                ],
            ],
        },
    )
    summary: str | None = Field(default=None, validation_alias=AliasChoices("summary", "goal", "objective"), description="任务板总目标；不传则保持原值。")
    contract: dict | None = Field(default=None, description="结构化创作契约；不传则保持原值。")

    @model_validator(mode="after")
    def _validate_update_mode(self):
        if self.overwrite:
            if self.items is None:
                raise ValueError("overwrite=true 时必须提供完整 items。")
            if self.operations:
                raise ValueError("整板覆盖与增量 operations 不能在同一次调用中混用。")
        elif self.items is not None:
            raise ValueError("增量更新不能直接传 items；创建全新计划时请显式设置 overwrite=true。")
        elif not self.operations and self.summary is None and self.contract is None:
            raise ValueError("增量更新必须提供 operations、summary 或 contract。")
        return self


class CheckScriptwriterStatusInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class UpdateProjectStoryTagsInput(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    workspace_mode: str | None = Field(default=None, validation_alias=AliasChoices("workspace_mode", "workspaceMode", "mode"), description="只读兼容字段：项目创作模式只能在创建项目时决定，创建后不可通过此工具修改。")
    style: str | None = Field(default=None, description="风格，单选字符串，如 '治愈'、'悬疑'。")
    genres: list[str] | None = Field(default=None, description="题材，多选字符串数组，如 ['仙侠', '冒险']；即使只有一个也必须传数组。")
    tones: list[str] | None = Field(default=None, description="基调，多选字符串数组，如 ['暗黑', '治愈']；即使只有一个也必须传数组。")
    worldviews: list[str] | None = Field(default=None, description="世界观，多选字符串数组，如 ['修真']；即使只有一个也必须传数组。")
    pov: str | None = Field(default=None, validation_alias=AliasChoices("pov", "point_of_view", "pointOfView"), description="人称视角，单选字符串，如 '第一人称'、'第三人称全知'。")
    length_hint: str | None = Field(default=None, validation_alias=AliasChoices("length_hint", "lengthHint", "length"), description="作品规模，单选字符串，如 '短篇'、'中篇'、'长篇'；不要填写单章或单场目标。")
    scene_length_hint: str | None = Field(default=None, validation_alias=AliasChoices("scene_length_hint", "sceneLengthHint", "scene_length"), description="历史兼容字段 scene_length_hint：表示当前 story_unit 的正文篇幅软目标；剧本模式解释为场景，小说模式解释为章节。concise=精简、standard=标准、expanded=充实。不要按字段名猜测层级。")
    scene_target_chars: int | None = Field(default=None, ge=100, le=100000, validation_alias=AliasChoices("scene_target_chars", "sceneTargetChars", "target_chars"), description="历史兼容字段 scene_target_chars：当前 story_unit（剧本场景/小说章节）的正文目标字符数，作为软目标；具体值存在时优先于三档区间。不要将其理解为固定的场景字数。")
    clear_scene_target_chars: bool = Field(default=False, validation_alias=AliasChoices("clear_scene_target_chars", "clearSceneTargetChars"), description="是否清除项目级具体字数目标，恢复仅按三档控制。")
    active_inspiration_id: str | None = Field(default=None, validation_alias=AliasChoices("active_inspiration_id", "activeInspirationId"), description="当前生效的灵感 ID，可选字符串，用于追溯来源。")

    @model_validator(mode="before")
    @classmethod
    def _normalize_wrapped_story_tags(cls, value):
        if not isinstance(value, dict):
            return value
        data = dict(value)
        for wrapper_key in ("story_tags", "storyTags", "tags", "data", "payload"):
            wrapped = data.get(wrapper_key)
            if isinstance(wrapped, dict):
                data.pop(wrapper_key, None)
                data = {**wrapped, **data}
                break
        return data

    @field_validator("genres", "tones", "worldviews", mode="before")
    @classmethod
    def _normalize_tag_list(cls, value):
        if value is None or isinstance(value, list):
            return value
        if isinstance(value, str):
            import re

            return [item.strip() for item in re.split(r"[,，、\n]", value) if item.strip()]
        return value


@tool(args_schema=TriggerAutoWriteInput)
def trigger_auto_write(
    start_chapter: int = 1,
    start_scene: int = 1,
    mode: str = "continuous_write",
    auto_review: bool = False,
) -> str:
    """在后台启动自动写作任务。"""
    start_chapter_index = max(0, start_chapter - 1)
    start_scene_index = max(0, start_scene - 1)

    user_id, project_name = ToolExecutionContext.get_context()
    instance = project_instance_key(str(user_id), project_name)
    workspace_mode = get_workspace_mode(str(user_id), project_name)
    terms = get_story_terminology(workspace_mode)
    export_format = "novel" if workspace_mode == "novel" else "arc"
    project_path = get_project_path(user_id, project_name)
    from story.outline_parser import parse_outline_markup

    outline_path = os.path.join(project_path, "大纲.txt")

    if not os.path.exists(outline_path):
        return "触发写作失败：当前项目尚无大纲（大纲.txt 不存在），请先完成大纲规划。"

    try:
        with open(outline_path, "r", encoding="utf-8") as f:
            outline = parse_outline_markup(f.read())
    except Exception as e:
        return f"触发写作失败：读取大纲出错 — {e}"

    chapter_nodes = [n for n in (outline.get("nodes") or []) if n.get("type") == "chapter"]
    total_chapters = len(chapter_nodes)
    if total_chapters == 0:
        return f"触发写作失败：大纲中未找到任何{terms['group']}，请检查大纲.txt 格式。"

    if start_chapter_index >= total_chapters:
        return f"触发写作失败：start_chapter_index={start_chapter_index} 超出{terms['group']}范围（共 {total_chapters} 个{terms['group']}）。"

    total_scenes = sum(len(ch.get("children") or []) for ch in chapter_nodes[start_chapter_index:])

    start_result = start_auto_write_background(
        project_instance=instance,
        user_id=str(user_id),
        project_name=project_name,
        outline=outline,
        mode=mode,
        start_chapter_index=start_chapter_index,
        start_scene_index=start_scene_index,
        export_format=export_format,
        context_strategy="accumulate",
        auto_review=auto_review,
        from_director=True,
    )
    if not start_result.started:
        return f"触发写作失败：{start_result.error or '当前项目已有自动写作任务正在运行。'}"

    remaining_chapters = total_chapters - start_chapter_index

    side_band_meta = json.dumps(
        {
            "runId": start_result.entry.run_id,
            "project_name": project_name,
            "start_chapter_index": start_chapter_index,
            "start_scene_index": start_scene_index,
            "mode": mode,
            "export_format": export_format,
            "auto_review": auto_review,
            "total_chapters": remaining_chapters,
            "total_scenes": total_scenes,
        },
        ensure_ascii=False,
    )

    return (
        f"__director_auto_write_started__:{side_band_meta}\n"
        f"自动写作任务已在后台启动。\n"
        f"- 项目：{project_name}\n"
        f"- 从第 {start_chapter_index + 1} 个{terms['group']}的第 {start_scene_index + 1} 个{terms['unit']}开始，"
        f"共 {remaining_chapters} 个{terms['group']}，{total_scenes} 个{terms['unit']}\n"
        f"- 输出格式：{export_format}（由项目 story tags 创作模式决定）\n"
        f"- 模式：{mode}\n"
        f"- 自动审稿：{'开启' if auto_review else '关闭'}\n"
        f"写作已在后台进行，前端顶部状态条将实时显示进度，你可以在进度面板中随时中断任务。"
    )


@tool(args_schema=CheckScriptwriterStatusInput)
def check_scriptwriter_status() -> str:
    """查询自动写作状态与编剧任务板。"""
    user_id, project_name = ToolExecutionContext.get_context()
    terms = get_story_terminology(get_workspace_mode(str(user_id), project_name))

    try:
        aw_state = load_auto_write_status(user_id, project_name)
    except Exception as e:
        aw_state = {"status": "unknown", "lastError": str(e)}

    status = aw_state.get("status", "idle")
    status_labels = {
        "idle": "待机（尚未启动任何写作任务）",
        "running": "✅ 正在写作中",
        "chapter_paused": f"⏸️  {terms['group']}暂停（写完一个{terms['group']}后暂停，等待指令）",
        "interrupted": "⚠️  被中断（客户端断开连接或手动停止）",
        "error": "❌ 写作异常（发生错误）",
        "complete": "🎉 已全部完成",
        "unknown": "状态未知",
    }
    status_label = status_labels.get(status, status)

    lines = ["══ 编剧自动写作状态 ══", f"状态：{status_label}"]

    if status == "running":
        ch_idx = aw_state.get("currentChapterIndex")
        ch_title = aw_state.get("currentChapterTitle", "")
        sc_title = aw_state.get("currentSceneTitle", "")
        if ch_idx is not None:
            lines.append(f"当前{terms['group']}：第 {ch_idx + 1} 个 · {ch_title}")
        if sc_title:
            lines.append(f"当前{terms['unit']}：{sc_title}")
        started = aw_state.get("startedAt", "")
        if started:
            lines.append(f"启动时间：{started}")
    elif status in ("chapter_paused", "interrupted"):
        next_idx = aw_state.get("nextChapterIndex")
        if next_idx is not None:
            lines.append(f"下一{terms['group']}索引：{next_idx}（可从此处继续）")
        last_error = aw_state.get("lastError", "")
        if last_error:
            lines.append(f"中断原因：{last_error}")
    elif status == "error":
        last_error = aw_state.get("lastError", "（未记录错误原因）")
        lines.append(f"错误详情：{last_error}")
        resume_idx = aw_state.get("availableResumeChapterIndex")
        if resume_idx is not None:
            lines.append(f"可从第 {resume_idx + 1} 个{terms['group']}重试（start_chapter_index={resume_idx}）")
    elif status == "complete":
        completed_at = aw_state.get("completedAt", "")
        if completed_at:
            lines.append(f"完成时间：{completed_at}")
        scene_files = aw_state.get("generatedSceneFiles", [])
        lines.append(f"共生成{terms['unit']}正文文件：{len(scene_files)} 个")

    lines.append("")

    project_path = get_project_path(user_id, project_name)
    tracker_path = os.path.join(project_path, "work_tracker_agent_scriptwriter.json")
    lines.append("══ 编剧任务板（Work Tracker）══")

    try:
        if not os.path.exists(tracker_path):
            lines.append("任务板为空（无历史记录）")
        else:
            with open(tracker_path, "r", encoding="utf-8") as f:
                tracker = json.load(f)
            items = tracker.get("items") or []
            summary = tracker.get("summary", "")
            contract = tracker.get("contract") or {}
            updated = tracker.get("updated_at", "")

            if summary:
                lines.append(f"目标：{summary}")
            if contract:
                lines.append("创作契约：")
                for key, value in contract.items():
                    if isinstance(value, (dict, list)):
                        value_text = json.dumps(value, ensure_ascii=False)
                    else:
                        value_text = str(value)
                    lines.append(f"- {key}：{value_text}")
            if updated:
                lines.append(f"最后更新：{updated}")

            if not items:
                lines.append("任务板为空")
            else:
                lines.append(f"共 {len(items)} 个任务：")
                for idx, item in enumerate(items, 1):
                    status_icon = {
                        "completed": "✅",
                        "in_progress": "🔄",
                        "blocked": "🚫",
                    }.get(item.get("status", ""), "⬜")
                    priority = item.get("priority", "")
                    priority_tag = f"[{priority}] " if priority else ""
                    notes = f"  → {item['notes']}" if item.get("notes") else ""
                    lines.append(f"{idx}. {status_icon} {priority_tag}{item.get('task', '（无描述）')}{notes}")
    except Exception as e:
        lines.append(f"读取任务板失败：{e}")

    return "\n".join(lines)


@tool(args_schema=WorkTrackerInput)
def work_tracker(
    overwrite: bool = False,
    items: list[dict] | None = None,
    operations: list[dict] | None = None,
    summary: str | None = None,
    contract: dict | None = None,
) -> str:
    """更新当前 Agent 的持久任务板；当前板面已由系统自动注入消息尾部。状态用 set_status，备注等字段用 edit。"""
    from agents.work_tracker import update_work_tracker

    user_id, project_name = ToolExecutionContext.get_context()
    agent_id = ToolExecutionContext.get_agent_id() or "unknown"

    effective_contract = contract
    if effective_contract is None and overwrite:
        try:
            story_tags = get_project_story_tags(user_id, project_name)
            if story_tags:
                effective_contract = {
                    "workspace_mode": story_tags.get("workspace_mode", "script"),
                    "style": story_tags.get("style"),
                    "genres": story_tags.get("genres", []),
                    "tones": story_tags.get("tones", []),
                    "worldviews": story_tags.get("worldviews", []),
                    "pov": story_tags.get("pov"),
                    "length_hint": story_tags.get("length_hint"),
                    "scene_length_hint": story_tags.get("scene_length_hint", "standard"),
                }
        except Exception:
            effective_contract = None
    try:
        data = update_work_tracker(
            user_id,
            project_name,
            agent_id,
            overwrite=overwrite,
            items=items,
            operations=operations,
            summary=summary,
            contract=effective_contract,
        )
    except ValueError as exc:
        return f"任务板更新失败：{exc}"
    return json.dumps(data, ensure_ascii=False)


@tool
def read_project_story_tags() -> str:
    """读取当前项目的故事主题参数（风格/题材/基调/世界观/人称/作品规模/单次正文目标）。
    
    这些参数是"项目宪法"，贯穿整个创作周期，所有 Agent 通过 context_provider 统一读取。
    返回格式化的文本，若某项未设置则标注"未设置"。
    """
    user_id, project_name = ToolExecutionContext.get_context()
    
    try:
        tags = get_project_story_tags(user_id, project_name)
    except Exception as e:
        return f"读取项目故事主题参数失败：{e}"
    
    lines = ["══ 项目故事主题参数 ══"]

    workspace_mode = tags.get("workspace_mode", "script")
    mode_label = "小说模式（novel）" if workspace_mode == "novel" else "剧本模式（script）"
    lines.append(f"创作模式：{mode_label}（创建项目时锁定，不可通过 story tags 修改）")
    
    # POV 醒目展示
    pov = tags.get("pov")
    if pov:
        lines.append(f"⚠️ 人称视角：{pov}（已锁定）")
    else:
        lines.append("人称视角：未设置")
    
    # 其他参数
    style = tags.get("style")
    lines.append(f"风格：{style or '未设置'}")
    
    genres = tags.get("genres", [])
    lines.append(f"题材：{'、'.join(genres) if genres else '未设置'}")
    
    tones = tags.get("tones", [])
    lines.append(f"基调：{'、'.join(tones) if tones else '未设置'}")
    
    worldviews = tags.get("worldviews", [])
    lines.append(f"世界观：{'、'.join(worldviews) if worldviews else '未设置'}")
    
    length_hint = tags.get("length_hint")
    lines.append(f"作品规模：{length_hint or '未设置'}")

    scene_length_labels = {"concise": "精简", "standard": "标准", "expanded": "充实"}
    terms = get_story_terminology(workspace_mode)
    scene_length_hint = tags.get("scene_length_hint", "standard")
    lines.append(
        f"{terms['unit_body']}目标：{scene_length_labels.get(scene_length_hint, '标准')}（软目标；"
        f"scene_length_hint 为历史兼容字段，按当前模式表示{terms['unit']}）"
    )
    scene_target_chars = tags.get("scene_target_chars")
    lines.append(
        f"{terms['unit_body']}目标字数：约 {scene_target_chars} 个可见正文字符（软目标，优先于档位区间；"
        f"scene_target_chars 为历史兼容字段，表示{terms['unit']}正文）"
        if scene_target_chars
        else f"{terms['unit_body']}目标字数：自动（使用档位区间；scene_target_chars 为历史兼容字段）"
    )
    
    return "\n".join(lines)


@tool(args_schema=UpdateProjectStoryTagsInput)
def update_project_story_tags(
    workspace_mode: str | None = None,
    style: str | None = None,
    genres: list[str] | None = None,
    tones: list[str] | None = None,
    worldviews: list[str] | None = None,
    pov: str | None = None,
    length_hint: str | None = None,
    scene_length_hint: str | None = None,
    scene_target_chars: int | None = None,
    clear_scene_target_chars: bool = False,
    active_inspiration_id: str | None = None,
) -> str:
    """更新当前项目的故事主题参数（部分更新，仅覆盖传入的字段）。
    
    这些参数是"项目宪法"，贯穿整个创作周期，所有 Agent 通过 context_provider 统一读取。
    Director 在"从头创作"流程中应调用此工具固化用户确认的创作参数。
    """
    user_id, project_name = ToolExecutionContext.get_context()
    
    try:
        tags = set_project_story_tags(
            user_id=user_id,
            project_name=project_name,
            style=style,
            genres=genres,
            tones=tones,
            worldviews=worldviews,
            pov=pov,
            length_hint=length_hint,
            scene_length_hint=scene_length_hint,
            scene_target_chars=(
                None if clear_scene_target_chars
                else scene_target_chars if scene_target_chars is not None else STORY_TAG_VALUE_UNSET
            ),
            active_inspiration_id=active_inspiration_id,
        )
    except Exception as e:
        return f"更新项目故事主题参数失败：{e}"
    
    # 构建更新摘要
    updated_fields = []
    if workspace_mode is not None:
        locked_mode = tags.get("workspace_mode", get_workspace_mode(str(user_id), project_name))
        locked_label = "novel" if locked_mode == "novel" else "script"
        updated_fields.append(f"创作模式已锁定为 {locked_label}，忽略修改请求")
    if style is not None:
        updated_fields.append(f"风格={style}")
    if genres is not None:
        updated_fields.append(f"题材={genres}")
    if tones is not None:
        updated_fields.append(f"基调={tones}")
    if worldviews is not None:
        updated_fields.append(f"世界观={worldviews}")
    if pov is not None:
        updated_fields.append(f"人称视角={pov}")
    if length_hint is not None:
        updated_fields.append(f"作品规模={length_hint}")
    terms = get_story_terminology(tags.get("workspace_mode"))
    if scene_length_hint is not None:
        scene_length_labels = {"concise": "精简", "standard": "标准", "expanded": "充实"}
        normalized_scene_length = tags.get("scene_length_hint", "standard")
        updated_fields.append(
            f"{terms['unit_body']}目标={scene_length_labels.get(normalized_scene_length, '标准')}"
            "（scene_length_hint 为历史兼容字段）"
        )
    if clear_scene_target_chars:
        updated_fields.append(f"{terms['unit_body']}目标字数=自动（scene_target_chars 为历史兼容字段）")
    elif scene_target_chars is not None:
        updated_fields.append(
            f"{terms['unit_body']}目标字数≈{tags.get('scene_target_chars')}字"
            "（scene_target_chars 为历史兼容字段）"
        )
    if active_inspiration_id is not None:
        updated_fields.append(f"灵感ID={active_inspiration_id}")
    
    summary = "、".join(updated_fields) if updated_fields else "无变更"
    
    return f"项目故事主题参数已更新：{summary}\n所有 Agent 将在下次对话时自动读取新参数。"
