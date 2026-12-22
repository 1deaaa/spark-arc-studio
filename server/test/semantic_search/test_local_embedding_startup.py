from __future__ import annotations

import asyncio
import subprocess
import threading
from pathlib import Path

import pytest

from agents.routes import semantic_search_routes as routes
from agents.vector_index import local_embedding
from core.runtime_cache import configure_runtime_cache_environment, get_runtime_cache_dir


def test_set_local_embedding_primes_startup_state_before_spawn(monkeypatch) -> None:
    status = {
        "configured": False,
        "running": False,
        "alive": False,
        "startup": {
            "phase": "idle",
            "message": "",
            "progress": 0,
            "error": "",
            "updated_at": "",
        },
    }
    calls = {"start": 0}

    def fake_start_background():
        calls["start"] += 1
        status["startup"] = {
            "phase": "starting",
            "message": "开始加载本地嵌入服务",
            "progress": 1,
            "error": "",
            "updated_at": "2026-06-20T00:00:00Z",
        }
        return True

    def fake_get_status():
        return {
            **status,
            "startup": dict(status["startup"]),
        }

    monkeypatch.setattr(routes, "set_local_embedding_enabled", lambda enabled: {"local_embedding_enabled": bool(enabled)})
    monkeypatch.setattr(local_embedding, "start_local_embedding_service_background", fake_start_background)
    monkeypatch.setattr(local_embedding, "get_local_embedding_status", fake_get_status)
    monkeypatch.setattr(local_embedding, "stop_local_embedding_service", lambda: None)

    async def invoke():
        return await routes.set_local_embedding(
            routes.LocalEmbeddingToggleRequest(enabled=True),
            admin_user={"user_id": "u-1"},
        )

    result = asyncio.run(invoke())

    assert calls["start"] == 1
    assert result["success"] is True
    assert result["enabled"] is True
    assert result["status"]["startup"]["phase"] == "starting"
    assert result["status"]["startup"]["message"] == "开始加载本地嵌入服务"
    assert result["status"]["startup"]["progress"] == 1


def test_restore_local_embedding_uses_persisted_switch(monkeypatch) -> None:
    calls = {"start": 0}

    monkeypatch.setattr("core.system_settings.get_local_embedding_enabled", lambda: True)
    monkeypatch.setattr(
        local_embedding,
        "start_local_embedding_service_background",
        lambda: calls.__setitem__("start", calls["start"] + 1) or True,
    )

    assert local_embedding.restore_local_embedding_service_from_settings() is True
    assert calls["start"] == 1


def test_restore_local_embedding_does_not_start_when_persisted_switch_is_off(monkeypatch) -> None:
    calls = {"start": 0}

    monkeypatch.setattr("core.system_settings.get_local_embedding_enabled", lambda: False)
    monkeypatch.setattr(
        local_embedding,
        "start_local_embedding_service_background",
        lambda: calls.__setitem__("start", calls["start"] + 1) or True,
    )

    assert local_embedding.restore_local_embedding_service_from_settings() is False
    assert calls["start"] == 0


def test_cancelled_local_embedding_start_does_not_spawn_process(monkeypatch) -> None:
    cancel_event = threading.Event()
    cancel_event.set()
    popen_calls = {"count": 0}

    monkeypatch.setattr(local_embedding, "get_local_embedding_status", lambda: {
        "configured": False,
        "running": False,
        "alive": False,
        "startup": local_embedding._get_startup_state(),
    })
    monkeypatch.setattr(
        subprocess,
        "Popen",
        lambda *args, **kwargs: popen_calls.__setitem__("count", popen_calls["count"] + 1),
    )

    status = local_embedding.start_local_embedding_service(cancel_event=cancel_event)

    assert popen_calls["count"] == 0
    assert status["startup"]["phase"] == "idle"


def test_start_local_embedding_does_not_hold_state_lock_while_building_command(monkeypatch) -> None:
    observed_progress: list[int] = []

    def fake_alive(*args, **kwargs):
        return False

    def fake_build_command(*, cancel_event):
        local_embedding._set_startup_state("downloading_model", "正在下载本地嵌入模型", progress=23)
        observed_progress.append(local_embedding._get_startup_state()["progress"])
        return ["llama-server", "--embedding"]

    class FakeProcess:
        pid = 12345

        def poll(self):
            return 0

    def fake_popen(*args, **kwargs):
        return FakeProcess()

    monkeypatch.setattr(local_embedding, "_process", None)
    monkeypatch.setattr(local_embedding, "is_local_embedding_alive", fake_alive)
    monkeypatch.setattr(local_embedding, "build_local_embedding_command", fake_build_command)
    monkeypatch.setattr(subprocess, "Popen", fake_popen)
    monkeypatch.setattr(local_embedding, "get_local_embedding_status", lambda: {
        "configured": True,
        "running": False,
        "alive": False,
        "startup": local_embedding._get_startup_state(),
    })

    status = local_embedding.start_local_embedding_service()

    assert observed_progress == [23]
    assert status["startup"]["phase"] == "error"
    assert status["startup"]["progress"] == 100


