"""本地批检只从本次清单取目录，计划、跳过与真实检查分开。"""
import json
import shutil
from pathlib import Path

from commands.__main__ import main


def test_game_batch_plans_stops_and_resumes_from_explicit_list(tmp_path, capsys, monkeypatch):
    source = Path(__file__).resolve().parents[3] / "presenter/Portable/examples/ferry"
    shutil.copytree(source, tmp_path / "first")
    shutil.copytree(source, tmp_path / "last")
    monkeypatch.chdir(tmp_path)
    Path("units.json").write_text('["first","missing","last"]', encoding="utf8")

    def run(*options, code=0):
        assert main(["game", "batch", "--input", "units.json", *options, "--json"]) == code
        return json.loads(capsys.readouterr().out)

    plan = run("--only", "1,3", "--plan")["data"]
    assert [r["status"] for r in plan["items"]] == ["planned", "excluded", "planned"]
    assert not plan["full"] and plan["checked"] == 0
    assert run("--only", "3-1", code=2)["error"]["code"] == "invalid_request"
    initial = run("--stop-on-error", code=5)
    assert initial["data"]["retry"] == [2, 3]
    assert [r["status"] for r in initial["data"]["items"]] == ["passed", "invalid", "stopped"]
    Path("previous.json").write_text(json.dumps(initial), encoding="utf8")
    replay = run("--previous", "previous.json", code=5)["data"]
    assert [r["status"] for r in replay["items"]] == ["unchanged", "invalid", "passed"]
    assert replay["checked"] == 2 and not replay["full"] and replay["retry"] == [2]
    routes = Path("first/routes.json")
    revised = json.loads(routes.read_text(encoding="utf8"))
    revised[0]["ending"] = "未发生的结局"
    routes.write_text(json.dumps(revised), encoding="utf8")
    changed = run("--previous", "previous.json", "--only", "1", code=5)["data"]
    assert changed["items"][0]["first_issue"]["code"] == "route_ending_missing"
    assert changed["retry"] == [1] and changed["checked"] == 1
