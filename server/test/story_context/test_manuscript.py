import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from commands.__main__ import main
from core.auth import get_current_user
from core.utils import ensure_project_directory
from story.manuscript import Layout, plan
from story.routes_manuscript import router

BOOK = "序言\r\n\r\n　旧港。  \r\n\r\n\r\n第一章 重逢\r\n甲\r\n第一章 重逢\r\n乙\r\n番外：*?\r\n潮汐"


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16", "gb18030", "big5"])
def test_lossless(encoding):
    text = BOOK.replace("旧", "舊").replace("湾", "灣")
    report, parts = plan(text.encode(encoding), ".txt", Layout(encoding=encoding))
    assert "".join(parts) == text
    assert [c.start for c in report.chapters] == [1, 6, 8, 10]


def test_cli_preview_and_fences(tmp_path, capsys):
    path = tmp_path / "原稿.md"
    path.write_text("# 夜航\n```\n# 注释\n```\n## 港口\n潮汐", encoding="utf-8")
    assert main(["novel", "preview", "--file", str(path), "--json"]) == 0
    assert [c["start"] for c in json.loads(capsys.readouterr().out)["data"]["chapters"]] == [1, 5]
    assert main(["novel", "preview", "--file", str(path), "--order", "1,1"]) == 2


def test_preview_reorder_and_recovery(tmp_path, monkeypatch):
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    monkeypatch.setattr("core.project_settings.get_workspace_mode", lambda *_: "novel")
    root = ensure_project_directory("1", "demo")
    from pathlib import Path

    stories = Path(root) / "stories"
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: {"user_id": "1"}
    client = TestClient(app)
    raw = BOOK.encode("utf-8-sig")
    layout = {"starts": [1, 6, 8, 10], "order": [1, 8, 6, 10]}

    def call(approval=None, spec=layout):
        data = {"layout": json.dumps(spec)}
        if approval:
            data["approval"] = approval
        return client.post("/api/manuscript/demo", data=data, files={"file": ("书.txt", raw)})

    preview = call().json()
    assert not stories.exists()
    approval = preview["approval"]
    assert call(approval, {}).status_code == 409
    with monkeypatch.context() as patch:
        def fail(*_):
            raise OSError("模拟失败")
        patch.setattr("story.manuscript.save_json_file_atomic", fail)
        assert call(approval).status_code == 500
        assert not list(stories.iterdir())
        assert not list(Path(root).glob(".manuscript-*"))
    result = call(approval).json()
    assert result["committed"]
    folder = stories / result["folder"]
    assert (folder / ".original.bin").read_bytes() == raw
    assert len(list(folder.glob("*.md"))) == 4
    assert "乙" in next(folder.glob("0002*.md")).read_text(encoding="utf-8")
    assert call().json()["duplicate"]
    assert call(approval).status_code == 409
