"""项目级跨稿跳转必须完整，失败后仍能读取上一次发布。"""
import json
import sqlite3
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.auth import get_current_user
from core.character_store import write_character_records
from core.utils import ensure_project_stories_directory
from story.importer import import_project_stories_to_db
from story.routes_files import files_router
from story.public_share_review import build_public_share_source_text
from story.scene_loader import RuntimeSourceError


@pytest.fixture
def published(tmp_path, monkeypatch):
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    root = Path(ensure_project_stories_directory("1", "demo"))
    write_character_records("1", "demo", {})
    start = root / "开场.arc"
    start.write_text("# 港口\n[旁白]\n出发。\n@next 塔门", encoding="utf-8")
    (root / "终场.arc").write_text("# 塔门\n[旁白]\n到了。", encoding="utf-8")
    result = import_project_stories_to_db("1", "demo")
    assert result["scenes"] == 2
    return root, result["db_path"]


@pytest.mark.parametrize("target", ["web", "unity"])
def test_runtime_preserves_scene_metadata_and_progress(published, target):
    root, db = published
    (root / "开场.arc").write_text(
        '# 港口\n@meta hidden:yes\n@meta priority:0\n@meta conditions:{}\n@meta once_key:harbor\n'
        '@meta effects:[{"op":"set","key":"door","value":false}]\n[旁白]\n出发。\n'
        '@act progress:main\n@show bg:dawn\n@next 塔门', encoding="utf8")
    import_project_stories_to_db("1", "demo", target=target)
    with sqlite3.connect(db) as connection:
        assert connection.execute("SELECT progress FROM stories ORDER BY progress").fetchall() == [(1,), (2,)]
        hidden, priority, conditions, effects, mark, dialogue = connection.execute(
            "SELECT hiden, priority, conditions, effects, once_key, dlg_json FROM stories WHERE scene_name='港口'"
        ).fetchone()
    assert (hidden, priority, mark) == (1, 0, "harbor")
    assert json.loads(conditions) == {}
    assert json.loads(effects) == [{"op": "set", "key": "door", "value": False}]
    line = json.loads(dialogue)[0]
    assert line["act"] == {"progress": "main"} and line["next"] == "塔门"
    assert line.get("show", line.get("presentation")) == ({"bg": "dawn"} if target == "web" else None)


@pytest.mark.parametrize("failure", ["missing", "duplicate", "unsupported", "encoding", "empty"])
def test_bad_source_is_visible_before_publish_and_old_database_survives(published, failure):
    root, db = published
    source = root / "终场.arc"
    if failure == "missing":
        source.write_text("# 新塔门\n[旁白]\n新稿", encoding="utf-8")
    elif failure == "duplicate":
        (root / "第二稿.arc").write_text("# 塔门\n[旁白]\n新稿", encoding="utf-8")
    elif failure == "unsupported":
        source.write_text("# 塔门\n[旁白]\n新稿\n@plugin x", encoding="utf-8")
    elif failure == "encoding":
        source.write_bytes(b"\xff\xff")
    else:
        source.write_bytes(b"")

    with pytest.raises(RuntimeSourceError):
        build_public_share_source_text("1", "demo", "script")
    app = FastAPI()
    app.include_router(files_router)
    app.dependency_overrides[get_current_user] = lambda: {"user_id": 1}
    with TestClient(app) as client:
        for suffix in ("", "/download"):
            response = client.post("/api/export-to-sqlite" + suffix, json={"projectName": "demo"})
            assert response.status_code == 422
            data = response.json()
            assert data["code"] == "runtime_source_invalid"
            diagnostic = data["source"]
            assert diagnostic["reason"] and str(root) not in str(data)
            if failure in ("missing", "duplicate"):
                assert diagnostic["path"] == "开场.arc" and diagnostic["line"] == 4
                assert diagnostic["scene"] == "港口" and "塔门" in diagnostic["reason"]
            else:
                assert diagnostic["path"] == "终场.arc"
                assert diagnostic["line"] == (4 if failure == "unsupported" else 1)

    with sqlite3.connect(db) as conn:
        assert sorted(conn.execute("SELECT scene_name FROM stories")) == [("塔门",), ("港口",)]
        dialogue = json.loads(conn.execute("SELECT dlg_json FROM stories WHERE scene_name='塔门'").fetchone()[0])
        assert dialogue[0]["txt"] == "到了。"
