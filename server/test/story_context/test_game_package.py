import json
from pathlib import Path

import pytest

from commands.__main__ import main
from story.game_check import GameRoutes, Manifest, inspect_package
from story.game_package import compile_package, PackageError

ROOT = Path(__file__).resolve().parents[3] / "client/src/examples/fog-harbor"
ROUTES = json.loads((ROOT / "routes.json").read_text(encoding="utf-8"))
FERRY = ROOT.parents[3] / "presenter/Portable/examples/ferry"


def test_host_samples_only_link_lines_reached_after_entry_and_successful_checks():
    from story.game_bindings import BindingTrace
    from story.game_runtime import replay_path

    source = (FERRY / "story.arc").read_text(encoding="utf8")
    package, receipt = compile_package(source)
    manifest = Manifest.model_validate_json((FERRY / "actions.json").read_bytes())
    sister, alone = GameRoutes.model_validate_json((FERRY / "routes.json").read_bytes()).root
    waiting = alone.model_copy(update={"id": "wait", "stop": "event", "stop_scene": "江心",
                                      "ending": "", "events": []})
    failed = alone.model_copy(update={"id": "invalid", "ending": "没出现的台词"})
    routes = GameRoutes(root=[waiting, sister, failed, alone])
    trace = BindingTrace(collect_samples=True)
    check = inspect_package(package, manifest, None, routes, source=source, trace=trace)
    assert [issue.code for issue in check.issues] == ["route_ending_missing"]
    assert [p.route for p in trace.samples[package.entry]] == [0, 1, 3]
    arrival = next(rule.entry for rule in package.rules if rule.scene == "江心")
    assert [p.route for p in trace.samples[arrival]] == [3]
    for index, points in trace.samples.items():
        for point in points:
            run = replay_path(package, receipt, routes.root[point.route].trial_path())
            visit = run.visits[point.step]
            assert (visit.at, visit.choices, visit.events) == (index, point.choices, point.events)


def test_event_coverage_is_per_entry_and_excludes_failed_routes():
    from story.game_bindings import BindingTrace, EventCoverage

    source = (FERRY / "story.arc").read_text(encoding="utf8")
    package, _ = compile_package(source)
    manifest = Manifest.model_validate_json((FERRY / "actions.json").read_bytes())
    routes = GameRoutes.model_validate_json((FERRY / "routes.json").read_bytes())
    sister, alone = routes.root
    waiting = alone.model_copy(update={"id": "wait", "stop": "event", "stop_scene": "江心",
                                      "ending": "", "events": []})
    failed = alone.model_copy(update={"ending": "没出现的台词"})
    trace = BindingTrace()
    report = inspect_package(package, manifest, None, GameRoutes(root=[sister, waiting, failed]),
                             source=source, trace=trace)
    assert [issue.code for issue in report.issues] == ["route_ending_missing"]
    events = {row.scene: row for row in trace.review().event_inputs}
    assert events["对岸"].event == events["江心"].event == "ferry_arrived"
    assert events["对岸"].received_routes == ["sister"] and not events["对岸"].waiting_routes
    assert events["江心"].waiting_routes == ["wait"] and not events["江心"].received_routes
    coverage = EventCoverage.from_inputs(list(events.values()))
    assert coverage.total == 2 and coverage.paired == 0
    assert {row.line: row.missing for row in coverage.examples} == {
        events["江心"].source_line: "received", events["对岸"].source_line: "waiting",
    }
    for row in events.values():
        assert source.splitlines()[row.source_line - 1].strip() == package.lines[row.entry].text


def test_changed_moment_follows_route_identity_and_skips_unvisited_dialogue():
    from story.game_review import first_changes

    source = (FERRY / "story.arc").read_text(encoding="utf8")
    routes = GameRoutes.model_validate_json((FERRY / "routes.json").read_bytes())
    after = GameRoutes(root=list(reversed(routes.root)))
    revised = source.replace("到了对岸，记得给我点一盏灯。", "天黑前记得点灯。\n    [黎音]\n    我认得那盏灯。")
    points = first_changes(*compile_package(source), routes, *compile_package(revised), after)
    assert len(points) == 1
    assert (points[0].route, points[0].step, points[0].kind) == (1, 2, "line")
    assert revised.splitlines()[points[0].line - 1].strip() == "天黑前记得点灯。"
    assert first_changes(*compile_package(source), routes, *compile_package("\n" + source), after) == []


