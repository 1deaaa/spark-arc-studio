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
    script = dict(version=0, anchor=anchor, speaker="阿青", text="风停了", fork=False, intent="灯亮后解锁渡船",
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
    assert changed["intent"] == "灯亮后解锁渡船"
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

def test_payoff_links_are_private_versioned_and_survive_legacy_edits(author):
    client, owner, data, _ = author
    clue, payoff = str(uuid4()), str(uuid4())
    link = dict(id=clue, version=1)
    first = {**data, "anchor": {**data["anchor"], "offset": data["anchor"]["offset"] - 3}}
    assert client.put(f"{URL}/{clue}", json=first).status_code == 200
    target = f"{URL}/{payoff}"
    mark = {**data, "kind":"comment", "moment":dict(aspect="payoff", payoff_for=link)}
    owner["user_id"] = "8"
    assert client.put(target, json=mark).status_code == 409
    owner["user_id"] = "7"
    assert client.put(f"{URL}/{clue}", json={**mark, "version":1}).status_code == 422
    assert client.put(target, json=mark).json()["moment"]["payoff_for"] == link
    old = {**mark, "version":1, "moment":dict(aspect="payoff")}
    assert client.put(target, json=old).json()["moment"]["payoff_for"] == link
    assert client.put(f"{URL}/{clue}", json={**first, "version":1}).status_code == 200
    assert client.put(f"{URL}/{uuid4()}", json=mark).status_code == 409
    clear = {**mark, "version":2, "moment":dict(aspect="payoff", payoff_for=None)}
    assert "payoff_for" not in client.put(target, json=clear).json()["moment"]


def test_journey_compatibility_and_time_validation(author):
    client, _, data, _ = author
    key = str(uuid4())
    url = f"{URL}/{key}"
    start = dict(day=1, clock="23:50")
    end = dict(day=2, clock="00:05")
    journey = dict(at=start, until=end, place="港口", from_note=str(uuid4()), minutes=40, reported=True)
    for invalid in [dict(until=start, at=end), dict(at=dict(day=1, clock="24:00")),
                    dict(minutes=30), dict(from_note=key), dict(minutes=-1)]:
        assert client.put(url, json={**data, "moment": dict(journey=invalid)}).status_code == 422
    assert client.put(url, json={**data, "moment": dict(journey=journey)}).status_code == 200
    old = dict(version=1, text="船票", kind="clue", moment=dict(subject="阿青"))
    assert client.put(url, json=old).json()["moment"]["journey"] == journey
    assert client.get(URL).json()["items"][0]["moment"]["journey"] == journey
    cleared = client.put(url, json={**old, "version": 2, "moment": dict(journey=None)})
    assert "journey" not in cleared.json()["moment"]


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


def test_relink_exact_source_only_after_author_choice(author):
    from core.text_revision import commit_text, read_text_snapshot

    client, owner, note, chapter = author
    uri = f"/api/manuscript/demo/excerpts/{uuid4()}"
    anchor = note["anchor"]
    current = client.put(uri, json=dict(
        version=0, anchor=anchor, speaker="灯", text="手改台词\n\n保留", fork=False,
        shots=[dict(line=0, caption="手改台词", bg="harbor")],
        branches=[dict(label="走", outcome="日出"), dict(label="留", outcome="月落")])).json()
    saved = client.put(uri, json=dict(version=current["version"], action="lines", anchor=anchor,
                                      pairs=[dict(source=0, target=2)])).json()
    text = anchor["matched"]
    body = "\n".join(f"🌧第{i}处{text}。" for i in range(7))
    commit_text(str(chapter), body, expected=read_text_snapshot(str(chapter)).revision)
    url = uri + "/matches?version=2"
    page = client.get(url).json()
    assert page["more"] and len(page["items"]) == 5
    last = page["items"][-1]
    next_page = url + f"&start={last['offset']+1}&revision={last['revision']}"
    more = client.get(next_page).json()
    assert not more["more"] and [row["line"] for row in more["items"]] == [6, 7]
    assert client.get(url + "&line=0").status_code == 404
    assert client.get(url + "&line=2").json() == page
    hit = more["items"][1]
    request = dict(action="relink", version=2, line=None, anchor={
        key: hit[key] for key in ("unit_id", "revision", "path", "matched", "offset")})
    for invalid in ({"matched": "🌧", "offset": 0}, {"unit_id": "0" * 64}):
        assert client.put(uri, json={**request, "anchor": {**request["anchor"], **invalid}}).status_code == 422
    updated = client.put(uri, json=request).json()
    assert updated == {**saved, "version": 3, "hit": hit}
    assert client.put(uri, json=request).status_code == 409
    linked = client.put(uri, json={**request, "version": 3, "line": 2}).json()
    assert linked == {**updated, "version": 4, "line_sources": {"2": hit}}
    commit_text(str(chapter), "序幕" + body, expected=read_text_snapshot(str(chapter)).revision)
    assert client.get(next_page.replace("version=2", "version=4")).status_code == 409
    assert client.put(uri, json={**request, "version": 4}).status_code == 409
    owner["user_id"] = "8"
    assert client.get(uri + "/matches?version=4").status_code == 404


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


def test_trial_rehearses_without_writing_and_edits_only_the_addressed_line(author):
    client, _, _, chapter = author
    original = chapter.read_bytes()
    url = "/api/manuscript/game-trial"
    source = ('# 车站\r\n[甲]\r\n等我。\r\n<choice>\r\n  <opt text="走">\r\n    [乙]\r\n    等我。\r\n'
              '    @next 渡口\r\n  </opt>\r\n</choice>\r\n# 渡口\r\n@meta trigger_event:到站\r\n[甲]\r\n上船。\r\n@act light:main')
    first = client.post(url, json={"source": source})
    assert first.json()["status"] == "choice" and first.headers["cache-control"] == "private, no-store"
    path = {"source": source, "choices": [0]}
    paused = client.post(url, json=path).json()
    assert paused["status"] == "event" and paused["key"] == "到站" and len(paused["visits"]) == 2
    edit = {"at": paused["visits"][-1]["at"], "original": "等我。", "text": "慢走。"}
    result = client.post(url, json=dict(path, events=["到站"], edit=edit)).json()
    assert result["edited_source"] == source.replace("    等我。", "    慢走。")
    assert result["status"] == "end"
    assert result["package"]["lines"][result["visits"][-1]["at"]]["actions"] == [{"name": "light", "args": ["main"]}]
    for invalid in (dict(path, events=["未到"]), dict(path, choices=[-1]), dict(path, user_id="8"),
                    dict(path, edit=dict(edit, original="过期")), dict(path, edit=dict(edit, text="@act light:other"))):
        assert client.post(url, json=invalid).status_code == 422
    assert chapter.read_bytes() == original


def test_trial_renames_only_visited_choice_and_preserves_other_scenes(author):
    client, *_ = author
    url = "/api/manuscript/game-trial"
    fork = ('[甲]\n再等等？\n<choice>\n  <opt text="留下">\n    [乙]\n    好。\n  </opt>\n'
            '  <opt text="离开">\n    [乙]\n    走吧。\n  </opt>\n</choice>\n')
    source = '# 站台\n' + fork + '[甲]\n车来了。\n@next 车厢\n# 车厢\n' + fork
    at = client.post(url, json={"source": source}).json()["visits"][0]["at"]
    edit = {"at": at, "option": 0, "original": "留下", "text": "再等一班",
            "routes": [{"choices": ["留下", "留下"]}, {"choices": ["离开", "留下"]}]}
    data = {"source": source, "choices": ["留下", "离开"], "edit": edit}
    result = client.post(url, json=data).json()
    assert result["renamed"] == [[0], [0], []]
    assert result["edited_source"] == source.replace("留下", "再等一班", 1)
    replay = client.post(url, json={"source": result["edited_source"], "choices": ["再等一班", "离开"]}).json()
    assert replay["visits"] == result["visits"] and replay["status"] == "end"
    for text in ("离开", '破坏">', "一\n二"):
        assert client.post(url, json=dict(data, edit=dict(edit, text=text))).status_code == 422


def test_trial_checks_work_even_for_new_drafts_and_copies(author):
    client, owner, _, chapter = author
    url = "/api/manuscript/demo/ideas"
    scope = client.get(url + "/scope").json()["scope"]
    headers = {"X-SparkArc-Work": scope}
    data = dict(seed="信", novel="落雪", speaker="", fork=False, dialogue=None, version=0,
                branches=[dict(label="", outcome="")] * 2)
    assert client.put(f"{url}/{uuid4()}", json=data, headers=headers).status_code == 200
    assert len(client.get(url, headers=headers).json()["items"]) == 1
    owner["user_id"] = "8"
    for target in ("另一账号", "同名新作"):
        if target == "同名新作":
            owner["user_id"] = "7"
            root = chapter.parent.parent
            root.rename(root.with_name("旧作"))
            ensure_project_directory("7", "demo")
        assert client.get(url, headers=headers).status_code == 412
        assert client.put(f"{url}/{uuid4()}", json=data, headers=headers).status_code == 412
        assert client.get(url).json()["items"] == []


def test_idea_is_private_versioned_and_keeps_manual_dialogue_and_game_events(author):
    client, owner, _, chapter = author
    original = chapter.read_bytes()
    url = "/api/manuscript/demo/ideas"
    key = str(uuid4())
    uri = f"{url}/{key}"
    data = dict(seed="迟到的信", novel="门响了。", speaker="", fork=True, dialogue=None, version=0, intent="开门会暴露行踪",
                branches=[dict(label="开门", outcome="十年后的我", lightMain=True,
                               consequence=dict(cost="钥匙", owned=True, reward="回信", event="门开了", text="她没有认出我。")),
                          dict(label="等", outcome="又一封信", lightMain=False)])
    saved = client.put(uri, json=data).json()
    assert saved == dict(data, id=key, version=1)
    assert client.put(uri, json=dict(data, version=1)).json() == saved
    edited = dict(data, version=1, dialogue="", fork=False, scene="雨夜")
    assert client.put(uri, json=edited).json() == dict(edited, version=2, id=key)
    legacy = {k: v for k, v in edited.items() if k not in {"intent", "scene"}}
    assert client.put(uri, json=dict(legacy, version=2)).json() == dict(edited, version=2, id=key)
    assert client.put(uri, json=dict(data, version=1, novel="另一份")).status_code == 409
    assert client.get(url).json()["items"] == [dict(edited, version=2, id=key)]
    assert client.put(uri, json=dict(data, version=2, branches=[])).status_code == 422
    assert chapter.read_bytes() == original
    owner["user_id"] = "8"
    assert client.get(url).json()["items"] == []
    assert client.put(uri, json=edited).status_code == 409

def test_sprite_intake_checks_owner_name_and_concurrent_fills(author):
    from concurrent.futures import ThreadPoolExecutor
    from io import BytesIO

    from PIL import Image

    from core.character_store import upsert_character
    from core.project_settings import initialize_project_workspace_mode
    from story.routes_presentation import presentation_router

    client, owner, _, _ = author
    client.app.include_router(presentation_router)
    initialize_project_workspace_mode("7", "demo", "script")
    upsert_character("7", "demo", 0, name="小雪", content="戴围巾")
    url = "/api/presentation/demo/sprites/fill"

    def submit(name="小雪", *, transparent=True, cid="0"):
        buf = BytesIO()
        image = Image.new("RGBA", (16, 24), (81, 88, 130, 255))
        if transparent:
            image.putpixel((0, 0), (0, 0, 0, 0))
        image.save(buf, "PNG")
        return client.post(url, data={"expectedMissingName": name, "characterId": cid},
                           files={"file": ("sprite-0-01.png", buf.getvalue(), "image/png")})

    from core.utils import get_project_path
    from story.presentation_manifest import save_manifest_to_root
    save_manifest_to_root(get_project_path("7", "demo"), {"assets": {
        "legacy": {"type": "character_sprite", "characterId": "小雪"},
    }})
    assert submit().status_code == 409
    upsert_character("7", "demo", 1, name="小雪", content="戴帽子")
    assert submit("旧名").status_code == 409
    assert submit(transparent=False).status_code == 400
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: submit(), range(2)))
    assert sorted(r.status_code for r in results) == [200, 409]
    payload = client.get("/api/presentation/demo").json()
    assert payload["manifest"]["assets"].pop("legacy")["characterId"] == "小雪"
    sprite, = payload["manifest"]["assets"].values()
    assert sprite["expression"] == "default" and sprite["characterId"] == "0"
    assert payload["settings"]["readiness"]["missingCharacterSprites"] == [{"id": "1", "name": "小雪"}]
    assert submit(cid="1").status_code == 200
    assert not client.get("/api/presentation/demo").json()["settings"]["readiness"]["missingCharacterSprites"]
    # 两个账号都有名为 demo 的项目，只有第一个项目有该角色。
    saved = next(r.json()["asset"] for r in results if r.status_code == 200)
    owner["user_id"] = "8"
    initialize_project_workspace_mode("8", "demo", "script")
    assert client.get(saved["url"]).status_code == 404
    assert submit().status_code == 409
    assert not client.get("/api/presentation/demo").json()["manifest"]["assets"]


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
    for invalid in ({"focus_x": "0.7"}, {"focus_x": "-0.1", "focus_y": "1"}):
        assert client.post(url, files=files, data={"library": "true", **invalid}).status_code == 400
    response = client.post(url, files=files, data={"library": "true", "focus_x": "0.84", "focus_y": "0.5"})
    assert response.status_code == 200, response.text
    asset = response.json()["asset"]
    manifest = client.get(base).json()["manifest"]
    assert manifest["assets"][asset["id"]]["library"]
    assert manifest["assets"][asset["id"]]["focus"] == {"x": 0.84, "y": 0.5}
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

