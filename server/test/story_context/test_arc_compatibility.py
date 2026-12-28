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
    ('@meta conditions:{"all":[{"key":"a","key":"b"}]}', "invalid"),
    ('@meta effects:[{"value":NaN}]', "invalid"),
    ('@meta effects:[{"value":1e500}]', "invalid"),
    ('@meta conditions:{"id":9007199254740993}', "invalid"),
    ('@meta priority:2147483648', "invalid"),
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
            assert response.status_code == 422 and response.json()["code"] == "arc_layout_required"
        stale = api.post("/api/save-story", json={**body, "expectedRevision": "old"})
        assert stale.status_code == 409 and stale.json()["current"]["edit_issue"] == opened["edit_issue"]
        assert api.post("/api/save-story", json={**body, "data": opened["content"]}).is_success
    assert path.read_bytes() == original


def test_editor_keeps_legacy_layout_and_version_for_nested_dialogue(tmp_path, monkeypatch):
    from story.arc_parser import parse_arc, serialize_to_arc

    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    path = Path(ensure_project_stories_directory("7", "demo")) / "港口.arc"
    source = ('# 港口\r\n@meta hidden:yes\r\n@meta priority:0\n@meta conditions:{"all": [ ]}\r\n'
              '<conception>\r\n再见\r\n</conception>\r\n[旁白]\r\n选择\r\n<choice>\r\n'
              '<opt text="东">\r\n[旁白]\r\n再见\r\n</opt>\r\n<opt text="西">\r\n'
              '[旁白]\r\n   再见  \r\n@act progress:main\r\n@show bg:dusk\r\n</opt>\r\n</choice>\r\n')
    path.write_bytes(source.encode())
    app = FastAPI()
    app.include_router(files_router)
    app.dependency_overrides[get_current_user] = app.dependency_overrides[get_optional_user] = lambda: {"user_id": "7"}
    with TestClient(app) as api:
        opened = api.get("/api/file-content/demo/港口").json()
        scenes = parse_arc(opened["content"])
        scenes[0]["dia"][0]["opt"][1]["dia"][0]["txt"] = "回家"
        body = dict(projectName="demo", filename="港口", data=serialize_to_arc(scenes),
                    expectedRevision=opened["revision"], preserveDialogueLayout=True)
        saved = api.post("/api/save-story", json=body).json()
        expected = source.replace("   再见  ", "   回家  ")
        assert path.read_bytes() == expected.encode()
        assert saved["savedContent"] == expected.replace("\r\n", "\n")
        assert api.post("/api/save-story", json=body).status_code == 409
        scenes[0]["conditions"] = {"all": [True]}
        body.update(expectedRevision=saved["revision"], data=serialize_to_arc(scenes))
        assert api.post("/api/save-story", json=body).is_success
        assert parse_arc(path.read_text(encoding="utf8"))[0]["conditions"] == {"all": [True]}


def test_layout_reconstruction_cannot_undo_reordered_actions_or_changed_notes():
    from story.change_impact import preserve_dialogue_layout

    original = "# 开门\n<conception>旧</conception>\n[旁白]\n开场\n@act door:open\n@act sound:bell"
    edited = original.replace("开场", "新句")
    for changed in (edited.replace("旧", "新"), edited.replace("@act door:open\n@act sound:bell",
                                                               "@act sound:bell\n@act door:open")):
        assert preserve_dialogue_layout(original, changed) == changed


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


def test_editor_round_trip_skips_multiple_extensions_without_losing_them(tmp_path, monkeypatch):
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    path = Path(ensure_project_stories_directory("7", "demo")) / "夜.arc"
    source = "# 夜\n[旁白]\n雨落\n@plugin rain\n@meta extra:1\n[旁白]\n天亮"
    path.write_text(source, encoding="utf8", newline="\n")
    app = FastAPI()
    app.include_router(files_router)
    app.dependency_overrides[get_current_user] = app.dependency_overrides[get_optional_user] = lambda: {"user_id": "7"}
    with TestClient(app) as api:
        doc = api.get("/api/file-content/demo/夜").json()
        assert [i["line"] for i in doc["edit_issues"]] == [4, 5]
        assert "@" not in doc["editor_content"]
        payload = dict(projectName="demo", filename="夜", data=doc["editor_content"].replace("雨落", "雨停"),
                       expectedRevision=doc["revision"], preserveDialogueLayout=True)
        saved = api.post("/api/save-story", json=payload)
        assert saved.is_success
        assert [row["excerpt"] for row in saved.json()["edit_issues"]] == ["@plugin rain", "@meta extra:1"]
        assert path.read_text(encoding="utf8") == source.replace("雨落", "雨停")
        assert api.post("/api/save-story", json=payload).status_code == 409