def test_local_embedding_runtime_cache_can_be_overridden(monkeypatch, tmp_path: Path) -> None:
    cache_root = tmp_path / "runtime-cache"
    monkeypatch.setenv("SPARKARC_RUNTIME_CACHE_DIR", str(cache_root))
    monkeypatch.delenv("HF_HOME", raising=False)
    monkeypatch.delenv("HF_HUB_CACHE", raising=False)
    monkeypatch.delenv("TRANSFORMERS_CACHE", raising=False)
    monkeypatch.delenv("TIKTOKEN_CACHE_DIR", raising=False)
    monkeypatch.delenv("SPARKARC_LOCAL_EMBEDDING_MODEL_PATH", raising=False)
    monkeypatch.delenv("SPARKARC_LLAMA_CPP_RUNTIME_DIR", raising=False)

    configured = configure_runtime_cache_environment()

    assert get_runtime_cache_dir() == cache_root
    assert configured["HF_HOME"] == str(cache_root / "huggingface")
    assert local_embedding.get_default_model_path() == cache_root / "models" / "embedding" / local_embedding.QWEN3_GGUF_FILENAME
    assert local_embedding.get_llama_cpp_runtime_dir() == cache_root / "llama.cpp"
    assert local_embedding.get_llama_cpp_log_path() == cache_root / "logs" / "local_embedding_llama_server.log"


def test_start_local_embedding_reports_llama_server_log_tail(monkeypatch, tmp_path: Path) -> None:
    log_path = tmp_path / "local_embedding_llama_server.log"

    def fake_alive(*args, **kwargs):
        return False

    class FakeProcess:
        pid = 12345
        returncode = 42

        def poll(self):
            return 42

    def fake_popen(*args, **kwargs):
        log_path.write_text("llama.cpp: unsupported pooling type\n", encoding="utf-8")
        return FakeProcess()

    monkeypatch.setattr(local_embedding, "_process", None)
    monkeypatch.setattr(local_embedding, "is_local_embedding_alive", fake_alive)
    monkeypatch.setattr(local_embedding, "build_local_embedding_command", lambda *, cancel_event: ["llama-server", "--embedding"])
    monkeypatch.setattr(local_embedding, "get_llama_cpp_log_path", lambda: log_path)
    monkeypatch.setattr(subprocess, "Popen", fake_popen)

    status = local_embedding.start_local_embedding_service()

    assert status["startup"]["phase"] == "error"
    assert "退出码 42" in status["startup"]["error"]
    assert "unsupported pooling type" in status["startup"]["error"]


def test_stopped_startup_process_does_not_overwrite_idle_state(monkeypatch) -> None:
    class FakeProcess:
        pid = 12345
        returncode = 0

        def poll(self):
            return 0

    process = FakeProcess()

    def fake_status():
        local_embedding._process = None
        local_embedding._set_startup_state(
            "idle",
            "本地嵌入服务已停止",
            progress=0,
            error="",
        )
        return {
            "configured": True,
            "running": False,
            "alive": False,
            "startup": local_embedding._get_startup_state(),
        }

    monkeypatch.setattr(local_embedding, "_process", None)
    monkeypatch.setattr(local_embedding, "is_local_embedding_alive", lambda *args, **kwargs: False)
    monkeypatch.setattr(local_embedding, "build_local_embedding_command", lambda *, cancel_event: ["llama-server", "--embedding"])
    monkeypatch.setattr(subprocess, "Popen", lambda *args, **kwargs: process)
    monkeypatch.setattr(local_embedding, "get_local_embedding_status", fake_status)

    status = local_embedding.start_local_embedding_service()

    assert status["startup"]["phase"] == "idle"
    assert status["startup"]["error"] == ""


def test_stop_local_embedding_clears_previous_startup_error(monkeypatch) -> None:
    class FakeRunningProcess:
        pid = 12345

        def __init__(self) -> None:
            self.returncode = None

        def poll(self):
            return self.returncode

        def terminate(self):
            self.returncode = 0

        def wait(self, timeout=None):
            return self.returncode

    process = FakeRunningProcess()
    monkeypatch.setattr(local_embedding, "_process", process)
    monkeypatch.setattr(local_embedding, "get_local_embedding_status", lambda: {
        "configured": True,
        "running": False,
        "alive": False,
        "startup": local_embedding._get_startup_state(),
    })
    local_embedding._set_startup_state(
        "error",
        "本地嵌入服务启动失败",
        progress=100,
        error="llama-server 已退出，退出码 0",
    )

    status = local_embedding.stop_local_embedding_service()

    assert status["startup"]["phase"] == "idle"
    assert status["startup"]["progress"] == 0
    assert status["startup"]["error"] == ""