def test_term_recheck_finds_original_chapter_without_inheriting_its_decision(author):
    from core.text_revision import commit_text, read_text_snapshot

    client, _, _, source = author
    base = "/api/manuscript/demo"
    headers = {"X-SparkArc-Work": client.get(base + "/scope").json()["scope"]}
    url = f"{base}/terms/{uuid4()}"
    sentence = "灯塔亮了。"
    source.write_text(sentence, encoding="utf8")
    hit = search_manuscripts("7", "demo", scope="novel", query="灯塔", cursor="0:0", limit=20).items[0]
    mark = hit.model_dump(include={"unit_id", "path", "revision", "matched", "offset"})
    plan = dict(word="灯塔", replacement="港口", marks=[dict(mark, role="plain", keep=True)])
    assert client.put(url, json=plan, headers=headers).status_code == 200
    target = source.with_name("晨.md")
    target.write_text(sentence, encoding="utf8")

    def check():
        rows = client.get(url + "/recheck", headers=headers).json()["items"]
        return [row for row in rows if row["path"] != hit.path]

    assert check()[0]["comparison"] == "repeated"
    commit_text(str(source), "天黑了。", expected=read_text_snapshot(str(source)).revision)
    moved, = check()
    assert moved["comparison"] == "relocated" and moved["previous_chapter"] == hit.path
    assert "keep" not in moved and "signatures" not in moved
    target.write_text(sentence + "灯塔熄了。" * 19 + sentence, encoding="utf8")
    first = client.get(url + "/recheck", headers=headers).json()
    assert first["next_cursor"]
    last = client.get(url + "/recheck", headers=headers, params={"cursor": first["next_cursor"]}).json()
    assert first["items"][0]["sentence_key"] == moved["sentence_key"] == last["items"][0]["sentence_key"]
    assert first["items"][1]["sentence_key"] != moved["sentence_key"]
    target.write_text(sentence * 2, encoding="utf8")
    assert [row["comparison"] for row in check()] == ["repeated", "repeated"]
    target.write_text(sentence, encoding="utf8")
    source.rename(source.with_suffix(".bak"))
    source.write_text("原路返回。", encoding="utf8")
    assert "previous_chapter" not in check()[0]


