"""通过隔离服务核对终端、原生工具和 MCP 的读取结果。"""

import contextvars
import json

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from commands.__main__ import main
from commands.http import router
from core.request_context import current_user_id
from core.utils import ensure_project_directory
from mcp_server.shared.tool_adapter import invoke_langchain_tool


@pytest.fixture
def api(monkeypatch, tmp_path):
    monkeypatch.setattr("core.utils.USERDATA_ROOT", str(tmp_path))

    async def verify(key):
        return {"user_id": "7"} if key == "test-only" else None

    monkeypatch.setattr("commands.http.verify_mcp_api_key", verify)
    monkeypatch.setenv("SPARKARC_MCP_KEY", "test-only")
    monkeypatch.setenv("SPARKARC_URL", "http://127.0.0.1:6688")
    from pathlib import Path
    for owner in ["7", "8"]:
        project = Path(ensure_project_directory(owner, "demo"))
        (project / "chr").mkdir()
        (project / "chr/characters.json").write_text("{}", encoding="utf-8")
        stories = project / "stories"
        stories.mkdir()
        (stories / "开端.__spark__chap=001.scene=001.order=001001.arc").write_text(
            f"# 开端\n[旁白]\n样例正文 {owner}", encoding="utf-8"
        )
    app = FastAPI()
    app.include_router(router)
    with TestClient(app) as client:
        yield client


def test_art_brief_uses_native_project_style_without_images_or_writes(api, tmp_path, capsys):
    from pathlib import Path
    from core.project_settings import set_visual_style_settings
    from core.utils import get_project_path
    from mcp_server.spark_control.server import prepare_art_brief
    from story.presentation_manifest import save_manifest_to_root
    from story.routes_presentation import VisualReferenceRequest, _resolve_reference_descriptors
    from story.presentation_generation import build_visual_generation_prompt

    root = Path(get_project_path("7", "demo"))
    (root / "世界观.txt").write_text("风雪渡口", encoding="utf8")
    (root / "chr/characters.json").write_text(json.dumps({
        "0": {"name": "灯", "content": "左手有痣"}, "1": {"name": "青", "content": "未授权的另一人"},
    }), encoding="utf8")
    save_manifest_to_root(str(root), {"assets": {
        "ink": {"id": "ink", "type": "style_reference", "title": "纸本", "path": "private_path"},
        "face": {"id": "face", "type": "character_sprite", "characterId": "0", "prompt": "private_note"},
    }})
    set_visual_style_settings("7", "demo", {"seed_prompt": "干笔飞白", "reference_asset_ids": ["ink"]})
    data = {"assetType": "character_sprite", "prompt": "披肩", "characterIds": ["0"],
            "referenceAssets": [{"assetId": "face", "role": "character"}]}
    path = tmp_path / "画面.json"
    path.write_text(json.dumps(data), encoding="utf8")

    def dispatch(request):
        return api.post(request.url.path, json=json.loads(request.content),
                        headers={"Authorization": request.headers["authorization"]})

    def mcp(user, payload):
        current_user_id.set(user)
        return json.loads(prepare_art_brief("demo", payload))

    before = {f: f.stat().st_mtime_ns for f in root.rglob("*")}
    assert main(["work", "art", "--project", "demo", "--input", str(path), "--json"],
                transport=httpx.MockTransport(dispatch)) == 0
    brief = json.loads(capsys.readouterr().out)["data"]
    assert brief == contextvars.Context().run(mcp, "7", data)
    assert brief["styleText"] == "干笔飞白"
    assert brief["characters"] == [{"name": "灯", "id": "0", "hasProfile": True}]

    from agents.agent_tools import get_tools_for_agent
    from core.request_context import set_agent_context
    from story.routes_presentation import get_current_user, presentation_router

    web = FastAPI()
    web.include_router(presentation_router)
    web.dependency_overrides[get_current_user] = lambda: {"user_id": "7"}
    with TestClient(web) as browser:
        url = "/api/presentation/demo/art-brief"
        assert browser.post(url, json=data).json() == brief
        assert browser.post(url, json={**data, "characterIds": ["7"]}).status_code == 400
        web.dependency_overrides[get_current_user] = lambda: {"user_id": "8"}
        assert browser.post(url, json=data).status_code == 400

    def director_art(request):
        set_agent_context("7", "demo")
        tool = next(t for t in get_tools_for_agent("agent_director", "7") if t.name == "preview_art_brief")
        return json.loads(tool.invoke({"input": request}))

    assert contextvars.Context().run(director_art, data) == brief
    scene = {"assetType": "scene_illustration", "prompt": "雾", "sceneName": "旧码头",
             "sceneIntro": "船已离岸", "sceneConception": "只留一盏灯", "nodeText": "别回头",
             "nearbyDialogue": ["我会回来"], "characterIds": ["0"], "referenceAssets": data["referenceAssets"]}
    proof = contextvars.Context().run(director_art, scene)
    assert proof == contextvars.Context().run(mcp, "7", scene)
    assert all(word in proof["prompt"] for word in ("旧码头", "船已离岸", "只留一盏灯", "别回头", "我会回来"))
    assert "未授权的另一人" not in proof["prompt"]
    assert "roleChanges" not in proof
    collision = {**scene, "referenceAssets": [{"assetId": "ink", "role": "scene"}]}
    changed = contextvars.Context().run(director_art, collision)
    assert changed == contextvars.Context().run(mcp, "7", collision)
    assert changed["references"] == [{"assetId": "ink", "role": "style"}]
    assert changed["roleChanges"] == [{"assetId": "ink", "requested": "scene", "actual": "style"}]
    assert not changed["omittedReferences"]

    def director_preview():
        set_agent_context("7", "demo")
        tool = next(t for t in get_tools_for_agent("agent_director", "7") if t.name == "preview_sprite_brief")
        return json.loads(tool.invoke({"character_id": "0", "prompt": "披肩", "use_references": False}))

    plain = {key: value for key, value in data.items() if key != "referenceAssets"}
    plain["useReferences"] = False
    assert contextvars.Context().run(director_preview) == contextvars.Context().run(mcp, "7", plain)
    assert "error" in contextvars.Context().run(mcp, "8", data)
    assert brief["status"] == "brief_only" and not brief["imagesAttached"]
    assert brief["size"] == "1024x1536" and brief["maxBytes"] == 25 * 1024 * 1024
    assert brief["references"] == [{"assetId": "ink", "role": "style"}, *data["referenceAssets"]]
    assert all(word in brief["prompt"] for word in ("干笔飞白", "左手有痣", "风雪渡口", "纯色"))
    assert not any(word in str(brief) for word in ("private_path", "private_note", "未授权的另一人"))
    for kind in ("style_reference", "background", "scene_reference", "scene_illustration"):
        text = contextvars.Context().run(mcp, "7", {"assetType": kind, "prompt": "雨", "useReferences": False})
        assert contextvars.Context().run(director_art, {"assetType": kind, "prompt": "雨", "useReferences": False}) == text
        assert text["size"] == "1536x1024" and text["references"] == [] and text["omittedReferences"] == ["ink"]
        assert "干笔飞白" in text["prompt"] and "左手有痣" not in text["prompt"]
    assert {f: f.stat().st_mtime_ns for f in root.rglob("*")} == before
    refs = _resolve_reference_descriptors("7", "demo", asset_ids=[],
                                         references=[VisualReferenceRequest(**data["referenceAssets"][0])])
    native, _ = build_visual_generation_prompt(user_id="7", project_name="demo", asset_type=data["assetType"],
                                                creative_prompt=data["prompt"], context=data, references=refs)
    assert native == brief["prompt"]


def test_sprite_study_exact_files(tmp_path, capsys):
    from PIL import Image

    first = "sprite-s0123456789ab-02.png"
    other = "sprite-s111111111111-01.png"
    image = Image.new("RGBA", (2, 3))
    image.putpixel((0, 0), (0, 0, 255, 255))
    image.save(tmp_path / first)
    args = ["art", "sprites", "--directory", str(tmp_path), "--json", "--files"]
    for bad in (first + "," + first, "../" + first, first.replace("02.png", "05.png")):
        assert main(args + [bad]) == 2
    assert main(args + [first, "--roles", "7"]) == 2
    capsys.readouterr()
    assert main(args + [first + "," + other]) == 5
    result = json.loads(capsys.readouterr().out)["data"]
    assert result["missing_files"] == [other] and result["missing"] == ["s111111111111"]
    image.save(tmp_path / other)
    assert main(args + [first + "," + other]) == 0
    assert json.loads(capsys.readouterr().out)["data"]["ready"]


def test_art_package_requires_matching_brief_and_complete_local_images(api, tmp_path, capsys):
    from io import BytesIO
    from pathlib import Path
    from zipfile import ZipFile
    from PIL import Image
    from core.utils import get_project_path
    from story.presentation_manifest import save_manifest_to_root
    from story.routes_presentation import get_current_user, presentation_router

    root = Path(get_project_path("7", "demo"))
    folder = root / "assets/presentation/references"
    folder.mkdir(parents=True)
    (root / "世界观.txt").write_text("渡口", encoding="utf8")
    assets = {}
    for number, name in enumerate(("ink", "face")):
        path = folder / (name + ".png")
        Image.new("RGB", (2, 2), (number, 0, 0)).save(path)
        assets[name] = {"id": name, "type": "scene_reference", "path": path.relative_to(root).as_posix()}
    save_manifest_to_root(str(root), {"assets": assets})
    job = {"assetType": "background", "prompt": "雨", "referenceAssets": [
        {"assetId": "face", "role": "scene"}, {"assetId": "ink", "role": "style"}]}
    app = FastAPI()
    app.include_router(presentation_router)
    app.dependency_overrides[get_current_user] = lambda: {"user_id": "7"}
    with TestClient(app) as client:
        def export(task):
            brief = client.post("/api/presentation/demo/art-brief", json=task)
            assert brief.status_code == 200
            return {"job": task, "expected": brief.json()}

        url = "/api/presentation/demo/art-package/download"
        payload = export(job)
        assert client.post(url, json={**payload, "outputFiles": ["sprite-0-02.png"]}).status_code == 400
        (root / "chr/characters.json").write_text(json.dumps({"0": {"name": "灯"}}), encoding="utf8")
        sprite = export({"assetType": "character_sprite", "prompt": "披肩", "characterIds": ["0"]})
        files = ["sprite-0-02.png", "sprite-0-04.png"]
        for invalid in ([], files * 2, ["sprite-1-01.png"], ["../sprite-0-01.png"], ["sprite-0-05.png"]):
            assert client.post(url, json={**sprite, "outputFiles": invalid}).status_code in (400, 422)
        patch = client.post(url, json={**sprite, "outputFiles": files})
        assert patch.status_code == 200
        repair = tmp_path / "sprite-0-02-04.art.zip"
        repair.write_bytes(patch.content)
        capsys.readouterr()
        assert main(["art", "receive", "--file", str(repair), "--json"]) == 0
        missing = json.loads(capsys.readouterr().out)["data"]["brief"]
        assert missing["format"] == "sparkarc.art.v2" and missing["outputFiles"] == files
        previews = client.post("/api/presentation/demo/art-package/preview", json=payload).json()
        assert len(previews) == 2 and all(item["png"] for item in previews)
        payload["digests"] = [item["digest"] for item in previews]
        response = client.post(url, json=payload)
        assert response.status_code == 200
        bundle = tmp_path / "SparkArc.art.zip"
        bundle.write_bytes(response.content)
        target = tmp_path / "art"
        command = ["art", "receive", "--file", str(bundle), "--json"]
        capsys.readouterr()
        assert main(command) == 0
        check = json.loads(capsys.readouterr().out)["data"]
        assert "outputFiles" not in check["brief"] and check["brief"]["format"] == "sparkarc.art.v1"
        assert not check["extracted"] and "渡口" not in str(check)
        assert main(command + ["--output", str(target)]) == 0
        result = json.loads(capsys.readouterr().out)["data"]
        assert result["extracted"] and result["brief"] == check["brief"]
        assert main(command + ["--output", str(target)]) == 2
        assert (target / "prompt.txt").read_text(encoding="utf8") == payload["expected"]["prompt"]
        with ZipFile(BytesIO(response.content)) as archive:
            refs = json.loads(archive.read("brief.json"))["references"]
            assert len(refs) == 2
            for i, (ref, item) in enumerate(zip(refs, payload["expected"]["references"]), 1):
                assert ref == {"file": f"references/{i:02d}.png", "role": item["role"]}
                assert archive.read(ref["file"]) == (folder / (item["assetId"] + ".png")).read_bytes()
                assert (target / ref["file"]).read_bytes() == archive.read(ref["file"])
            assert archive.read("prompt.txt").decode() == payload["expected"]["prompt"]
        with ZipFile(bundle, "a") as archive:
            archive.writestr("../private.txt", "越界")
        assert main(command + ["--output", str(tmp_path / "bad")]) == 2
        assert not (tmp_path / "bad").exists() and not (tmp_path / "private.txt").exists()
        original = (folder / "ink.png").read_bytes()
        Image.new("RGB", (3, 2), "blue").save(folder / "ink.png")
        assert client.post(url, json=payload).status_code == 409
        (folder / "ink.png").write_bytes(original)
        (root / "世界观.txt").write_text("雪山", encoding="utf8")
        assert client.post(url, json=payload).status_code == 409
        (folder / "ink.png").unlink()
        assert client.post(url, json={**export(job), "digests": payload["digests"]}).status_code == 400
        plain = export({"assetType": "background", "prompt": "雨", "useReferences": False})
        with ZipFile(BytesIO(client.post(url, json=plain).content)) as archive:
            assert set(archive.namelist()) == {"brief.json", "prompt.txt"}
        app.dependency_overrides[get_current_user] = lambda: {"user_id": "8"}
        assert client.post(url, json=payload).status_code == 400


