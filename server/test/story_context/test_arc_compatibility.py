from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.auth import get_current_user, get_optional_user
from core.utils import ensure_project_stories_directory
from story.arc_compatibility import first_arc_issue, inspect_arc
from story.routes_files import files_router
from story.work_inventory import inspect_manuscript


@pytest.mark.parametrize("directive,code", [
    ("<plugin mood=\"quiet\"/>", "unknown"), ("__CHOICE_0__", "invalid"),
    ("<choice>\n<opt text=\"出发\">\n</opt>", "invalid"),
    ("<choice>\n<opt label=\"出发\">\n</opt>\n</choice>", "invalid"),
    ("</opt>", "invalid"), ("<choice></choice>", "invalid"),
    ("@meta plugin:1", "unknown"), ("@progress clue", "unknown"),
    ("@meta conditions:{bad}", "invalid"), ("@next 两个 名字", "invalid"),
    ("@meta hidden:maybe", "invalid"), ("@meta effects:false", "invalid"),
    ("@show BG:day\n@show bg:night", "invalid"),
    ("@meta hidden:true\n@meta hiden:false", "invalid"),
    ("@act progress:start\n@act progress:end", "invalid"),
    ("@next B\n@next C", "invalid"),
    ("@act sprite:old", "legacy"), ("@presentation bg:old", "legacy"),
])
def test_protected_file_readable_but_not_overwritten(tmp_path, monkeypatch, directive, code):
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    folder = Path(ensure_project_stories_directory("7", "demo"))
    path = folder / "序幕.arc"
    original = f"# 序幕\r\n[旁白]\r\n开场\r\n  {directive}".encode()
    path.write_bytes(original)
    app = FastAPI()
    app.include_router(files_router)
    app.dependency_overrides[get_current_user] = app.dependency_overrides[get_optional_user] = lambda: {"user_id": "7"}
    with TestClient(app) as api:
        opened = api.get("/api/file-content/demo/序幕").json()
        assert opened["edit_issue"] == {"line": 4, "code": code}
        assert inspect_manuscript("7", "demo", path=path.name, offset=0, limit=10).edit_issue.line == 4
        body = {"projectName": "demo", "filename": "序幕", "data": "# 序幕\n[旁白]\n新稿"}
        for extra in ({}, {"expectedRevision": opened["revision"]}):
            response = api.post("/api/save-story", json={**body, **extra})
            assert response.status_code == 422 and response.json()["code"] == "arc_read_only"
        stale = api.post("/api/save-story", json={**body, "expectedRevision": "old"})
        assert stale.status_code == 409 and stale.json()["current"]["edit_issue"] == opened["edit_issue"]
        assert api.post("/api/save-story", json={**body, "data": opened["content"]}).is_success
    assert path.read_bytes() == original


def test_supported_directives_remain_editable():
    source = """# 港口
@meta hidden:true
@meta effects:[]
@meta once_key:fog
@intro
雾中
[旁白]
灯亮了
@act progress:main
@show bg:fog
@next 塔门"""
    assert first_arc_issue(source) is None


def test_notes_are_skipped_without_changing_line_numbers():
    from story.game_package import PackageError, compile_package

    source = "# 港口\n<conception>\n@custom 笔记\n</conception>\n[旁白]\n雾中"
    assert first_arc_issue(source) is None
    assert "笔记" not in compile_package(source)[0].model_dump_json()
    unsupported = source + "\n@presentation bg:old"
    assert first_arc_issue(unsupported).line == 7
    with pytest.raises(PackageError, match="第 7 行"):
        compile_package(unsupported)


def test_replay_excludes_private_directives_and_stops_on_lost_actions():
    from story.arc_replay import Recording, replay

    source = "# 港口\n<conception>\n# 私密\n[旁白]\n@act progress:hidden\n</conception>\n[旁白]\n雾中"
    recording = Recording(format="sparkarc.route.v1", revision="r", steps=[])
    assert replay(source, "r", recording, 0, 5).state == "line"
    broken = source + "\n@act progress:start\n@act progress:end"
    assert replay(broken, "r", recording, 0, 5).error == "arc_invalid:9"


def test_empty_conception_keeps_novel_body():
    from story.novel_parser import parse_novel_document

    assert parse_novel_document("<conception />\n雾中") == {"body": "雾中", "conception": ""}


def test_nested_choice_roundtrip_and_partial_loss():
    from story.arc_parser import serialize_to_arc

    source = ('# 港口\n[旁白]\n往哪里走？\n<choice>\n<opt text="东">\n[旁白]\n靠岸。\n'
              '<choice><opt text="东"></opt></choice>\n</opt>\n<opt text="西"></opt>\n</choice>')
    result = inspect_arc(source)
    assert result.issue is None
    assert inspect_arc(serialize_to_arc(result.scenes)).issue is None
    assert first_arc_issue(source.replace('<opt text="西">', '<opt text="西" plugin="x">')).line == 10
    assert first_arc_issue(source.replace('往哪里走？', 'a < b，c > d。')) is None