def test_term_recheck_tracks_unmarked_sentences_without_reapplying_decisions(author):
    from core.text_revision import commit_text, read_text_snapshot

    client, owner, _, path = author
    base = "/api/manuscript/demo"
    headers = {"X-SparkArc-Work": client.get(base + "/scope").json()["scope"]}
    url = f"{base}/terms/{uuid4()}"
    path.write_text("灯塔亮了。\n灯塔熄了。", encoding="utf8")
    hit = search_manuscripts("7", "demo", scope="novel", query="灯塔", cursor="0:0", limit=20).items[0]
    mark = hit.model_dump(include={"unit_id", "path", "revision", "matched", "offset"})
    plan = dict(word="灯塔", replacement="港口", marks=[dict(mark, role="plain", keep=True)])
    saved = client.put(url, json=plan, headers=headers)
    assert saved.status_code == 200 and "history" not in saved.json()

    def scan(text):
        commit_text(str(path), text, expected=read_text_snapshot(str(path)).revision if path.exists() else "")
        response = client.get(url + "/recheck", headers=headers)
        assert response.status_code == 200 and path.read_text(encoding="utf8") == text
        return [row.get("comparison") for row in response.json()["items"]]

    assert scan("灯塔亮了。\n🌧灯塔起火。\n灯塔熄了。") == ["same", "added", "shifted"]
    assert client.put(url, json=plan, headers=headers).json() == saved.json()
    assert scan("灯塔亮了。\n灯塔亮了。\n灯塔熄了。") == ["repeated", "repeated", "shifted"]
    assert scan("灯塔换了颜色。\n灯塔熄了。") == [None, "shifted"]
    path.rename(path.with_suffix(".bak"))
    assert scan("灯塔亮了。\n灯塔熄了。\n灯塔起火。") == [None, None, None]
    owner["user_id"] = "8"
    assert client.get(url + "/recheck", headers=headers).status_code == 412


