"""独立作者批注的持久化与定位契约。"""
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.auth import get_current_user
from core.project_private import private_folder
from core.utils import ensure_project_directory
from story.routes_manuscript import router
from story.work_search import search_manuscripts


@pytest.fixture
def author(tmp_path, monkeypatch):
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    for owner in ("7", "8"):
        root = Path(ensure_project_directory(owner, "demo")) / "stories"
        root.mkdir()
        (root / "夜.md").write_text("<conception>秘密</conception>\n雨\n🌧灯塔和灯塔", encoding="utf8")
    hit = search_manuscripts("7", "demo", scope="novel", query="灯塔", cursor="0:0", limit=10).items[1]
    app = FastAPI()
    app.include_router(router)
    owner = {"user_id": "7"}
    app.dependency_overrides[get_current_user] = lambda: owner
    data = dict(version=0, kind="clue", text="谁点的灯", anchor=hit.model_dump(
        include={"path", "revision", "matched", "offset"}))
    with TestClient(app) as client:
        yield client, owner, data, Path(ensure_project_directory("7", "demo")) / "stories/夜.md"


URL = "/api/manuscript/demo/notes"


def test_occurrence_identity_and_rebinding(author):
    client, owner, data, chapter = author
    url = URL + "/" + str(uuid4())
    original = chapter.read_bytes()
    created = client.put(url, json=data)
    assert created.status_code == 200, created.text
    note = created.json()
    assert note["hit"]["column"] == 5 and "秘密" not in created.text
    assert chapter.read_bytes() == original
    assert client.put(url, json=data).status_code == 409
    owner["user_id"] = "8"
    assert client.get(URL).json()["items"] == []
    assert client.put(url, json=data).status_code == 409
    owner["user_id"] = "7"
    chapter.write_text("灯塔", encoding="utf8")
    assert client.put(url, json=dict(data, version=1)).status_code == 409
    assert client.get(URL).json()["items"] == [note]
    updated = client.put(url, json=dict(data, version=1, anchor=None, resolved=True))
    assert updated.json()["hit"] == note["hit"]
    hit = search_manuscripts("7", "demo", scope="novel", query="灯塔", cursor="0:0", limit=1).items[0]
    data["anchor"].update(revision=hit.revision, offset=0)
    assert client.put(url, json=dict(data, version=2)).json()["hit"]["column"] == 1
    root = chapter.parent.parent
    root.rename(root.with_name("old"))
    root.mkdir()
    assert client.get(URL).json()["items"] == []


def test_storage_failure_does_not_replace_notes(author, monkeypatch):
    client, _, data, _ = author
    url = URL + "/" + str(uuid4())
    assert client.put(url, json=dict(data, anchor=dict(data["anchor"], matched="秘密"))).status_code == 409
    assert client.put(url, json=data).status_code == 200
    path = private_folder("7", "demo", "notes") / "notes.json"
    original = path.read_bytes()

    def fail(*args):
        raise OSError

    monkeypatch.setattr("story.novel_notes.save_json_file_atomic", fail)
    assert client.put(url, json=dict(data, version=1)).status_code == 500
    assert path.read_bytes() == original
    path.write_bytes(b"{")
    assert client.get(URL).status_code == 500
    assert client.put(url, json=data).status_code == 500
    assert path.read_bytes() == b"{"


def test_excerpt_retains_source_across_edits_and_rejects_stale_writes(author):
    client, owner, note, chapter = author
    url = "/api/manuscript/demo/excerpts"
    endpoint = f"{url}/{uuid4()}"
    anchor = dict(note["anchor"], offset=0, matched="雨\n🌧灯塔")
    script = dict(version=0, anchor=anchor, speaker="阿青", text="风停了", fork=False,
                  branches=[dict(label="去", outcome="见到灯塔"), dict(label="留", outcome="等雨停")])
    original = chapter.read_bytes()
    assert client.put(endpoint, json=dict(script, anchor=dict(anchor, offset=1))).status_code == 409
    saved = client.put(endpoint, json=script)
    assert saved.status_code == 200 and saved.json()["hit"]["matched"] == anchor["matched"]
    assert chapter.read_bytes() == original and client.get(URL).json()["items"] == []
    owner["user_id"] = "8"
    assert client.get(url).json()["items"] == []
    owner["user_id"] = "7"
    chapter.write_text("雪", encoding="utf8")
    assert client.put(f"{url}/{uuid4()}", json=script).status_code == 409
    update = dict(script, anchor=None, version=1, fork=True)
    changed = client.put(endpoint, json=update).json()
    assert changed["version"] == 2 and changed["hit"] == saved.json()["hit"]
    assert client.put(endpoint, json=update).status_code == 409
    assert client.get(url).json()["items"] == [changed]
    assert chapter.read_text(encoding="utf8") == "雪"


def test_excerpt_selective_review_and_undo(author):
    client, _, note, chapter = author
    uri = f"/api/manuscript/demo/excerpts/{uuid4()}"
    script = dict(version=0, anchor=note["anchor"], speaker="阿青", text="那座塔", fork=True,
                  branches=[dict(label="走", outcome="日出"), dict(label="留", outcome="月落")])
    original = client.put(uri, json=script).json()
    chapter.write_text("雾塔和雾塔", encoding="utf8")
    hit = search_manuscripts("7", "demo", scope="novel", query="雾塔", cursor="0:0", limit=2).items[1]
    anchor = hit.model_dump(include={"path", "revision", "matched", "offset"})
    review = dict(action="review", version=1, anchor=anchor, text="那座雾塔")
    assert client.put(uri, json=dict(review, anchor=note["anchor"])).status_code == 409
    assert client.put(uri, json=dict(review, branches=[])).status_code == 422
    edited = client.put(uri, json=review).json()
    assert edited["hit"]["offset"] == 3 and edited["text"] == "那座雾塔"
    assert edited["previous"] == {"text": original["text"], "hit": original["hit"]}
    assert client.put(uri, json=review).status_code == 409
    assert client.put(uri, json=dict(review, version=2)).json() == edited
    updated = client.put(uri, json=dict(script, anchor=None, version=2, speaker="小青", text="那座雾塔")).json()
    assert updated["previous"] == edited["previous"]
    restored = client.put(uri, json=dict(action="undo", version=3)).json()
    assert restored["speaker"] == "小青" and restored["branches"] == original["branches"]
    assert restored["hit"] == original["hit"] and restored["text"] == original["text"]
    assert restored["previous"]["text"] == edited["text"]
    assert chapter.read_text(encoding="utf8") == "雾塔和雾塔"
