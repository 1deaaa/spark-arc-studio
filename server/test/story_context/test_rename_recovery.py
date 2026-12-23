"""使用临时用户目录和独立解释器核对硬退出后的恢复。"""
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.auth import get_current_user, get_optional_user
from core.utils import ensure_project_stories_directory
from story.routes_files import files_router


INTERRUPT = """
import sys, os
from core import utils
from story.file_naming import batch_rename_story_files
utils.USERDATA_ROOT = sys.argv[1]
root = utils.get_project_stories_path("7", "demo")
replace = os.replace
steps = 0
def interrupt(source, target):
    global steps
    replace(source, target)
    if os.path.dirname(str(target)) == root:
        steps += 1
        if steps == int(sys.argv[2]):
            os._exit(42)
os.replace = interrupt
names = [os.path.join(root, name) for name in ("a.md", "b.md", "c.md")]
batch_rename_story_files(list(zip(names, names[1:] + names[:1])), stories_path=root)
"""


@pytest.fixture
def api(monkeypatch, tmp_path):
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    root = Path(ensure_project_stories_directory("7", "demo"))
    ensure_project_stories_directory("8", "demo")
    for name in "abc":
        (root / f"{name}.md").write_bytes(name.encode())
    owner = {"user_id": "7"}
    app = FastAPI()
    app.include_router(files_router)
    for dependency in (get_current_user, get_optional_user):
        app.dependency_overrides[dependency] = lambda: owner
    with TestClient(app) as client:
        yield root, owner, client


URL = "/api/story-files/demo"


def interrupt(tmp_path, step):
    result = subprocess.run([sys.executable, "-c", INTERRUPT, str(tmp_path), str(step)], timeout=20)
    assert result.returncode == 42


@pytest.mark.parametrize("step", [1, 3, 4, 5, 6])
def test_crash_and_restart(api, tmp_path, step):
    root, owner, client = api
    def positions():
        return {client.get("/api/file-content/demo/" + item["path"]).json()["content"]: item["unit_id"]
                for item in client.get(URL).json()}

    before = positions()
    interrupt(tmp_path, step)
    pending = client.get(URL)
    assert pending.status_code == 409
    assert client.post("/api/save-story", json={
        "projectName": "demo", "filename": "a.md", "data": "新稿", "expectedRevision": "",
    }).status_code == 409
    recovery = pending.json()["recovery"]
    assert recovery["count"] == 3
    endpoint = URL + "/recover/" + recovery["id"]
    owner["user_id"] = "8"
    assert client.get(URL).json() == []
    assert client.post(endpoint).status_code == 409
    owner["user_id"] = "7"
    assert client.post(endpoint + "x").status_code == 409
    result = client.post(endpoint)
    assert result.status_code == 200, result.text
    assert result.json()["result"] == ("committed" if step == 6 else "restored")
    assert len(client.get(URL).json()) == 3
    assert positions() == before
    assert client.post(endpoint).status_code == 409
    assert "".join(p.read_text() for p in sorted(root.iterdir())) == ("cab" if step == 6 else "abc")


def test_conflict_preserves_new_text_and_recreated_project(api, tmp_path):
    root, _, client = api
    interrupt(tmp_path, 4)
    receipt = client.get(URL).json()["recovery"]["id"]
    endpoint = URL + "/recover/" + receipt
    (root / "a.md").write_bytes(b"new")
    snapshot = {p.name: p.read_bytes() for p in root.iterdir()}
    assert client.post(endpoint).status_code == 409
    assert {p.name: p.read_bytes() for p in root.iterdir()} == snapshot
    root.parent.rename(root.parent.with_name("original"))
    ensure_project_stories_directory("7", "demo")
    assert client.post(endpoint).status_code == 409
    assert client.get(URL).json() == []


@pytest.mark.parametrize("committed", [False, True])
def test_directory_commit_boundary_and_reference_readback(api, tmp_path, monkeypatch, committed):
    import json
    from story import file_naming

    root, _, client = api
    old, new = root / "上卷", root / "往事"
    old.mkdir()
    content = "# 序言\n[旁白]\n雨\n@next 结局\n"
    (old / "开端.arc").write_text(content, encoding="utf8")
    order = root.parent / "stories_order.json"
    order.write_text(json.dumps({"": ["上卷"]}), encoding="utf8")
    save = file_naming.write_stories_order_atomic

    def shutdown(*args):
        if committed:
            save(*args)
        raise SystemExit

    with monkeypatch.context() as patch:
        patch.setattr(file_naming, "write_stories_order_atomic", shutdown)
        with pytest.raises(SystemExit):
            file_naming.batch_rename_story_directories_with_order(
                [(str(old), str(new))], stories_path=str(root), order_path=str(order),
                order_rename_map={"上卷": "往事"},
            )
    receipt = client.get(URL).json()["recovery"]["id"]
    result = client.post(URL + "/recover/" + receipt)
    assert result.json()["result"] == ("committed" if committed else "restored")
    folder = new if committed else old
    assert json.loads(order.read_text(encoding="utf8")) == {"": [folder.name]}
    assert (folder / "开端.arc").read_text(encoding="utf8") == content


def test_recovery_can_itself_be_interrupted(api, tmp_path, monkeypatch):
    import os
    from story.rename_recovery import recover_rename

    root, _, client = api
    interrupt(tmp_path, 5)
    receipt = client.get(URL).json()["recovery"]["id"]
    replace = os.replace

    def shutdown(source, target):
        replace(source, target)
        raise SystemExit

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", shutdown)
        with pytest.raises(SystemExit):
            recover_rename("7", "demo", receipt)
    assert client.post(URL + "/recover/" + receipt).json()["result"] == "restored"
    assert [p.read_bytes() for p in sorted(root.iterdir())] == [b"a", b"b", b"c"]
