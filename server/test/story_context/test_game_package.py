import json
from pathlib import Path

import pytest

from commands.__main__ import main
from story.game_check import GameRoutes, Manifest, inspect_package
from story.game_package import compile_package, PackageError

ROOT = Path(__file__).resolve().parents[3] / "client/src/examples/fog-harbor"
ROUTES = json.loads((ROOT / "routes.json").read_text(encoding="utf-8"))


def test_passage_rejects_embedded_source_text_and_invalid_ranges():
    reference = dict(unit_id="a" * 64, body_digest="b" * 64, offset=0, length=3)
    for invalid in (dict(reference, text="私稿"), dict(reference, offset=-1), dict(reference, length=True)):
        with pytest.raises(PackageError, match="第 2 行"):
            compile_package(f"# 夜\n@meta passage:{json.dumps(invalid)}\n[旁白]\n风停了。")


def test_delivery_runs_all_routes_and_locates_first_difference(tmp_path, capsys):
    package, _ = compile_package((ROOT / "story.arc").read_text(encoding="utf-8"))
    path = tmp_path / "story.json"
    path.write_text(package.model_dump_json(), encoding="utf-8")
    routes = tmp_path / "routes.json"
    routes.write_text(json.dumps([
        dict(ROUTES[0], actions=[{"name": "light", "args": ["other"]}]),
        dict(ROUTES[1], choices=[]), ROUTES[2], dict(ROUTES[3], marks=[]),
    ]))
    assert main(["game", "check", "--package", str(path), "--routes", str(routes),
                 "--manifest", str(ROOT.parents[3] / "presenter/Portable/actions.json"), "--json"]) == 5
    report = json.loads(capsys.readouterr().out)["data"]
    assert [(i["route_id"], i["code"]) for i in report["issues"]] == [
        ("A", "route_action_mismatch"), ("B1", "route_choice_required"), ("C", "route_marks_mismatch")]
    assert all(i["step"] > 0 and i["line_index"] is not None for i in report["issues"])
    assert report["routes"][2]["completed"] and report["routes"][2]["choices"] == 4


def test_route_does_not_guess_duplicate_labels_or_silently_end_loops():
    manifest = Manifest.model_validate({"schema": "sparkarc.game.actions@1", "actions": []})
    for body, choices, code, step in [
        ('<choice>\n<opt text="走">\n[旁白]\n甲\n</opt>\n<opt text="走">\n[旁白]\n乙\n</opt>\n</choice>',
         ["走"], "route_choice_ambiguous", 1),
        ("@next 门", [], "route_step_limit", 4096),
    ]:
        package, _ = compile_package("# 门\n[旁白]\n开场\n" + body)
        routes = GameRoutes.model_validate([dict(id="loop", choices=choices, ending="开场", actions=[], marks=[])])
        report = inspect_package(package, manifest, None, routes)
        assert not report.routes[0].completed
        assert [(issue.code, issue.step) for issue in report.issues] == [(code, step)]


@pytest.mark.parametrize("route", ROUTES, ids=lambda r: r["id"])
def test_engine_neutral_edges_match_author_choices(route):
    source = (ROOT / "story.arc").read_text(encoding="utf-8")
    package, receipt = compile_package(source)
    assert receipt.actions == ["light"] and receipt.omitted_visuals == 1
    assert receipt.revision == compile_package(source.replace("\n", "\r\n"))[1].revision
    index = package.entry
    choices = iter(route["choices"])
    marks, actions, text = [], [], []
    for _ in range(100):
        node = package.lines[index]
        text.append(node.text)
        actions.extend(action.model_dump() for action in node.actions)
        edge = node.advance
        if node.choices:
            label = next(choices)
            edge = next(e for e in node.choices if e.label == label)
        if edge.mark:
            marks.append(edge.mark)
        index = edge.to
        if index == -1:
            break
    assert index == -1 and not list(choices)
    assert route["ending"] in "".join(text)
    assert marks == route["marks"]
    assert actions == route["actions"]


