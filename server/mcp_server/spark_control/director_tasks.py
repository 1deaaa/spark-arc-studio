"""
MCP 导演任务管理器。

这里把 MCP 侧的导演调用建模为“远程工单”，而不是同步聊天返回。
外部客户端提交任务后立即拿到 task_id，再通过查询接口读取状态、事件和结果。
"""

from __future__ import annotations

import logging
import re
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from agents.routes.chat_persistence import ChatStreamAccumulator
from agents.stream_semantics import coerce_stream_error_text
from core.json_state import load_json_file, save_json_file_atomic
from core.utils import USERDATA_ROOT, bind_project_instance, project_instance_key, validate_project_name
from mcp_server.shared.tool_adapter import ensure_query_context


TERMINAL_STATUSES = {"completed", "cancelled", "error"}
logger = logging.getLogger(__name__)


class SnapshotUnavailable(RuntimeError):
    def __init__(self):
        super().__init__("导演工单快照无法核对，请先修复或恢复备份")


@dataclass
class DirectorTaskEntry:
    """一个 MCP 导演远程工单的运行态。"""

    task_id: str
    user_id: str
    project_name: str
    instruction: str
    intent: str
    return_style: str
    stop_event: threading.Event
    project_instance: str
    request_id: str | None = None
    status: str = "queued"
    phase: str = "queued"
    current_agent: str = ""
    summary: str = "任务已排队。"
    started_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    finished_at: float = 0.0
    error_message: str = ""
    event_log: list[dict[str, Any]] = field(default_factory=list)
    next_seq: int = 0
    accumulator: ChatStreamAccumulator = field(init=False)
    lock: threading.RLock = field(default_factory=threading.RLock)

    def __post_init__(self) -> None:
        self.accumulator = ChatStreamAccumulator(
            channel="mcp_director_task",
            task_id=self.task_id,
        )

    def append_event(self, event: Any, *, terminal: str = "") -> dict[str, Any] | None:
        if isinstance(event, dict):
            payload = dict(event)
        elif isinstance(event, str):
            payload = {"event": "assistant_delta", "text": event}
        else:
            payload = {"event": "assistant_delta", "text": str(event)}

        with _snapshot_locks[hash(self.user_id) % len(_snapshot_locks)], self.lock:
            # 状态和对应事件在同一把锁内提交，取消与后台收尾只有一个能获胜。
            if self.status in TERMINAL_STATUSES:
                return None
            previous_seq = self.next_seq
            previous_count = len(self.event_log)
            self._record(payload, terminal)
            try:
                _save_user_snapshot(self.user_id)
            except Exception:
                logger.warning("MCP 导演工单状态持久化失败")
                warning = "工单快照保存失败，请核对已提交的内容后再继续。"
                self.stop_event.set()
                if terminal == "completed":
                    # 成功帧尚未发布，复用它的序号发布失败，避免观察到两个终态。
                    self.event_log.pop()
                    self.next_seq = previous_seq
                if terminal not in {"error", "cancelled"}:
                    self._record({"event": "error", "data": warning, "message": warning}, "error")
                self.event_log[-1]["persistence_error"] = warning
                try:
                    _save_user_snapshot(self.user_id)
                except Exception:
                    logger.warning("MCP 导演工单失败终态仅保留在内存中")
            for frame in self.event_log[previous_count:]:
                self.accumulate(frame)
            if not terminal and self.status in TERMINAL_STATUSES:
                return None
            return dict(self.event_log[-1])

    def accumulate(self, event: dict[str, Any]) -> None:
        # 聊天展示会把错误文案拼入正文，工单已有独立错误字段，保留原始回答。
        if event.get("event") == "error":
            event = {**event, "message": ""}
        self.accumulator.append_event(event, seq=int(event.get("seq") or 0))

    @property
    def persistence_error(self) -> str:
        return str(self.event_log[-1].get("persistence_error") or "") if self.event_log else ""

    def _record(self, payload: dict[str, Any], terminal: str) -> None:
        if terminal:
            payload["status"] = terminal
            self.status = terminal
            self.phase = str(payload.get("phase") or terminal)
            self.finished_at = time.time()
            if terminal == "cancelled":
                self.stop_event.set()
                self.summary = "导演任务已取消。"
            elif terminal == "error":
                self.error_message = coerce_stream_error_text(payload.get("data")) or coerce_stream_error_text(payload)
            else:
                self.summary = str(payload.get("message") or "导演任务已完成。")
        elif payload.get("event") == "task_started":
            self.status = "running"
            self.phase = "director_starting"
            self.summary = "导演正在接收远程工单。"
        self.next_seq += 1
        payload["seq"] = self.next_seq
        payload["task_id"] = self.task_id
        self.event_log.append(payload)
        self.updated_at = time.time()
        self._refresh_progress_from_event(payload)

    def _refresh_progress_from_event(self, event: dict[str, Any]) -> None:
        event_name = str(event.get("event") or "").strip()
        source_agent = str(event.get("source_agent") or "").strip()
        if source_agent:
            self.current_agent = source_agent

        if event_name == "agent_turn_started":
            self.phase = "agent_turn"
            self.summary = f"{source_agent or 'Agent'} 正在处理任务。"
        elif event_name in {"tool_intent_started", "tool_exec_started"}:
            tool_name = str(event.get("tool_name") or "").strip()
            self.phase = "tool_running"
            self.summary = f"正在调用工具 {tool_name}。" if tool_name else "正在调用工具。"
        elif event_name == "tool_exec_finished":
            tool_name = str(event.get("tool_name") or "").strip()
            self.phase = "tool_finished"
            self.summary = f"工具 {tool_name} 已完成。" if tool_name else "工具调用已完成。"
        elif event_name == "tool_exec_failed":
            tool_name = str(event.get("tool_name") or "").strip()
            self.phase = "tool_failed"
            self.summary = f"工具 {tool_name} 调用失败。" if tool_name else "工具调用失败。"
        elif event_name == "director_auto_write_started":
            self.phase = "background_auto_write_started"
            self.summary = "导演已启动后台自动写作任务。"
        elif event_name == "error":
            self.phase = str(event.get("phase") or "error")
            self.summary = str(event.get("message") or "导演任务发生错误。")

    def events_after(self, after_seq: int = 0, limit: int = 50) -> list[dict[str, Any]]:
        cursor = max(0, int(after_seq or 0))
        capped = max(1, min(int(limit or 50), 200))
        with self.lock:
            return [dict(evt) for evt in self.event_log if int(evt.get("seq") or 0) > cursor][:capped]

    def status_payload(self, *, include_latest_events: bool = True) -> dict[str, Any]:
        with self.lock:
            payload = {
                "task_id": self.task_id,
                "project_name": self.project_name,
                "status": self.status,
                "phase": self.phase,
                "current_agent": self.current_agent,
                "summary": self.summary,
                "started_at": self.started_at,
                "updated_at": self.updated_at,
                "finished_at": self.finished_at,
                "last_seq": self.next_seq,
                "error": self.error_message,
                "persistence_error": self.persistence_error,
                "result_available": self.status in TERMINAL_STATUSES,
            }
            if self.request_id:
                payload["request_id"] = self.request_id
            if include_latest_events:
                payload["latest_events"] = [dict(evt) for evt in self.event_log[-10:]]
            return payload

    def result_payload(self) -> dict[str, Any]:
        with self.lock:
            metadata = self.accumulator.build_metadata(stream_status=self.status)
            changed_artifacts = self.accumulator.delivery.changed_artifacts()
            return {
                "task_id": self.task_id,
                "project_name": self.project_name,
                "status": self.status,
                "user_summary": self.accumulator.content,
                "operator_summary": self.summary,
                "changed_artifacts": changed_artifacts,
                "delivery": metadata["delivery"],
                "tool_calls": metadata.get("tool_traces", []),
                "warnings": _collect_warnings(self.event_log, self.error_message),
                "last_seq": self.next_seq,
                "error": self.error_message,
                "persistence_error": self.persistence_error,
            }