def test_changed_moment_includes_final_settlement():
    from story.game_review import first_changes

    source = (FERRY / "story.arc").read_text(encoding="utf8")
    routes = GameRoutes.model_validate_json((FERRY / "routes.json").read_bytes())
    updated = routes.model_copy(deep=True)
    next(counter for counter in updated.root[0].counters if counter.key == "rescued").value = 2
    changed = source.replace('"rescued","op":"add","value":1', '"rescued","op":"add","value":2')
    points = first_changes(*compile_package(source), routes, *compile_package(changed), updated)
    assert [p.model_dump() for p in points] == [{"route": 0, "step": 4, "line": 0, "kind": "state"}]


def test_find_dialogue_uses_visits_not_pending_or_same_text():
    from story.game_runtime import LineQuery, routes_to_line

    source = ('# 岸边\n[甲]\n等我。\n@next 船上\n'
              '# 船上\n@meta conditions:{"var":"票","op":">","value":0}\n[乙]\n等我。')
    request = LineQuery(source=source, at=1, paths=[{}, {"initial": {"票": 1}}, {"choices": ["不存在"]}])
    result = routes_to_line(request)
    assert result.invalid == [2]
    assert [item.model_dump() for item in result.arrivals] == [
        {"route": 1, "step": 1, "line": 8, "choices": 0, "events": 0},
    ]


def test_trial_suggests_verified_starting_stock_only():
    from story.game_runtime import TrialInput, trial_game

    town = (FERRY.parent / "clocktown/story.arc").read_text(encoding="utf8")
    path = TrialInput(source=town, choices=["开门营业", "再接一位客人"], initial={"bread": 1})
    stopped = trial_game(path)
    assert stopped.counters["bread"] == 0 and stopped.suggested_initial == 2
    resumed = trial_game(path.model_copy(update={"initial": {"bread": stopped.suggested_initial}}))
    assert resumed.status == "choice" and resumed.visits[-1].counters == {"bread": 1, "days": 1}
    # 前一场强制清零时，增加开局数量也无法通过。
    source = ('# 起点\n@meta effects:{"key":"x","value":0}\n[甲]\n来了。\n@next 终点\n'
              '# 终点\n@meta conditions:{"var":"x","op":">","value":0}\n[乙]\n走吧。')
    locked = trial_game(TrialInput(source=source))
    assert locked.status == "blocked" and locked.suggested_initial is None


@pytest.mark.parametrize("folder", [ROOT, FERRY, FERRY.parent / "clocktown"])
def test_author_trial_preserves_route_stops_and_observable_actions(folder):
    from story.game_runtime import TrialInput, trial_game

    source = (folder / "story.arc").read_text(encoding="utf8")
    for route in GameRoutes.model_validate_json((folder / "routes.json").read_bytes()).root:
        result = trial_game(TrialInput(source=source, choices=route.choices, events=route.events,
                                       initial={pair.key: pair.value for pair in route.initial}))
        assert result.status == (route.stop or "end"), route.id
        if route.stop:
            assert result.package.lines[result.pending].scene == route.stop_scene
        played = [result.package.lines[visit.at] for visit in result.visits]
        assert not route.ending or any(route.ending in line.text for line in played)
        assert [act for line in played for act in line.actions] == route.actions
        assert {v.mark for v in result.visits if v.mark} == set(route.marks)
        assert result.counters == {pair.key: pair.value for pair in route.counters}


def test_clocktown_checks_stop_location_inventory_and_repeat_rewards():
    town = FERRY.parent / "clocktown"
    package, _ = compile_package((town / "story.arc").read_text(encoding="utf8"))
    manifest = Manifest.model_validate_json((town / "actions.json").read_bytes())
    routes = GameRoutes.model_validate_json((town / "routes.json").read_bytes())
    result = inspect_package(package, manifest, None, routes)
    assert not result.issues and all(item.completed for item in result.routes)
    assert {item.id: item.stopped for item in result.routes if item.stopped} == {
        "guild-repeat": "played", "guild-no-data": "missing", "lock-closed": "event",
        "bakery-sold-out": "blocked", "north-unready": "blocked",
    }
    cases = {item.id: item for item in routes.root}
    cases["guild-repeat"].stop_scene = "北门"
    cases["guild-no-data"].stop = "blocked"
    cases["bakery-sold-out"].initial[0].value = 2
    cases["lock-closed"].events = ["拨对三枚齿轮"]
    failures = inspect_package(package, manifest, None, routes).issues
    assert {issue.route_id for issue in failures} == {
        "guild-repeat", "guild-no-data", "bakery-sold-out", "lock-closed",
    }


