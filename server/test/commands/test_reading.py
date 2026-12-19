"""通过隔离服务核对终端、原生工具和 MCP 的读取结果。"""

import contextvars
import json

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from commands.__main__ import main
from commands.http import router
from core.request_context import current_user_id
from core.utils import ensure_project_directory
from mcp_server.shared.tool_adapter import invoke_langchain_tool


@pytest.fixture
def api(monkeypatch, tmp_path):
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))

    async def verify(key):
        return {"user_id": "7"} if key == "test-only" else None

    monkeypatch.setattr("commands.http.verify_mcp_api_key", verify)
    monkeypatch.setenv("SPARKARC_MCP_KEY", "test-only")
    monkeypatch.setenv("SPARKARC_URL", "http://127.0.0.1:6688")
    from pathlib import Path
    for owner in ["7", "8"]:
        project = Path(ensure_project_directory(owner, "demo"))
        (project / "chr").mkdir()
        (project / "chr/characters.json").write_text("{}", encoding="utf-8")
        stories = project / "stories"
        stories.mkdir()
        (stories / "开端.__spark__chap=001.scene=001.order=001001.arc").write_text(
            f"# 开端\n[旁白]\n样例正文 {owner}", encoding="utf-8"
        )
    app = FastAPI()
    app.include_router(router)
    with TestClient(app) as client:
        yield client


def test_cli_mcp_same_scene(api, capsys):
    def dispatch(request):
        return api.post(request.url.path, json=json.loads(request.content),
                        headers={"Authorization": request.headers["authorization"]})

    transport = httpx.MockTransport(dispatch)
    assert main(["project", "list", "--json"], transport=transport) == 0
    assert json.loads(capsys.readouterr().out)["data"] == ["demo"]
    assert main(["scene", "read", "--project", "demo", "--chapter-index", "0",
                 "--scene-index", "0", "--json"], transport=transport) == 0
    content = json.loads(capsys.readouterr().out)["data"]

    def mcp():
        current_user_id.set("7")
        return invoke_langchain_tool("read_chapter_scene", "demo", {"chapter_index": 0, "scene_index": 0})

    assert content == contextvars.Context().run(mcp)
    assert "样例正文 7" in content and "样例正文 8" not in content


@pytest.mark.parametrize("project,args,status", [
    ("demo", {"chapter_index": 0, "user_id": "8"}, 400),
    ("../demo", {"chapter_index": 0}, 400),
    ("absent", {"chapter_index": 0}, 404),
    ("demo", {}, 400),
    ("demo", {"chapter_index": -1}, 400),
])
def test_reject_invalid_request(api, project, args, status):
    url = "/api/commands/v1/scene.read"
    payload = {"project": project, "args": args}
    assert api.post(url, json=payload).status_code == 401
    result = api.post(url, json=payload, headers={"Authorization": "test-only"})
    assert result.status_code == status
    assert result.json()["status"] == "error"


def test_schema_offline_and_remote_plaintext_denied(monkeypatch, capsys):
    monkeypatch.setenv("SPARKARC_URL", "http://example.invalid")
    assert main(["schema", "scene.read"]) == 0
    assert json.loads(capsys.readouterr().out)["input"]["required"] == ["chapter_index"]
    assert main(["project", "list", "--json"]) == 2
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "invalid_request"

def test_local_bundle_never_exposed_to_http(api):
    result = api.post("/api/commands/v1/check.route", json={"args": {}},
                      headers={"Authorization": "test-only"})
    assert result.status_code == 404