_tasks: dict[str, DirectorTaskEntry] = {}
_lock = threading.RLock()
# 同一用户的快照从取值到替换文件必须串行，避免较慢的旧快照覆盖终态。
_snapshot_locks = tuple(threading.RLock() for _ in range(32))
_loaded_users: set[str] = set()


def submit_director_task(
    *,
    user_id: str,
    project_name: str,
    instruction: str,
    intent: str = "execute",
    return_style: str = "brief",
    request_id: str | None = None,
) -> dict[str, Any]:
    """提交导演远程工单，立即返回任务状态。"""
    if request_id is not None and not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", request_id):
        return {"code": "invalid_request_id", "error": "请求编号须为 1 到 64 位字母、数字、下划线或连字符"}
    safe_project_name = validate_project_name(project_name)
    try:
        instance = project_instance_key(str(user_id), safe_project_name)
    except (LookupError, OSError):
        return {"code": "project_unavailable", "error": "项目不可用，请核对作品后重新提交"}
    task_id = f"dt_{uuid.uuid4().hex}"
    entry = DirectorTaskEntry(
        task_id=task_id,
        user_id=str(user_id),
        request_id=request_id,
        project_name=safe_project_name,
        project_instance=instance,
        instruction=str(instruction or "").strip(),
        intent=_normalize_intent(intent),
        return_style=_normalize_return_style(return_style),
        stop_event=threading.Event(),
    )
    # 编号复用与首份快照必须串行。先释放全局表锁，再读取条目，保持快照的锁顺序。
    with _snapshot_locks[hash(entry.user_id) % len(_snapshot_locks)]:
        try:
            _ensure_user_tasks_loaded(entry.user_id)
        except SnapshotUnavailable as exc:
            return {"code": "snapshot_unavailable", "error": str(exc)}
        with _lock:
            previous = None
            if request_id:
                previous = next((task for task in _tasks.values()
                                 if task.user_id == entry.user_id and task.request_id == request_id), None)
            if previous is None:
                _tasks[task_id] = entry
        if previous:
            if (previous.project_instance != instance or previous.project_name != entry.project_name
                    or previous.instruction != entry.instruction
                    or previous.intent != entry.intent or previous.return_style != entry.return_style):
                return {"code": "request_conflict", "error": "此请求编号已对应其他工单参数，请核对原始请求"}
            return previous.status_payload(include_latest_events=False)
        if not entry.append_event({
            "event": "task_submitted",
            "status": "queued",
            "message": "导演任务已提交。",
        }):
            return entry.status_payload(include_latest_events=False)
    thread = threading.Thread(
        target=_run_task,
        args=(entry,),
        daemon=True,
        name=f"mcp_director_{task_id}",
    )
    try:
        thread.start()
    except RuntimeError:
        entry.append_event({"event": "error", "data": "导演工单线程启动失败。"}, terminal="error")
    return entry.status_payload(include_latest_events=False)