def test_story_context_and_native_readers_share_project_evidence(api, tmp_path, capsys):
    from pathlib import Path
    from core.character_relations import RELATIONS_FILENAME
    from story.presentation_manifest import save_manifest_to_root
    from agents.story_memory import StoryMemoryFacade

    root = Path(ensure_project_directory("7", "demo"))
    for name in ("世界观", "梗概", "节拍表"):
        (root / (name + ".txt")).write_text(name + "里有灯塔", encoding="utf8")
    (root / "chr/characters.json").write_text(json.dumps({
        "1": {"name": "阿澄", "content": "守灯人"}, "2": {"name": "阿澄", "content": "收信人"},
    }), encoding="utf8")
    (root / RELATIONS_FILENAME).write_text(json.dumps([
        {"source": "1", "target": "2", "relation": "笔友"},
    ]), encoding="utf8")
    save_manifest_to_root(str(root), {"assets": {
        "tower": {"type": "background", "title": "塔", "path": "private", "prompt": "private"},
        "face": {"type": "character_sprite", "title": "肖像", "characterId": "2", "expression": "笑"},
    }})
    StoryMemoryFacade("7", "demo").save_state({"character_states": {
        "阿澄": {"name": "阿澄", "last_seen_title": "最后的航灯"},
    }})

    def dispatch(request):
        return api.post(request.url.path, json=json.loads(request.content),
                        headers={"Authorization": request.headers["authorization"]})

    def cli(group, verb, *args):
        assert main([group, verb, "--project", "demo", "--json", *args], transport=httpx.MockTransport(dispatch)) == 0
        return json.loads(capsys.readouterr().out)["data"]

    for group, tool in [("worldview", "read_worldview"), ("synopsis", "read_synopsis"),
                        ("beats", "read_beat_sheet"), ("character", "read_character")]:
        def native():
            current_user_id.set("7")
            return invoke_langchain_tool(tool, "demo", {"character_name": "阿澄"} if group == "character" else {})

        text = cli(group, "read", *(["--character-name", "阿澄"] if group == "character" else []))
        assert text == contextvars.Context().run(native)
        if group != "character":
            assert "灯塔" in text
            continue
        assert "同名" in text and "1" in text and "2" in text
        assert "守灯人" not in text and "收信人" not in text
        for cid, role in (("1", "守灯人"), ("2", "收信人")):
            selected = cli(group, "read", "--character-name", "阿澄", "--character-id", cid)
            def by_id():
                current_user_id.set("7")
                return invoke_langchain_tool(tool, "demo", {"character_name": "阿澄", "character_id": cid})
            assert selected == contextvars.Context().run(by_id)
            assert role in selected and "笔友" in selected and "阿澄（1） → 阿澄（2）" in selected
        wrong = cli(group, "read", "--character-name", "其他人", "--character-id", "1")
        assert "不匹配" in wrong and "守灯人" not in wrong

    query = tmp_path / "query.json"
    query.write_text(json.dumps({"cast": True, "assets": True, "characters": ["2", "9"],
                                 "limit": 1, "question": "阿澄最近在哪里？", "documents": ["beats"]}), encoding="utf8")
    pack = cli("story", "context", "--input", str(query))
    assert pack["next_cast"] == pack["next_assets"] == 1
    assert pack["characters"][0]["content"] == "收信人" and "笔友" in pack["characters"][0]["relations"][0]
    assert pack["missing_characters"] == ["9"] and "最后的航灯" in pack["memory"]
    assert pack["assets"][0]["character_id"] == "2" and pack["documents"] == {"beats": "节拍表里有灯塔"}
    context = tmp_path / "context.json"
    context.write_text(json.dumps(pack), encoding="utf8")
    plan = tmp_path / "review.json"
    plan.write_text(json.dumps({"notes": [{"scene": "对岸", "route": "sister", "reason": "靠岸时点灯",
        "references": [{"kind": "character", "character_id": "2", "quote": "收信人"},
                       {"kind": "relation", "character_id": "2", "quote": "笔友"},
                       {"kind": "beats", "quote": "灯塔"}]}]}), encoding="utf8")
    folder = Path(__file__).resolve().parents[3] / "presenter/Portable/examples/ferry"
    brief = tmp_path / "review.handoff.json"
    assert main(["game", "handoff", "--input", str(plan), "--context", str(context),
                 "--source", str(folder), "--output", str(brief), "--json"]) == 0
    capsys.readouterr()
    raw = brief.read_text(encoding="utf8")
    assert "收信人" not in raw and "最后的航灯" not in raw and "笔友" not in raw
    refs = json.loads(raw)["review"]["notes"][0]["references"]
    assert [item["kind"] for item in refs] == ["character", "relation", "beats"]
    assert refs[0]["character_id"] == "2"
    query.write_text(json.dumps({"assets": True, "offset": 1}), encoding="utf8")
    page = cli("story", "context", "--input", str(query))
    assert page["assets"][0]["id"] == "tower" and "private" not in json.dumps(page)
    assert page["next_assets"] is None and not page["cast"] and not page["memory"]
    assert page["missing_sprites"] is None

    from mcp_server.spark_control.server import read_story_context
    from story.context_pack import ContextQuery
    from story.routes_presentation import _missing_character_sprites

    def gaps(user):
        current_user_id.set(user)
        return json.loads(read_story_context("demo", ContextQuery(missing_sprites=True, limit=1)))

    query.write_text('{"missing_sprites":true,"limit":1}', encoding="utf8")
    first = cli("story", "context", "--input", str(query))
    assert first == contextvars.Context().run(gaps, "7")
    assert first["missing_sprites"] == _missing_character_sprites("7", "demo") == [{"id": "1", "name": "阿澄"}]
    assert not first["assets"] and not first["characters"] and first["next_missing_sprites"] is None
    from agents.agent_tools import get_tools_for_agent
    from core.request_context import set_agent_context

    def director_gaps(user, offset=0):
        set_agent_context(user, "demo")
        tools = get_tools_for_agent("agent_director", user)
        tool = next(item for item in tools if item.name == "list_missing_sprites")
        return json.loads(tool.invoke({"offset": offset}))

    assert contextvars.Context().run(director_gaps, "7") == {
        "missing_sprites": first["missing_sprites"], "next_missing_sprites": None,
    }
    other = Path(ensure_project_directory("8", "demo"))
    (other / "chr/characters.json").write_text(json.dumps({"0": {"name": "灯", "content": ""}}), encoding="utf8")
    assert contextvars.Context().run(gaps, "8")["missing_sprites"] == [{"id":"0","name":"灯"}]
    save_manifest_to_root(str(root), {"assets": {"legacy": {"type": "character_sprite", "characterId": "阿澄"}}})
    assert [row["id"] for row in _missing_character_sprites("7", "demo")] == ["1", "2"]
    assert contextvars.Context().run(director_gaps, "8")["missing_sprites"] == [{"id":"0","name":"灯"}]
    assert contextvars.Context().run(gaps, "7")["next_missing_sprites"] == 1
    query.write_text('{"missing_sprites":true,"offset":1}', encoding="utf8")
    second = cli("story", "context", "--input", str(query))["missing_sprites"]
    assert contextvars.Context().run(director_gaps, "7", 1)["missing_sprites"] == second == [{"id":"2","name":"阿澄"}]


def test_story_context_route_isolation_and_read_only(api):
    from pathlib import Path
    from core.text_revision import read_text_snapshot

    root = Path(ensure_project_directory("7", "demo"))
    path = next((root / "stories").glob("*.arc"))
    def call(**query):
        return api.post("/api/commands/v1/story.context", headers={"Authorization": "test-only"},
                        json={"project": "demo", "args": {"input": query}})

    route = {"path": path.name, "recording": {
        "format": "sparkarc.route.v1", "revision": read_text_snapshot(path).revision, "steps": [],
        "notes": [{"character": "阿澄", "fact": "信", "address": [0, 0], "kind": "learns", "basis": "看见邮戳"}],
    }}
    assert "看见邮戳" not in call(route=route).json()["data"]["memory"]
    route["recording"]["writing_scope"] = "current"
    assert "看见邮戳" in call(route=route).json()["data"]["memory"]
    assert call(route=route, question="全项目").status_code == 400
    assert call(route=route, missing_sprites=True).status_code == 400
    assert call(cast=True, user_id="8").status_code == 400
    path.write_text("# 开端\n[旁白]\n新版本", encoding="utf8")
    assert call(route=route).status_code == 400
    (root / "chr/characters.json").unlink()
    assert call(cast=True).json()["data"]["cast"] == []
    assert not (root / "chr/characters.json").exists() and not (root / ".story_memory").exists()


def test_cli_mcp_same_scene(api, capsys):
    def dispatch(request):
        return api.post(request.url.path, json=json.loads(request.content),
                        headers={"Authorization": request.headers["authorization"]})

    transport = httpx.MockTransport(dispatch)
    assert main(["project", "list", "--json"], transport=transport) == 0
    assert json.loads(capsys.readouterr().out)["data"] == ["demo"]
    assert main(["scene", "read", "--project", "demo", "--chapter-index", "0",
                 "--scene-index", "0", "--json"], transport=transport) == 0
    content = json.loads(capsys.readouterr().out)["data"]

    def mcp():
        current_user_id.set("7")
        return invoke_langchain_tool("read_chapter_scene", "demo", {"chapter_index": 0, "scene_index": 0})

    assert content == contextvars.Context().run(mcp)
    assert "样例正文 7" in content and "样例正文 8" not in content


@pytest.mark.parametrize("project,args,status", [
    ("demo", {"chapter_index": 0, "user_id": "8"}, 400),
    ("../demo", {"chapter_index": 0}, 400),
    ("absent", {"chapter_index": 0}, 404),
    ("demo", {}, 400),
    ("demo", {"chapter_index": -1}, 400),
])
def test_reject_invalid_request(api, project, args, status):
    url = "/api/commands/v1/scene.read"
    payload = {"project": project, "args": args}
    assert api.post(url, json=payload).status_code == 401
    result = api.post(url, json=payload, headers={"Authorization": "test-only"})
    assert result.status_code == status
    assert result.json()["status"] == "error"


def test_schema_offline_and_remote_plaintext_denied(monkeypatch, capsys):
    monkeypatch.setenv("SPARKARC_URL", "http://example.invalid")
    assert main(["schema", "scene.read"]) == 0
    assert json.loads(capsys.readouterr().out)["input"]["required"] == ["chapter_index"]
    assert main(["project", "list", "--json"]) == 2
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "invalid_request"

@pytest.mark.parametrize("name", ["check.route", "skill.install"])
def test_local_bundle_never_exposed_to_http(api, name):
    result = api.post("/api/commands/v1/" + name, json={"args": {}},
                      headers={"Authorization": "test-only"})
    assert result.status_code == 404


def test_speaker_edits_are_author_only_and_revision_bound(api):
    from core.auth import get_current_user
    from core.text_revision import read_text_snapshot
    from story.file_naming import resolve_manuscript
    from story.routes_changes import router as review_router

    api.app.include_router(review_router)
    url = "/api/changes/demo/speaker-edits"
    path = resolve_manuscript("7", "demo", "开端.arc")
    snapshot = read_text_snapshot(path)
    payload = dict(request_id="voice-1", path="开端.arc", base=snapshot.revision, speaker="旁白",
                   lines=[dict(scene_index=0, scene="开端", ordinal=0, choices=[],
                               search="样例正文 7", replacement="天黑了")])
    assert api.post(url, json=payload, headers={"Authorization": "test-only"}).status_code == 401
    api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "8"}
    assert api.post(url, json=payload).status_code == 409
    api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "7"}
    from pathlib import Path
    from core.text_revision import read_manuscript_snapshot
    _, unit_id = read_manuscript_snapshot("7", "demo", path)
    assert unit_id
    assert api.post(url, json=dict(payload, unit_id=unit_id)).status_code == 404
    assert api.post(url, json=payload).json()["status"] == "pending"
    exact = dict(payload, path=Path(path).name, request_id="voice-2")
    assert api.post(url, json=dict(exact, unit_id="0" * 64)).status_code == 404
    item = api.post(url, json=dict(exact, unit_id=unit_id)).json()
    assert item["source"] == "author" and item["status"] == "pending"
    assert read_text_snapshot(path).revision == snapshot.revision