@pytest.mark.parametrize("failure", ["short", "empty", "stream", "replace", "partial", "size"])
def test_interrupted_download_preserves_previous_file(monkeypatch, tmp_path, failure):
    from contextlib import nullcontext
    from types import SimpleNamespace

    target = tmp_path / "model.gguf"
    target.write_bytes(b"previous")
    monkeypatch.setattr(local_embedding, "_set_startup_state", lambda *a, **kw: None)

    def chunks(chunk_size):
        if failure == "empty":
            return
        yield b"new"
        if failure == "stream":
            raise OSError("下载中断")

    response = SimpleNamespace(
        headers={"content-length": "10"} if failure == "short" else {},
        status_code=206 if failure == "partial" else 200,
        raise_for_status=lambda: None, iter_content=chunks,
    )
    monkeypatch.setattr(local_embedding.requests, "get", lambda *args, **kwargs: nullcontext(response))
    if failure == "replace":
        def fail_replace(self, dest):
            assert dest.read_bytes() == b"previous"
            raise PermissionError("文件占用")
        monkeypatch.setattr(Path, "replace", fail_replace)
    with pytest.raises(RuntimeError, match="下载失败"):
        local_embedding._download_file_with_progress(
            ["mock"], target, phase="downloading_model", message="下载", progress_start=0, progress_span=40,
            min_bytes=5 if failure == "size" else 1,
        )
    assert list(tmp_path.iterdir()) == [target]
    assert target.read_bytes() == b"previous"


def test_stop_during_model_download_skips_fallback_and_allows_retry(monkeypatch, tmp_path):
    from contextlib import nullcontext
    from types import SimpleNamespace

    target = tmp_path / "model.gguf"
    target.write_bytes(b"old")
    event = threading.Event()
    calls = []
    monkeypatch.setattr(local_embedding, "_process", None)
    monkeypatch.setattr(local_embedding, "_background_startup_cancel", event)
    monkeypatch.setattr(local_embedding, "QWEN3_GGUF_MIN_BYTES", 6)
    monkeypatch.setattr(local_embedding, "resolve_model_path", lambda: target)
    monkeypatch.setattr(local_embedding, "_hf_endpoint", lambda: "mirror")
    monkeypatch.setattr(local_embedding, "_build_hf_file_url", lambda *a, endpoint="origin": endpoint)
    monkeypatch.setattr(local_embedding, "is_local_embedding_alive", lambda **kwargs: False)
    monkeypatch.setattr(local_embedding, "get_local_embedding_status", local_embedding._get_startup_state)
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **kw: pytest.fail("取消后不得启动进程"))

    def chunks(chunk_size):
        yield b"new"
        if len(calls) == 1:
            local_embedding.stop_local_embedding_service()
        yield b"123"

    def get(url, **kwargs):
        calls.append(url)
        return nullcontext(SimpleNamespace(
            headers={"content-length": "6"}, status_code=200, raise_for_status=lambda: None, iter_content=chunks,
        ))

    monkeypatch.setattr(local_embedding.requests, "get", get)
    result = local_embedding.start_local_embedding_service(cancel_event=event)
    assert result["phase"] == "idle" and not result["error"]
    assert calls == ["mirror"] and target.read_bytes() == b"old"
    assert list(tmp_path.iterdir()) == [target]
    assert local_embedding.ensure_local_model_available().read_bytes() == b"new123"
    assert calls == ["mirror", "mirror"]


def test_loopback_truncated_download_can_retry_without_losing_cache(monkeypatch, tmp_path):
    """用本机短响应验证实际 HTTP 客户端的断流行为，不访问上游。"""
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Length", "6")
            self.end_headers()
            self.wfile.write(b"abc" if self.path == "/short" else b"abcdef")

        def log_message(self, *args):
            pass

    target = tmp_path / "artifact"
    target.write_bytes(b"existing")
    monkeypatch.setattr(local_embedding, "_set_startup_state", lambda *a, **kw: None)
    with HTTPServer(("127.0.0.1", 0), Handler) as server, local_embedding.requests.Session() as session:
        session.trust_env = False
        monkeypatch.setattr(local_embedding.requests, "get", session.get)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        url = f"http://127.0.0.1:{server.server_port}"

        def download(path):
            local_embedding._download_file_with_progress(
                [url + path], target, phase="downloading_server", message="下载", progress_start=0, progress_span=40,
            )

        try:
            with pytest.raises(RuntimeError, match="下载失败"):
                download("/short")
            assert target.read_bytes() == b"existing"
            assert list(tmp_path.iterdir()) == [target]
            download("/full")
            assert target.read_bytes() == b"abcdef"
        finally:
            server.shutdown()
            thread.join(timeout=3)