def get_director_task(task_id: str, *, user_id: str) -> dict[str, Any]:
    entry = _get_owned_task_or_none(task_id, user_id)
    if not entry:
        return {"error": f"未找到导演任务：{task_id}"}
    return entry.status_payload()


def list_director_tasks(
    *,
    user_id: str,
    project_name: str | None = None,
    status: str | None = None,
) -> list[dict[str, Any]]:
    _ensure_user_tasks_loaded(user_id)
    wanted_project = str(project_name or "").strip()
    wanted_status = str(status or "").strip()
    with _lock:
        entries = list(_tasks.values())
    result = []
    for entry in entries:
        if entry.user_id != str(user_id):
            continue
        if wanted_project and entry.project_name != wanted_project:
            continue
        if wanted_status and entry.status != wanted_status:
            continue
        result.append(entry.status_payload(include_latest_events=False))
    result.sort(key=lambda item: float(item.get("started_at") or 0), reverse=True)
    return result


def read_director_task_events(
    task_id: str,
    *,
    user_id: str,
    after_seq: int = 0,
    limit: int = 50,
) -> dict[str, Any]:
    entry = _get_owned_task_or_none(task_id, user_id)
    if not entry:
        return {"error": f"未找到导演任务：{task_id}", "events": []}
    with entry.lock:
        return {
            "task_id": entry.task_id,
            "status": entry.status,
            "last_seq": entry.next_seq,
            "events": entry.events_after(after_seq=after_seq, limit=limit),
        }


def read_director_task_result(task_id: str, *, user_id: str) -> dict[str, Any]:
    entry = _get_owned_task_or_none(task_id, user_id)
    if not entry:
        return {"error": f"未找到导演任务：{task_id}"}
    return entry.result_payload()


