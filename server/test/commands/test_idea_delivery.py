"""同一作品经过命令行和工作台试演时，成功与止步的语义一致。"""
import json
from pathlib import Path

import pytest

from commands.catalog import GameInitInput, IdeaBuildInput, YarnBuildInput
from commands.game_delivery import build_idea, build_yarn, init_game
from story.game_package import PackageError
from story.game_runtime import TrialCases, TrialInput, trial_cases, trial_game
from story.game_check import GameRoutes


def test_offline_arrivals_return_only_replayable_positions(tmp_path, capsys):
    from commands.__main__ import main
    from story.game_package import compile_package
    from story.game_review import verify_reader_focus

    source = "# 港口\n[旁白]\n这句不应导出"
    path = tmp_path / "brief.json"
    route = {"id": "pier", "choices": [], "actions": [], "marks": [], "ending": "导出"}
    rows = [route]
    args = ["game", "arrivals", "--handoff", str(path), "--json", "--line"]
    def write():
        path.write_text(json.dumps({"format": "sparkarc.handoff.v1", "reader_review": {"reply": "回信私密"},
                                    "files": {"story.arc": source, "routes.json": rows}}), encoding="utf8")

    write()
    assert main([*args, "3"]) == 0
    result = json.loads(capsys.readouterr().out)["data"]
    assert "导出" not in str(result) and "私密" not in str(result)
    assert len(result["points"]) == 1 and result["routes_checked"] == 1
    verify_reader_focus(*compile_package(source), GameRoutes.model_validate(rows), result["points"][0])
    assert main([*args, "3", "--baseline", result["baseline"]]) == 0
    rows.append({**route, "id": "old", "choices": ["过期"]})
    write()
    assert main([*args, "3", "--baseline", result["baseline"]]) == 2
    capsys.readouterr()
    write()
    assert main([*args, "3"]) == 5
    assert json.loads(capsys.readouterr().out)["data"]["invalid_routes"] == ["old"]
    assert main([*args, "1"]) == 2
    rows[1]["id"] = route["id"]
    write()
    assert main([*args, "3"]) == 2


def test_private_trial_case_matches_two_file_bookmark(tmp_path, capsys):
    from commands.__main__ import main

    fixture = Path(__file__).resolve().parents[3] / "client/src/services/__tests__/trialBookmark.json"
    sample = json.loads(fixture.read_bytes())
    path = tmp_path / "night.trial.json"
    case = dict(format="sparkarc.trial.case.v1", source=sample["source"], mark=sample["mark"])
    path.write_text(json.dumps(case), encoding="utf8")
    args = ["game", "bookmark", "--input", str(path), "--json"]
    assert main(args) == 0
    report = json.loads(capsys.readouterr().out)["data"]
    assert report["status"] == "verified" and report["stage"] == "event"
    assert report["pending_line"] == 15 and report["line"] == 7
    assert "点灯" not in json.dumps(report, ensure_ascii=False)
    assert main([*args, "--file", "other.arc"]) != 0
    capsys.readouterr()
    case["source"] += "\n"
    path.write_text(json.dumps(case), encoding="utf8")
    assert main(args) == 5
    assert json.loads(capsys.readouterr().out)["data"]["status"] == "source_changed"
    path.write_text(json.dumps(sample["mark"]), encoding="utf8")
    assert main(args) != 0
    capsys.readouterr()
    draft = tmp_path / "night.arc"
    draft.write_bytes(sample["source"].encode("utf8"))
    assert main([*args, "--file", str(draft)]) == 0
    assert json.loads(capsys.readouterr().out)["data"] == report


def test_reproduce_case_preserves_observed_stop_for_engine_init(tmp_path, capsys):
    from commands.__main__ import main

    fixture = Path(__file__).resolve().parents[3] / "client/src/services/__tests__/trialBookmark.json"
    sample = json.loads(fixture.read_bytes())
    source = tmp_path / "night.trial.json"
    output = tmp_path / "replay.handoff.json"
    case = dict(format="sparkarc.trial.case.v1", source=sample["source"], mark=sample["mark"])
    source.write_text(json.dumps(case), encoding="utf8")
    args = ["game", "reproduce", "--input", str(source), "--output", str(output), "--json"]
    assert main(args) == 0
    capsys.readouterr()
    handoff = json.loads(output.read_bytes())
    assert handoff["reader_review"]["focus"]["line"] == 7
    route, = handoff["files"]["routes.json"]
    assert route["choices"] == ["等灯亮"] and route["stop"] == "event" and route["stop_scene"] == "河口"
    assert route["events"] == [] and route["actions"] == [] and route["ending"] == "等她把灯点起来。"
    assert main(["game", "init", "--handoff", str(output), "--output", str(tmp_path / "trial"), "--json"]) == 0
    report = json.loads(capsys.readouterr().out)["data"]["check"]
    assert not report["issues"] and report["routes"][0]["stopped"] == "event"
    assert main(["game", "sync", "--directory", str(tmp_path / "trial"), "--handoff", str(output), "--json"]) != 0
    assert "复测" in capsys.readouterr().out
    assert main(args) != 0
    assert json.loads(output.read_bytes()) == handoff
    case["mark"]["checkpoint"] = "0" * 64
    source.write_text(json.dumps(case), encoding="utf8")
    bad = tmp_path / "bad.json"
    assert main([*args[:-2], str(bad), "--json"]) != 0
    assert not bad.exists()


