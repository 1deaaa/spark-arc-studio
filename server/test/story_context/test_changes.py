"""隔离作者状态与改稿回执，覆盖文件和回执之间的中断。"""
from pathlib import Path

import pytest

from core.utils import ensure_project_directory
from story import changes
from story.change_contract import BatchDecision, Decision, Relocation, ReplayEdit, SpeakerEdits


@pytest.fixture
def draft(monkeypatch, tmp_path):
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))
    root = Path(ensure_project_directory("1", "故事"))
    folder = root / "stories"
    folder.mkdir()
    path = folder / "开头.__spark__chap=001.scene=001.order=001001.arc"
    path.write_text("# 开头\n[灯塔]\n天快亮了\n@act light:main", encoding="utf-8")
    book = changes.ChangeBook("1", "故事")
    book.authorize(True)
    base = book.external("inspect", path=path.name)["revision"]
    proposal = dict(path=path.name, base=base, edits=[dict(search="天快亮了", replacement="破晓了")])
    return book, proposal, path


@pytest.mark.parametrize("search,replacement", [
    ("main", "side"), ("天快亮了", "@next end"), ("亮", "<choice>"), ("天", "晚\n"),
    ("开头", "序章"), ("灯塔", "别人"), ("不存在", "临时"), ("天", "天"),
])
def test_preserve_arc_controls(draft, search, replacement):
    book, proposal, _ = draft
    proposal["edits"] = [dict(search=search, replacement=replacement)]
    with pytest.raises(ValueError):
        book.external("propose", input=proposal, request_id="one", dry_run=False)
    assert book.inbox()["total"] == 0


def test_image_review_checks_assets_and_only_commits_selected_sources(draft):
    from story.presentation_manifest import upload_presentation_asset, get_project_asset_path

    book, proposal, path = draft

    def add(title, kind="background"):
        return upload_presentation_asset(user_id="1", project_name="故事", asset_type=kind,
                                         data=title.encode(), content_type="image/png", title=title)

    old, new = add("晨"), add("夜")
    source, target = [f"@show bg:{asset['id']}" for asset in (old, new)]
    original = f"# 开头\n[旁白]\n晨\n{source}\n[旁白]\n船\n[旁白]\n灯\n{source}\n@act light:main"
    path.write_text(original, encoding="utf8")
    proposal.update(base=book.external("inspect", path=path.name)["revision"],
                    edits=[dict(search=source, replacement=target, offset=n)
                           for n in (original.index(source), original.rindex(source))])
    for invalid in ["@show bg:red", "@show bg:https://x", "@show sprite:hide", target + "<next>",
                    "@show bg:" + add("插画", "scene_illustration")["id"]]:
        edit = dict(proposal["edits"][0], replacement=invalid)
        with pytest.raises(ValueError):
            book.external("propose", input=dict(proposal, edits=[edit]), request_id="bad", dry_run=False)

    item = book.external("propose", input=proposal, request_id="swap", dry_run=False)
    assert item["impact"]["image_swap"]["affected_lines"] == [4, 6, 9]
    assert item["impact"]["image_swap"]["before"]["id"] == old["id"]
    assert book.compare("swap", item["digest"], [0])["impact"]["image_swap"]["affected_lines"] == [4, 6]
    assert path.read_text(encoding="utf8") == original
    decision = Decision(request_id="swap", digest=item["digest"], action="apply", selected=[1])
    image = Path(get_project_asset_path("1", "故事", new["path"]))
    image.write_bytes(b"changed")
    with pytest.raises(changes.ChangeConflict):
        book.decide(decision)
    image.write_bytes("夜".encode())
    saved = book.decide(decision)
    assert saved["impact"]["image_swap"]["affected_lines"] == [9]
    assert path.read_text(encoding="utf8") == original[:original.rindex(source)] + target + "\n@act light:main"
    undo = book.decide(decision.model_copy(update={"action": "reverse"}))
    book.decide(Decision(request_id=undo["request_id"], digest=undo["digest"], action="apply", selected=[0]))
    assert path.read_text(encoding="utf8") == original


def test_author_image_draft_uses_visible_descendants_and_exact_source_lines(draft):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from core.auth import get_current_user
    from story.presentation_manifest import upload_presentation_asset
    from story.routes_changes import router

    book, _, path = draft
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: {"user_id": "1"}
    client = TestClient(app)
    url = "/api/changes/故事/image-"

    def add(title, kind="background"):
        return upload_presentation_asset(user_id="1", project_name="故事", asset_type=kind, title=title,
                                         data=title.encode(), content_type="image/png")["id"]

    old, new, art = add("雨"), add("晴"), add("窗", "scene_illustration")
    choices = client.get(url + "options", params={"asset": old}).json()
    assert [(row["id"], row["title"]) for row in choices] == [(new, "晴")]
    source = f"  @show bg: {old}  "
    original = f"# 开头\n[旁白]\n🌧\n{source}\n@show illustration:{art}\n[旁白]\n天亮了\n@show illustration:hide"
    path.write_text(original, encoding="utf8")
    base = book.external("inspect", path=path.name)["revision"]
    data = dict(path=path.name, base=base, before=old, after=new, lines=[4], request_id="c"*32)
    for invalid in [dict(lines=[3]), dict(lines=[4, 4]), dict(lines=[99]), dict(after=art), dict(before=new)]:
        assert client.post(url + "draft", json={**data, **invalid}).status_code == 400
    item = client.post(url + "draft", json=data).json()
    assert item["source"] == "author" and item["status"] == "pending"
    assert item["impact"]["image_swap"]["affected_lines"] == [7]
    assert client.post(url + "draft", json=data).json() == item
    assert path.read_text(encoding="utf8") == original
    book.decide(Decision(request_id=item["request_id"], digest=item["digest"], action="apply", selected=[0]))
    assert path.read_text(encoding="utf8") == original.replace(old, new)
    assert client.post(url + "draft", json=data).status_code == 409


