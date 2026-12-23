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


def test_project_rename_preserves_work_without_transferring_approvals(author, monkeypatch):
    from core.project_private import rename_project_directory
    from core.text_revision import commit_text
    from story.manuscript import Layout, import_manuscript
    from story.work_inventory import inventory

    client, _, data, chapter = author
    monkeypatch.setattr("core.project_settings.get_workspace_mode", lambda *_: "novel")
    note = client.put(f"{URL}/{uuid4()}", json=data).json()
    commit_text(str(chapter), "灯塔在北岸", expected=note["hit"]["revision"])
    original = inventory("7", "demo", offset=0, limit=1)
    pending = private_folder("7", "demo", "changes")
    args = ("新章".encode(), ".txt", Layout(starts=[1]))
    preview = import_manuscript("7", "demo", *args)
    old = "demo"
    for new in ("重命名", "定稿"):
        rename_project_directory("7", old, new)
        old = new
        current = inventory("7", new, offset=0, limit=1)
        assert current.project_instance == original.project_instance
        assert current.items[0].unit_id == note["hit"]["unit_id"]
        assert client.get(f"/api/manuscript/{new}/notes").json()["items"] == [note]
        assert private_folder("7", new, "changes") != pending
    with pytest.raises(FileExistsError):
        import_manuscript("7", old, *args, approval=preview.approval)
    fresh = import_manuscript("7", old, *args)
    assert import_manuscript("7", old, *args, approval=fresh.approval).committed
    ensure_project_directory("7", "demo")
    assert client.get(URL).json()["items"] == []
    assert inventory("7", "demo", offset=0, limit=1).project_instance != original.project_instance


def test_excerpt_and_note_share_location_without_rebinding(author):
    import json

    from core.text_revision import commit_text
    from story.arc_parser import parse_arc, serialize_to_arc
    from story.game_package import compile_package, GamePackage

    client, owner, data, chapter = author
    note = client.put(f"{URL}/{uuid4()}", json=data).json()["hit"]
    excerpt = client.put(f"/api/manuscript/demo/excerpts/{uuid4()}", json={
        "version": 0, "anchor": dict(data["anchor"], offset=0, matched="雨\n🌧灯塔"),
        "speaker": "", "text": "夜", "fork": False, "branches": [{"label": "", "outcome": ""}] * 2,
    }).json()["hit"]
    assert note["unit_id"] == excerpt["unit_id"] and note["body_digest"] == excerpt["body_digest"]
    endpoint = "/api/manuscript/demo/passage"
    reference = dict(unit_id=excerpt["unit_id"], body_digest=excerpt["body_digest"],
                     offset=excerpt["offset"], length=len(excerpt["matched"]))
    source = f"# 夜\n@meta passage:{json.dumps(reference)}\n[旁白]\n风停了。"
    scenes = parse_arc(source)
    scenes[0]["scene"] = "海边"
    package, _ = compile_package(serialize_to_arc(scenes))
    plain, _ = compile_package("# 海边\n[旁白]\n风停了。")
    assert package.revision == plain.revision and "passages" not in plain.source_map.model_dump()
    delivered = GamePackage.model_validate_json(package.model_dump_json())
    assert "灯塔" not in delivered.model_dump_json() and "夜.md" not in delivered.model_dump_json()
    assert delivered.source_map.passages["海边"].model_dump() == reference
    folder = chapter.parent / "新卷"
    folder.mkdir()
    moved = chapter.rename(folder / "雾.md")
    chapter.write_bytes(moved.read_bytes())
    found = client.post(endpoint, json=delivered.source_map.passages["海边"].model_dump()).json()
    assert found["path"] == "新卷/雾.md" and found["status"] == "verified"
    assert found["line"] == 1 and found["end_line"] == 2 and "秘密" not in str(found)
    assert client.post(endpoint, json=dict(reference, length=999)).status_code == 422
    owner["user_id"] = "8"
    assert client.post(endpoint, json=reference).status_code == 404
    owner["user_id"] = "7"
    updated = commit_text(str(moved), "<conception>新构思</conception>\n雨\n🌧灯塔和灯塔", expected=found["revision"])
    assert client.post(endpoint, json=reference).json()["status"] == "verified"
    commit_text(str(moved), "雨\n🌧灯塔和灯塔变了", expected=updated.revision)
    changed = client.post(endpoint, json=reference).json()
    assert changed["status"] == "changed" and changed["line"] is None
    moved.unlink()
    assert client.post(endpoint, json=reference).status_code == 404
    assert client.get(URL).json()["items"][0]["hit"] == note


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