def test_pair_only_compares_same_path_and_one_received_event(tmp_path, capsys):
    from commands.__main__ import main

    fixture = Path(__file__).resolve().parents[3] / "client/src/services/__tests__/trialBookmark.json"
    sample = json.loads(fixture.read_bytes())
    pair = dict(format="sparkarc.trial.pair.v1", source=sample["source"], mark=sample["mark"], after=sample["after"])
    source = tmp_path / "night.json"
    after = tmp_path / "after.json"
    output = tmp_path / "check.json"
    args = ["game", "reproduce", "--input", str(source), "--output", str(output), "--json"]
    source.write_text(json.dumps(pair), encoding="utf8")
    assert main(args) == 0
    report = json.loads(capsys.readouterr().out)["data"]["check"]
    assert not report["issues"] and len(report["routes"]) == 2
    brief = json.loads(output.read_bytes())
    waiting, received = brief["files"]["routes.json"]
    assert waiting["stop"] == "event" and waiting["events"] == []
    assert received["events"] == ["点灯"] and received["ending"] == "水面浮起一片火光。"
    assert brief["reader_review"]["routes"] == [waiting["id"], received["id"]]
    single = dict(format="sparkarc.trial.case.v1", source=sample["source"], mark=sample["mark"])
    source.write_text(json.dumps(single), encoding="utf8")
    second = dict(single, mark=sample["after"])
    after.write_text(json.dumps(second), encoding="utf8")
    target = tmp_path / "both.json"
    separate = [*args[:-2], str(target), "--after", str(after), "--json"]
    assert main(separate) == 0
    assert json.loads(target.read_bytes()) == brief
    for invalid in [single, dict(second, source=sample["source"] + "\n"),
                    dict(second, mark=dict(sample["after"], checkpoint="0"*64)),
                    *(dict(second, mark=dict(sample["after"], path=dict(sample["after"]["path"], **change)))
                      for change in ({"initial": {"船票": 1}}, {"choices": []}, {"events": ["点灯", "点灯"]}))]:
        after.write_text(json.dumps(invalid), encoding="utf8")
        bad = tmp_path / "bad.json"
        assert main([*args[:-2], str(bad), "--after", str(after), "--json"]) != 0
        assert not bad.exists()


def test_quest_handoff_includes_actual_stops_and_only_settles_once(tmp_path):
    sample = Path(__file__).resolve().parents[3] / "presenter/Portable/examples/ferry/SparkArc.idea.json"
    idea = json.loads(sample.read_bytes())
    change = idea["branches"][0]["consequence"]
    change.update(owned=True, quest=dict(name="渡河", step="complete", requires="送信", excludes="巡夜"))
    idea["branches"][1]["consequence"] = dict(cost="", reward="", event="", text="渡船走了。",
                                                quest=dict(name="渡河", step="fail"))
    output = tmp_path / "brief.json"
    built = build_idea(IdeaBuildInput(input=idea, output=str(output)))
    assert not built.check.issues
    files = json.loads(output.read_bytes())["files"]
    routes = GameRoutes.model_validate(files["routes.json"]).root
    results = trial_cases(TrialCases(source=files["story.arc"], paths=[r.trial_path() for r in routes]))
    outcomes = dict(zip((r.id for r in routes), results, strict=True))
    # 作者改过任务状态后，整组选择都用相同开局，不预置成功用例的到场信号。
    for required in (1, 2):
        initial = {"船票": 1, "quest.渡河": 1, "quest.送信": required, "quest.巡夜": 0}
        cases = TrialCases(source=files["story.arc"], paths=[
            {"initial": initial, "choices": route.choices} for route in routes[:2]
        ])
        readings = trial_cases(cases)
        assert readings[0].status == ("blocked" if required == 1 else "event")
        for path, reading in zip(cases.paths, readings, strict=True):
            run = trial_game(TrialInput(source=cases.source, **path.model_dump()))
            assert (run.status, run.key, run.counters) == (reading.status, reading.key, reading.counters)
            assert run.package.lines[run.visits[-1].at].text == reading.text
    success = outcomes["1"]
    assert success.counters == {"船票": 0, "回信": 1, "quest.渡河": 2, "quest.送信": 2, "quest.巡夜": 0}
    assert success.actions == 1 and outcomes["2"].counters["quest.渡河"] == 3
    for suffix, key in [("quest", "quest.渡河"), ("unstarted", "quest.渡河"), ("requires", "quest.送信"),
                        ("excludes", "quest.巡夜"), ("empty", "船票"), ("waiting", "渡船靠岸")]:
        stop = outcomes["1-" + suffix]
        assert stop.status == ("event" if suffix == "waiting" else "blocked")
        assert stop.key == key and stop.actions == 0 and "回信" not in stop.counters
        assert stop.counters["船票"] == int(suffix != "empty")