def test_replay_edit_is_author_only_and_revision_bound(api):
    from core.auth import get_current_user
    from core.text_revision import read_text_snapshot
    from story.file_naming import resolve_manuscript
    from story.routes_changes import router as review_router

    api.app.include_router(review_router)
    url = "/api/changes/demo"
    snapshot = read_text_snapshot(resolve_manuscript("7", "demo", "开端.arc"))
    payload = {"request_id": "manual-1", "path": "开端.arc", "base": snapshot.revision,
               "steps": [], "address": [0, 0], "search": "样例正文 7", "replacement": "天黑了"}
    assert api.post(url + "/replay-edit", json=payload, headers={"Authorization": "test-only"}).status_code == 401
    api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "8"}
    assert api.post(url + "/replay-edit", json=payload).status_code == 409
    api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "7"}
    item = api.post(url + "/replay-edit", json=payload).json()
    assert item["source"] == "author" and item["status"] == "pending"
    assert api.get(url).json()["items"] == [item]


def test_change_review_flow(api, tmp_path, capsys):
    from core.auth import get_current_user
    from story.routes_changes import router as review_router

    api.app.include_router(review_router)
    base = "/api/changes/demo"
    assert api.get(base, headers={"Authorization": "test-only"}).status_code == 401
    api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "7"}

    def dispatch(request):
        return api.post(request.url.path, json=json.loads(request.content),
                        headers={"Authorization": request.headers["authorization"]})

    def run(*args, code=0):
        assert main(["change", *args, "--project", "demo", "--json"],
                    transport=httpx.MockTransport(dispatch)) == code
        result = json.loads(capsys.readouterr().out)
        return result.get("data", result.get("error"))

    inspect = ("inspect", "--path", "开端.arc")
    assert run(*inspect, code=3)["code"] == "permission_denied"
    assert api.post(base + "/access", json={"enabled": True}).is_success
    snapshot = run(*inspect)
    assert "样例正文 7" in snapshot["content"]
    proposal = dict(path="开端.arc", base=snapshot["revision"], edits=[
        dict(search="样例", replacement="新版"), dict(search="正文", replacement="对白")])
    file = tmp_path / "input.json"
    file.write_text(json.dumps(proposal))
    submit = ("propose", "--request-id", "abc", "--input", str(file))
    assert run(*submit, "--dry-run")["status"] == "preview"
    assert api.get(base).json()["total"] == 0
    current = api.get(base + "/activity").json()
    assert current["enabled"] and not current["mcp_enabled"]
    pending = run(*submit)
    assert pending["status"] == "pending"
    fresh = api.get(base + "/activity").json()
    assert set(fresh) == {"cursor", "enabled", "mcp_enabled"} and fresh["cursor"] != current["cursor"]
    assert fresh["cursor"] == api.get(base + "?include_activity=true").json()["cursor"]
    other_page = api.get(base + "?offset=10&pinned=abc").json()
    assert other_page["pages"] == {"abc": 1} and other_page["pinned"][0]["digest"] == pending["digest"]
    comparison = base + "/compare/abc?digest=" + pending["digest"]
    assert "current" not in pending and "original" not in pending
    assert "新版对白" in api.get(comparison).json()["candidate"]
    preview = api.get(comparison + "&selected=1").json()
    assert preview["selected"] == [1] and "样例对白" in preview["candidate"]
    assert preview["impact"]["lines"] == 1 and preview["current"] == snapshot["content"]
    api.app.dependency_overrides.clear()
    assert api.get(comparison, headers={"Authorization": "test-only"}).status_code == 401
    api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "7"}
    assert run(*submit) == pending
    assert fresh == api.get(base + "/activity").json()
    assert run(*inspect) == snapshot
    api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "8"}
    assert api.get(base).json()["total"] == 0
    assert api.get(comparison).status_code == 404
    decision = dict(request_id="abc", digest=pending["digest"], action="apply", selected=[1])
    assert api.post(base + "/decision", json=decision).status_code == 404
    api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "7"}
    assert api.post(base + "/decision", json=decision).json()["status"] == "committed"
    assert api.post(base + "/decision", json=decision).json()["status"] == "committed"
    assert fresh != api.get(base + "/activity").json()
    assert "样例对白 7" in run(*inspect)["content"]
    compared = api.get(comparison).json()
    assert compared["candidate"] == compared["current"] and "样例对白" in compared["current"]
    assert not compared["stale"]
    assert run("status", "--request-id", "abc")["status"] == "committed"
    assert run("propose", "--request-id", "def", "--input", str(file), code=5)["code"] == "conflict"
    reverse = api.post(base + "/decision", json={**decision, "action": "reverse"}).json()
    assert reverse["status"] == "pending"
    decision.update(request_id=reverse["request_id"], digest=reverse["digest"], selected=[0])
    assert api.post(base + "/decision", json=decision).json()["status"] == "committed"
    assert run(*inspect)["content"] == snapshot["content"]
    assert api.post(base + "/access", json={"enabled": False}).is_success
    assert run("status", "--request-id", "abc", code=3)["code"] == "permission_denied"


def test_search_shows_only_the_matching_arc_branch(api, capsys):
    from pathlib import Path
    from core.auth import get_current_user
    from core.utils import get_project_path
    from mcp_server.spark_control.server import search_manuscripts
    from story.routes_files import files_router

    story = Path(get_project_path("7", "demo")) / "stories" / "渡口.arc"
    story.write_text("""# 渡口
@intro 旧信沉在水下

[林]
把旧信给我
<choice>
<opt text="藏起旧信">
[青]
🌧旧信在家
</opt>
<opt text="离开">
[灯]
🌧旧信在家
</opt>
</choice>
# 次日
[旁白]
旧信不见了""", encoding="utf8")
    api.app.include_router(files_router)
    api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "7"}
    query = {"query": "旧信", "scope": "arc", "limit": 4}
    first = api.post("/api/story-search/demo", json=query).json()
    intro, speaker, option, left = first["items"]
    assert intro["arc"]["kind"] == "intro"
    assert speaker["arc"]["ordinal"] == 0 and speaker["arc"]["speaker"] == "林"
    assert option["arc"]["kind"] == "option"
    assert left["arc"]["choices"] == ["藏起旧信"] and left["arc"]["speaker"] == "青"
    assert left["before"] == "🌧" and left["after"] == "在家"
    cursor = first["next_cursor"]
    assert cursor
    second = api.post("/api/story-search/demo", json={**query, "cursor": cursor}).json()

    def mcp():
        current_user_id.set("7")
        return json.loads(search_manuscripts("demo", cursor=cursor, **query))

    def dispatch(request):
        return api.post(request.url.path, json=json.loads(request.content),
                        headers={"Authorization": request.headers["authorization"]})

    assert main(["work", "search", "--project", "demo", "--query", "旧信", "--scope", "arc",
                 "--cursor", cursor, "--limit", "4", "--json"], transport=httpx.MockTransport(dispatch)) == 0
    assert second == json.loads(capsys.readouterr().out)["data"] == contextvars.Context().run(mcp)
    right, end = second["items"]
    assert right["arc"]["choices"] == ["离开"] and right["arc"]["speaker"] == "灯"
    assert right["arc"]["ordinal"] == 2 and right["offset"] == right["arc"]["start"] + 1
    assert right["before"] == "🌧" and right["after"] == "在家"
    assert end["arc"]["scene"] == "次日" and end["arc"]["ordinal"] == 0


def test_search_crosses_empty_windows_without_losing_skips_or_next_cursor(api, capsys):
    from pathlib import Path
    from core.auth import get_current_user
    from core.utils import get_project_path
    from mcp_server.spark_control.server import search_manuscripts
    from story.routes_files import files_router
    from story.work_inventory import inventory

    stories = Path(get_project_path("7", "demo")) / "stories"
    for number in range(105):
        (stories / f"远行{number:03}.md").write_text("海风", encoding="utf8")
    ordered = inventory("7", "demo", offset=0, limit=110).items
    (stories / ordered[3].path).write_bytes(b"\xff")
    for n in (55, 102):
        (stories / ordered[n].path).write_text("旧灯塔", encoding="utf8")

    api.app.include_router(files_router)
    api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "7"}
    query = {"query": "旧灯塔", "scope": "novel"}
    def search(**args):
        return api.post("/api/story-search/demo", json={**query, **args}).json()

    first = search()
    assert not first["items"] and first["next_cursor"] == "50:0"
    found = search(windows=3)
    assert found["next_cursor"] == "100:0" and found["skipped"] == [ordered[3].path]
    assert [hit["path"] for hit in found["items"]] == [ordered[55].path]
    assert search(windows=3, cursor=found["next_cursor"])["items"][0]["path"] == ordered[102].path
    hit = found["items"][0]
    cutoff = f"{hit['unit_id']}:{hit['revision']}:0"
    bounded = search(windows=3, before=cutoff)
    assert not bounded["items"] and not bounded["next_cursor"]

    def mcp():
        current_user_id.set("7")
        return json.loads(search_manuscripts("demo", windows=3, **query))

    def dispatch(request):
        return api.post(request.url.path, json=json.loads(request.content),
                        headers={"Authorization": request.headers["authorization"]})

    assert main(["work", "search", "--project", "demo", "--query", "旧灯塔", "--scope", "novel",
                 "--windows", "3", "--json"], transport=httpx.MockTransport(dispatch)) == 0
    assert found == json.loads(capsys.readouterr().out)["data"] == contextvars.Context().run(mcp)


def test_search_pages_literal_visible_body_across_cli_and_mcp(api, capsys):
    from pathlib import Path
    from core.utils import get_project_path
    from mcp_server.spark_control.server import search_manuscripts

    stories = Path(get_project_path("7", "demo")) / "stories"
    (stories / "旧稿.md").write_text("<conception>隐藏内容</conception>\n灯[1]。\n🌧灯[1]。", encoding="utf-8")
    (stories / "附录.arc").write_text("# 附录\n[旁白]\n晨光\n<Conception>\n[旁白]\n隐藏内容", encoding="utf-8")
    (stories / ".私稿.md").write_text("灯[1]。", encoding="utf-8")
    (stories / "损坏.md").write_bytes(bytes([255]))
    before = {p: p.stat().st_mtime_ns for p in stories.iterdir()}

    def dispatch(request):
        return api.post(request.url.path, json=json.loads(request.content),
                        headers={"Authorization": request.headers["authorization"]})

    def page(cursor="0:0"):
        assert main(["work", "search", "--project", "demo", "--query", "灯[1]", "--limit", "1",
                     "--cursor", cursor, "--json"], transport=httpx.MockTransport(dispatch)) == 0
        return json.loads(capsys.readouterr().out)["data"]

    def mcp(owner, query, scope="all"):
        current_user_id.set(owner)
        return json.loads(search_manuscripts("demo", query, scope=scope, limit=1))

    first = page()
    from core.auth import get_current_user
    from story.routes_files import files_router

    api.app.include_router(files_router)
    api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "7"}
    desk = api.post("/api/story-search/demo", json={"query": "灯[1]", "limit": 1})
    assert first == desk.json() == contextvars.Context().run(mcp, "7", "灯[1]")
    assert first["items"][0]["matched"] == "灯[1]" and "隐藏内容" not in str(first)
    second = page(first["next_cursor"])
    hit = second["items"][0]
    assert (hit["path"], hit["line"], hit["column"]) == ("旧稿.md", 2, 2)
    assert len(hit["revision"]) == 64
    assert second["next_cursor"] is None
    assert "损坏.md" in first["skipped"] + second["skipped"]
    boundary = f"{hit['unit_id']}:{hit['revision']}:{hit['offset']}"
    params = dict(query="灯[1]", scope="novel", before=boundary)
    assert main(["work", "search", "--project", "demo", "--query", "灯[1]", "--scope", "novel",
                 "--before", boundary, "--json"], transport=httpx.MockTransport(dispatch)) == 0
    limited = json.loads(capsys.readouterr().out)["data"]
    assert limited == api.post("/api/story-search/demo", json=params).json()

    def read_before():
        current_user_id.set("7")
        return json.loads(search_manuscripts("demo", **params))

    assert limited == contextvars.Context().run(read_before)
    assert len(limited["items"]) == 1 and limited["items"][0]["after"] == "。\n🌧"
    assert limited["next_cursor"] is None
    assert api.post("/api/story-search/demo", json={**params, "before": boundary.replace(hit["revision"], "0"*64)}).status_code == 400
    assert api.post("/api/story-search/demo", json={**params, "scope": "all"}).status_code == 400
    assert contextvars.Context().run(mcp, "7", "隐藏内容")["items"] == []
    assert contextvars.Context().run(mcp, "7", "正文", "arc")["items"][0]["after"] == " 7"
    assert contextvars.Context().run(mcp, "7", "正文", "novel")["items"] == []
    assert contextvars.Context().run(mcp, "8", "灯[1]")["items"] == []
    assert "error" in contextvars.Context().run(mcp, None, "正文")
    assert "error" in contextvars.Context().run(mcp, "7", "   ")
    assert before == {p: p.stat().st_mtime_ns for p in stories.iterdir()}

    from mcp_server.spark_control.server import locate_novel_passage

    (stories / "旧稿.md").rename(stories / "新章.md")
    assert main(["work", "passage", "--project", "demo", "--unit-id", hit["unit_id"],
                 "--body-digest", hit["body_digest"], "--offset", str(hit["offset"]),
                 "--length", str(len(hit["matched"])), "--json"], transport=httpx.MockTransport(dispatch)) == 0
    location = json.loads(capsys.readouterr().out)["data"]

    def locate():
        current_user_id.set("7")
        return json.loads(locate_novel_passage("demo", hit["unit_id"], hit["body_digest"],
                                               hit["offset"], len(hit["matched"])))

    assert location == contextvars.Context().run(locate)
    assert location["path"] == "新章.md" and location["status"] == "verified"
    assert location["line"] == location["column"] == 2
    assert hit["matched"] not in str(location)