def test_term_sheet_resume_preserves_namesakes_and_does_not_repeat_committed_chapter(author):
    from story.changes import ChangeBook
    from story.change_contract import Decision

    client, owner, data, path = author
    base = "/api/manuscript/demo"
    headers = {"X-SparkArc-Work": client.get(base + "/scope").json()["scope"]}
    url = f"{base}/terms/{uuid4()}"
    before = path.read_bytes()
    anchor = data["anchor"]
    marks = [dict(anchor, role="other", keep=True, offset=anchor["offset"] - 3),
             dict(anchor, role="speech", keep=False)]
    plan = dict(word="灯塔", replacement="港口", marks=marks)
    assert client.put(url, json=dict(plan, marks=[dict(marks[0], keep=False)]), headers=headers).status_code == 422
    for _ in range(2):
        assert client.put(url, json=plan, headers=headers).status_code == 200
    assert client.put(url, json=dict(plan, replacement="海港"), headers=headers).status_code == 409
    owner["user_id"] = "8"
    assert client.get(url, headers=headers).status_code == 412
    owner["user_id"] = "7"
    review = url + "/review/0"
    pending = client.post(review, headers=headers).json()
    assert pending["status"] == "pending" and before == path.read_bytes()
    book = ChangeBook("7", "demo")
    item, = book.inbox()["items"]
    book.decide(Decision(request_id=item["request_id"], digest=item["digest"], action="apply", selected=[0]))
    assert path.read_text(encoding="utf8").endswith("🌧灯塔和港口")
    receipt, = client.get(url, headers=headers).json()["receipts"]
    assert receipt["status"] == "committed" and receipt["selected"] == [0]
    assert client.post(review, headers=headers).json() == receipt
    assert book.inbox()["total"] == 1

