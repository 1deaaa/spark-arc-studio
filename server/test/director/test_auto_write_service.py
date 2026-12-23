from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from core import utils


@pytest.fixture(autouse=True)
def isolate_projects(tmp_path, monkeypatch):
    monkeypatch.setattr(utils, "USERDATA_ROOT", str(tmp_path))


def _start(service, user_id: str, project_name: str):
    utils.ensure_project_directory(user_id, project_name)
    return service.start_auto_write_background(
        project_instance=utils.project_instance_key(user_id, project_name),
        user_id=user_id,
        project_name=project_name,
        outline={"nodes": []},
        mode="continuous_write",
        start_chapter_index=0,
        start_scene_index=0,
        export_format="arc",
    )


def test_replaced_project_cannot_receive_cached_write_or_replay_old_progress(monkeypatch):
    from agents import auto_write_service as service
    from core.text_revision import commit_text

    async def runner(**kwargs):
        path = Path(utils.get_project_worldview_path("7", "港口"))
        yield 'data: {"status":"started"}\n\n'
        path.parent.rename(path.parent.with_name("旧作品"))
        path.parent.mkdir()
        commit_text(str(path), "旧任务", expected="")
        yield 'data: {"status":"complete"}\n\n'

    monkeypatch.setattr(service, "_AUTO_WRITE_RUNNER", runner)
    entry = _start(service, "7", "港口").entry
    entry.thread.join(timeout=3)
    assert entry.done and json.loads(entry.events[-1][1].removeprefix("data: "))["status"] == "error"
    assert not list(Path(utils.get_project_path("7", "港口")).iterdir())
    assert service.get_auto_write_task("7", "港口") is None


def test_auto_write_tasks_are_isolated_by_user_and_stop_target_only(monkeypatch) -> None:
    from agents import auto_write_service as service

    async def fake_stream(**kwargs):
        yield 'data: {"status":"started"}\n\n'
        while not kwargs["stop_event"].is_set():
            await asyncio.sleep(0.005)
        yield 'data: {"status":"cancelled"}\n\n'

    service.configure_auto_write_runner(fake_stream)

    first = _start(service, "u-auto-1", "同名项目")
    second = _start(service, "u-auto-2", "同名项目")
    duplicate = _start(service, "u-auto-1", "同名项目")

    assert first.started is True
    assert second.started is True
    assert duplicate.started is False
    assert not service.stop_auto_write("u-auto-1", "同名项目", expected_run_id=second.entry.run_id)
    assert not first.entry.stop_event.is_set()
    assert service.stop_auto_write("u-auto-1", "同名项目", expected_run_id=first.entry.run_id)
    first.entry.thread.join(timeout=2)
    assert first.entry.done is True
    assert service.is_auto_write_running("u-auto-2", "同名项目") is True

    assert service.cancel_auto_write_background("u-auto-2", "同名项目", wait_timeout=2) is True
    assert second.entry.done is True


def test_auto_write_completed_task_can_restart_and_replay_progress(monkeypatch) -> None:
    from agents import auto_write_service as service

    async def fake_stream(**kwargs):
        yield 'data: {"status":"started"}\n\n'
        yield 'data: {"status":"complete"}\n\n'

    service.configure_auto_write_runner(fake_stream)


    first = _start(service, "u-auto-3", "可重启项目")
    first.entry.thread.join(timeout=2)
    assert first.entry.done is True

    async def collect():
        return [event async for event in service.observe_auto_write_progress("u-auto-3", "可重启项目")]

    replayed = asyncio.run(collect())
    payloads = [
        json.loads(next(line[5:].strip() for line in event.splitlines() if line.startswith("data:")))
        for event in replayed
    ]
    assert [item["status"] for item in payloads] == ["started", "complete"]
    assert [item["streamSeq"] for item in payloads] == [1, 2]
    assert {item["runId"] for item in payloads} == {first.entry.run_id}

    restarted = _start(service, "u-auto-3", "可重启项目")
    restarted.entry.thread.join(timeout=2)
    assert restarted.started is True
    assert restarted.entry is not first.entry
    assert restarted.entry.run_id != first.entry.run_id


def test_auto_write_start_fails_cleanly_before_runner_registration(monkeypatch) -> None:
    from agents import auto_write_service as service

    monkeypatch.setattr(service, "_AUTO_WRITE_RUNNER", None)

    result = _start(service, "u-auto-4", "未初始化项目")

    assert result.started is False
    assert result.entry is None
    assert result.error == "自动写作执行器尚未初始化"