def test_author_outline_trial_preserves_interleaved_metadata_and_indent(draft):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from agents.structure_artifacts import read_outline, save_project_outline
    from core.auth import get_current_user
    from story.passage import text_digest
    from story.routes_changes import router

    book, _, _ = draft
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: {"user_id": "1"}
    client = TestClient(app)
    url = "/api/changes/故事/outline-draft"
    prefix = "## 夜渡\n### 🌧港口\n船靠岸。\n### 🌧港口\n"
    original = prefix + "  船靠岸。  \n\n> 登场：阿青\n@key_dialogue 好。\n  阿青等了很久。"
    save_project_outline("1", "故事", original)
    data = dict(base=text_digest(original), group=1, unit=2, original="船靠岸。\n阿青等了很久。",
                content="船离岸。\n阿青等了一夜。", request_id="a"*32)
    assert client.post(url, json=dict(data, unit=1)).status_code == 409
    assert client.post(url, json=dict(data, content="船离岸。\n@next 北岸")).status_code == 400
    item = client.post(url, json=data).json()
    assert item["source"] == "author" and item["impact"]["outline_scene"].startswith("1.2")
    assert read_outline("1", "故事") == original
    assert client.post(url, json=data).json() == item
    book.decide(Decision(request_id=item["request_id"], digest=item["digest"], action="apply", selected=[1]))
    assert read_outline("1", "故事") == original.replace("很久", "一夜")
    assert client.post(url, json=dict(data, request_id="b"*32)).status_code == 409


def test_outline_review_only_changes_one_description_and_keeps_origin(draft):
    from agents.structure_artifacts import read_outline, save_project_outline, save_project_synopsis
    from agents.structure_state import load_structure_state
    from story.change_impact import find_change_targets
    from story.passage import text_digest

    book, _, _ = draft
    path = "setting:outline"
    markup = ("@title 灯塔\n## 夜航\n章内梗概\n### 港口\n> 登场：阿青 | 设置引用：船票\n"
              "🌧他等在岸边。\n天亮了。\n@key_dialogue 别回头。\n@next 返航\n### 港口\n他等在岸边。")
    save_project_outline("1", "故事", markup)
    save_project_synopsis("1", "故事", "改过的梗概")
    prior = load_structure_state("1", "故事")["artifacts"]["outline"]
    assert prior["stale"]
    page = find_change_targets("1", "故事", path, "岸边", 0)
    assert [h["outline_scene"] for h in page["hits"]] == ["1.1 · 夜航 › 港口", "1.2 · 夜航 › 港口"]
    assert page["base"] == text_digest(markup)
    edits = [dict(search="岸边", replacement="船头", offset=h["offset"]) for h in page["hits"]]
    def propose(rows):
        return book.external("propose", input=dict(path=path, base=page["base"], edits=rows),
                             request_id="night", dry_run=False)

    with pytest.raises(ValueError):
        propose(edits)
    for protected in ("灯塔", "章内梗概", "阿青", "船票", "别回头", "返航", "### 港口"):
        with pytest.raises(ValueError):
            propose([dict(search=protected, offset=markup.index(protected), replacement="换船")])
    for control in ("@next 返航", "> 登场：阿青", "### 换船", "<choice>", "[旁白]"):
        with pytest.raises(ValueError):
            propose([dict(search="天亮了。", replacement=control)])
    item = propose([edits[0], dict(search="天亮了。", replacement="海面有雾。")])
    assert item["impact"]["outline_scene"] == "1.1 · 夜航 › 港口"
    assert read_outline("1", "故事") == markup
    decision = Decision(request_id="night", digest=item["digest"], action="apply", selected=[0])
    applied = book.decide(decision)
    expected = markup.replace("岸边", "船头", 1)
    assert read_outline("1", "故事") == expected
    assert applied["revision"] == text_digest(expected)
    state = load_structure_state("1", "故事")["artifacts"]["outline"]
    assert state["stale"] and state["derived_from"] == prior["derived_from"]
    assert state["revision"] == prior["revision"] + 1
    reverse = book.decide(decision.model_copy(update={"action": "reverse"}))
    book.decide(Decision(request_id=reverse["request_id"], digest=reverse["digest"], action="apply", selected=[0]))
    assert read_outline("1", "故事") == markup


@pytest.mark.parametrize("path", ["setting:outline", "setting:worldview"])
def test_relocate_setting_after_author_edit(draft, path):
    from agents.structure_artifacts import save_project_outline
    from agents.project_content import write_worldview

    book, _, _ = draft
    write = save_project_outline if path == "setting:outline" else write_worldview
    text = "## 夜航\n### 港口\n天亮了。"
    write("1", "故事", text)
    payload = dict(path=path, base=book.external("inspect", path=path)["revision"],
                   edits=[dict(search="天亮", replacement="起风")])
    item = book.external("propose", input=payload, request_id="late", dry_run=False)
    write("1", "故事", text.replace("天亮", "潮退了。\n天亮"))
    with pytest.raises(changes.ChangeConflict):
        book.decide(Decision(request_id="late", digest=item["digest"], action="apply", selected=[0]))
    version = book.external("inspect", path=path)["revision"]
    hit, = book.relocation_targets("late", item["digest"], version, 0, 0)["hits"]
    moved = book.relocate(Relocation(request_id="late", digest=item["digest"], revision=version,
                                   targets=[{"index": 0, "offset": hit["offset"]}]))
    assert moved["status"] == "pending" and moved["relocated_from"] == "late"
    assert "天亮" in book.external("inspect", path=path)["content"]


def test_world_module_trial_anchors_duplicate_text_and_never_autosaves(draft):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from agents.project_content import write_worldview, load_worldview
    from core.auth import get_current_user
    from story.routes_changes import router

    book, _, _ = draft
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: {"user_id": "1"}
    client = TestClient(app)
    url = "/api/changes/故事/world-draft"
    module = "- 夜间：封港\n- 白天：开放"
    start = "# 🌧潮汐\n## 北岸\n" + module + "\n## 南岸\n"
    raw = start + module
    base = write_worldview("1", "故事", raw).revision
    data = dict(original=module, content="- 夜间：开放\n- 白天：封港", offset=len(start),
                request_id="a"*32, base=base)
    assert client.post(url, json=dict(data, offset=len(start)-1)).status_code == 409
    assert client.post(url, json=dict(data, content="另起一行")).status_code == 400
    first = client.post(url, json=data).json()
    assert first["source"] == "author" and first["status"] == "pending"
    assert client.post(url, json=data).json() == first
    assert load_worldview("1", "故事") == raw
    book.decide(Decision(request_id=first["request_id"], digest=first["digest"], action="apply", selected=[0]))
    assert load_worldview("1", "故事") == start + module.replace("封港", "开放")
    assert client.post(url, json=dict(data, request_id="b"*32)).status_code == 409


