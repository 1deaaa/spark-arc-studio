from __future__ import annotations

import asyncio
import json
import threading
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Dict
from core.utils import bind_project_instance, project_instance_key

from core.request_context import (
    current_project_name,
    current_user_id,
    set_current_export_format,
)


AUTO_WRITE_EVENT_LOG_LIMIT = 2048
AutoWriteTaskKey = tuple[str, str]


@dataclass
class AutoWriteTaskEntry:
    user_id: str
    project_name: str
    project_instance: str
    run_id: str = field(default_factory=lambda: str(uuid.uuid4()), init=False)
    stop_event: threading.Event = field(default_factory=threading.Event)
    events: list[tuple[int, str]] = field(default_factory=list)
    next_seq: int = 1
    done: bool = False
    thread: threading.Thread | None = None
    condition: threading.Condition = field(default_factory=threading.Condition)

    def append(self, event: str, *, terminal: bool = False) -> None:
        with self.condition:
            if self.done:
                return
            # 封存和发布同处一个临界区，迟到的工具回调不能出现在终态之后。
            self.done = terminal
            self.events.append((self.next_seq, event))
            self.next_seq += 1
            if len(self.events) > AUTO_WRITE_EVENT_LOG_LIMIT:
                del self.events[: len(self.events) - AUTO_WRITE_EVENT_LOG_LIMIT]
            self.condition.notify_all()

    def finish(self) -> None:
        with self.condition:
            self.done = True
            self.condition.notify_all()

    def wait_after(self, after_seq: int, timeout: float) -> tuple[list[tuple[int, str]], bool]:
        with self.condition:
            available = [item for item in self.events if item[0] > after_seq]
            if not available and not self.done:
                self.condition.wait(timeout=timeout)
                available = [item for item in self.events if item[0] > after_seq]
            return available, self.done


@dataclass(frozen=True)
class AutoWriteStartResult:
    started: bool
    entry: AutoWriteTaskEntry | None = None
    error: str = ""


_TASKS: dict[AutoWriteTaskKey, AutoWriteTaskEntry] = {}
_TASKS_LOCK = threading.RLock()
_AUTO_WRITE_RUNNER: Callable[..., Any] | None = None


def _task_key(user_id: str, project_name: str) -> AutoWriteTaskKey:
    return str(user_id), str(project_name)


def get_auto_write_task(user_id: str, project_name: str) -> AutoWriteTaskEntry | None:
    with _TASKS_LOCK:
        entry = _TASKS.get(_task_key(user_id, project_name))
    try:
        if entry and project_instance_key(str(user_id), project_name) == entry.project_instance:
            return entry
    except (LookupError, OSError):
        pass
    return None


def is_auto_write_running(user_id: str, project_name: str) -> bool:
    entry = get_auto_write_task(user_id, project_name)
    return bool(entry and not entry.done and entry.thread and entry.thread.is_alive())


def configure_auto_write_runner(runner: Callable[..., Any]) -> None:
    """由应用层注册自动写作执行器，避免后台服务反向依赖 HTTP 路由。"""
    if not callable(runner):
        raise TypeError("自动写作执行器必须可调用")
    global _AUTO_WRITE_RUNNER
    with _TASKS_LOCK:
        _AUTO_WRITE_RUNNER = runner


def start_auto_write_background(
    *,
    user_id: str,
    project_name: str,
    project_instance: str,
    outline: Dict[str, Any],
    mode: str,
    start_chapter_index: int,
    start_scene_index: int,
    export_format: str,
    context_strategy: str = "accumulate",
    auto_review: bool = False,
    from_director: bool = True,
) -> AutoWriteStartResult:
    """通过唯一后台任务服务启动自动写作。"""
    key = _task_key(user_id, project_name)
    with _TASKS_LOCK:
        runner = _AUTO_WRITE_RUNNER
        if runner is None:
            return AutoWriteStartResult(
                started=False,
                error="自动写作执行器尚未初始化",
            )
        existing = _TASKS.get(key)
        if existing and not existing.done and existing.thread and existing.thread.is_alive():
            return AutoWriteStartResult(started=False, entry=existing, error="该项目已有自动撰写任务正在运行")

        entry = AutoWriteTaskEntry(user_id=str(user_id), project_name=project_name, project_instance=project_instance)
        _TASKS[key] = entry

        thread = threading.Thread(
            target=_run_auto_write,
            kwargs={
                "entry": entry,
                "runner": runner,
                "outline": outline,
                "mode": mode,
                "start_chapter_index": start_chapter_index,
                "start_scene_index": start_scene_index,
                "export_format": export_format,
                "context_strategy": context_strategy,
                "auto_review": auto_review,
                "from_director": from_director,
            },
            daemon=True,
            name=f"auto_write_{user_id}_{project_name}",
        )
        entry.thread = thread
        thread.start()
        return AutoWriteStartResult(started=True, entry=entry)