def test_story_moment_survives_old_clients_and_requires_explicit_clear(author):
    client, _, data, _ = author
    url = f"{URL}/{uuid4()}"
    moment = dict(order=-5, strand="前传", subject="灯塔守夜人", aspect="alias")
    assert client.put(url, json={**data, "moment": moment}).json()["moment"] == moment
    assert client.put(url, json=dict(version=1, text="小夜", kind="character")).status_code == 200
    assert client.get(URL).json()["items"][0]["moment"] == moment
    assert client.put(url, json={**data, "version": 1, "moment": None}).status_code == 409
    assert client.put(url, json={**data, "version": 2, "moment": None}).json()["moment"] is None
    assert client.put(url, json={**data, "version": 3, "moment": {"order": 1.5}}).status_code == 422

def test_line_review_updates_only_chosen_lines_and_tracks_sources(author):
    client, _, note, chapter = author
    uri = f"/api/manuscript/demo/excerpts/{uuid4()}"
    script = dict(version=0, anchor=note["anchor"], speaker="阿青", text="塔\r\n\r\n塔\r\n别走", fork=True,
                  branches=[dict(label="走", outcome="日出"), dict(label="留", outcome="月落")])
    first = client.put(uri, json=script).json()
    anchor = dict(note["anchor"], offset=0, matched="雨\n🌧灯塔")
    pairs = [dict(source=1, target=2), dict(source=0, target=3)]
    patch = dict(version=1, action="lines", anchor=anchor, pairs=pairs)
    assert client.put(uri, json=dict(patch, pairs=pairs * 2)).status_code == 422
    new = client.put(uri, json=patch).json()
    assert new["hit"] == first["hit"] and new["branches"] == script["branches"]
    assert new["text"] == "塔\r\n\r\n🌧灯塔\r\n雨"
    assert new["line_sources"]["2"]["offset"] == 2
    assert new["line_sources"]["3"]["matched"] == "雨"
    assert client.put(uri, json=dict(patch, version=2)).json() == new
    manual = dict(script, anchor=None, version=2, text="手改")
    assert client.put(uri, json=manual).status_code == 422
    assert client.put(uri, json=dict(manual, detach_lines=True)).json()["line_sources"] == {}
    restored = client.put(uri, json=dict(action="undo", version=3)).json()
    assert restored["line_sources"] == new["line_sources"] and restored["text"] == new["text"]
    chapter.write_text("灯灭了", encoding="utf8")
    assert client.put(uri, json=dict(patch, version=4)).status_code == 409
    assert client.get("/api/manuscript/demo/excerpts").json()["items"] == [restored]

def test_line_locks_survive_legacy_writes_and_protect_whole_review(author):
    client, _, note, _ = author
    uri = f"/api/manuscript/demo/excerpts/{uuid4()}"
    script = dict(version=0, anchor=note["anchor"], speaker="阿青", text="塔\n塔", fork=True,
                  branches=[dict(label="走", outcome="日出"), dict(label="留", outcome="月落")])
    assert client.put(uri, json=dict(script, locked_lines=[0])).status_code == 200
    old_client = dict(script, version=1, anchor=None, speaker="青")
    assert client.put(uri, json=old_client).json()["locked_lines"] == [0]
    request = dict(action="lines", version=2, anchor=note["anchor"])
    assert client.put(uri, json=dict(request, pairs=[dict(source=0, target=0)])).status_code == 422
    assert client.put(uri, json=dict(request, pairs=[dict(source=0, target=1)])).json()["text"] == "塔\n灯塔"
    assert client.put(uri, json=dict(action="undo", version=3)).status_code == 422
    assert client.put(uri, json=dict(old_client, version=3, locked_lines=[], detach_lines=True)).status_code == 422
    unlocked = client.put(uri, json=dict(old_client, version=3, locked_lines=[], text="塔\n灯塔")).json()
    assert unlocked["locked_lines"] == [] and unlocked["line_sources"]["1"]["matched"] == "灯塔"