def test_world_review_versions_partial_undo_and_late_autosave(draft):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from core.auth import get_current_user
    from agents.routes.lorebook import lorebook_router

    book, _, _ = draft
    app = FastAPI()
    app.include_router(lorebook_router)
    app.dependency_overrides[get_current_user] = lambda: {"user_id": "1"}
    client = TestClient(app)
    api = "/api/lorebooks"
    raw = "# 浮城\n## 潮汐\n- 夜间：封港\n- 白天：开放"
    post = dict(projectName="故事", fileName="世界观.txt", content=raw, revision="")
    saved = client.post(api, json=post).json()
    source = client.get(api + "/故事/世界观.txt").json()
    assert source["revision"] == saved["revision"] and source["content"] == raw
    path = "setting:worldview"
    from core.utils import project_instance_key
    assert book.external("inspect", path=path) == {**source, "review_scope": project_instance_key("1", "故事")}
    for bad in ("setting:世界观.txt", "setting:worldview/../角色", "世界观.txt"):
        with pytest.raises((LookupError, ValueError, FileNotFoundError)):
            book.external("inspect", path=bad)
    proposal = dict(path=path, base=saved["revision"], edits=[
        dict(search="封港", replacement="开港"), dict(search="开放", replacement="限行")])
    item = book.external("propose", input=proposal, request_id="tide", dry_run=False)
    assert item["impact"]["kind"] == "worldview"
    assert book.external("inspect", path=path)["content"] == raw
    candidate = raw.replace("封港", "开港")
    assert book.compare("tide", item["digest"], [0])["candidate"] == candidate
    decision = Decision(request_id="tide", digest=item["digest"], action="apply", selected=[0])
    committed = book.decide(decision)
    assert book.decide(decision)["revision"] == committed["revision"]
    response = client.post(api, json=dict(post, revision=saved["revision"], content="迟到的草稿"))
    assert response.status_code == 409 and response.json()["current"]["content"] == candidate
    assert book.external("inspect", path=path)["content"] == candidate
    with pytest.raises(changes.ChangeConflict):
        book.external("propose", input=proposal, request_id="stale", dry_run=False)
    undo = book.decide(decision.model_copy(update={"action": "reverse"}))
    assert book.external("inspect", path=path)["content"] == candidate
    book.decide(Decision(request_id=undo["request_id"], digest=undo["digest"], action="apply", selected=[0]))
    assert book.external("inspect", path=path)["content"] == raw


def test_profile_review_preserves_same_name_and_extra_fields(draft):
    import json
    from core.character_store import get_character_store_path, write_character_records

    book, _, _ = draft
    write_character_records("1", "故事", {"1": {"name": "青", "content": "十七岁\n旧姓林"},
                                           "2": {"name": "青", "content": "另一位\n十七岁"}})
    path = Path(get_character_store_path("1", "故事"))
    original = json.loads(path.read_text(encoding="utf8"))
    original["1"]["extra"] = {"portrait": 7}
    path.write_text(json.dumps(original), encoding="utf8")
    one = book.external("inspect", path="character:1")
    assert one["content"] == "十七岁\n旧姓林"
    assert one["revision"] != book.external("inspect", path="character:2")["revision"]
    for invalid in ("-1", "01", "../2", "3"):
        with pytest.raises((LookupError, ValueError)):
            book.external("inspect", path="character:" + invalid)
    payload = dict(path="character:1", base=one["revision"],
                   edits=[dict(search="十七", replacement="十八"), dict(search="林", replacement="许")])
    with pytest.raises(changes.ChangeConflict):
        book.external("propose", input=dict(payload, path="character:2"), request_id="wrong", dry_run=False)
    item = book.external("propose", input=payload, request_id="profile1", dry_run=False)
    assert item["impact"]["character_name"] == "青"
    assert book.compare("profile1", item["digest"], [0])["candidate"] == "十八岁\n旧姓林"
    decision = Decision(request_id="profile1", digest=item["digest"], action="apply", selected=[0])
    book.decide(decision)
    expected = {**original, "1": dict(original["1"], content="十八岁\n旧姓林")}
    assert json.loads(path.read_text(encoding="utf8")) == expected
    reverse = book.decide(decision.model_copy(update={"action": "reverse"}))
    book.decide(Decision(request_id=reverse["request_id"], digest=reverse["digest"], action="apply", selected=[0]))
    assert json.loads(path.read_text(encoding="utf8")) == original