def test_mixed_inventory_is_read_only_and_scoped(api, capsys):
    from pathlib import Path
    from core.utils import get_project_path
    from mcp_server.spark_control.server import list_manuscripts

    root = Path(get_project_path("7", "demo"))
    stories = root / "stories"
    (stories / "开端.md").write_text("不应返回正文", encoding="utf-8")
    (stories / ".草稿.md").write_text("隐藏", encoding="utf-8")
    (stories / "old.json").write_text("{}")
    before = {p: p.stat().st_mtime_ns for p in root.rglob("*")}

    def dispatch(request):
        return api.post(request.url.path, json=json.loads(request.content),
                        headers={"Authorization": request.headers["authorization"]})

    def page(offset):
        assert main(["work", "list", "--project", "demo", "--limit", "1", "--offset", str(offset), "--json"],
                    transport=httpx.MockTransport(dispatch)) == 0
        return json.loads(capsys.readouterr().out)["data"]

    first = page(0)
    assert first["novel_count"] == first["arc_count"] == first["next_offset"] == 1
    second = page(first["next_offset"])
    assert second["next_offset"] is None
    assert first["workspace_mode"] == "script"
    items = first["items"] + second["items"]
    assert {i["format"] for i in items} == {"arc", "novel"}
    assert all(i["title"] == "开端" and not Path(i["path"]).is_absolute() for i in items)
    assert "不应返回正文" not in str(items)

    def mcp(owner):
        current_user_id.set(owner)
        return json.loads(list_manuscripts("demo"))

    assert contextvars.Context().run(mcp, "7")["items"] == items
    assert contextvars.Context().run(mcp, "8")["novel_count"] == 0
    assert "error" in contextvars.Context().run(mcp, None)
    assert {p: p.stat().st_mtime_ns for p in root.rglob("*")} == before


def test_unit_lookup_after_save_move_copy_and_recreation(api, capsys):
    from pathlib import Path
    from core.text_revision import commit_text, read_text_snapshot
    from core.utils import get_project_stories_path
    from mcp_server.spark_control.server import list_manuscripts
    from story.file_naming import batch_copy_story_files, batch_rename_story_files, rebuild_story_filename

    def dispatch(request):
        return api.post(request.url.path, json=json.loads(request.content),
                        headers={"Authorization": request.headers["authorization"]})

    def listing(*args):
        assert main(["work", "list", "--project", "demo", "--json", *args],
                    transport=httpx.MockTransport(dispatch)) == 0
        return json.loads(capsys.readouterr().out)["data"]

    def mcp(user, key):
        current_user_id.set(user)
        return json.loads(list_manuscripts("demo", unit_id=key))

    root = Path(get_project_stories_path("7", "demo"))
    first = listing()
    key = first["items"][0]["unit_id"]
    source = root / first["items"][0]["path"]
    for text in ["改稿", "再改稿"]:
        commit_text(str(source), text, expected=read_text_snapshot(str(source)).revision)
        assert listing()["items"][0]["unit_id"] == key
    target = root / "新卷" / rebuild_story_filename(source.name, display_name="尾声", order=8, chapter_num=3)
    target.parent.mkdir()
    batch_rename_story_files([(str(source), str(target))], stories_path=str(root))
    batch_copy_story_files([(str(target), str(source))], stories_path=str(root))
    found = listing("--unit-id", key)
    assert found == contextvars.Context().run(mcp, "7", key)
    assert found["project_instance"] == first["project_instance"]
    assert found["arc_count"] == 1 and found["items"][0]["path"] == target.relative_to(root).as_posix()
    assert main(["work", "inspect", "--project", "demo", "--unit-id", key, "--json"],
                transport=httpx.MockTransport(dispatch)) == 0
    report = json.loads(capsys.readouterr().out)["data"]
    assert report["unit_id"] == key and report["path"] == found["items"][0]["path"]
    assert api.post("/api/commands/v1/work.inspect", headers={"Authorization": "test-only"},
                    json={"project": "demo", "args": {"path": source.name, "unit_id": key}}).status_code == 404
    assert contextvars.Context().run(mcp, "8", key)["items"] == []
    assert len({item["unit_id"] for item in listing()["items"]}) == 2
    target.unlink()
    commit_text(str(target), "再改稿", expected="")
    assert not listing("--unit-id", key)["items"]


def test_arc_cut_preserves_sources_and_rejects_wrong_jump_or_revision(api, capsys, tmp_path):
    from io import BytesIO
    from pathlib import Path
    from zipfile import ZipFile

    from core.auth import get_current_user
    from core.utils import get_project_stories_path
    from mcp_server.spark_control.server import preview_arc_recut
    from story.arc_recut import ArcCutPlan
    from story.game_package import compile_package
    from story.routes_manuscript import router as manuscript_router
    from story.work_inventory import inventory

    root = Path(get_project_stories_path("7", "demo"))
    ref = "b" * 32
    a, b = root / "上.arc", root / "下.arc"
    a.write_text(f'# 夜\n@ref scene {ref}\n<conception>\n# 秘密\n</conception>\n[旁白]\n海风\n'
                 '<choice>\n<opt text="进">\n[旁白]\n雨\n@next 塔\n</opt>\n</choice>\n# 塔\n[旁白]\n夜色\n@next 岸',
                 encoding="utf8")
    b.write_text("# 岸\n[旁白]\n天明\n@act light:dawn\n# 塔\n[旁白]\n另一座塔", encoding="utf8")
    original = [a.read_bytes(), b.read_bytes()]
    api.app.include_router(manuscript_router)
    owner = {"user_id": "7"}
    api.app.dependency_overrides[get_current_user] = lambda: owner
    units = {item.path: item.unit_id for item in inventory("7", "demo", offset=0, limit=20).items}
    url = "/api/manuscript/demo/arc-recut"

    def picks(path):
        response = api.get("/api/manuscript/demo/arc-scenes/" + units[path.name])
        assert response.status_code == 200, response.text
        return [{k: row[k] for k in ("unit_id", "revision", "scene_index")} for row in response.json()]

    night, tower = picks(a)
    shore, other = picks(b)
    for selected, code in (([night], "missing"), ([night, other], "replaced"), ([tower, other], "duplicate")):
        report = api.post(url, json={"scenes": selected}).json()
        assert not report["digest"] and code in {issue["code"] for issue in report["issues"]}
    plan = {"scenes": [night, tower, shore]}
    spec = tmp_path / "cut.json"
    spec.write_text(json.dumps(plan))

    def dispatch(request):
        return api.post(request.url.path, json=json.loads(request.content),
                        headers={"Authorization": request.headers["authorization"]})

    def via_mcp():
        current_user_id.set("7")
        return json.loads(preview_arc_recut("demo", ArcCutPlan(**plan)))

    assert main(["script", "recut", "--project", "demo", "--input", str(spec), "--json"],
                transport=httpx.MockTransport(dispatch)) == 0
    report = json.loads(capsys.readouterr().out)["data"]
    assert report == contextvars.Context().run(via_mcp) == api.post(url, json=plan).json()
    assert report["issues"] == [{"code": "joined", "scene": "塔", "target": "岸"}]
    assert "秘密" not in str(report) and "海风" not in str(report)
    assert report["scenes"][0]["ref_id"] == ref and report["scenes"][1]["start"] == 15
    download = url + "?digest=" + report["digest"]
    result = api.post(download, json=plan)
    assert result.status_code == 200
    with ZipFile(BytesIO(result.content)) as archive:
        assert json.loads(archive.read("sources.json")) == report
        source = archive.read("story.arc").decode()
        assert "秘密" not in source and "海风" in source and "另一座塔" not in source
        assert source.splitlines()[report["scenes"][2]["output_line"] - 1] == "# 岸"
        package, _ = compile_package(source)
        assert package.source_map.source_revision == report["digest"]
        (tmp_path / "story.arc").write_bytes(archive.read("story.arc"))
        (tmp_path / "sources.json").write_bytes(archive.read("sources.json"))
    (tmp_path / "game.json").write_text(package.model_dump_json(), encoding="utf8")
    (tmp_path / "actions.json").write_text('{"schema":"sparkarc.game.actions@1","actions":[]}')
    check = ["game", "check", "--package", str(tmp_path / "game.json"), "--manifest", str(tmp_path / "actions.json"),
             "--source", str(tmp_path / "story.arc"), "--origins", str(tmp_path / "sources.json"), "--json"]
    assert main(check) == 5
    issue, = json.loads(capsys.readouterr().out)["data"]["issues"]
    assert issue["code"] == "missing_action" and issue["origin"] == {**shore, "line": 4}
    assert issue["source_line"] == report["scenes"][2]["output_line"] + 3
    report["scenes"][2]["output_line"] += 1
    (tmp_path / "sources.json").write_text(json.dumps(report))
    assert main(check) == 5
    issues = json.loads(capsys.readouterr().out)["data"]["issues"]
    assert "origins_mismatch" in {i["code"] for i in issues} and all(not i.get("origin") for i in issues)
    assert [a.read_bytes(), b.read_bytes()] == original
    owner["user_id"] = "8"
    assert api.post(download, json=plan).status_code == 409
    owner["user_id"] = "7"
    assert api.post(download, json={"scenes": [shore]}).status_code == 409
    a.write_text("# 夜\n[旁白]\n改稿", encoding="utf8")
    assert api.post(download, json=plan).status_code == 409


def test_recut_preview_and_author_commit_trace_saved_lines(api, capsys, monkeypatch, tmp_path):
    from pathlib import Path
    from core.auth import get_current_user
    from core.text_revision import commit_text, read_text_snapshot
    from core.utils import get_project_stories_path
    from mcp_server.spark_control.server import preview_chapter_recut
    from story.manuscript import RecutPlan
    from story.routes_manuscript import router as manuscript_router
    from story.work_inventory import inventory, inspect_manuscript

    monkeypatch.setattr("core.project_settings.get_workspace_mode", lambda *_: "novel")
    api.app.include_router(manuscript_router)
    owner = {"user_id": "7"}
    api.app.dependency_overrides[get_current_user] = lambda: owner
    root = Path(get_project_stories_path("7", "demo"))
    first, second = root / "A.md", root / "B.md"
    first.write_bytes("<conception>隐私</conception>\n风\n雨\n雪".encode())
    second.write_bytes("潮汐\n月亮".encode())
    units = [entry.unit_id for entry in inventory("7", "demo", offset=0, limit=10).items if entry.format == "novel"]
    plan = {"units": units, "starts": [1, 3], "order": [3, 1]}
    spec = tmp_path / "plan.json"
    spec.write_text(json.dumps(plan))
    url = "/api/manuscript/demo/recut"

    def dispatch(request):
        return api.post(request.url.path, json=json.loads(request.content),
                        headers={"Authorization": request.headers["authorization"]})

    def via_mcp():
        current_user_id.set("7")
        return json.loads(preview_chapter_recut("demo", RecutPlan(**plan)))

    assert main(["novel", "recut", "--project", "demo", "--input", str(spec), "--json"],
                transport=httpx.MockTransport(dispatch)) == 0
    report = json.loads(capsys.readouterr().out)["data"]
    assert report == contextvars.Context().run(via_mcp)
    assert "潮汐" not in str(report) and "approval" not in report["chapters"][0]
    assert [(s["unit_id"], s["start"], s["end"]) for s in report["chapters"][0]["sources"]] == [
        (units[0], 3, 3), (units[1], 1, 2)]
    preview = api.post(url, json={"plan": plan}).json()
    assert preview["chapters"][0]["preview"] == "雪\n潮汐\n月亮" and "隐私" not in str(preview)
    assert not list(root.glob("重编-*"))
    owner["user_id"] = "8"
    assert api.post(url, json={"plan": plan}).status_code == 409
    owner["user_id"] = "7"
    commit_text(str(second), "潮汐\n月光", expected=read_text_snapshot(str(second)).revision)
    assert api.post(url, json={"plan": plan, "approval": preview["approval"]}).status_code == 409
    updated = api.post(url, json={"plan": plan}).json()
    request = {"plan": plan, "approval": updated["approval"]}
    result = api.post(url, json=request).json()
    assert result["committed"] and api.post(url, json=request).status_code == 409
    assert first.read_bytes().decode().endswith("风\n雨\n雪") and second.read_bytes().decode() == "潮汐\n月光"
    unit = result["chapters"][0]["unit_id"]
    assert unit not in units
    output = next((root / result["folder"]).glob("0001*.md"))
    moved = root / "重写.md"
    output.rename(moved)

    def trace():
        return inspect_manuscript("7", "demo", path=None, unit_id=unit, offset=0, limit=10).origin

    assert not trace().edited and [s.unit_id for s in trace().sources] == units
    commit_text(str(moved), "新稿", expected=read_text_snapshot(str(moved)).revision)
    assert trace().edited and trace().sources[0].start == 3