def test_parent_continuation_and_private_notes():
    source = """# 开始
<conception>未公开笔记</conception>
[旁白]
选吧
<choice>
  <opt text="继续">
    [旁白]
    分支
  </opt>
</choice>
[旁白]
返回"""
    package, _ = compile_package(source)
    assert "未公开笔记" not in package.model_dump_json()
    branch = package.lines[package.lines[package.entry].choices[0].to]
    assert package.lines[branch.advance.to].text == "返回"


@pytest.mark.parametrize("source", [
    "# A\n[旁白]\n开始\n@next B",
    "# A\n[旁白]\n开始\n# A\n[旁白]\n重复",
    "# A\n@meta conditions:{}\n[旁白]\n有门槛",
    "# A\n@meta unknown:1\n[旁白]\n忽略条件会改变剧情",
])
def test_reject_incompatible_graph(source):
    with pytest.raises(PackageError):
        compile_package(source)


def test_cli_export_no_overwrite(tmp_path, capsys):
    output = tmp_path / "story.json"
    args = ["game", "build", "--file", str(ROOT / "story.arc"), "--output", str(output), "--json"]
    assert main(args) == 0
    receipt = json.loads(capsys.readouterr().out)["data"]
    assert receipt["revision"] == json.loads(output.read_text(encoding="utf-8"))["revision"]
    output.write_text("保留", encoding="utf-8")
    assert main(args) == 2
    assert output.read_text(encoding="utf-8") == "保留"


def test_check_game_delivery(tmp_path, capsys):
    package, _ = compile_package((ROOT / "story.arc").read_text(encoding="utf-8"))
    path = tmp_path / "story.json"
    manifest = tmp_path / "actions.json"
    save = tmp_path / "save.json"
    args = ["game", "check", "--package", str(path), "--manifest", str(manifest), "--save", str(save), "--json"]
    path.write_text(package.model_dump_json(), encoding="utf-8")
    save.write_text(json.dumps(dict(at=-1, revision=package.revision, marks=["fog_final"])))
    manifest.write_bytes((ROOT.parents[3] / "presenter/Portable/actions.json").read_bytes())
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out)["data"]["calls"] > 0

    save.write_text(json.dumps(dict(at=0, revision="old", marks=[])))
    unity = {"schema": "sparkarc.unity.actions@1", "actions": []}
    for params, expected in [(None, "missing_action"), ([], "argument_count"),
                             (["int"], "argument_type"), (["string[]"], None)]:
        if params is not None:
            unity["actions"] = [{"act_name": "light", "func_name": "SwitchLight",
                                 "parameters": [{"type": p, "optional": False} for p in params]}]
        manifest.write_text(json.dumps(unity))
        assert main(args) == 5
        issues = json.loads(capsys.readouterr().out)["data"]["issues"]
        assert {item["code"] for item in issues} == ({"stale_save", expected} if expected else {"stale_save"})

    package.entry = -1
    for update_revision in [False, True]:
        if update_revision:
            package.revision = package.content_revision()
        path.write_text(package.model_dump_json(), encoding="utf-8")
        assert main(args) == 2
        assert json.loads(capsys.readouterr().out)["error"]["code"] == "invalid_game_package"


@pytest.mark.parametrize("body,number", [
    ("# A\n[旁白]\n开场\n@next 缺失", 4),
    ("# A\n[旁白]\n开场\n# A\n[旁白]\n重复", 4),
    ("# A\n@act progress:main\n[旁白]\n开场", 2),
    ("# A\n[旁白]\n开场\n@act progress:main\n@act progress:end", 4),
    ("# A\n@meta once_key:start\n@meta once_key:end\n[旁白]\n开场", 2),
    ("# A\n@next A\n[旁白]\n开场", 2),
    ("# A\n[旁白]\n开场\n@next A\n@next A", 4),
    ("# A\n[旁白]\n开场\n@next A\n@next B\n# B\n[旁白]\n到达", 4),
    ("# A\n[旁白]\n开场\n<conception>\n隐私", 4),
    ("# A\n[旁白]\n开场\n</conception>", 4),
    ("# A\n[旁白]\n开场\n<conception><conception>隐私</conception>", 4),
])
def test_publish_rejects_lost_links_and_broken_notes(tmp_path, capsys, body, number):
    path = tmp_path / "source.arc"
    target = tmp_path / "output.json"
    path.write_bytes(body.encode())
    assert main(["game", "build", "--file", str(path), "--output", str(target), "--json"]) == 2
    error = json.loads(capsys.readouterr().out)["error"]
    assert error["code"] == "invalid_game_package" and f"第 {number} 行" in error["message"]
    assert "隐私" not in str(error) and "开场" not in str(error)
    assert not target.exists() and path.read_bytes() == body.encode()