@pytest.mark.parametrize("state", ["partial", "changed", "approved"])
def test_novel_follows_only_approved_profile_edits(draft, state):
    from core.character_store import upsert_character
    from story.change_contract import Proposal

    book, _, path = draft
    upsert_character("1", "故事", 7, name="灯", content="十六岁，住在海边")
    profile = dict(path="character:7", base=book.external("inspect", path="character:7")["revision"],
                   edits=[dict(search="十六岁", replacement="十七岁"), dict(search="海边", replacement="山里")])
    parent = book.external("propose", input=profile, request_id="age", dry_run=False)
    chapter = path.with_name("灯.md")
    raw = "<conception>十六岁</conception>\n\n她十六岁。\n🌧十六岁。"
    chapter.write_text(raw, encoding="utf8")
    data = Proposal(path=chapter.name, base=changes.read_text_snapshot(str(chapter)).revision,
                    requires=["age"], edits=[dict(search="十六岁", replacement="十七岁", offset=7)])
    with pytest.raises(changes.ChangeConflict):
        book.propose_novel_edits(data)
    book.decide(Decision(request_id="age", digest=parent["digest"], action="apply",
                         selected=[0] if state == "partial" else [0, 1]))
    if state == "partial":
        with pytest.raises(changes.ChangeConflict):
            book.propose_novel_edits(data)
        return
    wrong = data.model_copy(deep=True)
    wrong.edits[0].replacement = "十八岁"
    with pytest.raises(ValueError):
        book.propose_novel_edits(wrong)
    item = book.propose_novel_edits(data)
    assert book.propose_novel_edits(data) == item
    assert item["status"] == "pending" and chapter.read_text(encoding="utf8") == raw
    decision = Decision(request_id=item["request_id"], digest=item["digest"], action="apply", selected=[0])
    if state == "changed":
        upsert_character("1", "故事", 7, name="灯", content="二十岁")
        with pytest.raises(changes.ChangeConflict):
            book.decide(decision)
        assert chapter.read_text(encoding="utf8") == raw
    else:
        book.decide(decision)
        assert chapter.read_text(encoding="utf8") == raw.replace("🌧十六岁", "🌧十七岁")


@pytest.mark.parametrize("target", ["setting:outline", "setting:worldview"])
def test_follow_setting_phrase_from_committed_source_only(draft, target):
    from agents.structure_artifacts import save_project_outline
    from agents.project_content import write_worldview
    from story.change_contract import Proposal

    book, _, path = draft
    write = save_project_outline if target == "setting:outline" else write_worldview
    content = "## 旅人\n### 港口\n他的故乡是白桦镇。"
    write("1", "故事", content)
    source = book.external("inspect", path=target)
    edit = dict(search="他的故乡是白桦镇。", replacement="他的故乡是远帆港。")
    parent = book.external("propose", input=dict(path=target, base=source["revision"], edits=[edit]),
                           request_id="home", dry_run=False)
    phrase = book.inbox(include_activity=True)["details"]["home"]["phrases"][0]
    assert phrase == dict(search="白桦镇", replacement="远帆港")
    book.decide(Decision(request_id="home", digest=parent["digest"], action="apply", selected=[0]))
    chapter = path.with_name("信.md")
    chapter.write_text("在白桦镇，没人认识我。", encoding="utf8")
    data = Proposal(path=chapter.name, base=changes.read_text_snapshot(str(chapter)).revision,
                    requires=["home"], edits=[dict(**phrase, offset=1)])
    wrong = data.model_copy(deep=True)
    wrong.edits[0].replacement = "远帆城"
    with pytest.raises(ValueError):
        book.propose_novel_edits(wrong)
    child = book.propose_novel_edits(data)
    assert child["status"] == "pending"
    write("1", "故事", content.replace("白桦镇", "雪乡"))
    with pytest.raises(changes.ChangeConflict):
        book.decide(Decision(request_id=child["request_id"], digest=child["digest"], action="apply", selected=[0]))
    assert chapter.read_text(encoding="utf8") == "在白桦镇，没人认识我。"


def test_profile_review_stops_on_library_change(draft):
    from core.character_store import upsert_character

    book, _, _ = draft
    upsert_character("1", "故事", 1, name="青", content="旧信")
    base = book.external("inspect", path="character:1")["revision"]
    payload = dict(path="character:1", base=base, edits=[dict(search="旧信", replacement="新信")])
    item = book.external("propose", input=payload, request_id="letter", dry_run=False)
    upsert_character("1", "故事", 2, name="乙", content="作者刚写的")
    assert book.compare("letter", item["digest"])["stale"]
    with pytest.raises(changes.ChangeConflict):
        book.decide(Decision(request_id="letter", digest=item["digest"], action="apply", selected=[0]))
    assert book.external("inspect", path="character:1")["content"] == "旧信"


def test_speaker_edits_check_branch_and_actor_then_allow_partial_review(draft):
    book, _, path = draft
    original = """# 开头
[乙]
🌧等我
<choice>
<opt text="左">
[甲]
🌧等我
</opt>
<opt text="右">
[甲]
🌧等我
@act light:main
</opt>
</choice>
# 尾声
[甲]
🌧等我"""
    path.write_text(original, encoding="utf8")
    book.authorize(False)
    row = dict(scene_index=0, scene="开头", ordinal=2, choices=["右"], search="🌧等我", replacement="等等我")
    last = dict(row, scene_index=1, scene="尾声", ordinal=0, choices=[])
    base = changes.read_text_snapshot(str(path)).revision

    def request(*rows):
        return SpeakerEdits(request_id="voices1", path="开头.arc", base=base, speaker="甲", lines=list(rows))

    for invalid in [dict(row, ordinal=0, choices=[]), dict(row, ordinal=1), dict(row, replacement="@next 尾声")]:
        with pytest.raises(ValueError):
            book.propose_speaker_edits(request(invalid))
    with pytest.raises(ValueError):
        book.propose_speaker_edits(request(row, row))
    assert book.inbox()["total"] == 0
    proposal = request(row, last)
    item = book.propose_speaker_edits(proposal)
    assert item == book.propose_speaker_edits(proposal)
    assert [r["choices"] for r in item["impact"]["dialogues"]] == [["右"], []]
    assert path.read_text(encoding="utf8") == original
    book.decide(Decision(request_id="voices1", digest=item["digest"], action="apply", selected=[0]))
    assert path.read_text(encoding="utf8") == original.replace("🌧等我\n@act", "等等我\n@act")
    with pytest.raises(changes.ChangeConflict):
        book.propose_speaker_edits(proposal)