def test_inspect_manuscript_returns_references_not_private_notes(api):
    from pathlib import Path
    from core.utils import get_project_path
    from mcp_server.spark_control.server import inspect_manuscript
    from story.presentation_manifest import MANIFEST_FILENAME

    root = Path(get_project_path("7", "demo"))
    source = Path(__file__).resolve().parents[3] / "client/src/examples/fog-harbor/story.arc"
    (root / "stories/example.arc").write_bytes(source.read_bytes())
    (root / "stories/example.md").write_text("<conception>隐私</conception>\n正文", encoding="utf-8")
    (root / MANIFEST_FILENAME).write_text(json.dumps({"assets": {
        "fog": {"type": "background", "library": True, "prompt": "隐私"},
        "other": {"type": "background", "library": True},
    }}))

    def query(path, **args):
        return api.post("/api/commands/v1/work.inspect", headers={"Authorization": "test-only"},
                        json={"project": "demo", "args": {"path": path, **args}})

    first = query("example.arc", limit=1).json()["data"]
    assert first["next_offset"] == 1 and first["scene_count"] == 3
    assert first["catalog_backgrounds"] == ["fog"]
    scene = first["scenes"][0]
    assert scene["actions"] == ["light"] and scene["options"] == 5
    assert scene["targets"] == ["塔门"] and scene["backgrounds"] == ["fog"]
    assert "隐私" not in str(first) and "潮汐" not in str(first)
    second = query("example.arc", offset=1).json()["data"]
    assert second["next_offset"] is None and second["revision"] == first["revision"]
    assert second["scenes"][0]["targets"] == ["塔门", "潮声"]
    novel = query("example.md").json()["data"]
    assert novel["format"] == "novel" and not novel["scenes"]
    assert novel["body_chars"] == 2 and "隐私" not in str(novel)
    assert query("../example.arc").status_code == 400
    assert query("开端.arc").status_code == 404
    assert query("example.arc", limit=201).status_code == 400

    def via_mcp():
        current_user_id.set("7")
        return json.loads(inspect_manuscript("demo", "example.arc", limit=1))

    assert contextvars.Context().run(via_mcp) == first


def test_sample_cli_only_previews(api, capsys):
    def dispatch(request):
        return api.post(request.url.path, json=json.loads(request.content),
                        headers={"Authorization": request.headers["authorization"]})

    result = main(["sample", "preview", "--project", "demo", "--json"], transport=httpx.MockTransport(dispatch))
    assert result == 0
    preview = json.loads(capsys.readouterr().out)["data"]
    assert preview["mode"] == "script" and not preview["duplicate"]
    assert api.post("/api/commands/v1/sample.copy", headers={"Authorization": "test-only"},
                    json={"project": "demo", "args": preview}).status_code == 404


def test_workspace_command_checks_only_current_account(api, monkeypatch, capsys):
    from story.sample import read_sample

    def dispatch(request):
        return api.post(request.url.path, json=json.loads(request.content),
                        headers={"Authorization": request.headers["authorization"]})

    checked = []
    monkeypatch.setattr("story.workspace_check._model_state", lambda user: checked.append(user) or "missing")
    revision, _ = read_sample("novel")
    args = ["workspace", "check", "--project", "demo", "--revision", revision, "--json"]
    assert main(args, transport=httpx.MockTransport(dispatch)) == 0
    assert checked == ["7"]
    assert json.loads(capsys.readouterr().out)["data"] == {
        "storage": "ready", "sample": "ready", "model": "missing",
    }


def test_saved_route_cli_mcp_and_web_share_addresses(api, capsys, tmp_path):
    from pathlib import Path
    from core.utils import get_project_path
    from core.text_revision import read_text_snapshot
    from mcp_server.spark_control.server import replay_manuscript
    from story.arc_replay import Recording

    root = Path(__file__).resolve().parents[3] / "client/src"
    trace = json.loads((root / "services/__tests__/harborReplay.json").read_text(encoding="utf-8"))
    path = Path(get_project_path("7", "demo")) / "stories" / "example.arc"
    path.write_bytes((root / "examples/fog-harbor/story.arc").read_bytes())
    record = Recording(format="sparkarc.route.v1", revision=read_text_snapshot(path).revision, steps=trace["steps"])
    local = tmp_path / "route.json"
    local.write_text(record.model_dump_json(), encoding="utf-8")

    def dispatch(request):
        return api.post(request.url.path, json=json.loads(request.content),
                        headers={"Authorization": request.headers["authorization"]})

    args = ["work", "replay", "--path", path.name, "--input", str(local), "--project", "demo", "--json"]
    assert main(args, transport=httpx.MockTransport(dispatch)) == 0
    result = json.loads(capsys.readouterr().out)["data"]
    assert result["state"] == "end"
    assert [s["address"] for s in result["stops"]] == trace["addresses"]
    assert [s["visit"] for s in result["stops"]] == trace["visits"]
    assert "口令" not in str(result) and "南星" not in str(result)

    def via_mcp(user, **kwargs):
        current_user_id.set(user)
        return json.loads(replay_manuscript("demo", path.name, record, **kwargs))

    call = contextvars.Context().run
    assert call(via_mcp, "7") == result
    assert "error" in call(via_mcp, "8")
    page = call(via_mcp, "7", offset=11, limit=1)
    assert page["stops"] == result["stops"][11:12] and page["next_offset"] == 12
    from core.auth import get_current_user
    from story.routes_files import files_router
    from story.route_sandbox import SandboxInput

    api.app.include_router(files_router)
    api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "7"}
    record.track_outcomes = True
    record.sandbox = SandboxInput(variables={"score": 5}, events=["bell"])
    local.write_text(record.model_dump_json(), encoding="utf-8")
    assert main(args, transport=httpx.MockTransport(dispatch)) == 0
    simulated = json.loads(capsys.readouterr().out)["data"]
    desk = api.post("/api/story-replay/demo/example.arc", json=record.model_dump())
    assert simulated == call(via_mcp, "7") == desk.json()
    assert simulated["outcomes"] is not None
    assert simulated["stops"][0]["sandbox"]["before"] == {"score": 5}
    from story.route_exploration import Exploration
    record.explore = Exploration(mode="search")
    local.write_text(record.model_dump_json(), encoding="utf-8")
    assert main(args, transport=httpx.MockTransport(dispatch)) == 5
    explored = json.loads(capsys.readouterr().out)["data"]
    assert explored == call(via_mcp, "7") == api.post("/api/story-replay/demo/example.arc", json=record.model_dump()).json()
    assert any(item["reason"] == "external" for item in explored["survey"]["trials"])
    record.explore = Exploration(mode="players")
    local.write_text(record.model_dump_json(), encoding="utf-8")
    assert main(args, transport=httpx.MockTransport(dispatch)) == 5
    players = json.loads(capsys.readouterr().out)["data"]
    assert players == call(via_mcp, "7") == api.post("/api/story-replay/demo/example.arc", json=record.model_dump()).json()
    assert len(players["survey"]["trials"]) == 4
    record.explore = None
    assert read_text_snapshot(path).revision == record.revision
    record.sandbox = None
    record.steps[3] = 99
    assert call(via_mcp, "7")["error"] == "invalid_choice"
    path.write_text("# 新版\n[旁白]\n秘密", encoding="utf-8")
    assert main(args, transport=httpx.MockTransport(dispatch)) == 5
    stale = json.loads(capsys.readouterr().out)["data"]
    assert stale["state"] == "stale" and not stale["stops"]
    path.write_bytes("# 门口\n@meta trigger_event:bell\n[旁白]\n夜深".encode())
    record = Recording(format="sparkarc.route.v1", revision=read_text_snapshot(path).revision, steps=[None],
                       sandbox=SandboxInput())
    local.write_text(record.model_dump_json(), encoding="utf-8")
    assert main(args, transport=httpx.MockTransport(dispatch)) == 5
    paused = json.loads(capsys.readouterr().out)["data"]
    assert paused["paused_at"] == 0 and paused["pause"]["status"] == "event"
    assert call(via_mcp, "7") == paused

def test_review_permissions_and_retries_across_transports(api, capsys):
    """同一 MCP 会话即时响应授权变化，CLI 重试沿用首次提交回执。"""
    import asyncio
    from fastmcp import Client
    from fastmcp.client.transports import StreamableHttpTransport

    from core.auth import get_current_user
    from mcp_server.shared.host import McpAuthMiddleware, create_mcp_http_app
    from mcp_server.unified import mcp
    from story.routes_changes import router as review_router

    api.app.include_router(review_router)
    api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "7"}
    url = "/api/changes/demo"
    path = "开端.__spark__chap=001.scene=001.order=001001.arc"

    def cli(name, **args):
        return api.post("/api/commands/v1/" + name, headers={"Authorization": "test-only"},
                        json={"project": "demo", "args": args})

    def dispatch(request):
        return api.post(request.url.path, json=json.loads(request.content),
                        headers={"Authorization": request.headers["authorization"]})

    def capabilities():
        assert main(["workspace", "capabilities", "--project", "demo", "--json"],
                    transport=httpx.MockTransport(dispatch)) == 0
        return {c["name"] for c in json.loads(capsys.readouterr().out)["data"]["commands"]}

    async def verify(key):
        return {"user_id": "7"} if key == "test-only" else None

    app = create_mcp_http_app(mcp)
    protected = McpAuthMiddleware(app, verify_fn=verify)

    def factory(**kwargs):
        return httpx.AsyncClient(transport=httpx.ASGITransport(app=protected), **kwargs)

    async def check():
        transport = StreamableHttpTransport("http://testserver/", headers={"Authorization": "test-only"},
                                           httpx_client_factory=factory)
        async with app.router.lifespan_context(app), Client(transport) as client:
            async def call(tool, **args):
                result = await client.call_tool("control_" + tool, {"project_name": "demo", **args})
                return json.loads(result.data)

            async def names():
                info = await call("workspace_capabilities")
                assert info["channel"] == "mcp"
                return {c["mcp_name"] for c in info["commands"]}

            assert "change.propose" not in capabilities()
            assert "read_story_context" in await names()
            assert (await call("read_story_context", input={"cast": True}))["cast"] == []
            assert cli("change.inspect", path=path).status_code == 403
            assert api.post(url + "/access", json={"enabled": True}).is_success
            assert "change.propose" in capabilities()
            assert "propose_change" not in await names()
            assert (await call("inspect_change_base", path=path))["error"] == "permission_denied"
            assert api.post(url + "/access", json={"enabled": True, "channel": "mcp"}).is_success
            assert {"propose_change", "search_manuscripts"} <= await names()
            base = await call("inspect_change_base", path=path)
            assert base == cli("change.inspect", path=path).json()["data"]
            from core.character_store import upsert_character
            upsert_character("7", "demo", 7, name="林", content="旧居在海边")
            role = await call("inspect_change_base", path="character:7")
            assert role == cli("change.inspect", path="character:7").json()["data"]
            from agents.project_content import write_worldview
            write_worldview("7", "demo", "# 海港\n今晚封港")
            world = await call("inspect_change_base", path="setting:worldview")
            assert world == cli("change.inspect", path="setting:worldview").json()["data"]
            world_preview = {"request_id": "tide", "dry_run": True, "input": {
                "path": "setting:worldview", "base": world["revision"],
                "edits": [{"search": "封港", "replacement": "开放"}]}}
            preview = await call("propose_change", request=world_preview)
            assert preview["impact"]["kind"] == "worldview" and preview["status"] == "preview"
            assert cli("change.propose", **world_preview).json()["data"]["impact"] == preview["impact"]
            preview_role = {"request_id": "profile", "dry_run": True, "input": {
                "path": "character:7", "base": role["revision"],
                "edits": [{"search": "海边", "replacement": "山里"}]}}
            assert (await call("propose_change", request=preview_role))["impact"]["kind"] == "character"
            assert cli("change.propose", **preview_role).json()["data"]["status"] == "preview"
            scope = base["review_scope"]
            assert cli("change.inspect", path=path, review_scope="0"*64).status_code == 409
            assert (await call("inspect_change_base", path=path, review_scope="0"*64))["error"] == "conflict"
            proposal = {"path": path, "base": base["revision"], "review_scope": scope,
                        "edits": [{"search": "样例正文", "replacement": "新正文"}]}
            request = {"request_id": "cross", "input": proposal}
            preview = await call("propose_change", request={**request, "dry_run": True})
            assert preview["status"] == "preview" and api.get(url).json()["total"] == 0
            pending = await call("propose_change", request=request)
            assert pending["source"] == "mcp" and pending["status"] == "pending"
            assert cli("change.propose", **request).json()["data"] == pending
            assert api.get(url).json()["total"] == 1
            assert await call("inspect_change_base", path=path) == base
            api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "8"}
            assert api.get(url).json()["total"] == 0
            decision = {"request_id": "cross", "action": "apply", "digest": pending["digest"], "selected": [0]}
            assert api.post(url + "/decision", json=decision).status_code == 404
            api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "7"}
            assert api.post(url + "/decision", json=decision).is_success
            assert (await call("get_change_status", request_id="cross", review_scope=scope))["status"] == "committed"
            assert cli("change.status", request_id="cross", review_scope="0"*64).status_code == 409
            current = await call("inspect_change_base", path=path)
            assert "新正文 7" in current["content"]

            from pathlib import Path
            from core.utils import get_project_path

            second = Path(get_project_path("7", "demo")) / "stories" / "尾声.md"
            second.write_text("风起", encoding="utf-8")
            parent = cli("change.propose", request_id="part1", input={
                "path": path, "base": current["revision"], "group": "尾声",
                "edits": [{"search": "新正文", "replacement": "前文"}],
            }).json()["data"]
            child = await call("propose_change", request={"request_id": "part2", "input": {
                "path": second.name, "base": (await call("inspect_change_base", path=second.name))["revision"],
                "group": "尾声", "requires": ["part1"], "edits": [{"search": "风起", "replacement": "潮起"}],
            }})
            assert child["proposal"]["requires"] == ["part1"]
            approvals = {"items": [dict(request_id=item["request_id"], digest=item["digest"],
                                        action="apply", selected=[0]) for item in (child, parent)]}
            assert api.post(url + "/batch", json=approvals).json()["complete"]
            assert api.get(url + "/original/part2").json()["content"] == "风起"
            assert second.read_text(encoding="utf-8") == "潮起"
            assert (await call("get_change_status", request_id="part2"))["status"] == "committed"

            from agents.structure_artifacts import save_project_outline
            save_project_outline("7", "demo", "## 渡口\n### 夜雨\n渡船靠岸。")
            outline = cli("change.inspect", path="setting:outline").json()["data"]
            change = {"path": "setting:outline", "base": outline["revision"],
                      "edits": [{"search": "靠岸", "replacement": "离岸"}]}
            ticket = await call("propose_change", request={"request_id": "boat", "input": change})
            assert ticket["impact"]["outline_scene"] == "1.1 · 渡口 › 夜雨"
            assert (await call("inspect_change_base", path="setting:outline")) == outline
            assert api.post(url + "/decision", json={"request_id": "boat", "digest": ticket["digest"],
                                                       "action": "apply", "selected": [0]}).is_success
            updated = cli("change.inspect", path="setting:outline").json()["data"]
            assert "渡船离岸" in updated["content"]
            assert updated == await call("inspect_change_base", path="setting:outline")
            api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "8"}
            assert api.get(url + "/original/part2").status_code == 404
            assert api.post(url + "/batch", json=approvals).status_code == 404
            api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "7"}
            assert api.post(url + "/access", json={"enabled": False, "channel": "mcp"}).is_success
            assert "propose_change" not in await names()
            assert (await call("get_change_status", request_id="cross"))["error"] == "permission_denied"
            assert cli("change.status", request_id="cross").json()["data"]["status"] == "committed"

    asyncio.run(check())