def test_unhandled_runner_failure_persists_error_and_replays_terminal_event(monkeypatch) -> None:
    from agents import auto_write_service as service

    state_updates: list[dict] = []
    monkeypatch.setattr(
        "agents.auto_write_state.patch_auto_write_state",
        lambda *_args, **fields: state_updates.append(dict(fields)) or fields,
    )

    async def failing_stream(**_kwargs):
        yield 'data: {"status":"started"}\n\n'
        raise RuntimeError("模型调用被迫停止")

    service.configure_auto_write_runner(failing_stream)
    started = _start(service, "u-auto-error", "异常项目")
    started.entry.thread.join(timeout=2)

    async def collect():
        return [event async for event in service.observe_auto_write_progress("u-auto-error", "异常项目")]

    replayed = asyncio.run(collect())
    payloads = [
        json.loads(next(line[5:].strip() for line in event.splitlines() if line.startswith("data:")))
        for event in replayed
    ]

    assert started.entry.done is True
    assert state_updates[-1]["status"] == "error"
    assert state_updates[-1]["runId"] == started.entry.run_id
    assert "模型调用被迫停止" in state_updates[-1]["lastError"]
    assert [item["status"] for item in payloads] == ["started", "error"]


def test_runner_without_terminal_preserves_run_id_and_fails_after_progress(tmp_path, monkeypatch):
    from agents import auto_write_service as service
    from agents.auto_write_state import begin_auto_write_run
    from core.utils import ensure_project_directory

    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    ensure_project_directory("7", "sample")

    async def runner(**kwargs):
        begin_auto_write_run(
            kwargs["user_id"], kwargs["project_name"], mode=kwargs["mode"],
            start_chapter_index=0, export_format="arc", run_id=kwargs["run_id"],
        )
        yield 'data: {"status":"started"}\n\n'

    monkeypatch.setattr(service, "_AUTO_WRITE_RUNNER", runner)
    result = _start(service, "7", "sample")
    result.entry.thread.join(timeout=3)
    state = service.load_auto_write_status("7", "sample")
    assert state["runId"] == result.entry.run_id and state["status"] == "error"
    assert "终态" in state["lastError"]
    events = [json.loads(raw.removeprefix("data: ")) for _, raw in result.entry.events]
    assert [row["status"] for row in events] == ["started", "error"]
    assert events[-1]["message"] == state["lastError"]


def test_first_terminal_ends_runner_and_replay_ignores_late_callbacks(monkeypatch):
    from agents import auto_write_service as service

    callbacks = []

    async def runner(**kwargs):
        callbacks.append(kwargs["prewrite_tool_callback"])
        yield 'data: {"status":"error","message":"正文保存失败"}\n\n'
        yield 'data: {"status":"complete"}\n\n'

    monkeypatch.setattr(service, "_AUTO_WRITE_RUNNER", runner)
    entry = _start(service, "7", "重放").entry
    entry.thread.join(timeout=3)
    callbacks[0]({"event": "model_request_started"})

    async def replay():
        return [json.loads(raw.removeprefix("data: ")) async for raw in
                service.observe_auto_write_progress("7", "重放")]

    assert entry.done
    assert asyncio.run(replay()) == asyncio.run(replay()) == [{
        "status": "error", "message": "正文保存失败", "runId": entry.run_id, "streamSeq": 1,
    }]


def test_state_failure_still_reports_original_error(monkeypatch):
    from agents import auto_write_service as service

    def unavailable(*args, **kwargs):
        raise OSError("无法保存")

    async def runner(**kwargs):
        yield 'data: {"status":"started"}\n\n'
        raise RuntimeError("生成意外停止")

    monkeypatch.setattr("agents.auto_write_state.patch_auto_write_state", unavailable)
    monkeypatch.setattr(service, "_AUTO_WRITE_RUNNER", runner)
    entry = _start(service, "7", "异常").entry
    entry.thread.join(timeout=3)
    assert entry.done
    events = [json.loads(raw.removeprefix("data: ")) for _, raw in entry.events]
    assert [frame["status"] for frame in events] == ["started", "error"]
    assert "生成意外停止" in events[-1]["message"]
    assert "状态未能保存" in events[-1]["message"]


def test_controls_reject_stale_or_active_acknowledgement(tmp_path, monkeypatch):
    import pytest
    from fastapi import HTTPException
    from agents import auto_write_state as state
    from agents.routes.auto_write import auto_write_acknowledge, auto_write_pause
    from core.utils import ensure_project_directory

    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    ensure_project_directory("7", "sample")
    user = {"user_id": "7"}
    state.begin_auto_write_run("7", "sample", mode="continuous_write", export_format="arc",
                               start_chapter_index=0, run_id="new")
    with pytest.raises(HTTPException) as active:
        asyncio.run(auto_write_acknowledge("sample", "new", user))
    assert active.value.status_code == 409
    state.patch_auto_write_state("7", "sample", status="complete")
    for handler, run_id in [(auto_write_acknowledge, "old"), (auto_write_acknowledge, ""),
                            (auto_write_pause, "new")]:
        with pytest.raises(HTTPException) as stale:
            asyncio.run(handler("sample", run_id, user))
        assert stale.value.status_code == 409
    saved = state.load_auto_write_state("7", "sample")
    assert saved["status"] == "complete" and not saved["acknowledged"]
    asyncio.run(auto_write_acknowledge("sample", "new", user))
    assert state.load_auto_write_state("7", "sample")["acknowledged"]