def test_replay_edit_uses_actual_branch_and_shared_approval(draft):
    book, _, path = draft
    original = """# 开头
[旁白]
<conception>
等我
</conception>
去哪？
<choice>
<opt text="左">
[旁白]
等我
</opt>
<opt text="右">
[旁白]
等我
@act light:main
</opt>
</choice>"""
    path.write_text(original, encoding="utf-8")
    book.authorize(False)
    request = ReplayEdit(request_id="author1", path="开头.arc", base=changes.read_text_snapshot(str(path)).revision,
                         steps=[1], address=[0, 0, 1, 0], search="等我", replacement="🌧先走")
    with pytest.raises(ValueError):
        book.propose_replay_edit(request.model_copy(update={"steps": [0]}))
    item = book.propose_replay_edit(request)
    assert item["source"] == "author" and item["impact"]["dialogues"][0]["choices"] == ["右"]
    assert item == book.propose_replay_edit(request)
    assert path.read_text(encoding="utf-8") == original
    decision = Decision(request_id="author1", digest=item["digest"], action="apply", selected=[0])
    result = book.decide(decision)
    assert result == book.decide(decision)
    assert path.read_text(encoding="utf-8") == original.replace("等我\n@act", "🌧先走\n@act")
    with pytest.raises(changes.ChangeConflict):
        book.propose_replay_edit(request)
    reverse = book.decide(decision.model_copy(update={"action": "reverse"}))
    book.decide(Decision(request_id=reverse["request_id"], digest=reverse["digest"], action="apply", selected=[0]))
    assert path.read_text(encoding="utf-8") == original


def test_interrupted_receipt_reconciles_without_rewriting(draft, monkeypatch):
    book, proposal, path = draft
    item = book.external("propose", input=proposal, request_id="one", dry_run=False)
    decision = Decision(request_id="one", digest=item["digest"], action="apply", selected=[0])
    save = changes.save_json_file_atomic

    def interrupt(file, data):
        if data.get("status") == "committed":
            raise OSError
        save(file, data)

    with monkeypatch.context() as m:
        m.setattr(changes, "save_json_file_atomic", interrupt)
        with pytest.raises(OSError):
            book.decide(decision)
    current = changes.read_text_snapshot(str(path))
    assert "破晓了" in current.content
    assert book.inbox()["items"][0]["status"] == "committed"
    assert book.decide(decision)["revision"] == current.revision
    assert changes.read_text_snapshot(str(path)) == current


def test_stale_comparison_survives_reopen_and_never_rebases(draft):
    book, proposal, path = draft
    original = path.read_text(encoding="utf8")
    item = book.external("propose", input=proposal, request_id="compare", dry_run=False)
    path.write_text("作者已将这一场移走", encoding="utf8")
    reopened = changes.ChangeBook("1", "故事")
    result = reopened.compare("compare", item["digest"])
    assert result == {"display_path": "开头", "original": original, "current": "作者已将这一场移走", "stale": True, "status": "pending",
                      "candidate": original.replace("天快亮了", "破晓了")}
    with pytest.raises(changes.ChangeConflict):
        reopened.compare("compare", "过期回执")
    with pytest.raises(changes.ChangeConflict):
        reopened.decide(Decision(request_id="compare", digest=item["digest"], action="apply", selected=[0]))
    assert path.read_text(encoding="utf8") == result["current"]
    assert reopened.inbox()["items"][0]["status"] == "pending"


def test_author_moves_one_line_to_new_version_without_overwriting_either(draft):
    book, proposal, path = draft
    source = book.external("propose", input=proposal, request_id="late", dry_run=False)
    current = "# 开头\n[灯塔]\n天快亮了\n[旅客]\n天快亮了\n@act light:main"
    path.write_bytes(current.replace("\n", "\r\n").encode())
    digest = source["digest"]
    revision = book.compare("late", digest, include_revision=True)["revision"]
    hits = book.relocation_targets("late", digest, revision, 0, 0)["hits"]
    assert [h["previous"] for h in hits] == ["[灯塔]", "[旅客]"]
    assert hits[1]["offset"] == current.rindex("天快亮了")
    def move(*indices):
        return book.relocate(Relocation(request_id="late", digest=digest, revision=revision,
                             targets=[{"index": 0, "offset": hits[i]["offset"]} for i in indices]))

    with pytest.raises(ValueError):
        move(0, 1)
    result = move(1)
    assert result == move(1)
    assert result["source"] == "author" and result["relocated_from"] == "late"
    assert result["status"] == "pending" and result["impact"]["dialogues"][0]["line"] == 5
    assert source == book.external("status", request_id="late")
    assert path.read_text(encoding="utf8") == current
    book.decide(Decision(request_id=result["request_id"], digest=result["digest"], selected=[0], action="apply"))
    expected = current.replace("[旅客]\n天快亮了", "[旅客]\n破晓了")
    assert path.read_bytes() == expected.replace("\n", "\r\n").encode()
    with pytest.raises(changes.ChangeConflict):
        move(0)
    with pytest.raises(changes.ChangeConflict):
        book.relocation_targets("late", digest, revision, 0, 0)


def test_novel_relocation_never_targets_conception(draft):
    book, _, path = draft
    novel = path.with_name("雪.md")
    novel.write_bytes("等我".encode())
    base = book.external("inspect", path=novel.name)["revision"]
    old = book.propose_novel_edits(changes.Proposal(path=novel.name, base=base,
        edits=[dict(search="等我", replacement="走吧", offset=0)]))
    current = "<conception>等我</conception>\n🌧等我"
    novel.write_bytes(current.encode())
    revision = book.external("inspect", path=novel.name)["revision"]
    def move(pos):
        return book.relocate(Relocation(request_id=old["request_id"], digest=old["digest"], revision=revision,
                                        targets=[dict(index=0, offset=pos)]))

    with pytest.raises(ValueError):
        move(current.index("等我"))
    assert move(current.rindex("等我"))["status"] == "pending"
    assert novel.read_text(encoding="utf8") == current


def test_stale_baseline_and_expiry(draft, monkeypatch):
    book, proposal, path = draft
    item = book.external("propose", input=proposal, request_id="one", dry_run=False)
    path.write_text("作者新稿", encoding="utf-8")
    with pytest.raises(changes.ChangeConflict):
        book.decide(Decision(request_id="one", digest=item["digest"], action="apply", selected=[0]))
    assert path.read_text(encoding="utf-8") == "作者新稿"
    monkeypatch.setattr(changes.time, "time", lambda: 1e12)
    with pytest.raises(PermissionError):
        book.external("inspect", path=path.name)
    assert book.decide(Decision(request_id="one", digest=item["digest"], action="reject"))["status"] == "rejected"
    assert path.read_text(encoding="utf-8") == "作者新稿"