def test_shots_follow_explicit_sync_but_never_guess_after_recut(author):
    client, _, note, _ = author
    uri = f"/api/manuscript/demo/excerpts/{uuid4()}"
    shot = dict(line=1, caption="旧台词", bg="harbor", sprite="actor_2", illustration=None)
    script = dict(version=0, anchor=note["anchor"], speaker="阿青", text="开场\n旧台词", fork=True,
                  branches=[dict(label="走", outcome="日出"), dict(label="留", outcome="月落")])
    assert client.put(uri, json=dict(script, shots=[shot, shot])).status_code == 422
    assert client.put(uri, json=dict(script, shots=[dict(shot, bg="a\n@act x:y")])).status_code == 422
    assert client.put(uri, json=dict(script, shots=[shot])).status_code == 200
    partial = dict(action="lines", version=1, anchor=note["anchor"], pairs=[dict(source=0, target=1)])
    edited = client.put(uri, json=partial).json()
    assert edited["text"] == "开场\n灯塔" and edited["shots"] == [shot]
    whole = dict(action="review", version=2, anchor=note["anchor"], text="新开场", detach_lines=True)
    orphan = client.put(uri, json=whole).json()
    assert orphan["shots"] == [dict(shot, line=None)]
    restored = client.put(uri, json=dict(action="undo", version=3)).json()
    assert restored["shots"] == [shot]
    modified = dict(shot, bg="sunset", caption="灯塔")
    update = dict(script, anchor=None, version=4, text=restored["text"], shots=[modified])
    assert client.put(uri, json=update).status_code == 200
    undone = client.put(uri, json=dict(action="undo", version=5)).json()
    assert undone["shots"] == [dict(modified, line=None)]
    legacy = client.put(uri, json=dict(script, anchor=None, version=6, text="旧台词")).json()
    assert legacy["shots"] == undone["shots"]


def test_draft_source_check_follows_move_and_distinguishes_same_name(author):
    client, owner, note, chapter = author
    uri = f"/api/manuscript/demo/excerpts/{uuid4()}"
    script = dict(version=0, anchor=note["anchor"], speaker="青", text="塔\n雨", fork=False,
                  branches=[dict(label="走", outcome="日出"), dict(label="留", outcome="月落")])
    assert client.put(uri, json=script).status_code == 200
    saved = client.put(uri, json=dict(version=1, action="lines", anchor=note["anchor"],
                                      pairs=[dict(source=0, target=1)])).json()
    url = uri + "/sources?version=2"
    moved = chapter.rename(chapter.with_name("清晨.md"))
    chapter.write_text(moved.read_text(encoding="utf8"), encoding="utf8")
    checks = client.get(url).json()
    assert {row["line"] for row in checks} == {None, 1}
    assert all(row["status"] == "verified" and "清晨" in row["display_path"] for row in checks)
    from core.text_revision import commit_text, read_text_snapshot
    commit_text(str(moved), "晴天", expected=read_text_snapshot(str(moved)).revision)
    assert {row["status"] for row in client.get(url).json()} == {"changed"}
    moved.unlink()
    assert {row["status"] for row in client.get(url).json()} == {"missing"}
    assert client.get(uri + "/sources?version=1").status_code == 409
    assert client.get("/api/manuscript/demo/excerpts").json()["items"] == [saved]
    owner["user_id"] = "8"
    assert client.get(url).status_code == 404


def test_check_passage_can_preview_then_sync_only_a_confirmed_line(author):
    from core.text_revision import commit_text, read_text_snapshot

    client, _, _, chapter = author
    uri = f"/api/manuscript/demo/excerpts/{uuid4()}"
    original = "入夜。\n她说：“等我回来。”\n远处传来汽笛声。"
    chapter.write_text(original, encoding="utf8")
    hit = search_manuscripts("7", "demo", scope="novel", query="等我回来。", cursor="0:0", limit=1).items[0]
    anchor_fields = {"path", "revision", "matched", "offset", "unit_id"}
    saved = client.put(uri, json=dict(
        version=0, anchor=hit.model_dump(include=anchor_fields), speaker="青", text="开场\n等我。", fork=False,
        shots=[dict(line=1, caption="等我。", bg="harbor")],
        branches=[dict(label="走", outcome="日出"), dict(label="留", outcome="月落")])).json()

    def revise(body):
        commit_text(str(chapter), body, expected=read_text_snapshot(str(chapter)).revision)
        return client.get(uri + "/sources?version=1").json()[0]

    shifted = revise("🌧\n" + original)
    assert shifted["status"] == "intact" and shifted["current"]["line"] == 3
    assert shifted["current"]["offset"] == hit.offset + 2
    assert revise(original * 2)["status"] == "changed"
    assert revise(original.replace("等我回来。", ""))["status"] == "removed"
    update = original.replace("等我回来。", "别等我了。")
    suggestion = revise(update)
    assert suggestion["status"] == "candidate" and suggestion["current"]["matched"] == "别等我了。"
    assert client.get("/api/manuscript/demo/excerpts").json()["items"] == [saved]
    anchor = {k: suggestion["current"][k] for k in anchor_fields}
    request = dict(version=1, action="lines", anchor=anchor, pairs=[dict(source=0, target=1)])
    assert client.put(uri, json=dict(request, anchor=dict(anchor, unit_id="0" * 64))).status_code == 409
    result = client.put(uri, json=request).json()
    assert result["text"] == "开场\n别等我了。" and result["shots"] == saved["shots"]
    assert client.put(uri, json=dict(request, version=2)).json() == result