def test_scene_declarations_use_visible_source_and_keep_original_line_numbers(api, capsys):
    from pathlib import Path

    from core.auth import get_current_user
    from core.utils import get_project_path
    from mcp_server.spark_control.server import list_scene_references
    from story.routes_files import files_router

    root = Path(get_project_path("7", "demo")) / "stories"
    content = ("# 邮局\n<Conception>\n# 私人\n@next 塔门\n</Conception>\n[旁白]\n正文\n"
               "<choice>\n<opt text=\"前行\">\n[旁白]\n雾\n   @next 塔门\n</opt>\n</choice>\n"
               "# 塔门\n[旁白]\n雨\n# 塔门\n[旁白]\n雾\n@next 塔门外\n<conception>\n# 秘密\n@next 塔门")
    (root / "引用.arc").write_text(content, encoding="utf8")
    (root / "外部.arc").write_text("# 海面\n[旁白]\n风\n@next 塔门", encoding="utf8")
    (root / "小说.md").write_text("# 塔门\n@next 塔门", encoding="utf8")
    (root / "损坏.arc").write_bytes(b"\xff")
    api.app.include_router(files_router)
    api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "7"}

    def dispatch(request):
        return api.post(request.url.path, json=json.loads(request.content),
                        headers={"Authorization": request.headers["authorization"]})

    def mcp(owner, cursor):
        current_user_id.set(owner)
        return json.loads(list_scene_references("demo", "塔门", cursor=cursor, limit=1))

    assert contextvars.Context().run(mcp, "8", "0:0")["items"] == []
    hits = []
    skipped = set()
    cursor = "0:0"
    while cursor:
        assert main(["work", "references", "--project", "demo", "--scene", "塔门", "--limit", "1",
                     "--cursor", cursor, "--json"], transport=httpx.MockTransport(dispatch)) == 0
        data = json.loads(capsys.readouterr().out)["data"]
        desk = api.post("/api/story-references/demo", json={"scene": "塔门", "cursor": cursor, "limit": 1})
        assert data == desk.json() == contextvars.Context().run(mcp, "7", cursor)
        hits.extend(data["items"])
        skipped.update(data["skipped"])
        cursor = data["next_cursor"]
        assert len(hits) <= 4

    assert skipped == {"损坏.arc"}
    assert sorted((hit["line"], hit["kind"], hit["local_titles"]) for hit in hits) == [
        (4, "jump", 0), (12, "jump", 2), (15, "title", 2), (18, "title", 2),
    ]
    assert all(len(hit["revision"]) == 64 for hit in hits)
    assert (root / "引用.arc").read_text(encoding="utf8") == content
    report = api.post("/api/commands/v1/work.inspect", headers={"Authorization": "test-only"},
                      json={"project": "demo", "args": {"path": "引用.arc"}}).json()["data"]
    assert report["edit_issue"] == {"code": "invalid", "line": 22}
    assert report["scene_count"] == 3 and "秘密" not in str(report) and "私人" not in str(report)
    assert api.post("/api/story-references/demo", json={"scene": "塔门", "cursor": "-1:0"}).status_code == 422