def test_protected_inherited_frame_survives_local_rewrite_and_requires_saved_release(author):
    client, _, note, _ = author
    url = f"/api/manuscript/demo/excerpts/{uuid4()}"
    cue = dict(line=0, caption="海面", bg="night")
    script = dict(version=0, anchor=note["anchor"], speaker="", text="海面\r\n抵达", fork=False,
                  branches=[dict(label="", outcome="")]*2, locked_frames=[1], locked_lines=[0], shots=[cue])
    assert client.put(url, json=script).status_code == 200
    update = dict(script, anchor=None, version=1, shots=[dict(cue, bg="day")])
    assert client.put(url, json=dict(update, locked_frames=[])).status_code == 422
    rewrite = dict(action="rewrite", version=1, target=1, text="登船")
    assert client.put(url, json=dict(rewrite,target=0)).status_code == 422
    result = client.put(url, json=rewrite).json()
    assert result["text"] == "海面\r\n登船" and result["locked_frames"] == [1]
    assert result["shots"][0]["bg"] == "night"
    release = dict(script, anchor=None, version=2, text=result["text"], locked_frames=[])
    assert client.put(url, json=release).status_code == 200
    assert client.put(url, json=dict(release, version=3, shots=update["shots"])).status_code == 200

def test_locate_note_marks_requires_owner_version_and_intact_context(author):
    client, owner, data, path = author
    key = str(uuid4())
    note = client.put(f"{URL}/{key}", json={**data, "moment": {"subject": "守塔人", "aspect": "alias"}})
    assert note.status_code == 200
    request = {"notes": [{"id": key, "version": 1}]}
    endpoint = URL + "/locate"
    found, = client.post(endpoint, json=request).json()
    assert found["status"] == "verified" and found["current"]["offset"] == data["anchor"]["offset"]
    owner["user_id"] = "8"
    assert client.post(endpoint, json=request).status_code == 409
    owner["user_id"] = "7"
    old = path.read_text(encoding="utf8")
    from core.text_revision import commit_text, read_text_snapshot
    # 工作台提交会保留稿件身份。直接写文件属于未登记的外部修改。
    moved_version = commit_text(str(path), "前言。\n" + old, expected=read_text_snapshot(str(path)).revision)
    moved, = client.post(endpoint, json=request).json()
    assert moved["status"] == "intact" and moved["current"]["offset"] > found["current"]["offset"]
    commit_text(str(path), old.replace("和灯塔", "和另一个人"), expected=moved_version.revision)
    assert client.post(endpoint, json=request).json() == [{"id": key, "status": "review", "current": None}]
    request["notes"][0]["version"] = 2
    assert client.post(endpoint, json=request).status_code == 409

def test_recording_keys_survive_rewrite_and_only_unambiguous_lines_move(author):
    client, owner, note, chapter = author
    uri = f"/api/manuscript/demo/excerpts/{uuid4()}"
    script = dict(version=0, anchor=note["anchor"], speaker="青", text="下雨了。\n\n别走。", fork=False,
                  branches=[dict(label="走", outcome="日出"), dict(label="留", outcome="月落")])
    assert client.put(uri, json=script).status_code == 200

    def record(version, edits, **options):
        return client.put(uri, json=dict(version=version, action="recording", language="en-US", edits=edits, **options))

    first, second = record(1, []).json()["cues"]
    assert [first["line"], second["line"]] == [0, 2]
    edits = [dict(key=first["key"], translation="Rain.", duration_ms=1700),
             dict(key=second["key"], translation="Stay.", actor="A")]
    saved = record(2, edits).json()
    assert record(2, edits).status_code == 409
    preview = uri + "/recording-preview"
    data = dict(version=3, speaker="青", text="别走。\n别走。\n下雨了。", fork=False, branches=script["branches"])
    assert client.post(preview, json=data).json() == {first["key"]: 2, second["key"]: None}
    assert client.get("/api/manuscript/demo/excerpts").json()["items"] == [saved]
    assert client.post(preview, json=dict(data, version=2)).status_code == 409
    owner["user_id"] = "8"
    assert client.post(preview, json=data).status_code == 404
    owner["user_id"] = "7"
    rewritten = client.put(uri, json=dict(version=3, action="rewrite", target=0, text="下雪了。")).json()
    assert rewritten["cues"] == saved["cues"]
    assert rewritten["cues"][0]["takes"]["en-us"]["source"] == "下雨了。"
    assert rewritten["text"].startswith("下雪了。")
    changed = client.put(uri, json=dict(script, version=4, anchor=None, text="别走。\n别走。\n下雪了。")).json()
    assert [c["line"] for c in changed["cues"]] == [2, None]
    assert record(5, [], rebind=second["key"], target=2).status_code == 422
    rebound = record(5, [], rebind=second["key"], target=0).json()
    assert rebound["cues"][1]["takes"]["en-us"]["actor"] == "A"
    assert rebound["cues"][1]["line"] == 0
    assert client.get("/api/manuscript/demo/excerpts").json()["items"] == [rebound]
    owner["user_id"] = "8"
    assert record(6, edits).status_code == 409


