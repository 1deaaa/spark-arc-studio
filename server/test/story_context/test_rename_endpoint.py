"""以文件树和内容接口实际返回的标识执行改名。"""
import json
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.auth import get_current_user, get_optional_user
from core.utils import ensure_project_stories_directory
from story.routes_files import files_router


@pytest.fixture
def editor(monkeypatch, tmp_path):
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    root = Path(ensure_project_stories_directory("7", "demo"))
    app = FastAPI()
    app.include_router(files_router)
    for dependency in (get_current_user, get_optional_user):
        app.dependency_overrides[dependency] = lambda: {"user_id": "7"}
    with TestClient(app) as client:
        yield root, client


URL = "/api/file-operations/rename"


@pytest.mark.parametrize("old,new,ext", [("雨.md", "夜.二", ".md"), ("雨", "夜.二", ".arc")])
def test_exact_rename_and_retry(editor, old, new, ext):
    root, client = editor
    tail = ".__spark__chap=001.scene=002.legacy=ok" + ext
    path = root / ("雨" + tail)
    path.write_bytes(b"# rain\r\n")
    original = client.get("/api/file-content/demo/" + old).json()
    revision = original["revision"]
    data = dict(projectName="demo", type="story", oldPath=old, newPath=new,
                expectedRevision=revision, requestId=uuid4().hex)
    result = client.post(URL, json=data)
    assert result.status_code == 200, result.text
    assert result.json()["filename"] == (new + ext if ext == ".md" else new)
    target = root / (new + tail)
    assert target.read_bytes() == b"# rain\r\n"
    after = client.get("/api/file-content/demo/" + result.json()["filename"]).json()
    assert after["revision"] == result.json()["revision"]
    assert after["unit_id"] == original["unit_id"] == client.get("/api/story-files/demo").json()[0]["unit_id"]
    assert client.post(URL, json=data).json() == result.json()
    assert client.post(URL, json=dict(data, newPath="另一个")).status_code == 409
    assert not path.exists()


def test_revision_probe_tracks_external_edit_without_returning_content(editor):
    root, client = editor
    path = root / "试读.md"
    path.write_text("第一稿", encoding="utf-8")
    url = "/api/file-content/demo/试读.md"
    old = client.get(url).json()["revision"]
    probe = client.get(url, params={"revision_only": True})
    assert probe.json() == {"revision": old}
    assert "no-store" in probe.headers["cache-control"]
    path.write_text("另一端的修订", encoding="utf-8")
    new = client.get(url, params={"revision_only": True}).json()["revision"]
    assert new != old and new == client.get(url).json()["revision"]


def test_rename_conflict_and_recreated_project(editor):
    root, client = editor
    source = root / "甲.md"
    source.write_bytes(b"A")
    other = root / "乙.__spark__free=1.md"
    other.write_bytes(b"B")
    revision = client.get("/api/file-content/demo/甲.md").json()["revision"]
    data = dict(projectName="demo", type="story", oldPath="甲.md", newPath="乙",
                expectedRevision=revision, requestId=uuid4().hex)
    assert client.post(URL, json=data).status_code == 409
    assert other.read_bytes() == b"B" and source.read_bytes() == b"A"
    assert client.post(URL, json=dict(data, newPath="../丙")).status_code == 400
    source.write_bytes(b"edited")
    assert client.post(URL, json=dict(data, newPath="丙")).status_code == 409
    root.parent.rename(root.parent.with_name("old"))
    ensure_project_stories_directory("7", "demo")
    source.write_bytes(b"A")
    assert client.post(URL, json=dict(data, newPath="丙")).status_code == 409
    assert source.read_bytes() == b"A"


def test_nested_folder_rename_preserves_other_volume(editor):
    root, client = editor
    for volume in ("上", "下"):
        (root / volume / "序" / "小节").mkdir(parents=True)
    order = root.parent / "stories_order.json"
    order.write_text(json.dumps({"上": ["序"], "下": ["序"], "上/序": ["小节"]}), encoding="utf8")
    tree = client.get("/api/story-files/demo").json()
    item = next(node for node in tree if node["name"] == "上")["children"][0]
    data = dict(projectName="demo", type="folder", oldPath=item["path"], newPath="上/序言",
                expectedRevision=item["revision"], requestId=uuid4().hex)
    assert client.post(URL, json=data).status_code == 200
    assert json.loads(order.read_text(encoding="utf8")) == {"上": ["序言"], "下": ["序"], "上/序言": ["小节"]}
    assert (root / "上/序言/小节").is_dir()


def test_retry_after_receipt_write_failed_never_replays_move(editor, monkeypatch):
    from story import rename_service

    root, client = editor
    source = root / "旧名.md"
    source.write_bytes(b"A")
    revision = client.get("/api/file-content/demo/旧名.md").json()["revision"]
    data = dict(projectName="demo", type="story", oldPath="旧名.md", newPath="新名",
                expectedRevision=revision, requestId=uuid4().hex)
    save = rename_service.save_json_file_atomic

    def fail_receipt(path, record):
        if "result" in record:
            raise OSError
        save(path, record)

    with monkeypatch.context() as patch:
        patch.setattr(rename_service, "save_json_file_atomic", fail_receipt)
        assert client.post(URL, json=data).status_code == 500
    target = root / "新名.md"
    assert target.read_bytes() == b"A"
    source.write_bytes(b"next")
    retry = client.post(URL, json=data)
    assert retry.json()["revision"] == client.get("/api/file-content/demo/新名.md").json()["revision"]
    assert source.read_bytes() == b"next" and target.read_bytes() == b"A"