def test_reject_preview_keeps_original_revision(draft):
    book, proposal, path = draft
    before = changes.read_text_snapshot(str(path))
    item = book.external("propose", input=proposal, request_id="review", dry_run=False)
    assert "破晓了" in book.compare("review", item["digest"], [0])["candidate"]
    book.decide(Decision(request_id="review", digest=item["digest"], action="reject"))
    assert changes.read_text_snapshot(str(path)) == before
    assert changes.ChangeBook("1", "故事").inbox()["items"][0]["status"] == "rejected"


def test_recreated_project_rejects_old_access_and_decisions(draft, tmp_path):
    book, proposal, path = draft
    item = book.external("propose", input=proposal, request_id="one", dry_run=False)
    decision = Decision(request_id="one", digest=item["digest"], action="apply", selected=[0])
    root = path.parent.parent.resolve()
    previous = root.with_name("旧稿")
    assert root.is_relative_to(tmp_path.resolve()) and previous.is_relative_to(tmp_path.resolve())
    root.rename(previous)
    path.parent.mkdir(parents=True)
    path.write_text("新项目正文", encoding="utf-8")

    new_book = changes.ChangeBook("1", "故事")
    assert new_book.inbox() == {"enabled": False, "mcp_enabled": False, "items": [], "total": 0}
    with pytest.raises(PermissionError):
        new_book.external("inspect", path=path.name)
    with pytest.raises(LookupError):
        new_book.decide(decision)
    with pytest.raises(changes.ChangeConflict):
        book.external("inspect", path=path.name)
    with pytest.raises(changes.ChangeConflict):
        book.decide(decision)
    with pytest.raises(changes.ChangeConflict):
        book.authorize(True)
    assert path.read_text(encoding="utf-8") == "新项目正文"


def test_reverse_repeated_lines_after_partial_out_of_order_approval(draft):
    book, proposal, path = draft
    path.write_text("# 开头\n[灯塔]\n🌧\n好\n不同意\n不行\n待定", encoding="utf-8")
    proposal["base"] = book.external("inspect", path=path.name)["revision"]
    proposal["edits"] = [dict(search=text, replacement="好") for text in ("不行", "待定", "不同意")]
    item = book.external("propose", input=proposal, request_id="repeat", dry_run=False)

    def decide(item, action, selected):
        return book.decide(Decision(request_id=item["request_id"], digest=item["digest"],
                                    action=action, selected=selected))

    saved = decide(item, "apply", [0, 2])
    before = changes.read_text_snapshot(str(path))
    assert before.content.endswith("好\n好\n好\n待定")
    reverse = decide(saved, "reverse", [])
    assert reverse["status"] == "pending"
    assert changes.read_text_snapshot(str(path)) == before
    assert [p["line"] for p in reverse["locations"]] == [6, 5]
    partial = decide(reverse, "apply", [0])
    assert changes.read_text_snapshot(str(path)).content.endswith("好\n好\n不行\n待定")
    redo = decide(partial, "reverse", [])
    decide(redo, "apply", [0])
    assert changes.read_text_snapshot(str(path)).content == before.content


def test_anchored_proposal_cannot_fall_back_or_shift_target(draft):
    book, proposal, path = draft
    path.write_text("# 序幕\n[旁白]\n好好", encoding="utf-8")
    snapshot = book.external("inspect", path=path.name)
    proposal["base"] = snapshot["revision"]
    proposal["edits"] = [dict(search="好", replacement="行", offset=0)]
    with pytest.raises(ValueError):
        book.external("propose", request_id="exact", input=proposal, dry_run=True)
    proposal["edits"][0]["offset"] = snapshot["content"].rindex("好")
    preview = book.external("propose", request_id="exact", input=proposal, dry_run=True)
    assert preview["locations"] == [{"line": 3, "column": 2}]
    assert not book.inbox()["items"]
    item = book.external("propose", request_id="exact", input=proposal, dry_run=False)
    proposal["edits"][0]["offset"] -= 1
    with pytest.raises(changes.ChangeConflict):
        book.external("propose", request_id="exact", input=proposal, dry_run=False)
    book.decide(Decision(request_id="exact", digest=item["digest"], action="apply", selected=[0]))
    assert path.read_text(encoding="utf-8").endswith("好行")

@pytest.mark.parametrize("broken", ["{", "[]", '{"until":"always","mcp_until":Infinity}'])
def test_invalid_grants_default_to_closed(draft, broken):
    book, _, _ = draft
    book.grant.write_text(broken, encoding="utf-8")
    assert not book.enabled("cli") and not book.enabled("mcp")
    book.authorize(True, "mcp")
    assert not book.enabled("cli") and book.enabled("mcp")