def _run_auto_write(
    *,
    entry: AutoWriteTaskEntry,
    runner: Callable[..., Any],
    outline: Dict[str, Any],
    mode: str,
    start_chapter_index: int,
    start_scene_index: int,
    export_format: str,
    context_strategy: str,
    auto_review: bool,
    from_director: bool,
) -> None:
    current_user_id.set(entry.user_id)
    current_project_name.set(entry.project_name)
    set_current_export_format(export_format)

    async def _drain() -> None:
        try:
            async for event in runner(
                run_id=entry.run_id,
                user_id=entry.user_id,
                project_name=entry.project_name,
                outline=outline,
                request=None,
                mode=mode,
                start_chapter_index=start_chapter_index,
                start_scene_index=start_scene_index,
                context_strategy=context_strategy,
                export_format=export_format,
                auto_review=auto_review,
                from_director=from_director,
                stop_event=entry.stop_event,
                prewrite_tool_callback=lambda payload: entry.append(
                    _prewrite_tool_event(payload)
                ),
            ):
                if event.lstrip().startswith(":"):
                    continue
                payload = _event_payload(event)
                if payload.get("status") in {"complete", "paused", "cancelled", "error"}:
                    entry.append(event, terminal=True)
                    return
                entry.append(event)
            raise RuntimeError("自动写作未收到终态，请核对已保存场景后继续。")
        except Exception as exc:
            from agents.error_formatting import format_ai_error
            from agents.stream_semantics import on_error, semantic_sse_data
            from agents.auto_write_state import patch_auto_write_state

            friendly = format_ai_error(exc)
            try:
                patch_auto_write_state(
                    entry.user_id,
                    entry.project_name,
                    expected_run_id=entry.run_id,
                    runId=entry.run_id,
                    status="error",
                    phase="",
                    phaseEvent="failed",
                    phaseError=friendly,
                    lastError=friendly,
                )
            except Exception:
                friendly += "；任务状态未能保存，请核对正文和恢复位置。"
            entry.append(semantic_sse_data("error", message=friendly, **on_error(friendly)), terminal=True)
        finally:
            entry.finish()

    try:
        with bind_project_instance(entry.user_id, entry.project_name, entry.project_instance):
            asyncio.run(_drain())
    except (LookupError, OSError):
        # 启动前原项目已不存在，禁止把旧任务的失败状态写入同名新项目。
        from agents.stream_semantics import on_error, semantic_sse_data
        message = "项目已更换或不可用，请重新核对大纲。"
        entry.append(semantic_sse_data("error", message=message, **on_error(message)), terminal=True)


def _prewrite_tool_event(payload: dict[str, Any]) -> str:
    """把模型请求和工具调用生命周期转换为可回放的业务语义帧。"""
    from agents.stream_semantics import semantic_sse_data

    event = str(payload.get("event") or "tool_started")
    status_by_event = {
        "model_request_started": "model_request_started",
        "model_request_succeeded": "model_request_succeeded",
        "model_request_failed": "model_request_failed",
        "tool_started": "prewrite_tool",
        "tool_succeeded": "tool_succeeded",
        "tool_failed": "tool_failed",
    }
    return semantic_sse_data(
        status_by_event.get(event, event),
        tool_name=str(payload.get("tool_name") or ""),
        attempt=payload.get("attempt"),
        max_attempts=payload.get("max_attempts"),
        will_retry=payload.get("will_retry"),
        error=str(payload.get("error") or ""),
        result=str(payload.get("result") or ""),
        tool_count=payload.get("tool_count"),
        chapter_index=payload.get("chapter_index"),
        scene_index=payload.get("scene_index"),
        chapter_title=str(payload.get("chapter_title") or ""),
        scene_title=str(payload.get("scene_title") or ""),
        write_started=bool(payload.get("write_started")),
        backend_reason=str(payload.get("backend_reason") or ""),
        backend_code=str(payload.get("backend_code") or ""),
    )


def stop_auto_write(user_id: str, project_name: str, *, expected_run_id: str) -> bool:
    entry = get_auto_write_task(user_id, project_name)
    if not entry or entry.done or entry.run_id != expected_run_id:
        return False
    entry.stop_event.set()
    return True


def cancel_auto_write_background(
    user_id: str,
    project_name: str,
    *,
    wait_timeout: float = 4.0,
) -> bool:
    """停止项目自动写作并等待后台线程释放项目文件。"""
    entry = get_auto_write_task(user_id, project_name)
    if not entry or entry.done:
        return True
    entry.stop_event.set()
    thread = entry.thread
    if thread and thread is not threading.current_thread():
        thread.join(timeout=max(0.0, wait_timeout))
    return bool(entry.done or not thread or not thread.is_alive())


async def observe_auto_write_progress(user_id: str, project_name: str, after_seq: int = 0):
    """从追加式事件日志观察进度；断线重连可以按序号续读。"""
    entry = get_auto_write_task(user_id, project_name)
    if entry is None:
        from agents.stream_semantics import semantic_sse_data

        yield semantic_sse_data("idle", message="没有正在运行的自动撰写任务")
        return

    cursor = max(0, int(after_seq or 0))
    while True:
        events, done = await asyncio.to_thread(entry.wait_after, cursor, 3.0)
        if events:
            for seq, event in events:
                cursor = seq
                yield _with_stream_seq(event, seq, entry.run_id)
            continue
        if done:
            return
        yield ": heartbeat\n\n"


def _event_payload(event: str) -> dict[str, Any]:
    data_lines = [line[5:].lstrip() for line in event.splitlines() if line.startswith("data:")]
    try:
        payload = json.loads("\n".join(data_lines))
    except ValueError:
        return {}
    return payload if isinstance(payload, dict) else {}


def _with_stream_seq(event: str, seq: int, run_id: str) -> str:
    """给标准单帧 SSE 数据补充可恢复游标。"""
    payload = _event_payload(event)
    if not payload:
        return event
    payload["runId"] = run_id
    payload["streamSeq"] = seq
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


def load_auto_write_status(user_id: str, project_name: str) -> Dict[str, Any]:
    from agents.auto_write_state import load_auto_write_state

    return load_auto_write_state(user_id, project_name)