def test_publish_masks_private_scene_headers_before_linking():
    source = "# A\n[旁白]\n出发\n<Conception>\n# 隐私\n[旁白]\n构思\n@next 缺失\n</Conception>\n@next B\n# B\n[旁白]\n到达"
    package, _ = compile_package(source)
    assert {line.scene for line in package.lines} == {"A", "B"}
    assert "构思" not in package.model_dump_json()
    with pytest.raises(PackageError, match="第 10 行"):
        compile_package(source.replace("@next B", "@next 不存在"))


def test_repeat_action_across_lines_is_preserved():
    source = "# A\n@meta once_key:start\n[旁白]\n开场\n@act progress:main\n[旁白]\n结束\n@act progress:end"
    package, _ = compile_package(source)
    first = package.lines[package.entry]
    last = package.lines[first.advance.to]
    assert first.actions[0].args == ["main"]
    assert last.actions[0].args == ["end"]
    assert last.advance.mark == "start"


def test_source_map_tracks_nested_choices_and_actions_without_invalidating_saves(tmp_path, capsys):
    source = """# 门
@intro
开场

@meta once_key:door
<conception>
秘密
</conception>
[旁白]
风
风
<choice>
<opt text="左">
[旁白]
风
<choice>
<opt text="回">
[旁白]
@act unlock:1
</opt>
</choice>
</opt>
<opt text="右">
[旁白]
风
</opt>
</choice>
[旁白]
风
# 外
[旁白]
风"""
    package, receipt = compile_package(source)
    shifted, other = compile_package(source.replace("秘密", "秘密\n笔记"))
    assert receipt.revision == other.revision and receipt.source_revision != other.source_revision
    assert "秘密" not in package.model_dump_json()
    loc = package.source_map.locations
    first = package.entry
    fork = package.lines[first].advance.to
    left, right = [edge.to for edge in package.lines[fork].choices]
    action = package.lines[left].choices[0].to
    resume = package.lines[action].advance.to
    assert [loc[i].line for i in (first, fork, left, action, right, resume)] == [10, 11, 15, 18, 25, 29]
    assert loc[fork].choices == [13, 23] and loc[left].choices == [17]
    assert shifted.source_map.locations[action].actions == [20]
    assert next(loc[i].line for i, line in enumerate(package.lines) if line.scene == "外") == 32

    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"schema": "sparkarc.game.actions@1", "actions": []}))
    path = tmp_path / "game.json"
    args = ["game", "check", "--package", str(path), "--manifest", str(manifest), "--json"]
    original = tmp_path / "story.arc"
    original.write_bytes(source.encode())
    for legacy in (False, True):
        path.write_text(package.model_dump_json(exclude={"source_map"} if legacy else set()), encoding="utf-8")
        assert main(args) == 5
        report = json.loads(capsys.readouterr().out)["data"]
        assert report["source_revision"] == (None if legacy else receipt.source_revision)
        assert report["issues"][0]["source_line"] == (None if legacy else 19)
        assert main([*args, "--source", str(original)]) == 5
        checked = json.loads(capsys.readouterr().out)["data"]
        assert checked["source_check"] == ("runtime_only" if legacy else "verified")
        assert checked["issues"][0]["source_line"] == 19

    path.write_text(package.model_dump_json(), encoding="utf-8")
    original.write_bytes(source.replace("秘密", "新笔记").encode())
    assert main([*args, "--source", str(original)]) == 5
    stale = json.loads(capsys.readouterr().out)["data"]
    assert stale["source_check"] == "mismatch"
    assert {issue["code"] for issue in stale["issues"]} == {"source_mismatch", "missing_action"}
    assert all(issue["source_line"] is None for issue in stale["issues"])
    loc[action].actions[0] = 1
    path.write_text(package.model_dump_json(), encoding="utf-8")
    assert main(args) == 2