def test_term_address_forms_follow_author_tags_and_resume(author):
    from story.changes import ChangeBook

    client, _, data, path = author
    base = "/api/manuscript/demo"
    headers = {"X-SparkArc-Work": client.get(base + "/scope").json()["scope"]}
    url = f"{base}/terms/{uuid4()}"
    anchor = data["anchor"]
    marks = [dict(anchor, role="speech", keep=False, offset=anchor["offset"] - 3),
             dict(anchor, role="narration", keep=False)]
    plan = dict(word="灯塔", replacement="北塔", marks=marks, variants={"speech": "老灯"})
    assert client.put(url, json=dict(plan, variants={"other":"别名"}), headers=headers).status_code == 422
    assert client.put(url, json=plan, headers=headers).status_code == 200
    assert client.get(url, headers=headers).json()["sheet"]["variants"] == plan["variants"]
    assert client.post(url + "/review/0", headers=headers).json()["status"] == "pending"
    proposal, = ChangeBook("7", "demo").inbox()["items"]
    assert [e["replacement"] for e in proposal["proposal"]["edits"]] == ["老灯", "北塔"]
    assert path.read_text(encoding="utf8").endswith("🌧灯塔和灯塔")


def test_stage_reference_is_author_scoped_and_independent_of_undo(author):
    client, owner, note, chapter = author
    before = chapter.read_bytes()
    uri = f"/api/manuscript/demo/excerpts/{uuid4()}"
    branches = [dict(label="走", outcome="天亮。"), dict(label="留", outcome="雨停。")]
    script = dict(text="开门。", speaker="青", intent="仅作者可见", fork=True, branches=branches,
                  shots=[dict(line=0, bg="shore", caption="开门。")])
    assert client.put(uri, json=dict(script, version=0, anchor=note["anchor"])).status_code == 200
    record = dict(action="recording", language="en")
    cue = client.put(uri, json=dict(record, version=1, edits=[])).json()["cues"][0]
    edit = dict(key=cue["key"], translation="Open.", duration_ms=2300)
    assert client.put(uri, json=dict(record, version=2, edits=[edit])).status_code == 200
    pin = dict(action="reference", operation="pin", version=3)
    assert client.put(uri, json=dict(pin, text="外部注入")).status_code == 422
    old = client.put(uri, json=pin).json()["reference"]
    assert old["version"] == 3 and old["cues"][0]["takes"]["en"]["translation"] == "Open."
    assert old["shots"][0]["bg"] == "shore" and not set(old).intersection({"reference", "intent", "hit"})
    assert client.put(uri, json=pin).status_code == 409
    revised = client.put(uri, json=dict(version=4, action="rewrite", target=0, text="关门。")).json()
    assert revised["previous"]["text"] == "开门。" and revised["reference"] == old
    change = dict(script, version=5, branches=branches[::-1], text="关门。", shots=[])
    assert client.put(uri, json=change).json()["reference"] == old
    collection = "/api/manuscript/demo/excerpts"
    owner["user_id"] = "8"
    assert client.get(collection).json()["items"] == []
    assert client.put(uri, json=dict(pin, version=6)).status_code == 409
    owner["user_id"] = "7"
    assert client.get(collection).json()["items"][0]["reference"] == old
    replaced = client.put(uri, json=dict(pin, version=6)).json()["reference"]
    assert replaced["text"] == "关门。" and "reference" not in replaced
    cleared = client.put(uri, json=dict(pin, version=7, operation="clear")).json()
    assert not cleared.get("reference") and cleared["previous"]["text"] == "开门。"
    assert chapter.read_bytes() == before


