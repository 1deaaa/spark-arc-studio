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
    assert len(data["cases"]) == 3 * len(routes) + 20
    assert data["simulated"] and data["comparison"] is None
    assert {c["stage"] for c in data["cases"]} == {"tool", "persistence", "observation", "model", "runtime"}
    assert len(data["implementation"]) == 64
    assert {"adapt.parallel", "adapt.locked_voice", "adapt.deleted", "context.tail", "fog.adaptation", "arc.revisit", "game.save", "novel.long_edit", "session.disconnected"} <= {
        c["case"] for c in data["cases"]
    }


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
    for name in ("manifest.json", "story.arc", "novel.md"):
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


def test_compare_local_reports_and_redact_prior_inputs(tmp_path, capsys, monkeypatch):
    assert main(["bench", "run", "--json"]) == 0
    baseline = json.loads(capsys.readouterr().out)
    data = baseline["data"]
    data["prompt"] = "private-prompt-marker"
    data["tools"] = ["private-tool-marker"]
    for case in data["cases"]:
        if case["case"] in ("arc.unknown", "session.disconnected"):
            case["passed"] = False
            case["reason"] = "private-reason-marker"
    path = tmp_path / "prior.json"
    path.write_text(json.dumps(baseline), encoding="utf-8-sig")
    monkeypatch.setattr("commands.bench_cases._session", lambda fault: fault not in ("disconnected", "cancelled"))
    assert main(["bench", "run", "--baseline", str(path), "--json"]) == 5
    output = capsys.readouterr().out
    assert "private-" not in output and str(tmp_path) not in output
    comparison = json.loads(output)["data"]["comparison"]
    assert comparison == dict(changed_fields=["prompt", "tools"], regressed=["session.cancelled"],
                              recovered=["arc.unknown"], still_failing=["session.disconnected"])


def test_comparison_rejects_mismatched_fixtures_duplicates_and_oversize(tmp_path, capsys):
    assert main(["bench", "run", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)["data"]
    path = tmp_path / "private-report.json"
    args = ["bench", "run", "--baseline", str(path), "--json"]
    for payload in [dict(data, corpus="different"), dict(data, cases=data["cases"] + data["cases"][:1]),
                    dict(data, cases=data["cases"][1:]), {"command": "novel.preview", "data": data}]:
        path.write_text(json.dumps(payload), encoding="utf8")
        assert main(args) == 2
        output = capsys.readouterr()
        assert "private-report" not in output.err + output.out
    path.write_bytes(b" " * 2_097_153)
    assert main(args) == 2


def test_adaptation_drift_and_context_leak_are_independent(tmp_path, monkeypatch, capsys):
    from commands import bench_cases

    for name in ("manifest.json", "routes.json", "story.arc"):
        (tmp_path / name).write_bytes((ROOT / name).read_bytes())
    (tmp_path / "novel.md").write_text("已另行改写的小说", encoding="utf-8")
    monkeypatch.setattr("commands.bench.ROOT", tmp_path)
    build = bench_cases.build_chat_prompt_layout

    def leak(**kwargs):
        layout = build(**kwargs)
        layout.system_instruction += layout.active_context
        return layout

    monkeypatch.setattr(bench_cases, "build_chat_prompt_layout", leak)
    assert main(["bench", "run", "--json"]) == 5
    output = capsys.readouterr().out
    assert "已另行改写" not in output
    cases = json.loads(output)["data"]["cases"]
    assert {case["case"]: case["stage"] for case in cases if not case["passed"]} == {
        "context.tail": "observation", "fog.adaptation": "runtime",
    }