def test_task_settlement_event_and_save_boundary():
    from story.game_check import Save
    source = (FERRY / "story.arc").read_text(encoding="utf8")
    package, _ = compile_package(source)
    assert package.format == "sparkarc.game.v2"
    manifest = Manifest.model_validate_json((FERRY / "actions.json").read_bytes())
    routes = GameRoutes.model_validate_json((FERRY / "routes.json").read_bytes())
    wait = next(rule.entry for rule in package.rules if rule.event)
    save = Save(revision=package.revision, at=wait, marks=["ticket_checked"], pending=True,
                counters=[{"key": "tickets", "value": 0}])
    result = inspect_package(package, manifest, save, routes, source=source)
    assert not result.issues and all(item.completed for item in result.routes)
    routes.root[0].events = ["wrong_boat"]
    routes.root[1].counters[0].value = 1
    save.at = -1
    assert [issue.code for issue in inspect_package(package, manifest, save, routes).issues] == [
        "invalid_save", "route_entry_event", "route_counters_mismatch"]
    blocked, _ = compile_package(source.replace('">=","value":1', '">=","value":2'))
    assert all(issue.code == "route_entry_blocked" for issue in inspect_package(blocked, manifest, None, routes).issues)


def test_legacy_package_does_not_change_format_or_add_empty_rules():
    package, _ = compile_package((ROOT / "story.arc").read_text(encoding="utf8"))
    assert package.format == "sparkarc.game.v1" and "rules" not in package.model_dump()
    with pytest.raises(PackageError):
        compile_package('# 门\n@meta effects:{"key":"coin","value":true}\n[旁白]\n门开了。')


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


def test_save_preview_never_accepts_or_mutates_a_stale_slot(tmp_path, capsys):
    source = (FERRY / "story.arc").read_text(encoding="utf8")
    previous, _ = compile_package(source)
    at = next(rule.entry for rule in previous.rules if rule.event)
    saved = dict(revision=previous.revision, at=at, pending=True, marks=["ticket_checked"],
                 counters=[dict(key="tickets", value=0)])
    package, prior, slot = (tmp_path / name for name in ("new.json", "old.json", "save.json"))
    prior.write_text(previous.model_dump_json(), encoding="utf8")
    slot.write_text(json.dumps(saved), encoding="utf8")
    original = slot.read_bytes()

    def check(text, code):
        package.write_text(compile_package(text)[0].model_dump_json(), encoding="utf8")
        assert main(["game", "check", "--package", str(package), "--previous-package", str(prior),
                     "--save", str(slot), "--manifest", str(FERRY / "actions.json"), "--json"]) == code
        data = json.loads(capsys.readouterr().out)["data"]
        assert slot.read_bytes() == original
        if code:
            assert data["issues"][0]["code"] == "stale_save"
        return data["save_review"]

    assert check(source, 0)["recommendation"] == "keep"
    edit = check(source.replace("过了这道门", "踏过门槛"), 5)
    assert edit["recommendation"] == "test_copy" and edit["candidate_at"] == at
    change = check(source.replace('">=","value":1', '">=","value":2'), 5)
    assert change["recommendation"] == "new_slot" and change["fresh_entry"] == previous.entry
    assert "candidate_at" not in change
    slot.write_text(json.dumps({**saved, "at": -1}), encoding="utf8")
    original = slot.read_bytes()
    assert check(source.replace("过了这道门", "踏过门槛"), 5)["recommendation"] == "blocked"