def test_branch_recording_isolated_from_opening_and_other_choices(author):
    client, owner, note, chapter = author
    uri = f"/api/manuscript/demo/excerpts/{uuid4()}"
    branches = [
        dict(label="走", outcome="再见。", consequence=dict(text="再见。", event="车到站", cost="", reward="")),
        dict(label="留", outcome="再见。"),
    ]
    script = dict(version=0, anchor=note["anchor"], speaker="青", text="再见。", fork=True, branches=branches)
    assert client.put(uri, json=script).status_code == 200

    def record(version, track, edits):
        return client.put(uri, json=dict(version=version, action="recording", language="en", track=track, edits=edits))

    keys = {}
    for version, part in enumerate(["main", "choice:走", "after:走", "choice:留"], 1):
        response = record(version, part, [])
        assert response.status_code == 200
        cue = response.json()["cues"][-1]
        assert cue.get("track", "main") == part
        keys[part] = cue["key"]
    assert len(set(keys.values())) == 4
    edit = dict(key=keys["choice:走"], translation="Goodbye.")
    assert record(5, "choice:留", [edit]).status_code == 422
    assert record(5, "choice:走", [edit]).status_code == 200
    assert record(5, "after:走", []).status_code == 409
    swapped = client.put(uri, json=dict(script, version=6, anchor=None, branches=branches[::-1])).json()
    cue = next(cue for cue in swapped["cues"] if cue["key"] == edit["key"])
    assert cue["track"] == "choice:走" and cue["takes"]["en"]["speaker"] == ""
    branches[0]["label"] = "坐车"
    renamed = client.put(uri, json=dict(script, version=7, anchor=None)).json()
    cue = next(cue for cue in renamed["cues"] if cue["key"] == edit["key"])
    assert cue["line"] is None and cue["takes"]["en"]["translation"] == "Goodbye."
    assert record(8, "choice:走", [edit]).status_code == 422
    assert client.get("/api/manuscript/demo/excerpts").json()["items"] == [renamed]


def test_recording_guide_only_uses_matching_saved_evidence_and_owner(author):
    client, owner, note, _ = author
    base = "/api/manuscript/demo/excerpts"
    uri = f"{base}/{uuid4()}"
    script = dict(version=0, anchor=note["anchor"], speaker="青", text="重楼。\n重楼前。\n回家。", fork=False,
                  branches=[dict(label="走", outcome="日出"), dict(label="留", outcome="月落")])
    assert client.put(uri, json=script).status_code == 200
    payload = dict(action="recording", language="zh-CN")
    cues = client.put(uri, json=dict(payload, version=1, edits=[])).json()["cues"]
    edits = [dict(key=cue["key"], actor="小雪", pronunciation=reading, translation="未公开的译文")
             for cue, reading in zip(cues, ["chóng lóu", "重读楼字", "轻声"], strict=True)]
    assert client.put(uri, json=dict(payload, version=2, edits=edits)).status_code == 200

    def guide(**kwargs):
        query = dict(language="zh-cn", term="重楼", speaker="青")
        response = client.post(base + "/recording-guide", json={**query, **kwargs})
        assert response.status_code == 200 and "no-store" in response.headers["cache-control"]
        assert "未公开的译文" not in response.text
        return response.json()

    data = guide()
    assert data["matched"] == 2 and data["references"][0]["count"] == 2
    assert {row["value"] for row in data["references"]} == {"小雪", "chóng lóu", "重读楼字"}
    assert not guide(language="ja-JP")["references"] and not guide(speaker="其他人")["references"]
    assert client.put(uri, json=dict(action="rewrite", version=3, target=0, text="城门。")).status_code == 200
    assert guide()["skipped"] == 1 and "chóng lóu" not in {row["value"] for row in guide()["references"]}
    owner["user_id"] = "8"
    assert guide()["matched"] == 0


def _saved_terms(author):
    client, _, data, _ = author
    base = "/api/manuscript/demo"
    headers = {"X-SparkArc-Work": client.get(base + "/scope").json()["scope"]}
    url = base + "/terms"
    anchor = data["anchor"]

    def save(word, replacement, delta, keep=False, revision=None, variants=None):
        key = str(uuid4())
        mark = dict(anchor, matched=word, offset=anchor["offset"] + delta, keep=keep, role="speech",
                    revision=revision or anchor["revision"])
        plan = dict(word=word, replacement=replacement, marks=[mark], variants=variants or {})
        assert client.put(url + "/" + key, headers=headers, json=plan).status_code == 200
        return key

    return url, headers, save