def test_writing_receipts_cli_mcp_and_workspace_share_evidence(api, capsys):
    from pathlib import Path
    from agents.auto_write_state import save_auto_write_state
    from agents.routes.auto_write import get_auto_write_state
    from core.text_revision import read_text_snapshot
    from mcp_server.spark_control.server import check_writing_receipts

    def dispatch(request):
        return api.post(request.url.path, json=json.loads(request.content),
                        headers={"Authorization": request.headers["authorization"]})

    def mcp(owner, attention=False, offset=0):
        current_user_id.set(owner)
        return json.loads(check_writing_receipts("demo", attention, offset, limit=1))

    root = Path(ensure_project_directory("7", "demo"))
    (root / "大纲.txt").write_text("## Chapter 1: 开端\n### 相逢\n### 离开", encoding="utf8")
    path = next((root / "stories").glob("*.arc"))
    revision = read_text_snapshot(str(path)).revision
    receipt = dict(chapterIndex=0, sceneIndex=0, filename="隐藏文件名", chars=9, revision=revision)
    save_auto_write_state("7", "demo", dict(status="interrupted", lastError="私人错误",
        streamingPreview="私人预览", savedScenes=[receipt, receipt, dict(receipt, sceneIndex=1)]))
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    assert main(["work", "receipts", "--project", "demo", "--limit", "1", "--json"],
                transport=httpx.MockTransport(dispatch)) == 0
    page = json.loads(capsys.readouterr().out)["data"]
    assert page == contextvars.Context().run(mcp, "7")
    assert page["total"] == 2 and page["attention"] == 1 and page["next_offset"] == 1
    desk = get_auto_write_state("demo", {"user_id": "7"}, True)
    assert page["items"][0]["unit_id"] == desk["sceneFiles"][0]["openTarget"]["unitId"]
    assert page["items"][0]["current_revision"] == revision
    assert not any(text in str(page) for text in ("隐藏文件名", "私人错误", "私人预览", "样例正文"))
    filtered = contextvars.Context().run(mcp, "7", True)
    assert filtered["items"][0]["recovery"] == "missing"
    assert filtered["items"] == contextvars.Context().run(mcp, "7", False, 1)["items"]
    assert contextvars.Context().run(mcp, "8")["total"] == 0
    assert before == {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    path.write_text("替换", encoding="utf8")
    updated = contextvars.Context().run(mcp, "7", True)
    assert updated["base"] != page["base"] and updated["items"][0]["unit_id"] is None


def test_outline_plan_cli_and_mcp_scoped_without_writes(api, capsys):
    from pathlib import Path
    from agents.structure_artifacts import save_project_outline
    from commands.catalog import OUTLINE_PLAN
    from commands.service import execute
    from mcp_server.spark_control.server import plan_outline_files

    def dispatch(request):
        return api.post(request.url.path, json=json.loads(request.content),
                        headers={"Authorization": request.headers["authorization"]})

    def mcp(owner):
        current_user_id.set(owner)
        return json.loads(plan_outline_files("demo", "arc", limit=1))

    save_project_outline("7", "demo", "## Chapter 1: 开端\n隐去这一句\n## Chapter 2: 渡口")
    root = Path(ensure_project_directory("7", "demo"))
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    assert main(["outline", "plan", "--project", "demo", "--format", "arc", "--limit", "1", "--json"],
                transport=httpx.MockTransport(dispatch)) == 0
    report = json.loads(capsys.readouterr().out)["data"]
    assert report == contextvars.Context().run(mcp, "7")
    assert report["items"][0]["exists"] and report["next_offset"] == 1
    assert "隐去这一句" not in str(report) and "样例正文" not in str(report)
    assert contextvars.Context().run(mcp, "8")["items"] == []
    with pytest.raises(ValueError):
        execute(OUTLINE_PLAN, "7", "demo", {"format": "arc", "overwrite": True}, channel="mcp")
    assert before == {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_preflight_shared_read_only_and_scoped(api, capsys):
    from pathlib import Path
    from core.utils import get_project_stories_path
    from mcp_server.spark_control.server import check_publication

    def dispatch(request):
        return api.post(request.url.path, json=json.loads(request.content),
                        headers={"Authorization": request.headers["authorization"]})

    def mcp(owner):
        current_user_id.set(owner)
        return json.loads(check_publication("demo"))

    root = Path(get_project_stories_path("7", "demo"))
    path = root / "渡口.arc"
    path.write_text("# 渡口\n[旁白]\n船靠岸了。\n@act bg:old\n@next 塔门", encoding="utf8")
    for code in (5, 0):
        before = {p: p.read_bytes() for p in root.parent.rglob("*") if p.is_file()}
        assert main(["work", "preflight", "--project", "demo", "--json"],
                    transport=httpx.MockTransport(dispatch)) == code
        report = json.loads(capsys.readouterr().out)["data"]
        assert report == contextvars.Context().run(mcp, "7")
        assert report["ignored_visuals"] == {"渡口.arc": [4]}
        assert before == {p: p.read_bytes() for p in root.parent.rglob("*") if p.is_file()}
        if code:
            assert report["problem"]["path"] == "渡口.arc"
            assert report["problem"]["line"] == 5 and report["problem"]["scene"] == "渡口"
            assert "塔门" in report["problem"]["reason"]
            assert contextvars.Context().run(mcp, "8")["files_checked"] == 1
            (root / "塔门.arc").write_text("# 塔门\n[旁白]\n到了。", encoding="utf8")
        else:
            assert report["problem"] is None
            assert report["files_checked"] == report["scenes_checked"] == 3


def test_link_preview_is_local_read_only_and_matches_mcp(api, capsys):
    from pathlib import Path

    from core.utils import get_project_path
    from mcp_server.spark_control.server import preview_scene_links

    root = Path(get_project_path("7", "demo")) / "stories"
    original = ("# 起点\n<Conception>\n# 码头\n</Conception>\n@next 塔门\n"
                "# 塔门\n@next 码头\n# 塔门\n@next 起点")
    (root / "开端.arc").write_text(original, encoding="utf8")
    (root / "别稿.arc").write_text("# 码头", encoding="utf8")
    before = {p.name: p.read_bytes() for p in root.iterdir() if p.is_file()}

    def dispatch(request):
        return api.post(request.url.path, json=json.loads(request.content),
                        headers={"Authorization": request.headers["authorization"]})

    def read(owner, offset):
        current_user_id.set(owner)
        return json.loads(preview_scene_links("demo", "开端.arc", offset, 3))

    assert main(["work", "links", "--project", "demo", "--path", "开端.arc", "--limit", "3",
                 "--json"], transport=httpx.MockTransport(dispatch)) == 0
    page = json.loads(capsys.readouterr().out)["data"]
    assert page == contextvars.Context().run(read, "7", 0)
    assert "error" in contextvars.Context().run(read, "8", 0)
    assert page["duplicate_names"] == page["ambiguous_jumps"] == page["missing_jumps"] == 1
    end = contextvars.Context().run(read, "7", page["next_offset"])
    assert end["revision"] == page["revision"] and end["next_offset"] is None
    assert [(item["line"], item["status"], item["candidate_lines"])
            for item in page["items"] + end["items"] if item["kind"] == "jump"] == [
        (5, "ambiguous", [6, 8]), (7, "missing", []), (9, "unique", [1])]
    assert before == {p.name: p.read_bytes() for p in root.iterdir() if p.is_file()}


def test_explicit_image_references_across_entries(api, capsys):
    from pathlib import Path
    from core.auth import get_current_user
    from core.utils import get_project_path
    from mcp_server.spark_control.server import list_image_references
    from story.presentation_manifest import upload_presentation_asset
    from story.routes_files import files_router

    api.app.include_router(files_router)
    api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "7"}
    root = Path(get_project_path("7", "demo")) / "stories"
    def add():
        return upload_presentation_asset(user_id="7", project_name="demo", asset_type="background",
                                         data=b"image", content_type="image/png", title="雨")["id"]

    asset, other = add(), add()
    content = (f"# 入口\n[旁白]\n雨\n@show bg:{asset}\n[旁白]\n晨\n@show bg:{other}\n"
               f"# 塔\n[旁白]\n暗\n@show bg:{asset}\n<conception>\n秘密\n</conception>")
    (root / "塔.arc").write_text(content, encoding="utf8")
    (root / "坏.arc").write_bytes(b"\xff")

    def dispatch(request):
        return api.post(request.url.path, json=json.loads(request.content),
                        headers={"Authorization": request.headers["authorization"]})

    def mcp(owner, cursor):
        current_user_id.set(owner)
        return json.loads(list_image_references("demo", asset, cursor=cursor, limit=1))

    assert "error" in contextvars.Context().run(mcp, "8", "0:0")
    cursor, rows, skipped = "0:0", [], set()
    while cursor:
        assert main(["work", "images", "--project", "demo", "--asset", asset, "--limit", "1",
                     "--cursor", cursor, "--json"], transport=httpx.MockTransport(dispatch)) == 0
        data = json.loads(capsys.readouterr().out)["data"]
        desk = api.post("/api/story-images/demo", json={"asset": asset, "cursor": cursor, "limit": 1})
        assert data == desk.json() == contextvars.Context().run(mcp, "7", cursor)
        rows.extend((r["scene"], r["quote"], r["line"]) for r in data["items"])
        skipped.update(data["skipped"])
        cursor = data["next_cursor"]
        assert len(rows) <= 2
    assert rows == [("入口", "雨", 4), ("塔", "暗", 11)]
    assert skipped == {"坏.arc"}


def test_default_sprite_uses_visible_dialogue_and_character_identity(api):
    from pathlib import Path
    from core.character_store import upsert_character
    from core.utils import get_project_path
    from story.presentation_audit import image_references
    from story.presentation_manifest import upload_character_sprite_asset

    upsert_character("7", "demo", 19, name="青", content="角色私注")

    def sprite(expression):
        return upload_character_sprite_asset(user_id="7", project_name="demo", data=b"image",
                                             content_type="image/png", character_id="019", expression=expression)["id"]

    base, other = sprite("base"), sprite("laugh")
    path = Path(get_project_path("7", "demo")) / "stories" / "夜.arc"
    path.write_text(f"# 塔\n[青]\n雨\n[青]\n躲\n@show sprite:hide\n[青]\n笑\n@show sprite:{other}\n"
                    '[旁白]\n夜\n<choice>\n<opt text="开门">\n[19]\n灯\n</opt>\n</choice>', encoding="utf8")

    def uses(asset):
        page = image_references("7", "demo", asset=asset, cursor="0:0", limit=10)
        assert not page.skipped
        return [(row.kind, row.line, row.quote) for row in page.items]

    assert uses(base) == [("automatic", 3, "雨"), ("automatic", 15, "灯")]
    assert uses(other) == [("explicit", 9, "笑")]


def test_image_origins_distinguish_identical_bindings_at_a_merge(api):
    from pathlib import Path
    from core.utils import get_project_path
    from story.presentation_audit import image_references
    from story.presentation_manifest import upload_presentation_asset

    opts = dict(user_id="7", project_name="demo", data=b"image", content_type="image/png")
    bg = upload_presentation_asset(**opts, asset_type="background")["id"]
    art = upload_presentation_asset(**opts, asset_type="scene_illustration")["id"]
    path = Path(get_project_path("7", "demo")) / "stories" / "夜班.arc"
    path.write_text(f"""# 夜班
[旁白]
抉择
<choice>
<opt text="留">
[旁白]
留在码头
@show bg:{bg}
@show illustration:{art}
</opt>
<opt text="走">
[旁白]
离开码头
@show bg:{bg}
</opt>
</choice>
[旁白]
再见
[旁白]
天明
@show illustration:clear
[旁白]
日出
@show bg:{bg}""", encoding="utf8")
    page = image_references("7", "demo", asset=bg, cursor="0:0", limit=100)
    rows = {row.quote:row for row in page.items}
    assert rows["再见"].origins == [8, 14] and rows["再见"].shown_origins == [14]
    assert rows["天明"].origins == rows["天明"].shown_origins == [8, 14]
    assert rows["天明"].visibility == "shown"
    assert rows["日出"].origins == [24]

    from story.changes import ChangeBook
    from story.change_contract import ImageDraft

    new = upload_presentation_asset(**opts, asset_type="background")["id"]
    book = ChangeBook("7", "demo")
    item = book.propose_image_draft(ImageDraft(path=path.name, base=page.items[0].revision,
                                              before=bg, after=new, lines=[8, 14], request_id="a"*32))
    assert "再见" not in str(item)
    args = item["request_id"], item["digest"]
    both = book.compare(*args)["images"]
    assert both["sources"] == {8: ["留"], 14: ["走"]}
    shots = {shot["quote"]: shot for shot in both["shots"]}
    assert shots["再见"]["conditional"] and shots["再见"]["sources"] == [14]
    assert not shots["天明"]["conditional"] and shots["天明"]["sources"] == [8, 14]
    one = book.compare(*args, selected=[0])["images"]["shots"]
    assert [(s["quote"], s["sources"], s["conditional"]) for s in one] == [("天明", [8], True)]


def test_image_layers_keep_branches_distinct_and_reset_on_scene_entry(api):
    from pathlib import Path
    from core.character_store import upsert_character
    from core.utils import get_project_path
    from story.presentation_audit import image_references
    from story.presentation_manifest import upload_character_sprite_asset, upload_presentation_asset

    upsert_character("7", "demo", 0, name="青", content="不公开")
    args = dict(user_id="7", project_name="demo", data=b"image", content_type="image/png")
    actor = upload_character_sprite_asset(**args, character_id="00", expression="default")["id"]
    bg = upload_presentation_asset(**args, asset_type="background")["id"]
    art = upload_presentation_asset(**args, asset_type="scene_illustration")["id"]
    path = Path(get_project_path("7", "demo")) / "stories" / "渡口.arc"
    path.write_text(f"""# 渡口
[旁白]
决定
@show bg:{bg}
<choice>
<opt text="留">
[青]
信
@show illustration:{art}
[青]
信背面
</opt>
<opt text="走">
[青]
船
</opt>
</choice>
[青]
汇合
[青]
清场
@show illustration:clear
[旁白]
再选
<choice>
<opt text="回家">
[青]
离场
@show illustration:{art}
@next 家
</opt>
<opt text="等">
[青]
等待
</opt>
</choice>
[青]
仍在渡口
[旁白]
换景
@show bg:#223344
[青]
天亮
# 家
[青]
到家""", encoding="utf8")

    def rows(asset):
        cursor = "0:0"
        result = {}
        while cursor:
            page = image_references("7", "demo", asset=asset, cursor=cursor, limit=2)
            assert not page.skipped and page.next_cursor != cursor
            for row in page.items:
                assert row.quote not in result
                result[row.quote] = row
            cursor = page.next_cursor
        return result

    sprites = rows(actor)
    assert sprites["信背面"].choices == ["留"] and sprites["信背面"].visibility == "covered"
    assert sprites["船"].visibility == "shown" and sprites["船"].speaker == "青"
    assert sprites["汇合"].visibility == "conditional"
    assert sprites["清场"].visibility == sprites["仍在渡口"].visibility == sprites["到家"].visibility == "shown"
    assert "再选" not in sprites
    illustrations = rows(art)
    assert illustrations["信"].kind == "explicit"
    assert illustrations["信背面"].kind == "inherited"
    assert illustrations["汇合"].visibility == "conditional"
    assert set(illustrations) == {"信", "信背面", "汇合", "离场"}
    backgrounds = rows(bg)
    assert backgrounds["决定"].kind == "explicit"
    assert backgrounds["信背面"].visibility == "covered"
    assert backgrounds["汇合"].visibility == "conditional"
    assert backgrounds["清场"].visibility == "shown"
    assert "换景" not in backgrounds and "天亮" not in backgrounds and "到家" not in backgrounds


def test_asset_identity_in_object_preview(api):
    from pathlib import Path
    from core.utils import get_project_path
    from story import presentation_manifest as pm
    from story.arc_objects import preview_objects

    root = Path(get_project_path("7", "demo"))
    def upload():
        return pm.upload_presentation_asset(user_id="7", project_name="demo", asset_type="background",
                                            data=b"image", content_type="image/png", title="夜")

    original = upload()
    key = original["id"]
    copy = upload()
    assert copy["id"] != key
    target = root / "stories" / "夜.arc"
    target.write_text(f"# 入口\n[旁白]\n夜\n@show bg:{key}\n@show sprite:hide\n"
                      f"@show illustration:{key}\n[旁白]\n晨\n@show bg:red", encoding="utf8")

    def preview():
        return preview_objects("7", "demo", path=target.name, unit_id=None, offset=0, limit=10)

    report = preview()
    assert report.asset_issues == 1 and report.first_asset_issue == 3
    assert [item.asset.status if item.asset else None for item in report.items] == [
        None, "id", None, "wrong_type", None]
    moved = root / original["path"]
    moved.rename(moved.with_name("夜.png"))
    assert preview().items[1].asset.status == "unavailable"
    _, manifest = pm.update_presentation_asset_metadata("7", "demo", key, {
        "title": "新夜", "path": moved.with_name("夜.png").relative_to(root).as_posix()})
    assert preview().items[1].asset.title == "新夜"
    manifest["assets"]["old"] = manifest["assets"].pop(key)
    pm.save_manifest_to_root(str(root), manifest)
    assert preview().items[1].asset.status == "legacy"
    manifest["assets"][key] = copy
    pm.save_manifest_to_root(str(root), manifest)
    assert preview().items[1].asset.status == "ambiguous"
    del manifest["assets"][key], manifest["assets"]["old"]
    pm.save_manifest_to_root(str(root), manifest)
    assert preview().items[1].asset.status == "missing"
    (root / pm.MANIFEST_FILENAME).write_text("{", encoding="utf8")
    assert preview().items[1].asset.status == "invalid"


def test_arc_objects_follow_edits_and_do_not_change_runtime(api, capsys):
    from pathlib import Path

    from core.auth import get_current_user
    from core.text_revision import commit_text
    from core.utils import get_project_path
    from mcp_server.spark_control.server import list_arc_objects
    from story.arc_compatibility import inspect_arc
    from story.arc_parser import serialize_to_arc
    from story.game_package import compile_package
    from story.routes_files import files_router

    target = Path(get_project_path("7", "demo")) / "stories" / "塔.arc"
    original = ('# 塔\n[旁白]\n雨\n@show bg:night\n@act sound:rain\n<choice>\n'
                '<opt text="前行">\n[旁白]\n风\n</opt>\n<opt text="前行">\n[旁白]\n雪\n</opt>\n</choice>')
    target.write_bytes(original.replace("\n", "\r\n").encode())
    before = target.read_bytes()
    api.app.include_router(files_router)
    api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "7"}
    url = "/api/story-objects/demo/塔"
    page = api.get(url).json()
    assert page["pending"] == page["total"] == 5 and target.read_bytes() == before
    body = {key: page[key] for key in ("unit_id", "revision")}
    response = api.post(url, json=body)
    assert response.status_code == 200, response.text
    assert api.post(url, json=body).status_code == 409
    assert b"\r\n".join(row for row in target.read_bytes().split(b"\r\n") if b"@ref" not in row) == before
    page = api.get(url).json()
    assert page["pending"] == 0 and page["unit_id"] == body["unit_id"]
    scene, show, action, first, last = [item["ref_id"] for item in page["items"]]
    source = target.read_text(encoding="utf8")
    assert inspect_arc(source.replace(last, first)).issue
    package, _ = compile_package(source)
    assert package.revision == compile_package(original)[0].revision
    refs = package.source_map.locations[package.entry].refs
    assert refs.scene == scene
    assert [loc.refs.choices for loc in package.source_map.locations if loc.choices] == [[first, last]]
    assert refs.actions == {"sound": action} and refs.shows == {"bg": show}
    scenes = inspect_arc(source).scenes
    scenes[0]["scene"] = "雪山"
    options = next(node["opt"] for node in scenes[0]["dia"] if node.get("opt"))
    options.reverse()
    options[0]["optn"] = "回头"
    commit_text(str(target), serialize_to_arc(scenes), expected=page["revision"])

    def dispatch(request):
        return api.post(request.url.path, json=json.loads(request.content),
                        headers={"Authorization": request.headers["authorization"]})

    def read(owner):
        current_user_id.set(owner)
        return json.loads(list_arc_objects("demo", unit_id=page["unit_id"], ref_id=last))

    assert main(["work", "objects", "--project", "demo", "--unit-id", page["unit_id"],
                 "--ref-id", last, "--json"], transport=httpx.MockTransport(dispatch)) == 0
    result = json.loads(capsys.readouterr().out)["data"]
    assert result == contextvars.Context().run(read, "7")
    assert "error" in contextvars.Context().run(read, "8")
    assert [item["name"] for item in result["items"]] == ["回头"]
    assert result["pending"] == 0
    copy = target.with_name("副本.arc")
    copy.write_bytes(target.read_bytes())
    duplicate = api.get("/api/story-objects/demo/副本").json()
    assert duplicate["unit_id"] != result["unit_id"]
    assert api.post("/api/story-objects/demo/副本", json={
        "unit_id": result["unit_id"], "revision": duplicate["revision"],
    }).status_code == 409
    latest = {"unit_id": result["unit_id"], "revision": result["revision"]}
    assert api.post(url, json=latest).json() == {"revision": result["revision"]}


