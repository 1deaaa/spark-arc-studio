from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.auth import get_current_user, get_optional_user
from core.utils import ensure_project_stories_directory
from story.routes_files import files_router

URL = "/api/story-dialogue-merge"
BASE = ('# 雾港\n<conception>再见</conception>\n[旁白]\n出发吗\n<choice>\n'
        '<opt text="东">\n[旁白]\n再见\n</opt>\n<opt text="西">\n'
        '[旁白]\n   再见  \n@show bg:dusk\n@act progress:main\n</opt>\n</choice>\n')
DRAFT = BASE.replace("   再见  ", "回家").replace("出发吗", "出发吧")
LIVE = BASE.replace("出发吗", "走吗").replace("\n再见\n", "\n等我\n@plugin rain\n").replace("\n", "\r\n")


@pytest.fixture
def manuscript(tmp_path, monkeypatch):
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    path = Path(ensure_project_stories_directory("7", "demo")) / "雾港.arc"
    path.write_bytes(LIVE.encode())
    app = FastAPI()
    app.include_router(files_router)
    app.dependency_overrides[get_current_user] = app.dependency_overrides[get_optional_user] = lambda: {"user_id": "7"}
    with TestClient(app) as client:
        revision = client.get("/api/file-content/demo/雾港").json()["revision"]
        yield client, path, dict(projectName="demo", filename="雾港", base=BASE, draft=DRAFT, expectedRevision=revision)


def test_merge_only_confirmed_dialogues(manuscript):
    client, path, body = manuscript
    preview = client.post(URL, json=body)
    assert preview.is_success, preview.text
    rows = preview.json()["rows"]
    assert [row["choices"] for row in rows] == [[], ["东"], ["西"]]
    assert [row["index"] for row in rows if row["conflict"]] == [0]
    assert client.post(URL, json=dict(body, decisions={})).status_code == 422
    assert path.read_bytes() == LIVE.encode()
    payload = dict(body, decisions={"0": "draft"})
    saved = client.post(URL, json=payload)
    assert saved.is_success, saved.text
    assert path.read_bytes() == LIVE.replace("走吗", "出发吧").replace("   再见  ", "   回家  ").encode()
    assert "@plugin" not in saved.json()["editor_content"]
    assert saved.json()["edit_issues"][0]["excerpt"] == "@plugin rain"
    assert client.post(URL, json=payload).status_code == 409


@pytest.mark.parametrize("draft", [DRAFT.replace("dusk", "snow"), DRAFT.replace("西", "南"),
                                    DRAFT.replace("main", "extra"), DRAFT.replace("回家", "再见\n[旁白]\n多一句")])
def test_changed_structure_never_replaces_source(manuscript, draft):
    client, path, body = manuscript
    assert client.post(URL, json=dict(body, draft=draft, decisions={"0": "current"})).status_code == 422
    assert path.read_bytes() == LIVE.encode()


def test_merge_owner_and_stale_revision(manuscript):
    client, path, body = manuscript
    client.app.dependency_overrides[get_current_user] = lambda: {"user_id": "8"}
    assert not client.post(URL, json=body).is_success
    client.app.dependency_overrides[get_current_user] = lambda: {"user_id": "7"}
    path.write_text("新稿", encoding="utf8")
    assert client.post(URL, json=dict(body, decisions={"0": "draft"})).status_code == 409
    assert path.read_text(encoding="utf8") == "新稿"