def test_game_preview_uses_same_package_as_cli_without_project(author):
    from story.game_package import compile_package
    client, *_ = author
    url = "/api/manuscript/game-package"
    source = ("# 站台\n[阿青]\n要上车吗？\n@show bg:station\n<choice>\n"
              '  <opt text="走">\n    [旁白]\n    门关了。\n  </opt>\n'
              '  <opt text="留">\n    [旁白]\n    人群散了。\n  </opt>\n</choice>\n')
    result = client.post(url, json={"source": source})
    package, receipt = compile_package(source)
    assert result.json() == {"package": package.model_dump(), "receipt": receipt.model_dump()}
    assert result.headers["cache-control"] == "private, no-store"
    assert receipt.omitted_visuals == 1
    assert [package.lines[e.to].text for e in package.lines[package.entry].choices] == ["门关了。", "人群散了。"]
    assert client.post(url, json={"source": "# 夜\n[青]\n走\n@next 无此场景"}).status_code == 422
    assert client.post(url, json={"source": "字" * 65537}).status_code == 422


def test_idea_is_private_versioned_and_keeps_manual_dialogue_and_game_events(author):
    client, owner, _, chapter = author
    original = chapter.read_bytes()
    url = "/api/manuscript/demo/ideas"
    key = str(uuid4())
    uri = f"{url}/{key}"
    data = dict(seed="迟到的信", novel="门响了。", speaker="", fork=True, dialogue=None, version=0,
                branches=[dict(label="开门", outcome="十年后的我", lightMain=True),
                          dict(label="等", outcome="又一封信", lightMain=False)])
    saved = client.put(uri, json=data).json()
    assert saved == dict(data, id=key, version=1)
    assert client.put(uri, json=dict(data, version=1)).json() == saved
    edited = dict(data, version=1, dialogue="", fork=False)
    assert client.put(uri, json=edited).json() == dict(edited, version=2, id=key)
    assert client.put(uri, json=dict(data, version=1, novel="另一份")).status_code == 409
    assert client.get(url).json()["items"] == [dict(edited, version=2, id=key)]
    assert client.put(uri, json=dict(data, version=2, branches=[])).status_code == 422
    assert chapter.read_bytes() == original
    owner["user_id"] = "8"
    assert client.get(url).json()["items"] == []
    assert client.put(uri, json=edited).status_code == 409

def test_novel_excerpt_can_save_library_background_without_enabling_script_settings(author):
    from io import BytesIO

    from PIL import Image

    from core.project_settings import initialize_project_workspace_mode
    from story.routes_presentation import presentation_router

    client, owner, note, _ = author
    client.app.include_router(presentation_router)
    initialize_project_workspace_mode("7", "demo", "novel")
    base = "/api/presentation/demo"
    image = BytesIO()
    Image.new("RGB", (64, 48), "#20314b").save(image, "PNG")
    files = {"file": ("night.png", image.getvalue(), "image/png")}
    url = base + "/backgrounds/upload"
    assert client.post(url, files=files).status_code == 409
    assert client.put(base + "/settings", json={"visualIllustrationEnabled": True}).status_code == 409
    response = client.post(url, files=files, data={"library": "true"})
    assert response.status_code == 200, response.text
    asset = response.json()["asset"]
    manifest = client.get(base).json()["manifest"]
    assert manifest["assets"][asset["id"]]["library"]
    assert client.get(asset["url"]).content == image.getvalue()

    drafts = "/api/manuscript/demo/excerpts"
    shot = {"line": 0, "caption": "灯塔", "bg": asset["id"]}
    script = dict(version=0, anchor=note["anchor"], speaker="", text="灯塔", fork=False,
                  branches=[dict(label="", outcome="")] * 2, shots=[shot])
    assert client.put(f"{drafts}/{uuid4()}", json=script).status_code == 200
    assert client.get(drafts).json()["items"][0]["shots"][0]["bg"] == asset["id"]
    owner["user_id"] = "8"
    assert client.get(asset["url"]).status_code == 404
    assert not client.get(drafts).json()["items"]