def test_yarn_checks_each_ending_and_rejects_unmapped_conditions(tmp_path):
    source = Path(__file__).resolve().parents[3] / "presenter/Portable/examples/ferry/last-light.yarn"
    output = tmp_path / "brief.json"
    report = build_yarn(YarnBuildInput(source=str(source), output=str(output)))
    assert [note.reason for note in report.notes] == ["pause"]
    assert report.delivery and not report.delivery.check.issues
    routes = report.delivery.check.routes
    assert len(routes) == 2 and all(r.completed for r in routes)
    assert "#line:" not in json.loads(output.read_text(encoding="utf8"))["files"]["story.arc"]
    unsupported = tmp_path / "guard.yarn"
    unsupported.write_text("title: Start\n---\n<<if $gate>>\n门开了。\n<<endif>>\n===", encoding="utf8")
    rejected = tmp_path / "unsafe.json"
    report = build_yarn(YarnBuildInput(source=str(unsupported), output=str(rejected)))
    assert not report.delivery and not rejected.exists()
    assert [(n.line,n.reason) for n in report.notes] == [(3,"command"),(5,"command")]


def test_reader_focus_replays_selected_route_before_creating_projects(tmp_path):
    from story.game_runtime import TrialInput, trial_game

    sample = Path(__file__).resolve().parents[3] / "client/src/examples/linked-scenes/zh-CN.sequence.json"
    output = tmp_path / "trial.json"
    build_idea(IdeaBuildInput(input=json.loads(sample.read_bytes()), output=str(output)))
    files = json.loads(output.read_bytes())["files"]
    route = next(r for r in files["routes.json"] if r["id"] == "path-1-1")
    files["routes.json"] = [route]
    path = GameRoutes.model_validate([route]).root[0].trial_path()
    run = trial_game(TrialInput(source=files["story.arc"], **path.model_dump()))
    visit = run.visits[-1]
    assert visit.events == 1
    focus = dict(route=route["id"], scene=run.package.lines[visit.at].scene,
                 line=run.package.source_map.locations[visit.at].line, step=len(run.visits)-1,
                 choices=visit.choices, events=visit.events)
    brief = dict(format="sparkarc.handoff.v1", files=files, reader_review=dict(focus=focus, evidence=["私信原话"]))
    target = tmp_path / "project"
    args = GameInitInput(handoff=str(output), output=str(target))
    for changed in (dict(events=0), dict(step=4095), dict(route="another"), dict(line=True)):
        brief["reader_review"]["focus"] = {**focus, **changed}
        output.write_text(json.dumps(brief), encoding="utf8")
        with pytest.raises(PackageError, match="复测位置"):
            init_game(args)
        assert not target.exists()
    brief["reader_review"]["focus"] = focus
    output.write_text(json.dumps(brief), encoding="utf8")
    result = init_game(args)
    assert not result.check.issues and result.output
    assert (target / "Unity").is_dir() and (target / "Godot").is_dir()
    assert json.loads((target / "source/routes.json").read_bytes()) == [route]
    assert all("私信原话".encode() not in file.read_bytes() for file in target.rglob("*") if file.is_file())


def test_serial_passes_only_earned_items_and_delays_exchange_until_event(tmp_path):
    sample = Path(__file__).resolve().parents[3] / "client/src/examples/linked-scenes/zh-CN.sequence.json"
    idea = json.loads(sample.read_bytes())
    output = tmp_path / "duet.json"
    built = build_idea(IdeaBuildInput(input=idea, output=str(output)))
    assert not built.check.issues
    text = output.read_text(encoding="utf8")
    assert all(act["idea"]["novel"] not in text and act["idea"]["seed"] not in text for act in idea["acts"])
    files = json.loads(text)["files"]
    routes = GameRoutes.model_validate(files["routes.json"]).root
    results = trial_cases(TrialCases(source=files["story.arc"], paths=[r.trial_path() for r in routes]))
    outcomes = dict(zip((r.id for r in routes), results, strict=True))
    assert len(outcomes) == 5
    assert outcomes["path-1-1"].counters == {"半张收据": 0, "旧地址": 0, "钥匙": 1}
    assert outcomes["path-1-1-waiting"].counters == {"半张收据": 0, "旧地址": 1}
    assert outcomes["path-2-1"].status == "blocked" and outcomes["path-2-1"].key == "旧地址"
    assert outcomes["path-2-2"].counters == {"半张收据": 1, "旧地址": 0}