def cancel_director_task(task_id: str, *, user_id: str) -> dict[str, Any]:
    entry = _get_owned_task_or_none(task_id, user_id)
    if not entry:
        return {"error": f"未找到导演任务：{task_id}", "cancelled": False}
    accepted = entry.append_event({"event": "task_cancel_requested"}, terminal="cancelled")
    return {
        "task_id": entry.task_id,
        "status": entry.status,
        "cancelled": accepted is not None,
        "persistence_error": entry.persistence_error,
        "message": "已请求取消导演任务。" if accepted else "任务已经结束，无法取消。",
    }


def _run_task(entry: DirectorTaskEntry) -> None:
    try:
        from agents.agent_factory import create_agent_instance

        if not entry.append_event({
            "event": "task_started",
            "status": "running",
            "intent": entry.intent,
            "return_style": entry.return_style,
        }):
            return
        with bind_project_instance(entry.user_id, entry.project_name, entry.project_instance):
            ensure_query_context(entry.user_id, entry.project_name)
            director = create_agent_instance("agent_director", entry.user_id, entry.project_name)
            for event in director.chat_stream(
                user_message=_build_director_instruction(entry),
                history=None,
                active_context="",
                skip_tool_confirmation=entry.intent == "execute",
                stop_event=entry.stop_event,
            ):
                if isinstance(event, dict):
                    if event.get("event") == "error":
                        entry.append_event(event, terminal="error")
                        return
                if entry.append_event(event) is None:
                    return

        if entry.stop_event.is_set():
            entry.append_event({"event": "task_cancelled"}, terminal="cancelled")
        elif entry.accumulator.delivery.handed_off:
            entry.append_event({
                "event": "task_done",
                "phase": "background_auto_write_started",
                "message": "已启动后台自动写作，请单独查看写作进度。",
            }, terminal="completed")
        elif entry.accumulator.has_result:
            entry.append_event({"event": "task_done"}, terminal="completed")
        else:
            entry.append_event({"event": "error", "data": "导演未返回有效结果。"}, terminal="error")
    except Exception as exc:
        entry.append_event({"event": "error", "data": str(exc)}, terminal="error")


def _build_director_instruction(entry: DirectorTaskEntry) -> str:
    style_instruction = (
        "请用面向远程操作者的简短执行报告收束，列出已完成事项、改动位置、后续建议。"
        if entry.return_style == "report"
        else "请用简短结果摘要收束，避免长篇寒暄。"
    )
    intent_instruction = {
        "discuss": "本次是远程讨论任务：优先澄清方案和风险，除非用户明确要求，不主动落盘。",
        "plan": "本次是远程规划任务：优先形成执行计划和检查清单，必要时可读取项目内容。",
        "execute": "本次是远程执行任务：若意图明确，请按导演调度链路委派专家并完成必要落盘。",
    }.get(entry.intent, "本次是远程执行任务。")
    return "\n".join([
        "【MCP 远程工单】",
        intent_instruction,
        style_instruction,
        "",
        "用户指令：",
        entry.instruction,
    ])


def _normalize_intent(value: str) -> str:
    normalized = str(value or "execute").strip().lower()
    return normalized if normalized in {"discuss", "plan", "execute"} else "execute"


def _normalize_return_style(value: str) -> str:
    normalized = str(value or "brief").strip().lower()
    return normalized if normalized in {"brief", "report"} else "brief"


def _get_task_or_none(task_id: str) -> DirectorTaskEntry | None:
    with _lock:
        return _tasks.get(str(task_id or "").strip())


def _get_owned_task_or_none(task_id: str, user_id: str) -> DirectorTaskEntry | None:
    _ensure_user_tasks_loaded(user_id)
    entry = _get_task_or_none(task_id)
    if entry is None or entry.user_id != str(user_id):
        return None
    return entry


def _task_state_path(user_id: str) -> str:
    return str(Path(USERDATA_ROOT) / f"uid_{user_id}" / ".sparkarc" / "mcp_director_tasks.json")


def _entry_state_payload(entry: DirectorTaskEntry) -> dict[str, Any]:
    with entry.lock:
        return {
            "task_id": entry.task_id,
            "user_id": entry.user_id,
            "project_name": entry.project_name,
            "project_instance": entry.project_instance,
            "instruction": entry.instruction,
            "request_id": entry.request_id,
            "intent": entry.intent,
            "return_style": entry.return_style,
            "status": entry.status,
            "phase": entry.phase,
            "current_agent": entry.current_agent,
            "summary": entry.summary,
            "started_at": entry.started_at,
            "updated_at": entry.updated_at,
            "finished_at": entry.finished_at,
            "error_message": entry.error_message,
            "event_log": _json_safe(entry.event_log),
            "next_seq": entry.next_seq,
        }


