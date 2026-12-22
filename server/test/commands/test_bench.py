import json

from commands.bench import ROOT

from commands.__main__ import main


def test_bench_without_secrets_or_upstream(monkeypatch, capsys):
    monkeypatch.setenv("SPARKARC_MCP_KEY", "sensitive-test-marker")
    assert main(["bench", "run", "--json"]) == 0
    output = capsys.readouterr().out
    assert all(marker not in output for marker in ("sensitive-test-marker", "口令", "船票", "Users", "projects"))
    data = json.loads(output)["data"]
    routes = json.loads((ROOT / "routes.json").read_text(encoding="utf-8"))
    assert {"A", "B1", "B2", "C"} <= {r["id"] for r in routes}
    assert data["true_positive"] == sum(not r["expected"]["nanxing"] for r in routes)
    assert data["precision"] == data["recall"] == 1
    assert data["usage"] is data["model"] is None
    assert len(data["cases"]) == 3 * len(routes) + 4


def test_bench_localizes_failure_without_dropping_remaining_cases(monkeypatch, capsys):
    def fail(*_, **__):
        raise OSError("不应出现在输出中的用户路径")

    monkeypatch.setattr("commands.bench.commit_text", fail)
    assert main(["bench", "run", "--json"]) == 5
    output = capsys.readouterr().out
    assert "用户路径" not in output
    cases = json.loads(output)["data"]["cases"]
    assert [(item["case"], item["stage"]) for item in cases if not item["passed"]] == [
        ("save.stale", "persistence")]
    assert cases[-1]["passed"]


def test_extra_route_uses_declared_visits(tmp_path, monkeypatch, capsys):
    for name in ("manifest.json", "story.arc"):
        (tmp_path / name).write_bytes((ROOT / name).read_bytes())
    routes = json.loads((ROOT / "routes.json").read_text(encoding="utf-8"))
    loop = next(r for r in routes if r["id"] == "B2")
    routes.append({**loop, "id": "extra", "visits": 3,
                   "choices": [*loop["choices"][:-1], "再看一眼船票", "收好船票"]})
    (tmp_path / "routes.json").write_text(json.dumps(routes), encoding="utf-8")
    monkeypatch.setattr("commands.bench.ROOT", tmp_path)
    assert main(["bench", "run", "--json"]) == 0
    cases = json.loads(capsys.readouterr().out)["data"]["cases"]
    assert {item["case"] for item in cases if item["case"].startswith("fog.extra.")} == {
        "fog.extra.source", "fog.extra.broken", "fog.extra.fixed"
    }