def test_profile_draft_from_editor_preserves_original_and_needs_no_agent_grant(api):
    from core.auth import get_current_user
    from core.character_store import upsert_character, read_profile_snapshot
    from story.routes_changes import router as review_router
    from story.changes import ChangeBook
    from story.change_contract import Decision

    original = "🌧年龄：十六岁，住在海边。\n职业：邮差"
    candidate = original.replace("十六", "十七").replace("邮差", "船长")
    upsert_character("7", "demo", 0, name="灯", content=original)
    api.app.include_router(review_router)
    url = "/api/changes/demo/profile-draft"
    data = dict(character_id=0, name="灯", original=original, content=candidate, request_id="a" * 32)
    assert api.post(url, json=data, headers={"Authorization": "test-only"}).status_code == 401
    api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "7"}
    assert api.post(url, json=dict(data, name="青")).status_code == 409
    assert api.post(url, json=dict(data, original="旧稿")).status_code == 409
    assert api.post(url, json=dict(data, content=candidate + "\n追加")).status_code == 400
    assert api.post(url, json=dict(data, character_id=-1)).status_code == 422
    item = api.post(url, json=data).json()
    assert item["source"] == "author" and item["status"] == "pending"
    assert api.post(url, json=data).json() == item
    assert item["proposal"]["edits"] == [
        {"offset": 4, "search": "十六岁", "replacement": "十七岁"},
        {"offset": original.index("邮差"), "search": "邮差", "replacement": "船长"},
    ]
    assert read_profile_snapshot("7", "demo", "0")[1].content == original
    book = ChangeBook("7", "demo")
    assert not book.enabled("cli") and not book.enabled("mcp")
    book.decide(Decision(request_id=item["request_id"], digest=item["digest"], action="apply", selected=[0, 1]))
    assert read_profile_snapshot("7", "demo", "0")[1].content == candidate


def test_author_uses_only_checked_dialogue_in_profile_followup(api):
    from pathlib import Path
    from core.auth import get_current_user
    from core.character_store import upsert_character
    from story.routes_changes import router as review_router
    from story.routes_files import files_router
    from story.changes import ChangeBook
    from story.change_contract import Decision

    api.app.include_router(review_router)
    api.app.include_router(files_router)
    path = Path(ensure_project_directory("7", "demo")) / "stories" / "渡口.arc"
    raw = """# 渡口
[青]
选一条路
<choice>
<opt text="回家">
[林]
🌧她才十六岁
</opt>
<opt text="离开">
[林]
🌧她才十六岁
@act light:main
</opt>
</choice>"""
    path.write_text(raw, encoding="utf8")
    upsert_character("7", "demo", 1, name="青", content="十六岁")
    book = ChangeBook("7", "demo")
    book.authorize(True)
    pair = {"search": "十六岁", "replacement": "十七岁"}
    profile = {"path": "character:1", "base": book.external("inspect", path="character:1")["revision"],
               "edits": [pair]}
    parent = book.external("propose", input=profile, request_id="cast", dry_run=False)
    url = "/api/changes/demo/profile-dialogues"
    api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "7"}
    hits = api.post("/api/story-search/demo", json={"query": "十六岁", "scope": "arc"}).json()["items"]
    left, right = hits
    arc = right["arc"]
    row = {**pair, **{k: arc[k] for k in ("scene_index", "scene", "ordinal", "choices", "speaker")},
           "offset": right["offset"] - arc["start"]}
    payload = {"path": right["path"], "base": right["revision"], "requires": ["cast"], "edits": [row]}
    assert api.post(url, json=payload).status_code == 409
    book.decide(Decision(request_id="cast", digest=parent["digest"], action="apply", selected=[0]))
    for invalid in [dict(ordinal=left["arc"]["ordinal"]), dict(choices=["回家"]), dict(speaker="青"),
                    dict(offset=2), dict(replacement="十八岁")]:
        assert api.post(url, json={**payload, "edits": [{**row, **invalid}]}).status_code == 400
    item = api.post(url, json=payload).json()
    assert item["status"] == "pending" and item["impact"]["dialogues"][0]["choices"] == ["离开"]
    assert path.read_text(encoding="utf8") == raw
    book.decide(Decision(request_id=item["request_id"], digest=item["digest"], action="apply", selected=[0]))
    assert path.read_text(encoding="utf8") == raw.replace("十六岁\n@act", "十七岁\n@act")


def test_author_reveal_edits_use_visible_offsets_and_review(api):
    from pathlib import Path
    from core.auth import get_current_user
    from core.text_revision import read_text_snapshot
    from story.routes_changes import router as review_router

    api.app.include_router(review_router)
    folder = Path(ensure_project_directory("7", "demo")) / "stories"
    file = folder / "回信.__spark__chap=002.scene=001.order=002001.md"
    raw = "<conception>阿晚的真名</conception>\r\n\r\n🌧阿晚。\r\n阿晚。"
    file.write_bytes(raw.encode())
    payload = {"path": file.name, "base": read_text_snapshot(str(file)).revision,
               "edits": [{"search": "阿晚", "replacement": "守灯人", "offset": 5}]}
    url = "/api/changes/demo/novel-edits"
    assert api.post(url, json=payload, headers={"Authorization": "test-only"}).status_code == 401
    api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "8"}
    assert api.post(url, json=payload).status_code == 404
    api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "7"}
    for invalid in [dict(offset=4), dict(offset=None), dict(replacement="<conception>隐藏</conception>")]:
        wrong = dict(payload, edits=[{**payload["edits"][0], **invalid}])
        assert api.post(url, json=wrong).status_code == 400
    item = api.post(url, json=payload).json()
    assert item["source"] == "author" and item["status"] == "pending"
    assert item == api.post(url, json=payload).json()
    assert file.read_bytes() == raw.encode()
    decision = dict(request_id=item["request_id"], digest=item["digest"], selected=[0], action="apply")
    assert api.post("/api/changes/demo/decision", json=decision).json()["status"] == "committed"
    assert file.read_bytes() == (raw[:-3] + "守灯人。").encode()
    assert api.post(url, json=payload).status_code == 409


def test_impact_matches_only_overlapping_saved_sources(api, capsys, tmp_path, monkeypatch):
    from pathlib import Path
    from uuid import uuid4
    from core.auth import get_current_user
    from core.utils import get_project_path
    from story.routes_manuscript import router as manuscript_router
    from story.novel_excerpts import save_excerpt, ExcerptWrite
    from mcp_server.spark_control.server import inspect_novel_impact, search_manuscripts

    api.app.include_router(manuscript_router)
    api.app.dependency_overrides[get_current_user] = lambda: {"user_id": "7"}
    path = Path(get_project_path("7", "demo")) / "stories" / "码头.md"
    path.write_text("🌊她把银钥匙藏好。\n银钥匙不见了。", encoding="utf-8")

    def search():
        current_user_id.set("7")
        return json.loads(search_manuscripts("demo", "她把银钥匙藏好"))["items"][0]

    hit = contextvars.Context().run(search)
    anchor = {key: hit[key] for key in ("path", "matched", "revision", "offset", "unit_id")}
    record = save_excerpt("7", "demo", uuid4(), ExcerptWrite(
        version=0, speaker="", text="藏到船底。", anchor=anchor, fork=True, branches=[
            dict(label="开门", outcome="入内", consequence=dict(cost="银钥匙", reward="回信", event="开门", text="")),
            dict(label="等待", outcome="天亮")]))
    query = dict(unit_id=hit["unit_id"], body_digest=hit["body_digest"], offset=hit["offset"] + 2, length=1)
    endpoint = "/api/manuscript/demo/passage/impact"
    data = api.post(endpoint, json=query).json()
    assert data["uses"] == [dict(excerpt=str(record.id), version=1, source_line=1, whole=True, lines=[], locked=[],
                                 rules=[dict(branch=1, field="cost", name="银钥匙")])]
    assert "藏到船底" not in str(data) and hit["matched"] not in str(data)

    def dispatch(request):
        return api.post(request.url.path, json=json.loads(request.content),
                        headers={"Authorization": request.headers["authorization"]})

    def inspect(owner):
        current_user_id.set(owner)
        return json.loads(inspect_novel_impact("demo", **query))

    assert main(["work", "impact", "--project", "demo", "--unit-id", hit["unit_id"],
                 "--body-digest", hit["body_digest"], "--offset", str(query["offset"]), "--length", "1",
                 "--json"], transport=httpx.MockTransport(dispatch)) == 0
    assert json.loads(capsys.readouterr().out)["data"] == data == contextvars.Context().run(inspect, "7")

    def director():
        from agents.agent_tools import get_tools_for_agent
        from core.request_context import set_agent_context
        from commands.catalog import PASSAGE_IMPACT, SEARCH
        set_agent_context("7", "demo")
        tools = {tool.name: tool for tool in get_tools_for_agent("agent_director", "7")}
        pair = ("search_manuscripts", "inspect_novel_impact", "inspect_novel_impacts")
        assert not set(pair).intersection(tool.name for tool in get_tools_for_agent("agent_critic", "7"))
        assert tools[pair[0]].args_schema is SEARCH.arguments
        assert tools[pair[1]].args_schema is PASSAGE_IMPACT.arguments
        before = [tools[name].tool_call_schema.model_json_schema() for name in pair]
        found = json.loads(tools[pair[0]].invoke({"query": "银", "scope": "novel", "limit": 1}))["items"][0]
        args = {key: found[key] for key in ("unit_id", "body_digest", "offset")}
        result = json.loads(tools[pair[1]].invoke(dict(**args, length=len(found["matched"]))))
        report = json.loads(tools[pair[2]].invoke({"input": [query, {**query, "unit_id": "0" * 64}]}))
        assert report["items"] == [result, "unavailable"]
        assert before == [tools[name].tool_call_schema.model_json_schema() for name in pair]
        return result

    assert contextvars.Context().run(director) == data
    assert "error" in contextvars.Context().run(inspect, "8")

    from story import novel_sources
    from mcp_server.spark_control.server import inspect_novel_impacts
    from unittest.mock import Mock

    other = path.with_name("山顶.md")
    other.write_text("她把银钥匙藏好。", encoding="utf-8")
    def second_unit():
        current_user_id.set("7")
        items = json.loads(search_manuscripts("demo", "银", scope="novel"))["items"]
        return next(row for row in items if row["path"] == other.name)

    second = contextvars.Context().run(second_unit)
    batch = [query, {**query, "offset": hit["offset"] + 9}, {**query, "body_digest": "0" * 64},
             {**query, "unit_id": "0" * 64}, {**query, "offset": 999},
             dict(unit_id=second["unit_id"], body_digest=second["body_digest"], offset=second["offset"], length=1)]
    read = Mock(wraps=novel_sources._read_source)
    monkeypatch.setattr(novel_sources, "_read_source", read)
    result = api.post(endpoint + "s", json={"input": batch}).json()
    assert read.call_count == 2
    rows = result["items"]
    assert rows[0] == data and rows[1]["uses"] == [] and rows[2]["status"] == "changed"
    assert rows[3:5] == ["unavailable", "invalid"] and rows[5]["uses"] == []
    assert api.post(endpoint + "s", json={"input": [query] * 51}).status_code == 422
    references = tmp_path / "引用.json"
    references.write_text(json.dumps(batch), encoding="utf-8")
    assert main(["work", "impacts", "--project", "demo", "--input", str(references), "--json"],
                transport=httpx.MockTransport(dispatch)) == 0

    def inspect_batch(owner):
        current_user_id.set(owner)
        return json.loads(inspect_novel_impacts("demo", batch))

    assert json.loads(capsys.readouterr().out)["data"] == result == contextvars.Context().run(inspect_batch, "7")
    assert contextvars.Context().run(inspect_batch, "8")["items"] == ["unavailable"] * len(batch)
    assert not api.post(endpoint, json={**query, "offset": hit["offset"] + 9}).json()["uses"]
    assert not api.post(endpoint, json={**query, "offset": hit["offset"] + 1}).json()["uses"][0]["rules"]
    from core.text_revision import commit_text
    commit_text(str(path), "换成铜钥匙。", expected=hit["revision"])
    stale = api.post(endpoint, json=query).json()
    assert stale["status"] == "changed" and not stale["uses"]
    path.write_text("另一份同名原稿。", encoding="utf-8")
    assert api.post(endpoint, json=query).status_code == 404
