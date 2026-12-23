"""手动续写的业务流、读回、重试与冲突，使用隔离稿件和假模型。"""
import asyncio
import json
from concurrent.futures import Future
from pathlib import Path
from types import SimpleNamespace

import pytest

from agents.routes import production as api
from agents.routes.schemas import ScriptwriterComposeRequest
from core.text_revision import read_text_snapshot
from core.utils import ensure_project_stories_directory


@pytest.fixture
def draft(tmp_path, monkeypatch):
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    path = Path(ensure_project_stories_directory("7", "作品")) / "开篇.md"
    path.write_text("原文", encoding="utf8")
    calls = []
    chunks = [{"type": "done", "arc_script": "下文"}]

    def execute(*args, **kwargs):
        calls.append("execute")
        yield from chunks

    agent = SimpleNamespace(llm=None, _clean_model_visible_arc_text=str, execute=execute, build_context=lambda **kw: kw)
    monkeypatch.setattr(api, "ScriptwriterAgent", lambda **kw: agent)
    monkeypatch.setattr(api, "get_current_project_name", lambda: "作品")
    monkeypatch.setattr(api, "get_project_story_tags", lambda *_: {"workspace_mode": "novel"})
    monkeypatch.setattr(api, "build_scriptwriter_context_pack", lambda **kw: {"worldview": "海岛"})
    monkeypatch.setattr(api, "load_project_style_profile", lambda **kw: {})
    def enqueue(**kwargs):
        calls.append("memory")
        return Future()

    monkeypatch.setattr("agents.story_memory.enqueue_story_file_memory_write", enqueue)
    monkeypatch.setattr("agents.scriptwriter_prewrite.run_autonomous_scriptwriter_prewrite",
                        lambda *a, **kw: SimpleNamespace(context_addition=""))
    body = dict(projectName="作品", filePath=path.name, requestId="a" * 32,
                expectedRevision=read_text_snapshot(str(path)).revision)
    return path, body, calls, chunks


async def _response(body):
    async def connected():
        return False
    return await api.scriptwriter_compose_stream(
        SimpleNamespace(is_disconnected=connected), ScriptwriterComposeRequest(**body), {"user_id": "7"})


async def _events(body):
    response = await _response(body)
    assert response.status_code == 200
    return [(row["event"], json.loads(row["data"])) async for row in response.body_iterator]


def test_repeat_after_save_reads_receipt_without_second_generation(draft):
    path, body, calls, _ = draft
    events = asyncio.run(_events(body))
    assert [name for name, _ in events if name in {"done", "cancelled", "error"}] == ["done"]
    receipt = events[-1][1]["receipt"]
    current = read_text_snapshot(str(path))
    assert current.content == "原文\n\n下文" and receipt["revision"] == current.revision
    repeated = asyncio.run(_events(body))
    assert repeated[-1][1]["receipt"] == receipt and calls == ["execute", "memory"]
    assert read_text_snapshot(str(path)) == current
    assert asyncio.run(_response(dict(body, guidance="另一份任务"))).status_code == 409


def test_author_change_during_generation_wins(draft, monkeypatch):
    path, body, calls, _ = draft

    async def changes(*args, **kw):
        path.write_text("作者刚写完", encoding="utf8")
        yield {"type": "done", "arc_script": "不可覆盖"}

    monkeypatch.setattr(api, "iterate_sync_iterable_in_thread", changes)
    events = asyncio.run(_events(body))
    assert events[-1][0] == "error" and events[-1][1]["code"] == "revision_conflict"
    assert path.read_text(encoding="utf8") == "作者刚写完" and not calls


def test_memory_failure_does_not_erase_committed_draft(draft, monkeypatch):
    path, body, calls, _ = draft

    failed = Future()
    failed.set_exception(OSError("入队失败"))
    monkeypatch.setattr("agents.story_memory.enqueue_story_file_memory_write", lambda **kw: failed)
    events = asyncio.run(_events(body))
    assert events[-1][0] == "done" and events[-1][1]["memory"] == "failed"
    assert events[-1][1]["receipt"]["revision"] == read_text_snapshot(str(path)).revision
    assert calls == ["execute"]


@pytest.mark.parametrize("terminal", [[], [{"type": "error", "error": "生成中断"}]])
def test_preview_without_completion_never_commits(draft, terminal):
    path, body, calls, chunks = draft
    chunks[:] = [{"type": "chunk", "content": "预览"}, *terminal]
    events = asyncio.run(_events(body))
    assert [name for name, _ in events if name in {"done", "error", "cancelled"}] == ["error"]
    assert calls == ["execute"] and path.read_text(encoding="utf8") == "原文"


def test_archive_failure_preserves_commit_and_rejects_stale_retry(draft, monkeypatch):
    path, body, calls, _ = draft

    def fail(*args):
        raise OSError("归档失败")

    monkeypatch.setattr("agents.compose_save.save_json_file_atomic", fail)
    events = asyncio.run(_events(body))
    assert events[-1][0] == "done" and events[-1][1]["receipt"]["archiveFailed"]
    assert asyncio.run(_response(body)).status_code == 409
    assert calls == ["execute", "memory"] and path.read_text(encoding="utf8") == "原文\n\n下文"


def test_arc_receipt_is_scoped_to_owner_and_replay_does_not_insert_twice(draft, monkeypatch):
    path, body, calls, chunks = draft
    arc = path.with_suffix(".arc")
    arc.write_text("# 雨夜\n[旁白]\n原句。\n", encoding="utf8")
    body.update(filePath=arc.name, sceneName="雨夜", expectedRevision=read_text_snapshot(str(arc)).revision)
    chunks[0]["arc_script"] = "[旁白]\n新句。"
    monkeypatch.setattr(api, "get_project_story_tags", lambda *_: {"workspace_mode": "arc"})
    monkeypatch.setattr("story.presentation_manifest.get_project_background_catalog", lambda *_: [])
    events = asyncio.run(_events(body))
    assert events[-1][0] == "done", events[-1]
    receipt = events[-1][1]["receipt"]
    assert api.compose_receipt(body["requestId"], "作品", {"user_id": "7"}) == {"receipt": receipt}
    ensure_project_stories_directory("8", "作品")
    assert api.compose_receipt(body["requestId"], "作品", {"user_id": "8"}).status_code == 404
    assert asyncio.run(_events(body))[-1][1]["replayed"]
    content = arc.read_text(encoding="utf8")
    assert content.count("新句。") == 1 and "原句。" in content and calls == ["execute", "memory"]
