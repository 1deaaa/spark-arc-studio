"""聊天运行时取消、重试与错误语义回归。"""

from __future__ import annotations

import threading
import time

import pytest

from agents.communication import SparkBaseAgent
from agents.context_budget import (
    ContextBudgetCancelledError,
    ContextBudgetResult,
    stream_context_budget_events,
)
from agents.routes.chat import _run_chat_stream_with_retry
from agents.routes.chat_task import ChatTaskEntry


def _make_entry() -> ChatTaskEntry:
    return ChatTaskEntry(
        task_key="u:p:agent_director:global",
        user_id="u",
        project_name="p",
        agent_id="agent_director",
        context_key="global",
        stop_event=threading.Event(),
        status="running",
        started_at=time.time(),
        assistant_message_id=42,
    )


def test_activity_is_private_and_stop_targets_only_the_listed_request(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from agents.routes import chat, chat_task

    monkeypatch.setattr(chat_task, "_active_chat_tasks", {})
    monkeypatch.setattr(chat, "get_current_project_name", lambda: None)
    app = FastAPI()
    app.include_router(chat.chat_router)
    owner = {"user_id": "u"}
    app.dependency_overrides[chat.get_current_user] = lambda: owner
    first = _make_entry()
    first.result_content = "私稿"
    first.error_message = "不公开的细节"
    first.append_event("片段")
    chat_task.register_task(first)
    uri = "/api/chat/recent-tasks?projectName=p"
    cancel = "/api/chat/task-cancel"
    body = {"taskId": first.task_id, "projectName": "p"}
    with TestClient(app) as client:
        def tasks():
            return client.get(uri + "&view=activity").json()["tasks"]

        assert tasks() == [dict(agentId=first.agent_id, startedAt=first.started_at,
                                taskId=first.task_id, status="running")]
        assert client.get(uri).json()["tasks"][0]["contextKey"] == "global"
        owner["user_id"] = "v"
        assert not tasks()
        assert not client.post(cancel, json=body).json()["success"]
        owner["user_id"] = "u"
        assert not client.post(cancel, json=dict(body, projectName="q")).json()["success"]
        assert not first.stop_event.is_set()
        assert client.post(cancel, json=body).json()["success"]
        assert tasks()[0]["status"] == "stopping"
        assert not first.finished_event.is_set()
        seq = first.next_seq
        assert client.post(cancel, json=body).json()["success"]
        assert first.next_seq == seq
        first.claim_terminal_status("cancelled")
        first.finished_event.set()
        assert tasks()[0]["status"] == "cancelled"
        second = _make_entry()
        chat_task.register_task(second)
        assert not client.post(cancel, json=body).json()["success"]
        assert not chat_task.cancel_task(first.task_key, expected_task_id=first.task_id)
        assert not second.stop_event.is_set()
        assert client.post(cancel, json={"agentId": second.agent_id, "projectName": "p"}).json()["success"]
        assert second.stop_event.is_set()


def test_context_budget_wait_stops_when_chat_is_cancelled() -> None:
    release = threading.Event()
    stop_event = threading.Event()

    def slow_budget(*, emit_event):
        emit_event({"event": "context_compaction_started"})
        release.wait(timeout=2)
        return ContextBudgetResult(messages=[])

    stream = stream_context_budget_events(slow_budget, stop_event=stop_event)
    assert next(stream)["event"] == "context_compaction_started"

    stop_event.set()
    started_at = time.monotonic()
    try:
        with pytest.raises(ContextBudgetCancelledError):
            next(stream)
    finally:
        release.set()

    assert time.monotonic() - started_at < 0.5


def test_whole_chat_retry_is_blocked_after_tool_execution(monkeypatch) -> None:
    entry = _make_entry()
    attempts = 0

    class FakeAgent:
        def chat_stream(self, *args, **kwargs):
            nonlocal attempts
            attempts += 1
            yield {"event": "tool_exec_started", "tool_name": "rewrite_outline"}
            yield {"event": "error", "message": "工具执行后的上游错误"}

    class FakeChatManager:
        def update_message_content_metadata(self, *args, **kwargs):
            return True

    monkeypatch.setattr("agents.routes.chat.update_task_status", lambda *args, **kwargs: None)
    monkeypatch.setattr("agents.routes.chat.cleanup_task", lambda *args, **kwargs: None)

    terminated, final_error, retry_count = _run_chat_stream_with_retry(
        agent_inst=FakeAgent(),
        message="继续",
        history=[],
        active_context=None,
        cm=FakeChatManager(),
        entry=entry,
        task_key=entry.task_key,
        stop_event=entry.stop_event,
        max_retries=3,
        retry_delay=0,
    )

    assert terminated is False
    assert "工具执行后的上游错误" in final_error
    assert retry_count == 0
    assert attempts == 1
    assert not any(event.get("event") == "retry_attempt" for event in entry.event_log)


def test_non_stream_chat_propagates_runtime_errors(monkeypatch) -> None:
    class BrokenMatchbox:
        def get_user_llm(self, *args, **kwargs):
            raise RuntimeError("模型配置损坏")

    monkeypatch.setattr("llm.agen_matchbox.matchbox", lambda: BrokenMatchbox())
    monkeypatch.setattr("agents.tools.registry.get_tools_for_agent", lambda *args, **kwargs: [])

    agent = SparkBaseAgent.__new__(SparkBaseAgent)
    agent.agent_id = "agent_director"
    agent.user_id = "u"
    agent.project_name = "p"
    agent.name = "导演"
    agent.intro = "测试"
    agent._context_checkpoint_candidate = None

    with pytest.raises(RuntimeError, match="模型配置损坏"):
        agent.chat("你好", history=[])


@pytest.mark.parametrize("case,expected_calls,failed", [
    ("empty", 2, True), ("reasoning", 2, True), ("only_tool_failure", 1, True),
    ("handoff_then_error", 1, True), ("handoff", 1, False), ("write", 1, False),
    ("empty_then_answer", 2, False),
])
def test_chat_requires_delivery_and_discards_failed_candidates(case, expected_calls, failed):
    from agents.routes.chat import CONTEXT_CHECKPOINT_READY_EVENT

    entry = _make_entry()
    attempts = []
    persisted = []

    class Agent:
        def chat_stream(self, *args, **kwargs):
            attempts.append(1)
            if case == "reasoning":
                yield {"event": "reasoning_delta", "text": "还在思考"}
            if case == "only_tool_failure":
                yield {"event": "tool_exec_failed", "tool_name": "patch_outline"}
            if case.startswith("handoff"):
                yield {"event": "director_auto_write_started", "runId": "child"}
                if case == "handoff_then_error":
                    yield {"event": "error", "message": "回复失败"}
            if case == "write":
                yield {"event": "tool_exec_finished", "tool_name": "patch_outline"}
            if case == "empty_then_answer":
                if len(attempts) == 1:
                    yield {"event": CONTEXT_CHECKPOINT_READY_EVENT, "checkpoint": {"stale": True}}
                else:
                    yield {"event": "assistant_delta", "text": "回答"}

    class Manager:
        def persist_context_checkpoint(self, **kwargs):
            persisted.append(kwargs)

        def update_message_content_metadata(self, *args):
            return True

    cancelled, error, retries = _run_chat_stream_with_retry(
        agent_inst=Agent(), message="继续", history=[], active_context=None, cm=Manager(),
        entry=entry, task_key=entry.task_key, stop_event=entry.stop_event, max_retries=2, retry_delay=0,
    )
    assert not cancelled and bool(error) == failed
    assert len(attempts) == expected_calls and retries == expected_calls - 1
    assert not persisted
    assert sum(event["event"] == "error" for event in entry.event_log) == int(failed)
    if case.startswith("handoff"):
        assert len(entry.build_metadata()["delivery"]["children"]) == 1


@pytest.mark.parametrize("failure", ["thread", "context", "retry_checkpoint"])
def test_chat_background_faults_have_one_error_terminal(monkeypatch, failure):
    from types import SimpleNamespace
    from agents.routes import chat

    from agents.routes.chat_task import cleanup_task, get_task

    attempts = []
    saves = []
    written = threading.Event()
    context = f"fault-{time.time_ns()}"
    task_key = chat._make_task_key("u", "p", "agent_director", context)

    class Agent:
        def chat_stream(self, *args, **kwargs):
            attempts.append(1)
            yield {"event": "error", "message": "连接中断"}

    class Manager:
        def append_message(self, **kwargs):
            return SimpleNamespace(id=87)

        def update_message_content_metadata(self, message_id, content, metadata):
            saves.append(metadata)
            if metadata["stream_status"] != "running":
                written.set()
            if failure == "retry_checkpoint" and len(saves) == 2:
                raise OSError("无法写入重试快照")
            return True

    def fail(*args, **kwargs):
        raise RuntimeError("模拟启动故障")

    monkeypatch.setattr(chat, "cleanup_task", lambda *args, **kwargs: None)
    monkeypatch.setattr(chat, "create_agent_instance", lambda *args: Agent())
    monkeypatch.setattr(chat, "_collect_chat_task_llm_usage", lambda *args: None)
    monkeypatch.setattr(chat, "_init_chat_task_ledger", lambda *args: None)
    monkeypatch.setattr(chat, "_persist_chat_task_ledger", lambda *args: None)
    if failure == "context":
        monkeypatch.setattr(chat, "_run_chat_background_context", fail)
    elif failure == "thread":
        monkeypatch.setattr(chat, "threading", SimpleNamespace(Event=threading.Event, Thread=fail))
    else:
        run = chat._run_chat_stream_with_retry
        monkeypatch.setattr(chat, "_run_chat_stream_with_retry", lambda **kwargs: run(**kwargs, retry_delay=0))

    def start():
        return chat._start_chat_stream_task(
            user={}, user_id="u", project_name="p", agent_id="agent_director", context_key=context,
            channel="direct_reply_stream", message="测试", active_context="", cm=Manager(),
            prepare_history=lambda: ([], 7),
        )

    try:
        if failure == "thread":
            with pytest.raises(RuntimeError):
                start()
        else:
            start()
        entry = get_task(task_key)
        assert entry.finished_event.wait(2)
        assert written.wait(2)
        assert entry.status == saves[-1]["stream_status"] == "error"
        assert len(attempts) == int(failure == "retry_checkpoint")
        done, = [item for item in entry.event_log if item["event"] == "task_done"]
        assert done["status"] == "error" and done["error"]
    finally:
        cleanup_task(task_key, delay=0)