def test_author_can_shorten_and_revoke_project_access_without_losing_suggestions(draft, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from core.auth import get_current_user
    from story.routes_changes import router

    book, proposal, path = draft
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: {"user_id": "1"}
    client = TestClient(app)
    url = "/api/changes/故事"
    now = changes.time.time()
    monkeypatch.setattr(changes.time, "time", lambda: now)
    for minutes in (0, 61, True, "10"):
        assert client.post(url + "/access", json={"enabled": True, "minutes": minutes}).status_code == 422
    for channel, minutes in (("cli", 10), ("mcp", 30)):
        assert client.post(url + "/access", json=dict(enabled=True, channel=channel, minutes=minutes)).is_success
    state = client.get(url + "/activity?include_grants=true").json()
    assert state["grant_ends"] == {"cli": now+600, "mcp": now+1800}
    assert state["cursor"] == book.inbox(include_activity=True)["cursor"]
    pending = book.external("propose", input=proposal, channel="mcp", dry_run=False, request_id="old")
    now += 601
    with pytest.raises(PermissionError):
        book.external("inspect", path=path.name)
    assert book.external("status", channel="mcp", request_id="old") == pending
    book.authorize(True, "cli")
    assert client.post(url + "/revoke-access").is_success
    for channel in ("cli", "mcp"):
        with pytest.raises(PermissionError):
            book.external("status", channel=channel, request_id="old")
    assert book.inbox()["items"][0]["status"] == "pending"
    assert book.activity(include_grants=True)["grant_ends"] == {}


def test_review_scope_guards_identical_drafts_and_request_retries(draft):
    from agents.structure_artifacts import save_project_outline

    first, _, _ = draft
    ensure_project_directory("1", "另一部作品")
    for name in ("故事", "另一部作品"):
        save_project_outline("1", name, "## 夜航\n### 港口\n天亮了。")
    other = changes.ChangeBook("1", "另一部作品")
    other.authorize(True)
    path = "setting:outline"
    before = first.external("inspect", path=path)
    twin = other.external("inspect", path=path)
    proposal = dict(path=path, base=before["revision"], edits=[dict(search="天亮了。", replacement="落雨了。")])
    assert before["revision"] == twin["revision"] and before["review_scope"] != twin["review_scope"]
    scoped = dict(proposal, review_scope=before["review_scope"])
    for dry_run in (True, False):
        with pytest.raises(changes.ChangeConflict):
            other.external("propose", request_id="cross", input=scoped, dry_run=dry_run)
    assert other.inbox()["total"] == 0
    old = other.external("propose", request_id="cross", input=proposal, dry_run=False)
    with pytest.raises(changes.ChangeConflict):
        other.external("propose", request_id="cross", input=scoped, dry_run=False)
    with pytest.raises(changes.ChangeConflict):
        other.external("status", request_id="cross", review_scope=before["review_scope"])
    retry = dict(proposal, review_scope=twin["review_scope"])
    assert other.external("propose", request_id="cross", input=retry, dry_run=False) == old


def test_each_grant_expires_independently(draft, monkeypatch):
    book, _, _ = draft
    now = changes.time.time()
    monkeypatch.setattr(changes.time, "time", lambda: now)
    book.authorize(True)
    now += 120
    book.authorize(True, "mcp")
    now += 3480
    assert not book.enabled("cli") and book.enabled("mcp")
    now += 120
    assert not book.enabled("mcp")


def _group(draft):
    book, proposal, path = draft
    second = path.with_name("后记.md")
    second.write_text("夜还长", encoding="utf-8")
    parent = book.external("propose", request_id="first", dry_run=False, input=dict(proposal, group="昼夜"))
    followup = {"path": second.name, "group": "昼夜", "requires": ["first"],
                "base": book.external("inspect", path=second.name)["revision"],
                "edits": [{"search": "夜还长", "replacement": "天已亮"}]}
    child = book.external("propose", input=followup, request_id="next", dry_run=False)
    decisions = [Decision(request_id=item["request_id"], digest=item["digest"], action="apply", selected=[0])
                 for item in (child, parent)]
    return BatchDecision(items=decisions), second


def test_cross_page_review_tracks_selected_and_dependency_state(draft):
    book, proposal, path = draft
    batch, _ = _group(draft)
    for i in range(10):
        book.external("propose", input=proposal, request_id=f"other-{i}", dry_run=False)
    # 固定分页顺序，避免依赖文件系统的时间戳精度。
    import os
    os.utime(book._record("first"), (1, 1))
    os.utime(book._record("next"), (2, 2))
    page = book.inbox(0, ["next", "not-found"])
    assert [item["request_id"] for item in page["pinned"]] == ["next"]
    assert page["dependencies"] == {"first": "pending"}
    assert page["pages"] == {"first": 2, "next": 2}
    assert not book.inbox(10, ["next"])["pinned"]
    # 对读参照在原批次已满时仍能返回，并与选中项去重。
    full = book.inbox(0, [f"other-{i}" for i in range(10)], reference="next")
    assert [item["request_id"] for item in full["pinned"]] == ["next"]
    assert full["dependencies"] == {"first": "pending"}
    assert book.inbox(0, ["next"], reference="next")["pinned"] == page["pinned"]
    with pytest.raises(ValueError):
        book.inbox(reference="../other")
    with pytest.raises(ValueError):
        book.inbox(0, ["first"] * 11)
    book.decide(batch.items[1])
    page = book.inbox(0, ["first", "next"])
    assert page["dependencies"] == {"first": "committed"}
    assert not book.inbox(reference="first")["pinned"]
    assert [item["request_id"] for item in page["pinned"]] == ["next"]
    path.write_text("再次编辑", encoding="utf-8")
    assert book.inbox(0, ["next"])["dependencies"] == {"first": "stale"}


def test_batch_dependencies_check_all_before_writing(draft):
    book, _, path = draft
    batch, second = _group(draft)
    before = path.read_bytes()
    with pytest.raises(changes.ChangeConflict):
        book.decide(batch.items[0])
    second.write_text("作者新稿", encoding="utf-8")
    with pytest.raises(changes.ChangeConflict):
        book.apply_batch(batch)
    assert path.read_bytes() == before
    assert second.read_text(encoding="utf-8") == "作者新稿"
    assert all(item["status"] == "pending" for item in book.inbox()["items"])


def test_batch_saved_originals_and_retries(draft, monkeypatch):
    book, _, path = draft
    batch, second = _group(draft)
    before = path.read_text(encoding="utf-8")
    commit = changes.commit_text

    def interrupt(target, *args, **kwargs):
        if Path(target) == second:
            raise OSError("存储异常")
        return commit(target, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(changes, "commit_text", interrupt)
        result = book.apply_batch(batch)
    assert result == {"complete": False, "items": [
        {"request_id": "first", "status": "committed"}, {"request_id": "next", "status": "verify"}]}
    assert book.original("first")["content"] == before
    assert second.read_text(encoding="utf-8") == "夜还长"
    first = changes.read_text_snapshot(str(path))
    assert "破晓了" in first.content
    fresh = changes.ChangeBook("1", "故事")
    assert fresh.apply_batch(batch)["complete"]
    assert fresh.apply_batch(batch)["complete"]
    assert changes.read_text_snapshot(str(path)) == first
    assert second.read_text(encoding="utf-8") == "天已亮"
    assert fresh.original("next")["content"] == "夜还长"
    assert "content" not in fresh.external("status", request_id="first")


def test_dependency_stops_if_original_was_changed_again(draft):
    book, _, path = draft
    batch, second = _group(draft)
    book.decide(batch.items[1])
    path.write_text("再次编辑", encoding="utf-8")
    with pytest.raises(changes.ChangeConflict):
        book.decide(batch.items[0])
    assert second.read_text(encoding="utf-8") == "夜还长"


def test_batch_cannot_skip_part_of_a_prerequisite_or_duplicate_target(draft):
    book, proposal, path = draft
    before = path.read_bytes()
    proposal["edits"] = [dict(search="天", replacement="夜"), dict(search="亮", replacement="暗")]
    batch, second = _group(draft)
    with pytest.raises(changes.ChangeConflict):
        book.apply_batch(batch)
    other = book.external("propose", request_id="alias", dry_run=False, input=proposal)
    batch.items[0] = Decision(request_id="alias", digest=other["digest"], action="apply", selected=[0])
    with pytest.raises(changes.ChangeConflict):
        book.apply_batch(batch)
    assert path.read_bytes() == before
    assert second.read_text(encoding="utf-8") == "夜还长"


def test_approval_impact_tracks_selected_branch_and_preserves_other_routes(draft):
    book, proposal, path = draft
    original = """# 开头
[灯塔]
选一条路。
<choice>
<opt text="A">
[旁白]
甲路
</opt>
<opt text="B">
[旁白]
乙路
@act txt:keep
@act camera:closeup
@show illustration:lighthouse.png
@show bg:harbor
@next 终点
</opt>
<opt text="C">
[旁白]
丙路
</opt>
</choice>
# 终点
[旁白]
天亮了"""
    path.write_text(original, encoding="utf8")
    proposal.update(base=book.external("inspect", path=path.name)["revision"],
                    edits=[dict(search=word, replacement="新" + word) for word in ("甲路", "乙路")])
    item = book.external("propose", input=proposal, request_id="branch", dry_run=False)
    assert [row["choices"] for row in item["impact"]["dialogues"]] == [["A"], ["B"]]
    preview = book.compare("branch", item["digest"], [1])
    assert preview["candidate"] == original.replace("乙路", "新乙路")
    assert path.read_text(encoding="utf8") == original
    for invalid in ([], [-1], [2], [1, 1]):
        with pytest.raises(ValueError):
            book.compare("branch", item["digest"], invalid)
    result = book.decide(Decision(request_id="branch", digest=item["digest"], action="apply", selected=[1]))
    assert preview["impact"] == result["impact"]
    assert result["impact"] == {
        "kind": "arc", "lines": 1, "options": 3, "jumps": 1, "actions": 2, "visuals": 2,
        "dialogues": [{"line": 11, "scene": "开头", "choices": ["B"]}],
    }
    assert path.read_text(encoding="utf8") == original.replace("乙路", "新乙路")


@pytest.mark.parametrize("source", [
    "# 场景\n@intro\n天快亮了\n[灯塔]\n早",
    "# 场景\n[灯塔]\n天快亮了\n@plugin extension",
    "# 场景\n[灯塔]\n早\n<conception>\n天快亮了\n</conception>",
    "# 场景\n天快亮了",
])
def test_non_dialogue_and_unreadable_arc_cannot_be_proposed(draft, source):
    book, proposal, path = draft
    path.write_text(source, encoding="utf8")
    proposal.update(base=book.external("inspect", path=path.name)["revision"])
    with pytest.raises(ValueError):
        book.external("propose", input=proposal, request_id="hidden", dry_run=False)
    assert not book.inbox()["items"]
    assert path.read_text(encoding="utf8") == source


def test_single_recovery_precedes_write_and_survives_restart(draft, monkeypatch):
    book, proposal, path = draft
    before = path.read_bytes()
    item = book.external("propose", input=proposal, request_id="solo", dry_run=False)
    decision = Decision(request_id="solo", digest=item["digest"], action="apply", selected=[0])
    save = changes.save_json_file_atomic

    def fail_backup(target, data):
        if Path(target).name.startswith("base-"):
            raise OSError("恢复点空间不足")
        save(target, data)

    with monkeypatch.context() as m:
        m.setattr(changes, "save_json_file_atomic", fail_backup)
        with pytest.raises(OSError):
            book.decide(decision)
    assert path.read_bytes() == before
    assert book.inbox()["items"][0]["status"] == "pending"
    result = book.decide(decision)
    assert result["has_backup"] is True
    reopened = changes.ChangeBook("1", "故事")
    assert reopened.decide(decision) == result
    assert reopened.original("solo") == {
        "path": path.name, "content": before.decode("utf8").replace("\r\n", "\n")
    }
    assert "破晓了" in path.read_text(encoding="utf8")


def test_unavailable_target_does_not_block_inbox(draft, monkeypatch):
    book, _, _ = draft
    batch, second = _group(draft)
    commit = changes.commit_text

    def move_away(target, *args, **kwargs):
        if Path(target) == second:
            second.rename(second.with_suffix(".moved"))
            raise FileNotFoundError
        return commit(target, *args, **kwargs)

    monkeypatch.setattr(changes, "commit_text", move_away)
    assert not book.apply_batch(batch)["complete"]
    assert {i["request_id"]: i["status"] for i in book.inbox()["items"]} == {
        "first": "committed", "next": "verify",
    }
    assert book.original("next")["content"] == "夜还长"


def test_batch_backups_must_all_succeed_before_writing(draft, monkeypatch):
    book, _, path = draft
    batch, second = _group(draft)
    before = path.read_bytes()
    save = changes.save_json_file_atomic

    def fail(file, data):
        if data.get("content") == "夜还长":
            raise OSError
        save(file, data)

    monkeypatch.setattr(changes, "save_json_file_atomic", fail)
    with pytest.raises(OSError):
        book.apply_batch(batch)
    assert path.read_bytes() == before
    assert second.read_text(encoding="utf-8") == "夜还长"