def test_joint_terms_reuse_receipt_after_partial_acceptance(author):
    from story.changes import ChangeBook
    from story.change_contract import Decision

    client, owner, _, path = author
    url, headers, save = _saved_terms(author)
    before = path.read_bytes()
    a, b = save("灯塔", "港口", 0, variants={"speech": "码头"}), save("🌧", "雪", -4)
    selected = {"keys": [a, b]}
    batch = url + "/batch"
    preview, = client.post(batch, headers=headers, json=selected).json()["items"]
    assert [e["replacement"] for e in preview["edits"]] == ["雪", "码头"]
    assert not preview["issue"] and not preview["receipt"]
    submit = batch + "/submit/" + preview["key"]
    assert client.post(submit + "x", headers=headers, json=selected).status_code == 404
    owner["user_id"] = "8"
    assert client.post(submit, headers=headers, json=selected).status_code == 412
    other = {"X-SparkArc-Work": client.get("/api/manuscript/demo/scope").json()["scope"]}
    assert client.post(batch, headers=other, json=selected).status_code == 404
    owner["user_id"] = "7"
    receipt = client.post(submit, headers=headers, json=selected).json()
    assert receipt["status"] == "pending" and path.read_bytes() == before
    book = ChangeBook("7", "demo")
    item, = book.inbox()["items"]
    book.decide(Decision(request_id=item["request_id"], digest=item["digest"], action="apply", selected=[1]))
    assert path.read_text(encoding="utf8").endswith("🌧灯塔和码头")
    restored, = client.post(batch, headers=headers, json={"keys": [b, a]}).json()["items"]
    assert restored["receipt"]["selected"] == [1]
    assert client.post(submit, headers=headers, json=selected).json() == restored["receipt"]
    assert book.inbox()["total"] == 1


def test_joint_terms_do_not_override_kept_or_submitted_words(author):
    client, _, _, path = author
    url, headers, save = _saved_terms(author)
    before = path.read_bytes()
    a = save("灯塔", "港口", 0)
    b = save("灯", "光", 0)
    keep = save("塔", "楼", 1, keep=True)
    c = save("灯塔", "北塔", -3)
    old = save("灯塔", "北塔", -3, revision="0" * 64)
    batch = url + "/batch"

    def compare(second):
        return client.post(batch, headers=headers, json={"keys": [a, second]}).json()["items"][0]

    assert compare(b)["issue"] == "overlap"
    assert compare(keep)["issue"] == "protected"
    assert compare(old)["issue"] == "versions"
    assert client.post(batch, headers=headers, json={"keys": [a, a]}).status_code == 422
    preview = compare(c)
    assert not preview["issue"]
    assert client.post(url + "/" + a + "/review/0", headers=headers).status_code == 200
    assert client.post(batch + "/submit/" + preview["key"], headers=headers, json={"keys": [a, c]}).status_code == 409
    assert compare(c)["issue"] == "separate"
    assert path.read_bytes() == before


def test_translation_approval_preserves_recording(author):
    client, owner, note, _ = author
    key = str(uuid4())
    uri = f"/api/manuscript/demo/excerpts/{key}"
    script = dict(version=0, anchor=note["anchor"], speaker="青", text="下雨了。", fork=False,
                  branches=[dict(label="走", outcome="日出"), dict(label="留", outcome="月落")])
    assert client.put(uri, json=script).status_code == 200
    request = dict(version=1, action="recording", language="en-US", edits=[])
    cue = client.put(uri, json=request).json()["cues"][0]["key"]
    edit = dict(key=cue, translation="Rain", actor="A", pronunciation="私", duration_ms=1700)
    assert client.put(uri, json=dict(request, version=2, edits=[edit])).status_code == 200
    saved = client.put(uri, json=dict(version=3, action="rewrite", target=0, text="下雪了。")).json()
    row = dict(key=cue, language="en-us", track="main", source="下雪了。", speaker="青", translation="Snow")
    approval = dict(action="translations", excerpt=key, version=4, edits=[row])
    owner["user_id"] = "8"
    assert client.put(uri, json=approval).status_code == 409
    assert client.get("/api/manuscript/demo/excerpts").json()["items"] == []
    owner["user_id"] = "7"
    for bad in (dict(approval, excerpt=str(uuid4())), dict(approval, edits=[row, row]),
                dict(approval, edits=[dict(row, actor="B")]), dict(approval, edits=[dict(row, track="choice:走")]),
                dict(approval, edits=[row, dict(row, language="ja")])):
        assert client.put(uri, json=bad).status_code == 422
    assert client.get("/api/manuscript/demo/excerpts").json()["items"] == [saved]
    result = client.put(uri, json=approval).json()
    assert result["version"] == 5
    take = saved["cues"][0]["takes"]["en-us"]
    assert result["cues"][0]["takes"]["en-us"] == dict(take, translation="Snow", source="下雪了。")
    assert client.put(uri, json=approval).status_code == 409
    assert client.put(uri, json=dict(approval, version=5)).status_code == 422