def test_voice_map_distinguishes_same_dialogue_on_two_routes(tmp_path, capsys):
    from uuid import uuid4
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from core.auth import get_current_user
    from story.game_voice import VoiceRequest, bind_voices
    from story.routes_manuscript import router

    source = """# 车站
[旁白]
车来了。
<choice>
  <opt text="回家">
    [旁白]
    好。
  </opt>
  <opt text="留下">
    [旁白]
    好。
    @next 后来
  </opt>
</choice>

# 后来
@meta trigger_event:汽笛
[旁白]
信到了。
"""
    def line(track, source):
        return dict(track=track, source=source, key=str(uuid4()), speaker="", review=False, selected=True)

    home = line("choice:回家", "好。")
    stay = line("choice:留下", "好。")
    after = line("after:留下", "信到了。")
    data = dict(source=source, excerpt=str(uuid4()), version=1, language="zh-CN",
                path=dict(choices=["留下"], events=["汽笛"]),
                rows=[line("main", "车来了。"), stay, {**after, "review": True}])
    target = tmp_path / "voice.json"
    target.write_text(json.dumps(data), encoding="utf-8")
    assert main(["recording", "bind", "--input", str(target), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)["data"]
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: {"user_id": "7"}
    with TestClient(app) as client:
        assert client.post("/api/manuscript/game-voices", json=data).json() == result
    assert "好。" not in str(result)
    pack, _ = compile_package(source)
    assert result["revision"] == pack.revision
    assert result["slots"][1]["at"] == pack.lines[pack.entry].choices[1].to
    assert result["slots"][1]["key"] == stay["key"]
    assert result["slots"][2]["status"] == "review"

    from story.game_voice import VoiceMap, check_voice_route
    package = tmp_path / "story.json"
    package.write_text(pack.model_dump_json(), encoding="utf-8")
    captions = tmp_path / "captions.json"
    translated = {"at": result["slots"][1]["at"], "text": "Private caption"}

    def inspect_captions(rows, code, revision=pack.revision):
        captions.write_text(json.dumps(dict(format="sparkarc.captions.v1", revision=revision,
                                            language="en", lines=rows)), encoding="utf8")
        assert main(["recording", "captions", "--package", str(package), "--input", str(captions), "--json"]) == code
        output = capsys.readouterr().out
        assert "Private caption" not in output
        return json.loads(output)

    assert inspect_captions([translated], 0)["data"]["original"] == len(pack.lines) - 1
    inspect_captions([translated], 2, "0" * 64)
    inspect_captions([translated, translated], 2)
    inspect_captions([dict(translated, at=len(pack.lines))], 2)
    clips = tmp_path / "voices"
    clips.mkdir()
    (clips / "unrelated-private.mp3").write_bytes(b"ignored")
    selected = clips / (stay["key"] + ".wav")
    selected.write_bytes(b"file-presence-only")
    (clips / (after["key"] + ".ogg")).write_bytes(b"pending")
    opening = clips / (data["rows"][0]["key"] + ".mp3")
    opening.touch()

    def verify(mapping, code):
        target.write_text(json.dumps(mapping), encoding="utf-8")
        assert main(["recording", "check", "--input", str(target), "--package", str(package),
                     "--clips", str(clips), "--json"]) == code
        report = json.loads(capsys.readouterr().out)["data"]
        assert "unrelated-private" not in str(report) and str(clips) not in str(report)
        assert report["complete"] == (code == 0)
        return [row["state"] for row in report["files"]]

    assert verify(result, 5) == ["unusable", "matched", "review"]
    selected.with_suffix(".ogg").write_bytes(b"second")
    opening.unlink()
    assert verify(result, 5) == ["absent", "ambiguous", "review"]
    selected.with_suffix(".ogg").unlink()
    opening.write_bytes(b"first")
    approved = bind_voices(VoiceRequest(**{**data, "rows": [data["rows"][0], stay, after]}))
    assert verify(approved.model_dump(mode="json"), 0) == ["matched"] * 3
    back = bind_voices(VoiceRequest(**{**data, "path": {"choices": ["回家"]}, "rows": [data["rows"][0], home]}))
    (clips / (home["key"] + ".wav")).write_bytes(b"home")
    assert verify([approved.model_dump(mode="json"), back.model_dump(mode="json")], 0) == ["matched"] * 4
    from story.game_voice import merged_voice_slots
    with pytest.raises(ValueError):
        merged_voice_slots(pack, [approved, back.model_copy(update={"language": "ja"})])
    with pytest.raises(ValueError):
        merged_voice_slots(pack, [approved, back.model_copy(update={"slots": [
            back.slots[0].model_copy(update={"key": uuid4()}), back.slots[1]]})])
    with pytest.raises(ValueError):
        check_voice_route(pack, VoiceMap(**{**result, "revision": "0" * 64}))
    with pytest.raises(ValueError):
        check_voice_route(pack, VoiceMap(**{**result, "slots": result["slots"][:2]}))
    for wrong in (home, {**stay, "source": "改了"}, {**stay, "key": after["key"]}):
        with pytest.raises(ValueError):
            bind_voices(VoiceRequest(**{**data, "rows": [data["rows"][0], wrong, after]}))
    with pytest.raises(ValueError):
        bind_voices(VoiceRequest(**{**data, "path": {"choices": ["留下"]}}))


def test_recording_stage_publishes_only_complete_wav_directory(tmp_path):
    import wave
    from uuid import uuid4
    from commands.catalog import VoiceStageInput
    from commands.game_delivery import stage_voices
    from story.game_voice import VoiceRequest, bind_voices

    source = "# 渡口\n[旁白]\n风停了。\n[旁白]\n走吧。"
    rows = [dict(key=uuid4(), track="main", source=line, speaker="", selected=True, review=False)
            for line in ["风停了。", "走吧。"]]
    mapping = bind_voices(VoiceRequest(source=source, excerpt=uuid4(), version=1, language="zh",
                                       path={}, rows=rows))
    package = tmp_path / "story.json"
    package.write_text(compile_package(source)[0].model_dump_json(), encoding="utf-8")
    target = tmp_path / "kit"
    args = VoiceStageInput(input=mapping, package=str(package), clips=str(tmp_path), output=str(target))
    paths = [tmp_path / f"{row['key']}.wav" for row in rows]

    def silent(path):
        with wave.open(str(path), "wb") as out:
            out.setparams((1, 2, 16000, 8000, "NONE", ""))
            out.writeframes(bytes(16000))

    silent(paths[0])
    paths[1].write_bytes(b"truncated")
    with pytest.raises(PackageError):
        stage_voices(args)
    assert not target.exists()
    silent(paths[1])
    assert stage_voices(args).count == 2
    assert sorted(p.name for p in (target / "voices" / mapping.revision).iterdir()) == ["0.wav", "1.wav"]
    with pytest.raises(PackageError):
        stage_voices(args)


def test_caption_carry_only_keeps_unchanged_dialogue_at_stable_positions(tmp_path, capsys):
    source = "# 海港\n[旁白]\n别走。\n等船。\n别走。\n"
    original = compile_package(source)[0]
    old, new, incoming, output = (tmp_path / name for name in ("old.json", "new.json", "en.json", "out.json"))
    old.write_text(original.model_dump_json(), encoding="utf8")
    rows = [{"at": i, "text": f"private-{i}"} for i in range(len(original.lines))]
    assert len(rows) == 3
    incoming.write_text(json.dumps(dict(format="sparkarc.captions.v1", revision=original.revision,
                                        language="en", lines=rows)), encoding="utf8")
    base = ["recording", "carry", "--input", str(incoming), "--previous-package", str(old),
            "--package", str(new), "--json"]

    def run(script, write=False, code=5):
        current = compile_package(script)[0]
        new.write_text(current.model_dump_json(), encoding="utf8")
        assert main(base + (["--output", str(output)] if write else [])) == code
        report = capsys.readouterr().out
        assert "private-" not in report
        return json.loads(report).get("data")

    assert run(source, code=0)["kept"] == [0, 1, 2]
    removed = run(source.replace("别走。", "", 1), write=True)
    assert not removed["written"] and not output.exists()
    assert sorted(row["reason"] for row in removed["review"]) == ["ambiguous", "ambiguous", "structure"]
    changed = source.replace("等船。", "等我。")
    preview = run(changed)
    assert not preview["written"] and not output.exists()
    assert preview["kept"] == [0, 2] and preview["review"] == [{"at": 1, "reason": "rewritten", "candidate": 1}]
    assert run(changed, write=True)["written"]
    saved = json.loads(output.read_bytes())
    assert saved["revision"] == compile_package(changed)[0].revision
    assert saved["lines"] == [rows[0], rows[2]]
    run(source, write=True, code=2)
    assert json.loads(output.read_bytes()) == saved