def _save_user_snapshot(normalized_user_id: str) -> None:
    with _lock:
        entries = [entry for entry in _tasks.values() if entry.user_id == normalized_user_id]
    save_json_file_atomic(
        _task_state_path(normalized_user_id),
        {"version": 1, "tasks": [_entry_state_payload(entry) for entry in entries]},
    )


def _json_safe(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_json_safe(item) for item in value]
    return str(value)


def _entry_from_state(payload: dict[str, Any], user_id: str) -> DirectorTaskEntry | None:
    try:
        entry = DirectorTaskEntry(
            task_id=str(payload["task_id"]),
            request_id=payload.get("request_id"),
            user_id=str(user_id),
            project_name=validate_project_name(payload["project_name"]),
            project_instance=str(payload.get("project_instance") or ""),
            instruction=str(payload.get("instruction") or ""),
            intent=_normalize_intent(payload.get("intent", "execute")),
            return_style=_normalize_return_style(payload.get("return_style", "brief")),
            stop_event=threading.Event(),
            status=str(payload.get("status") or "error"),
            phase=str(payload.get("phase") or "error"),
            current_agent=str(payload.get("current_agent") or ""),
            summary=str(payload.get("summary") or ""),
            started_at=float(payload.get("started_at") or time.time()),
            updated_at=float(payload.get("updated_at") or time.time()),
            finished_at=float(payload.get("finished_at") or 0),
            error_message=str(payload.get("error_message") or ""),
        )
    except (KeyError, TypeError, ValueError):
        return None

    events = [dict(event) for event in payload.get("event_log", []) if isinstance(event, dict)]
    entry.event_log = events
    entry.next_seq = max(
        int(payload.get("next_seq") or 0),
        max((int(event.get("seq") or 0) for event in events), default=0),
    )
    for event in events:
        entry.accumulate(event)
    return entry


def _ensure_user_tasks_loaded(user_id: str) -> None:
    normalized_user_id = str(user_id)
    with _lock:
        if normalized_user_id in _loaded_users:
            return
        path = _task_state_path(normalized_user_id)
        state = load_json_file(path, lambda: None) if Path(path).exists() else {"tasks": []}
        if not isinstance(state, dict) or state.get("version", 1) != 1 or not isinstance(state.get("tasks"), list):
            raise SnapshotUnavailable()
        restored = []
        seen_tasks, seen_requests = set(), set()
        for payload in state["tasks"]:
            if not isinstance(payload, dict) or str(payload.get("user_id", normalized_user_id)) != normalized_user_id:
                raise SnapshotUnavailable()
            try:
                entry = _entry_from_state(payload, normalized_user_id)
            except (ValueError, TypeError, KeyError):
                raise SnapshotUnavailable() from None
            if (not entry or entry.task_id in seen_tasks or entry.task_id in _tasks
                    or (entry.request_id is not None and (not isinstance(entry.request_id, str)
                                                          or entry.request_id in seen_requests))):
                raise SnapshotUnavailable()
            seen_tasks.add(entry.task_id)
            seen_requests.add(entry.request_id)
            restored.append(entry)

        interrupted = []
        for entry in restored:
            _tasks[entry.task_id] = entry
            if entry.status not in TERMINAL_STATUSES:
                interrupted.append(entry)
        _loaded_users.add(normalized_user_id)

    for entry in interrupted:
        entry.append_event({
            "event": "error",
            "phase": "interrupted",
            "message": "服务重启，导演任务已中断。",
            "data": "服务重启导致运行中的导演任务中断。",
        }, terminal="error")


def _collect_warnings(events: list[dict[str, Any]], error_message: str = "") -> list[str]:
    warnings: list[str] = []
    if error_message:
        warnings.append(error_message)
    for event in events:
        if str(event.get("event") or "") == "tool_exec_failed":
            tool_name = str(event.get("tool_name") or "工具").strip()
            message = str(event.get("message") or event.get("error") or "调用失败").strip()
            warnings.append(f"{tool_name}: {message}")
    return warnings
